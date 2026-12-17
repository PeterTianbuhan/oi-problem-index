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


def package(folder, core):
    name = "oi-core" if core else "oi"
    path = folder / (name + ".sqlite")
    counts = index.build(path, core=core)
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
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
        manifest = {
            "format": 1,
            "oi": package(folder, False),
            "oi-core": package(folder, True),
            "source_sha256": {p.relative_to(index.ROOT).as_posix(): sha256(p)
                              for p in sorted(index.BASE.glob("*/*.tsv"))},
            "attribution": "See SOURCES.md. oi includes OI Wiki and CP-Algorithms CC BY-SA 4.0 references. "
                           "oi-core omits both reference tables. Underlying works retain their own terms.",
        }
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
