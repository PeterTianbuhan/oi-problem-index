#!/usr/bin/env python3
"""One record per selected problem. Reconcile an optional judge inventory locally."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import index
import registry

HEADER = ["local_id", "reference", "relation"]
RELATIONS = {"exact", "candidate", "related", "variant"}


def read_inventory(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, delimiter="\t", strict=True)
        if next(reader, None) != HEADER:
            raise ValueError("expected a TSV with local_id, reference, relation")
        for row in reader:
            if (len(row) != 3 or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_./:-]*", row[0])
                    or not row[1].strip() or any(ord(c) < 32 for c in row[1]) or row[2] not in RELATIONS):
                raise ValueError(f"invalid inventory row at line {reader.line_num}")
            yield tuple(row)


def inventory(db, records):
    """Use exact lookups only. A local ID claiming distinct PIDs cannot cover either silently."""
    claims = defaultdict(lambda: defaultdict(set))
    by_local = defaultdict(set)
    issues = []
    for local, ref, relation in records:
        if relation not in RELATIONS:
            raise ValueError("invalid inventory relation")
        ids = index.exact(db, ref)
        pids = [registry.pid_for(db, root) for root in ids]
        if len(ids) != 1:
            issues.append({"local_id": local, "reference": ref,
                           "status": "ambiguous" if ids else "unknown", "pids": pids})
            relation = "candidate"
        for pid in pids:
            claims[pid][relation].add(local)
            if relation == "exact":
                by_local[local].add(pid)
    return claims, {k for k, v in by_local.items() if len(v) > 1}, issues


def selected(db, sources=(), works=(), editions=()):
    """Resolve each source through its original handles at this version of the registry."""
    known = {k for k, in db.execute("SELECT source_id FROM selected_source")}
    sources, works = set(sources), set(works)
    unknown = sources - known
    if unknown:
        raise ValueError("unknown selection: " + ", ".join(sorted(unknown)))
    selected_sources = sources if sources or works or editions else known
    papers = {index.normalize(name): name for name in editions}
    matched_papers = set()
    tasks = {}
    seen = set()
    rows = db.execute("""
        SELECT r.pid,i.id,p.title,r.source_id,r.kind,r.edition,r.section,r.position,
               r.handle,r.listed_handle,r.source
        FROM target_reason r JOIN identity i USING(pid) JOIN problem p ON p.id=i.id
        ORDER BY r.pid,r.source_id,r.edition,r.section,r.position,r.handle""")
    fields = [x[0] for x in rows.description][3:]
    for pid, root, title, *row in rows:
        source_id, kind, edition, section, position, handle, listed, url = row
        by_paper = kind == "contest" and index.normalize(edition) in papers
        if by_paper:
            matched_papers.add(index.normalize(edition))
        if not by_paper and source_id not in selected_sources and not (kind == "reference" and edition in works):
            continue
        if kind == "reference" and edition in works:
            seen.add((edition, section, position, listed, url))
        item = tasks.setdefault(pid, {"pid": pid, "id": root, "title": title, "selected_by": []})
        item["selected_by"].append(dict(zip(fields, row)))
    missing = sorted(papers[name] for name in papers.keys() - matched_papers)
    if missing:
        raise ValueError("unknown or unselected contest edition: " + ", ".join(missing))
    # A caller may choose a complete book, a local bibliography or a
    # separately licensed work. Reuse catalogued positions exactly once.
    for work in sorted(works):
        found = False
        for pid, root, title, section, position, handle, url in db.execute("""
                SELECT c.pid,c.id,p.title,b.section,b.locator,b.handle,b.source
                FROM citation b JOIN catalog c USING(handle) JOIN problem p ON p.id=c.id
                WHERE b.work=? ORDER BY b.section,b.locator,b.handle,b.source""", (work,)):
            found = True
            if (work, section, position, handle, url) in seen:
                continue
            item = tasks.setdefault(pid, {"pid": pid, "id": root, "title": title, "selected_by": []})
            item["selected_by"].append(dict(zip(fields, (
                "work:" + work, "reference", work, section, position, handle, handle, url))))
        if not found:
            raise ValueError("unknown work: " + work)
    for item in tasks.values():
        item["sources"] = sorted({r["source_id"] for r in item["selected_by"]})
    return tasks


def reconcile(db, sources=(), records=None, *, works=(), editions=()):
    tasks = selected(db, sources, works, editions)
    holds = defaultdict(list)
    for left, right, note, source in db.execute("""
            SELECT a.pid,b.pid,v.note,v.source FROM separation v
            JOIN catalog a ON a.handle=v.left_handle JOIN catalog b ON b.handle=v.right_handle
            WHERE v.status='hold' ORDER BY a.pid,b.pid"""):
        for a, b in ((left, right), (right, left)):
            holds[a].append({"other": b, "note": note, "source": source})

    claims, conflicts, issues = inventory(db, records if records is not None else ())
    nearby = defaultdict(list)
    if records is not None:
        for variant, original, relation in db.execute("""
                SELECT DISTINCT a.pid,b.pid,v.relation FROM variant v
                JOIN catalog a ON a.handle=v.handle JOIN catalog b ON b.handle=v.original
                ORDER BY 1,2,3"""):
            for pid, other in ((variant, original), (original, variant)):
                local = claims.get(other, {}).get("exact")
                if pid in tasks and local:
                    nearby[pid].append({"pid": other, "local_ids": sorted(local),
                                        "variant": variant, "original": original, "relation": relation})
    for pid, task in tasks.items():
        if holds[pid]:
            task["identity_review"] = holds[pid]
        if records is None:
            continue
        evidence = claims[pid]
        exact = evidence.get("exact", set())
        flags = []
        if len(exact) > 1:
            flags.append("multiple_local_ids")
        if conflicts & exact:
            flags.append("local_id_collision")
        if exact & (evidence.get("variant", set()) | evidence.get("related", set())):
            flags.append("conflicting_relations")
        if not exact and nearby[pid]:
            task["other_versions"] = nearby[pid]
            flags.append("other_version_only")
        if not exact and holds[pid]:
            flags.append("unresolved_identity")
        if not exact and "candidate" in evidence:
            flags.append("possible_match")
        if not exact and ("variant" in evidence or "related" in evidence):
            flags.append("non_equivalent")
        task["status"] = "review" if flags else "covered" if exact else "unmatched"
        task["local"] = {k: sorted(v) for k, v in sorted(evidence.items())}
        task["flags"] = flags

    # A book can cite one task more than once. Rank by distinct selected sources only.
    result = sorted(tasks.values(), key=lambda t: (-len(t["sources"]), t["pid"]))
    summary = {"targets": len(result), "positions": sum(len(t["selected_by"]) for t in result),
               "multi_source": sum(len(t["sources"]) > 1 for t in result),
               "identity_review": sum("identity_review" in t for t in result)}
    if records is not None:
        states = Counter(t["status"] for t in result)
        summary.update({k: states[k] for k in ("covered", "review", "unmatched")})
        summary["unresolved_inputs"] = len(issues)
    return {"summary": summary, "items": result, "unresolved": issues}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=index.DEFAULT_DB)
    parser.add_argument("--source", action="append", default=[], help="source ID, may be repeated")
    parser.add_argument("--edition", action="append", default=[], help="full name of a selected contest or division, may be repeated")
    parser.add_argument("--work", action="append", default=[], help="exact citation work title, may be repeated")
    parser.add_argument("--inventory", type=Path, help="local TSV of public problem correspondences")
    parser.add_argument("--json", action="store_true", help="include all occurrences and unresolved inputs")
    args = parser.parse_args()
    db = sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        if not registry.enabled(db):
            parser.error("rebuild the database with permanent IDs and selected sources")
        records = read_inventory(args.inventory) if args.inventory else None
        result = reconcile(db, args.source, records, works=args.work, editions=args.edition)
        print(json.dumps(result if args.json else result["summary"], ensure_ascii=False, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, csv.Error, sqlite3.Error) as exc:
        sys.exit(str(exc))
