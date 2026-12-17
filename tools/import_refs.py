#!/usr/bin/env python3
"""Build an optional local reference layer from a user-supplied source checkout."""
import argparse
import csv
from collections import Counter
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import index


def usaco(source, revision):
    files = sorted(source.rglob("*.problems.json"))
    if not files:
        raise ValueError("expected a USACO Guide content directory with .problems.json files")
    for path in files:
        data = json.loads(path.read_text(encoding="utf-8"))
        module = data["MODULE_ID"]
        filename = quote(path.relative_to(source).as_posix())
        citation = f"https://github.com/cpinitiative/usaco-guide/blob/{revision}/content/{filename}"
        for label, values in data.items():
            if isinstance(values, list):
                for rank, item in enumerate(values, 1):
                    yield "USACO Guide", module, f"{label} #{rank}", item.get("url", ""), citation


def sfoi(source, revision):
    section = None
    for n, line in enumerate(source.read_text(encoding="utf-8").splitlines(), 1):
        m = re.match(r"^#{2,}\s+(Part\s+\d+.*)", line)
        if m:
            section = m[1].strip()
        if not section:
            continue
        for k in re.findall(r"\]\(https?://(?:www\.)?luogu\.com\.cn/problem/(?:solution/)?([\w-]+)(?=[)#?/\s])", line):
            url = "https://www.luogu.com.cn/problem/" + k
            citation = f"https://github.com/SFOI-Team/luogu-problem-list/blob/{revision}/list.md#L{n}"
            yield "SFOI", section, f"L{n}", url, citation


def match(db, url):
    """Keep the referenced site handle, even if its identity has a different display ID."""
    if not isinstance(url, str) or not url:
        return None
    hits = db.execute("SELECT handle FROM site WHERE url=? ORDER BY handle", (url,)).fetchall()
    if len(hits) == 1:
        return hits[0][0]
    handle = index.url_handle(url)
    if not handle:
        return None
    row = db.execute("SELECT handle FROM site WHERE handle=?", (handle,)).fetchone()
    return row[0] if row else None


def collect(db, source_rows):
    resolved = set()
    counts = Counter()
    for work, section, locator, url, citation in source_rows:
        counts["mentions"] += 1
        h = match(db, url)
        if not h:
            counts["unresolved"] += 1
            continue
        row = (work, section, locator, h, citation)
        if row in resolved:
            counts["duplicate"] += 1
        resolved.add(row)
    if not resolved:
        raise ValueError("no unambiguous references found")
    counts["written"] = len(resolved)
    return sorted(resolved), dict(counts)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("kind", choices=("usaco", "sfoi"))
    p.add_argument("source", type=Path, help="content directory or list.md file")
    p.add_argument("--revision", required=True, help="source Git commit or branch")
    p.add_argument("--db", type=Path, default=index.DEFAULT_DB)
    args = p.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", args.revision):
        p.error("use a commit hash or a simple branch name")
    db = sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        generator = usaco if args.kind == "usaco" else sfoi
        result, counts = collect(db, generator(args.source, args.revision))
    finally:
        db.close()
    folder = index.ROOT / "local"
    folder.mkdir(exist_ok=True)
    dest = folder / (args.kind + ".tsv")
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        staging = Path(tmp) / dest.name
        with staging.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
            writer.writerow(index.FIELDS["refs"].split())
            writer.writerows(result)
        list(index.read_rows(Path(tmp), "refs", optional=[staging]))
        os.replace(staging, dest)
    print(json.dumps({"output": str(dest.relative_to(index.ROOT)), **counts}))


if __name__ == "__main__":
    try:
        main()
    except (KeyError, ValueError, OSError, csv.Error, sqlite3.Error) as error:
        sys.exit(str(error))
