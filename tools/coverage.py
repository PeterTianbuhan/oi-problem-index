#!/usr/bin/env python3
"""Measure exact URL coverage on local verification-helper tests, without executing them."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
import tarfile
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import index

# Two common formats used by competitive-verifier and verification-helper.
PROBLEM = re.compile(
    rb'(?m)^[ \t]*(?:#[ \t]*define[ \t]+PROBLEM[ \t]+"(https?://[^"\s]+)"'
    rb'|//[ \t]*competitive-verifier:[ \t]*PROBLEM[ \t]+(https?://[^\s]+))'
)
SUFFIXES = (".test.cpp", ".test.cc", ".test.hpp")
LIMIT = 2 * 1024 * 1024


def sources(path):
    if path.is_dir():
        for p in sorted(path.rglob("*")):
            if (p.name.endswith(SUFFIXES) and not p.is_symlink() and p.is_file()
                    and p.stat().st_size <= LIMIT):
                yield p.read_bytes()
    else:
        with tarfile.open(path, "r|*") as archive:
            for member in archive:
                if member.isfile() and member.name.endswith(SUFFIXES) and member.size <= LIMIT:
                    with archive.extractfile(member) as stream:
                        yield stream.read()


def urls(path):
    result = set()
    for raw in sources(path):
        src = re.sub(rb"\\\r?\n", b"", raw)
        for m in PROBLEM.finditer(src):
            # A designated dummy URL is a placeholder, not a test against that problem.
            if b"DUMMY" in src[m.end():].partition(b"\n")[0]:
                continue
            result.add((m[1] or m[2]).decode("utf-8"))
    return result


def measure(db, sample):
    result = Counter(total=0, unique=0, ambiguous=0, unknown=0)
    for url in sorted(set(sample)):
        ids = index.exact(db, url)
        result["total"] += 1
        result["unique" if len(ids) == 1 else "ambiguous" if ids else "unknown"] += 1
    return dict(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=index.DEFAULT_DB)
    parser.add_argument("--exclude", action="append", default=[], type=Path,
                        help="remove URLs in a prior checkout or tar archive (repeatable)")
    parser.add_argument("paths", nargs="+", type=Path, help="checkout directory or tar archive")
    args = parser.parse_args()
    all_urls = set()
    db = sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        inputs = []
        for path in args.paths:
            sample = urls(path)
            if not sample:
                parser.error(f"no literal problem URLs in {path}")
            inputs.append({"source": path.name, **measure(db, sample)})
            all_urls.update(sample)
        before = len(all_urls)
        for path in args.exclude:
            excluded = urls(path)
            if not excluded:
                parser.error(f"no literal problem URLs in excluded path {path}")
            all_urls.difference_update(excluded)
        digest = hashlib.sha256(("\n".join(sorted(all_urls)) + ("\n" if all_urls else "")).encode())
        hosts = Counter(urlsplit(url).hostname for url in all_urls)
        print(json.dumps({"sources": inputs, "combined": measure(db, all_urls),
                          "excluded": before - len(all_urls), "url_sha256": digest.hexdigest(),
                          "hosts": dict(sorted(hosts.items()))}, ensure_ascii=False, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()
