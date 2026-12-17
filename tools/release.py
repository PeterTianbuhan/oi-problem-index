#!/usr/bin/env python3
"""Rebuild the public downloads offline from the versioned tables."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
from contextlib import contextmanager

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import index
from tools import maintain, targets


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


@contextmanager
def compressed(path):
    with path.open("wb") as f, gzip.GzipFile(filename="", mode="wb", fileobj=f, mtime=0, compresslevel=6) as z:
        yield z


def export(db, path):
    count = 0
    with compressed(path) as out:
        for (root,) in db.execute("SELECT id FROM problem ORDER BY id"):
            record = index.entry(db, root)
            out.write((json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n").encode())
            count += 1
    return count


def export_map(db, dest):
    """One handle per line. Split PIDs have one row per possible destination."""
    with compressed(dest) as out:
        out.write(b"reference\tpid\tstatus\n")
        for h, pid in db.execute("SELECT handle,pid FROM catalog ORDER BY handle"):
            out.write(f"{h}\t{pid}\tcurrent\n".encode("utf-8"))
        for h, pid, status in db.execute("""
                SELECT requested,pid,CASE WHEN requested=pid THEN 'current'
                    WHEN EXISTS (SELECT 1 FROM redirect r WHERE r.old_pid=requested AND r.pid!=v.pid)
                    THEN 'split' ELSE 'merged' END
                FROM resolved v ORDER BY requested,pid"""):
            out.write(f"{h}\t{pid}\t{status}\n".encode("utf-8"))


def package(folder, core, metadata):
    name = "oi-core" if core else "oi"
    path = folder / (name + ".sqlite")
    counts = index.build(path, core=core)
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        seal = maintain.verify_seal(db)
        if core:
            if metadata["checkpoint"] != seal:
                raise ValueError("inconsistent identity checkpoints")
        else:
            metadata["checkpoint"] = seal
            metadata["review"] = maintain.review(db)
            export_map(db, folder / "identifiers.tsv.gz")
            selected = targets.reconcile(db)
            metadata["selection"] = selected["summary"]
            if len(selected["items"]) != counts["targets"]:
                raise ValueError("target export incomplete")
            with compressed(folder / "targets.jsonl.gz") as out:
                for item in selected["items"]:
                    out.write((json.dumps(item, ensure_ascii=False, separators=(",", ":")) + "\n").encode())
        with compressed(folder / (name + ".sqlite.gz")) as out, path.open("rb") as source:
            shutil.copyfileobj(source, out)
        if export(db, folder / (name + ".jsonl.gz")) != counts["problem"]:
            raise ValueError("JSONL export incomplete")
    finally:
        db.close()
    path.unlink()
    return counts


def main():
    dest = index.ROOT / "dist" / "release"
    dest.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as work:
        folder = Path(work)
        metadata = {}
        manifest = {
            "format": 2,
            "oi": package(folder, False, metadata),
            "oi-core": package(folder, True, metadata),
            **metadata,
            "source_sha256": {p.relative_to(index.ROOT).as_posix(): sha256(p)
                              for p in sorted(index.BASE.glob("*/*.tsv"))},
            "attribution": "See SOURCES.md. oi includes OI Wiki and CP-Algorithms CC BY-SA 4.0 references. "
                           "oi-core omits both reference tables. Underlying works retain their own terms.",
        }
        for key in manifest["oi"]:
            if key not in {"citation", "oi_wiki", "cp_algorithms"} and manifest["oi"][key] != manifest["oi-core"][key]:
                raise ValueError("registry mismatch between editions: " + key)
        for name in ("SOURCES.md", "LICENSES/CC0-1.0.txt", "LICENSES/CC-BY-SA-4.0.txt"):
            shutil.copyfile(index.ROOT / name, folder / Path(name).name)
        (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        digest = "".join(f"{sha256(path)}  {path.name}\n" for path in sorted(folder.iterdir()))
        (folder / "SHA256SUMS").write_text(digest, encoding="utf-8")
        for path in folder.iterdir():
            os.replace(path, dest / path.name)
    print(json.dumps(manifest["oi"], ensure_ascii=False, indent=2))
    print(dest)


if __name__ == "__main__":
    main()
