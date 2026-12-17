#!/usr/bin/env python3
"""Compare public Codeforces or AtCoder resource downloads with the index, offline."""
import argparse
import csv
from collections import Counter
import json
from pathlib import Path
import re
import sqlite3
import sys
import unicodedata

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import index


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def clean(value):
    text = " ".join("".join(" " if unicodedata.category(c) in ("Cc", "Cf", "Cs") else c for c in value).split())
    if not text:
        raise ValueError("empty title")
    return text


def cf_rows(problems, contests):
    if problems["status"] != "OK" or contests["status"] != "OK":
        raise ValueError("Codeforces API did not return OK")
    done = {row["id"] for row in contests["result"] if row["phase"] == "FINISHED"}
    for row in problems["result"]["problems"]:
        cid, pos = row["contestId"], row["index"]
        if cid not in done:
            continue
        yield ("cf:" + str(cid) + pos, clean(row["name"]),
               f"https://codeforces.com/problemset/problem/{cid}/{pos}", "CF " + str(cid), pos,
               f"https://codeforces.com/contest/{cid}")


PRACTICE = {"practice", "practice2", "abs", "tessoku-book", "math-and-algorithm", "typical90",
            "APG4b", "APG4bPython", "pastbook2022", "typical-algorithm", "abc-like", "dp"}


def at_rows(problems, assignments):
    entries = {p["id"]: p for p in problems}
    for row in assignments:
        cid, task = row["contest_id"], row["problem_id"]
        if cid.startswith("adt_") or cid in PRACTICE:
            continue
        name = clean(entries[task]["name"])
        yield ("atcoder:" + task, name, f"https://atcoder.jp/contests/{cid}/tasks/{task}",
               "AtCoder " + cid, row["problem_index"], f"https://atcoder.jp/contests/{cid}/tasks")


def compare(db, records):
    seen = set()
    for h, name, url, event, task, source in records:
        if not index.HANDLE.fullmatch(h) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_-]*", task):
            raise ValueError(f"unexpected handle or slot {h!r} {task!r}")
        index.check_url(url)
        index.check_url(source)
        pair = (event, task)
        if pair in seen:
            raise ValueError(f"repeated position {pair}")
        seen.add(pair)
        site = db.execute("SELECT id,title FROM site WHERE handle=?", (h,)).fetchone()
        slot = db.execute("""SELECT s.id FROM contest c JOIN site s USING(handle)
                             WHERE c.event=? AND c.day='-' AND c.task=?""", pair).fetchone()
        issues = []
        if not site:
            issues.append("new-handle")
        elif site[1] != name:
            issues.append("title")
        if not slot:
            issues.append("new-position")
        elif not site or site[0] != slot[0]:
            issues.append("conflict")
        if issues:
            if name.startswith(("=", "+", "-", "@", "'")):
                name = "'" + name
            yield ",".join(issues), h, name, url, event, task, source


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("kind", choices=("cf", "atcoder"))
    p.add_argument("problems", type=Path, help="problemset.problems or problems.json")
    p.add_argument("events", type=Path, help="contest.list or contest-problem.json")
    p.add_argument("--db", type=Path, default=index.DEFAULT_DB)
    args = p.parse_args()
    generator = cf_rows if args.kind == "cf" else at_rows
    db = sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        changes = list(compare(db, generator(load(args.problems), load(args.events))))
    finally:
        db.close()
    out = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    out.writerow("review handle title url event task source".split())
    out.writerows(changes)
    print(json.dumps(dict(Counter(row[0] for row in changes))), file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except (KeyError, ValueError, OSError, sqlite3.Error) as error:
        sys.exit(str(error))
