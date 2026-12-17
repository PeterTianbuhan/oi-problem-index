#!/usr/bin/env python3
"""Inspect identity edits, validate upgrades, and record immutable release prefixes."""
import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import index
import registry
from tools import duplicates


def plan(data):
    """Report differences between the reviewed ledger and the proposed site graph."""
    folder = data / "identity"
    known = {h for h, _, _ in index.read_rows(data, "sites")}
    roots = index.identities(known, index.read_rows(data, "same"))
    book = registry.Registry(registry.read(folder, "assignments", verify_seed=data == index.BASE))
    changes = list(registry.read(folder, "changes"))
    book.replay(changes, known, index.check_url)
    by_pid = defaultdict(set)
    by_root = defaultdict(set)
    for handle, pid in book.current.items():
        if handle in roots:
            by_pid[pid].add(roots[handle])
            by_root[roots[handle]].add(pid)
    return {
        "next_seq": int(changes[-1][0]) + 1 if changes else 1,
        "next_pid": f"OPI-{book.highest + 1:08d}",
        "missing_handles": sorted(book.current.keys() - known),
        "new_handles": [{"handle": h, "group": roots[h], "existing_pids": sorted(by_root[roots[h]])}
                        for h in sorted(known - book.current.keys())],
        "merges": {r: sorted(v) for r, v in sorted(by_root.items()) if len(v) > 1},
        "splits": {pid: sorted(v) for pid, v in sorted(by_pid.items()) if len(v) > 1},
    }


def verify_upgrade(previous, current):
    """Compare two read-only connections. Use indexed single-table reads for bounded work."""
    if not registry.enabled(current):
        raise ValueError("upgrade destination has no permanent registry")
    now = dict(current.execute("SELECT handle,pid FROM catalog"))
    # An old root is itself a public handle. It must still be uniquely addressable.
    lookup = {}
    for term, root in current.execute("SELECT term,id FROM lookup WHERE instr(term,':')>0"):
        if term in lookup:
            raise ValueError("ambiguous source handle: " + term)
        lookup[term] = root
    roots = dict(current.execute("SELECT pid,id FROM identity"))
    old_handles = dict(previous.execute("SELECT handle,id FROM site"))
    missing = old_handles.keys() - now.keys()
    if missing:
        raise ValueError(f"{len(missing)} source handles lost, including {min(missing)}")
    for h in old_handles:
        if lookup.get(index.normalize(h)) != roots[now[h]]:
            raise ValueError("source no longer resolves correctly: " + h)
    old_keys = set(old_handles.values())
    stats = {"handles": len(old_handles), "previous_entries": len(old_keys),
             "display_key_changes": sum(roots[now[h]] != h for h in old_keys)}
    if not registry.enabled(previous):
        return stats
    # Keep both immutable decision details and the published seals.
    for table in ("identity_change", "checkpoint"):
        new = set(map(tuple, current.execute(f"SELECT * FROM {table}")))
        if any(tuple(r) not in new for r in previous.execute(f"SELECT * FROM {table}")):
            raise ValueError("published history was rewritten: " + table)
    target = defaultdict(set)
    for old, new in current.execute("SELECT requested,pid FROM resolved"):
        target[old].add(new)
    for old, pid in previous.execute("SELECT requested,pid FROM resolved"):
        if not target[pid] or not target[pid].issubset(target[old]):
            raise ValueError("retired PID no longer resolves: " + old)
    for handle, pid in previous.execute("SELECT handle,pid FROM catalog"):
        if now[handle] not in target[pid]:
            raise ValueError(f"lost lineage for {handle} / {pid}")
    lookup = defaultdict(set)
    for term, root in current.execute("SELECT term,id FROM lookup WHERE term GLOB 'opi-[0-9]*'"):
        lookup[term].add(root)
    for old, pids in target.items():
        if lookup[old.lower()] != {roots[pid] for pid in pids}:
            raise ValueError("PID lookup disagrees with lineage: " + old)
    stats["ambiguous_pids"] = sum(len(v) > 1 for v in target.values())
    return stats


def review(db):
    """Ensure no new candidate pair can silently bypass the review queue."""
    items = list(duplicates.inspect(db))
    outstanding = [p for row in items for p in row["pairs"] if p["status"] == "unreviewed"]
    if outstanding:
        raise ValueError(f"{len(outstanding)} unreviewed pairs; run tools/duplicates.py --list")
    return {"flagged_groups": len(items),
            "flagged_hold_pairs": sum(p["status"] == "hold" for row in items for p in row["pairs"])}


def verify_seal(db):
    last = db.execute("SELECT COALESCE(max(seq),0) FROM identity_change").fetchone()[0]
    states = list(db.execute("SELECT * FROM checkpoint ORDER BY through_seq,version"))
    if not states or states[-1][1] != last:
        raise ValueError("unsealed decisions; run tools/maintain.py seal VERSION")
    version, through, digest = max(states, key=lambda r: tuple(map(int, r[0][1:].split("."))))
    if through != last:
        raise ValueError("latest version does not cover all decisions")
    return {"version": version, "through": through, "sha256": digest}


def seal(folder, version):
    if not re.fullmatch(r"v[0-9]+(?:\.[0-9]+)+", version):
        raise ValueError("expected a numeric tag like v2026.12.17.3")
    records = list(registry.checkpoints(folder))
    seq, digest = max(registry.digest_changes(folder).items())
    if any(record[0] == version for record in records):
        if records[-1] == (version, seq, digest):
            return
        raise ValueError("version already sealed")
    if records and tuple(map(int, version[1:].split("."))) <= tuple(map(int, records[-1][0][1:].split("."))):
        raise ValueError("new checkpoint version must increase")
    path = folder / "checksums.tsv"
    with tempfile.TemporaryDirectory(dir=folder) as work:
        tmp = Path(work) / path.name
        tmp.write_bytes(path.read_bytes() + f"{version}\t{seq}\t{digest}\n".encode("utf-8"))
        os.replace(tmp, path)


def open_readonly(path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("plan", help="show proposed groups and unallocated source handles")
    approve = sub.add_parser("seal", help="validate source tables and append a release checkpoint")
    approve.add_argument("version")
    upgrade = sub.add_parser("upgrade", help="check all identifiers from an older snapshot")
    upgrade.add_argument("previous", type=Path)
    upgrade.add_argument("--db", default=index.DEFAULT_DB, type=Path)
    args = parser.parse_args()
    if args.action == "plan":
        result = plan(index.BASE)
    elif args.action == "seal":
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "registry.sqlite"
            index.build(path)
            db = open_readonly(path)
            try:
                result = review(db)
            finally:
                db.close()
        seal(index.BASE / "identity", args.version)
        result["sealed"] = args.version
    else:
        old = open_readonly(args.previous)
        db = open_readonly(args.db)
        try:
            result = verify_upgrade(old, db)
        finally:
            old.close()
            db.close()
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, sqlite3.Error) as exc:
        sys.exit(str(exc))
