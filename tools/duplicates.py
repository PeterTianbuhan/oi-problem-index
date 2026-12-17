#!/usr/bin/env python3
"""Find identity conflicts, review explicit references and triage repeated names offline."""
import argparse
from collections import defaultdict
import json
from itertools import chain, combinations
from pathlib import Path
import re
import sqlite3
import sys
import unicodedata

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import index

MENTION = re.compile(
    r"(?<![a-zA-Z0-9])\b(PKU|POJ|UVa|BZOJ|UOJ|LOJ|CF|HDU|SPOJ|ZOJ|AcWing|SGU|TIOJ|QOJ|"
    r"CodeForces|Uva[- ]?Live|LightOJ|Timus)[\s:#_-]*(\d{1,6}[A-Z]?\d?)(?![a-zA-Z0-9])", re.I)

LABEL = re.compile(r"^[\[「【]([^】\]」]+)[】\]」]\s*(.*)")
MIRRORS = ("luogu:CF", "luogu:AT", "luogu:SP", "luogu:UVA", "timus-contest:",
           "yukicoder-internal:", "uva-internal:")


def compact(text):
    # Deliberately broad for a *candidate* list. Punctuation and alternate titles
    # can distinguish tasks. Never add a same_as edge based on this key alone.
    text = unicodedata.normalize("NFKD", text).casefold()
    text = text.replace("ł", "l").replace("đ", "d").replace("ø", "o")
    return re.sub("[^a-z0-9一-龥]+", "", text)


def groups(db):
    """Return normalized keys with all competing IDs and the matching source handles."""
    tagged = defaultdict(lambda: defaultdict(list))
    for handle, root, title in db.execute("SELECT handle,id,title FROM site ORDER BY handle"):
        if handle.startswith(MIRRORS):
            continue
        match = LABEL.match(title)
        if not match:
            continue
        event = compact(match[1])
        name = compact(match[2].split(" / ")[0])
        if name and re.search(r"[12][09]\d\d", event):
            tagged[event, name][root].append(handle)
    for (event, title), roots in sorted(tagged.items()):
        if len(roots) > 1:
            yield {"event_key": event, "title_key": title, "entries": dict(roots)}


def references(db):
    """Flag a foreign task number printed in a title, including explicit adaptations."""
    reported = set()
    for handle, root, title in db.execute("SELECT handle,id,title FROM site ORDER BY handle"):
        if handle.startswith(MIRRORS):
            continue
        for match in MENTION.finditer(title):
            site, code = match.groups()
            name = compact(site)
            name = {"codeforces": "cf", "pku": "poj"}.get(name, name)
            ref = name + ":" + code
            target = db.execute("SELECT id,handle FROM site WHERE handle=?", (ref,)).fetchone()
            if not target or target[0] == root or (handle, target[1]) in reported:
                continue
            reported.add((handle, target[1]))
            yield {"source": handle, "points_to": target[1],
                   "entries": {root: [handle], target[0]: [target[1]]}}


def usaco_names(db):
    """USACO reuses titles across divisions and years, including some shared tasks."""
    names = defaultdict(lambda: defaultdict(list))
    for handle, root, title in db.execute("""
            SELECT s.handle,s.id,s.title FROM site s
            WHERE s.handle GLOB 'usaco:*' ORDER BY s.handle"""):
        # Division annotations describe the paper, not the task. Keep numerals
        # and suffixes like II and III, which distinguish several series.
        name = re.sub(r"(?i)(?:\((?:Gold|Silver|Bronze|Platinum)(?: Level)?\)| [GSBP](?:/S)?)$", "", title)
        key = "".join(c for c in unicodedata.normalize("NFKC", name).casefold() if c.isalnum())
        if key:
            names[key][root].append(handle)
    for name, roots in sorted(names.items()):
        if len(roots) > 1:
            yield {"event_key": "usaco", "title_key": name, "entries": dict(roots)}


def relations(db):
    known = {}
    for table, a, b, label in (("variant", "handle", "original", "'variant'"),
                                ("separation", "left_handle", "right_handle", "r.status")):
        for x, y, status in db.execute(f"""
                SELECT s.id,t.id,{label} FROM {table} r
                JOIN site s ON s.handle=r.{a} JOIN site t ON t.handle=r.{b}"""):
            known[frozenset((x, y))] = status
    return known


def inspect(db):
    """Separate unknown pairs from explicit counterexamples, holds and linked variants."""
    decisions = relations(db)
    for item in chain(groups(db), references(db), usaco_names(db)):
        item["pairs"] = [{"left": a, "right": b,
                          "status": decisions.get(frozenset((a, b)), "unreviewed")}
                         for a, b in combinations(sorted(item["entries"]), 2)]
        yield item


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=index.DEFAULT_DB)
    parser.add_argument("--list", action="store_true", help="include candidate groups")
    parser.add_argument("--check", action="store_true", help="fail if any matching pair lacks a decision")
    args = parser.parse_args()
    db = sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        registered = db.execute("PRAGMA user_version").fetchone()[0] >= 2
        if args.check and not registered:
            parser.error("--check requires a database with the identity tables")
        candidates = list(inspect(db) if registered else chain(groups(db), references(db), usaco_names(db)))
        result = {"candidate_groups": len(candidates)}
        if registered:
            pairs = [p for item in candidates for p in item["pairs"]]
            result["pairs"] = {s: sum(p["status"] == s for p in pairs)
                               for s in ("unreviewed", "hold", "different", "variant")}
        if args.list:
            result["groups"] = candidates
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if args.check and result["pairs"]["unreviewed"]:
            raise SystemExit(1)
    finally:
        db.close()


if __name__ == "__main__":
    main()
