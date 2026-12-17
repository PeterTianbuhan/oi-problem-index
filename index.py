#!/usr/bin/env python3
"""Build and query the OI Problem Index with only the Python standard library."""
import argparse
import csv
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
import unicodedata
from urllib.parse import parse_qsl, unquote, urlsplit

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "data"
DEFAULT_DB = ROOT / "dist" / "oi.sqlite"
FIELDS = {
    "sites": "handle title url",
    "same": "handle same_as basis",
    "contests": "event day task handle source",
    "refs": "work section locator handle source",
    "topics": "handle topic",
    "variants": "handle original relation source",
}
HANDLE = re.compile(r"[a-z0-9-]+:[A-Za-z0-9_#.+/-]+")
SCHEMA = """
PRAGMA foreign_keys=ON;
PRAGMA user_version=1;
CREATE TABLE problem(id TEXT PRIMARY KEY, title TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE site(handle TEXT PRIMARY KEY COLLATE NOCASE, id TEXT NOT NULL REFERENCES problem,
                  title TEXT NOT NULL, url TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE same(handle TEXT PRIMARY KEY COLLATE NOCASE REFERENCES site, same_as TEXT NOT NULL COLLATE NOCASE REFERENCES site,
                  basis TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE contest(event TEXT NOT NULL, day TEXT NOT NULL, task TEXT NOT NULL,
                     handle TEXT NOT NULL COLLATE NOCASE REFERENCES site, source TEXT NOT NULL,
                     PRIMARY KEY(event, day, task, handle)) WITHOUT ROWID;
CREATE UNIQUE INDEX position ON contest(event, day, task) WHERE task != '-';
CREATE TABLE citation(work TEXT NOT NULL, section TEXT NOT NULL, locator TEXT NOT NULL,
                      handle TEXT NOT NULL COLLATE NOCASE REFERENCES site, source TEXT NOT NULL,
                      PRIMARY KEY(work,section,locator,handle,source)) WITHOUT ROWID;
CREATE TABLE topic(handle TEXT NOT NULL COLLATE NOCASE REFERENCES site, topic TEXT NOT NULL,
                   PRIMARY KEY(handle, topic)) WITHOUT ROWID;
CREATE TABLE variant(handle TEXT NOT NULL COLLATE NOCASE REFERENCES site, original TEXT NOT NULL COLLATE NOCASE REFERENCES site,
                     relation TEXT NOT NULL, source TEXT NOT NULL, PRIMARY KEY(handle,original)) WITHOUT ROWID;
CREATE TABLE lookup(term TEXT NOT NULL, id TEXT NOT NULL REFERENCES problem,
                    PRIMARY KEY(term, id)) WITHOUT ROWID;
CREATE INDEX site_id ON site(id);
CREATE INDEX site_url ON site(url);
CREATE INDEX contest_handle ON contest(handle);
CREATE INDEX citation_handle ON citation(handle);
CREATE INDEX variant_original ON variant(original);
CREATE INDEX topics_by_name ON topic(topic);
CREATE VIEW appearances AS
 SELECT s.id, c.event, c.day, c.task, c.handle, c.source FROM contest c JOIN site s USING(handle);
CREATE VIEW bibliography AS
 SELECT s.id, c.work, c.section, c.locator, c.handle, c.source FROM citation c JOIN site s USING(handle);
"""


def normalize(text):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text).casefold())


def ordering(value):
    # Numeric components in D2, T10, ABC042, etc. are compared numerically.
    return tuple((1, int(x)) if x.isdigit() else (0, x.casefold()) for x in re.split(r"(\d+)", value))


def check_url(text):
    url = urlsplit(text)
    if (url.scheme not in ("https", "http") or url.username is not None or url.port is not None
            or not url.hostname or not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", url.hostname)
            or url.hostname.endswith((".local", ".internal", ".invalid"))
            or "\\" in text or re.search(r"[\s<>]", text)):
        raise ValueError("expected a public source URL")
    allowed = {"page", "id", "pid", "cpid", "problem", "num", "space", "option", "Itemid",
               "problemSetProblemId", "category"}
    if any(k not in allowed for k, _ in parse_qsl(url.query, keep_blank_values=True)):
        raise ValueError("unexpected URL field")


def read_rows(folder, group, *, optional=(), core=False):
    header = FIELDS[group].split()
    files = sorted((folder / group).glob("*.tsv"))
    if group == "refs":
        if core:
            files = [f for f in files if f.name != "oi-wiki.tsv"]
        files += list(optional)
    for path in files:
        if path.is_symlink():
            raise ValueError("refusing symlink: " + str(path))
        with path.open(encoding="utf-8", newline="") as stream:
            rows = csv.reader(stream, delimiter="\t", strict=True)
            if next(rows, []) != header:
                raise ValueError(f"{path}: expected {header}")
            for lineno, row in enumerate(rows, 2):
                try:
                    if len(row) != len(header):
                        raise ValueError("unexpected number of columns")
                    for k, v in zip(header, row):
                        if not v.strip() or v.strip() != v or any(unicodedata.category(c) in ("Cc", "Cf", "Cs") for c in v):
                            raise ValueError(f"invalid whitespace in {k}")
                        if k in ("handle", "same_as", "original") and not HANDLE.fullmatch(v):
                            raise ValueError(f"invalid handle {v}")
                        if k in ("url", "source"):
                            check_url(v)
                        if v != "-" and v.startswith(("=", "+", "-", "@")):
                            raise ValueError(f"unescaped spreadsheet prefix in {k}")
                    if group == "sites":
                        if path.stem != row[0].partition(":")[0]:
                            raise ValueError("site namespace differs from filename")
                        if row[1].startswith("'") and row[1][1:2] in ("'", "=", "+", "-", "@"):
                            row[1] = row[1][1:]
                    if group == "contests":
                        if not re.fullmatch(r"D[1-9]\d*|-", row[1]):
                            raise ValueError("expected D1, D2, ... or -")
                        if not re.fullmatch(r"[A-Za-z0-9_-]+", row[2]):
                            raise ValueError("invalid task position")
                    if group == "variants" and row[2] not in ("strengthened", "simplified", "part-1", "part-2", "standard-io"):
                        raise ValueError("unknown variant relation")
                except ValueError as exc:
                    raise ValueError(f"{path}:{lineno}: {exc}") from exc
                yield tuple(row)


def identities(known, links):
    """Resolve an explicit directed forest. Adding an alias leaves the target ID unchanged."""
    parents = {}
    for a, b, _ in links:
        if a not in known or b not in known:
            raise ValueError(f"unknown handle in same: {a}, {b}")
        if a in parents:
            raise ValueError("two parents for " + a)
        parents[a] = b
    roots = {}
    for h in known:
        path = set()
        k = h
        while k in parents and k not in roots:
            if k in path:
                raise ValueError("cycle at " + k)
            path.add(k)
            k = parents[k]
        root = roots.get(k, k)
        roots[h] = root
        for key in path:
            roots[key] = root
    return roots


def keys(handle):
    site, _, n = handle.partition(":")
    yield normalize(handle)
    if site == "luogu":
        yield "lg" + n.casefold()
        yield "洛谷" + n.casefold()
        yield "luogu" + n.casefold()
    elif site in {"cf", "loj", "uoj", "bzoj", "cses", "poj", "hdu", "acwing", "usaco", "uva", "spoj", "qoj"}:
        yield site + n.casefold()
        if site == "cf":
            yield "codeforces" + n.casefold()
        if site == "loj":
            yield "libreoj" + n.casefold()
    elif site == "atcoder":
        yield "atcoder" + n.casefold()
        yield "at:" + n.casefold()
        yield n.casefold()
    elif site in {"timus", "ch", "dmoj", "ioi", "ojuz", "yosupo"}:
        yield site + n.casefold()
    if site == "ojuz":
        yield "oj.uz" + n.casefold()
        yield "oj.uz:" + n.casefold()


def event_keys(event, day, task):
    if task == "-":
        return
    prefix = normalize(event)
    names = [prefix]
    if prefix.startswith("atcoder"):
        names.append(prefix[7:])
    for name in names:
        if day == "-":
            if not (task.isdigit() and name[-1:].isdigit()):
                yield name + task.casefold()
            yield name + "t" + task.casefold()
        else:
            for d in (day.lower(), "day" + day[1:]):
                yield name + d + "t" + task.casefold()


def load_data(db, data=BASE, optional=(), *, core=False):
    db.executescript(SCHEMA)
    titles, sites, unique = {}, [], set()
    for h, name, url in read_rows(data, "sites"):
        if h.casefold() in unique:
            raise ValueError("duplicate handle: " + h)
        unique.add(h.casefold())
        titles[h] = name
        sites.append((h, name, url))
    if not sites:
        raise ValueError("empty site catalog")
    links = list(read_rows(data, "same"))
    roots = identities(titles, links)
    db.executemany("INSERT INTO problem VALUES (?,?)", ((h, titles[h]) for h in titles if roots[h] == h))
    db.executemany("INSERT INTO site VALUES (?,?,?,?)", ((h, roots[h], t, u) for h, t, u in sites))
    db.executemany("INSERT INTO same VALUES (?,?,?)", links)
    db.executemany("INSERT OR IGNORE INTO lookup VALUES (?,?)",
                   ((k, roots[h]) for h in titles for k in keys(h)))
    seen_events = set()
    positions = set()
    for row in read_rows(data, "contests"):
        event, day, task, h, url = row
        if h not in titles:
            raise ValueError("unknown contest handle: " + h)
        signature = normalize(event), roots[h]
        if signature in seen_events:
            raise ValueError(f"repeated problem in event: {event} {h}")
        seen_events.add(signature)
        slot = normalize(event), day, task.casefold()
        if task != "-":
            if slot in positions:
                raise ValueError(f"conflicting contest position: {row[:4]}")
            positions.add(slot)
        try:
            db.execute("INSERT INTO contest VALUES (?,?,?,?,?)", row)
        except sqlite3.IntegrityError as exc:
            raise ValueError(f"conflicting contest position: {row[:4]}") from exc
        db.executemany("INSERT OR IGNORE INTO lookup VALUES (?,?)",
                       ((k, roots[h]) for k in event_keys(event, day, task)))
    for group, table in (("refs", "citation"), ("topics", "topic"), ("variants", "variant")):
        for row in read_rows(data, group, optional=optional, core=core):
            h = row[3] if group == "refs" else row[0]
            if h not in titles:
                raise ValueError(f"unknown {group} handle: {h}")
            if group == "variants":
                if row[1] not in titles or roots[h] == roots[row[1]]:
                    raise ValueError(f"variant needs a distinct known original: {row[:2]}")
            try:
                db.execute(f"INSERT INTO {table} VALUES ({','.join(['?'] * len(row))})", row)
            except sqlite3.IntegrityError as exc:
                raise ValueError(f"conflict in {group}: {row[:4]}") from exc
    db.commit()
    if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("database integrity check failed")
    return counts(db)


def counts(db):
    ret = {t: db.execute("SELECT count(*) FROM " + t).fetchone()[0]
           for t in ("site", "problem", "same", "contest", "citation", "topic", "variant")}
    ret["namespaces"] = db.execute("SELECT count(DISTINCT substr(handle,1,instr(handle,':')-1)) FROM site").fetchone()[0]
    ret["events"] = db.execute("SELECT count(DISTINCT event) FROM contest").fetchone()[0]
    ret["positioned"] = db.execute("SELECT count(*) FROM contest WHERE task!='-'").fetchone()[0]
    ret["multiple_handles"] = db.execute("SELECT count(*) FROM (SELECT id FROM site GROUP BY id HAVING count(*)>1)").fetchone()[0]
    ret["daily_training"] = db.execute(
        "SELECT count(*) FROM citation WHERE work='AtCoder' AND section GLOB 'adt_*'").fetchone()[0]
    ret["oi_wiki"] = db.execute("SELECT count(*) FROM citation WHERE work='OI Wiki'").fetchone()[0]
    return ret


def build(dest, data=BASE, optional=(), *, core=False):
    dest = Path(dest)
    if (dest.is_symlink() or dest.suffix not in (".sqlite", ".sqlite3", ".db")
            or dest.exists() and not dest.is_file()):
        raise ValueError("choose a SQLite output file")
    if dest.exists() and dest.stat().st_size:
        with dest.open("rb") as current:
            if current.read(16) != b"SQLite format 3\x00":
                raise ValueError("refusing to replace a non-database file")
        old = sqlite3.connect(dest.resolve().as_uri() + "?mode=ro", uri=True)
        try:
            if {r[0] for r in old.execute("SELECT name FROM sqlite_master WHERE type='table'")} != {
                    "site", "same", "variant", "citation", "lookup", "contest", "problem", "topic"}:
                raise ValueError("refusing to replace an unrelated database")
        finally:
            old.close()
    if any(Path(str(dest) + suffix).exists() for suffix in ("-wal", "-shm", "-journal")):
        raise ValueError("close other database writers before rebuilding")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        tmp = Path(temp) / "oi.sqlite"
        db = sqlite3.connect(tmp)
        try:
            stats = load_data(db, data, optional, core=core)
        finally:
            db.close()
        os.replace(tmp, dest)
    return stats


def rows(db, sql, param):
    return [dict(r) for r in db.execute(sql, (param,))]


def entry(db, root):
    title = db.execute("SELECT title FROM problem WHERE id=?", (root,)).fetchone()[0]
    return {
        "id": root, "title": title,
        "sites": rows(db, "SELECT handle,title,url FROM site WHERE id=? ORDER BY handle", root),
        "events": rows(db, "SELECT event,day,task,handle,source FROM appearances WHERE id=? ORDER BY event,day,task", root),
        "references": rows(db, "SELECT work,section,locator,handle,source FROM bibliography WHERE id=? ORDER BY work,section,locator", root),
        "topics": rows(db, "SELECT t.topic,t.handle FROM topic t JOIN site s USING(handle) WHERE s.id=? ORDER BY t.topic,t.handle", root),
        "variants": rows(db, """SELECT * FROM variant WHERE handle IN (SELECT handle FROM site WHERE id=?1)
                               UNION SELECT * FROM variant WHERE original IN (SELECT handle FROM site WHERE id=?1)
                               ORDER BY handle,original""", root),
    }


def url_handle(text):
    """Resolve known public problem URL shapes without making a network request."""
    try:
        parsed = urlsplit(text)
        if parsed.scheme not in ("http", "https") or parsed.username is not None or parsed.port is not None:
            return None
    except ValueError:
        return None
    host = (parsed.hostname or "").removeprefix("www.")
    path = parsed.path.rstrip("/")
    paths = {
        "luogu.com.cn": (r"/problem/([A-Za-z0-9_-]+)", "luogu:"),
        "loj.ac": (r"/(?:p|problem)/(\d+)", "loj:"),
        "uoj.ac": (r"/problem/(\d+)", "uoj:"),
        "oj.uz": (r"/problem/view/([\w-]+)", "ojuz:"),
        "atcoder.jp": (r"/contests/[\w-]+/tasks/([\w-]+)", "atcoder:"),
        "cses.fi": (r"/problemset/task/(\d+)", "cses:"),
        "dmoj.ca": (r"/problem/([\w-]+)", "dmoj:"),
        "judge.yosupo.jp": (r"/problem/([\w-]+)", "yosupo:"),
        "codeforces.com": (r"/(?:contest/(\d+)/problem|problemset/problem/(\d+))/([A-Za-z][A-Za-z0-9]*)", "cf:"),
        "szkopul.edu.pl": (r"/problemset/problem/([\w-]+)/site", "szkopul:"),
        "spoj.com": (r"/problems/([\w-]+)", "spoj:"),
        "qoj.ac": (r"/(?:contest/\d+/)?problem/([0-9]+)", "qoj:"),
        "acmicpc.net": (r"/problem/(\d+)", "baekjoon:"),
        "leetcode.com": (r"/problems/([\w-]+)(?:/description)?", "leetcode:"),
        "stats.ioinformatics.org": (r"/tasks/(\d{4}/[\w-]+)", "ioi:"),
        "acwing.com": (r"/problem/content/(\d+)", "acwing-page:"),
        "codechef.com": (r"/(?:[\w-]+/)?problems/([\w-]+)", "codechef:"),
        "hackerrank.com": (r"/challenges/([\w-]+)(?:/problem)?", "hackerrank:"),
    }
    if host == "vjudge.net":
        match = re.fullmatch(r"/problem/(Baekjoon|HDU|POJ|洛谷|UVA|CodeForces)-([A-Za-z0-9_]+)", unquote(path), re.I)
        if match:
            names = {"洛谷": "luogu", "codeforces": "cf"}
            name = match[1].lower()
            return names.get(name, name) + ":" + match[2]
    if host in {"onlinejudge.org", "uva.onlinejudge.org"}:
        m = re.fullmatch(r"/external/(\d+)/(\d+)\.(?:pdf|html)", path)
        if m and int(m[1]) == int(m[2]) // 100:
            return "uva:" + m[2]
    if host == "codeforces.com" and path.startswith(("/gym/", "/problemset/gymProblem/")):
        paths[host] = (r"/(?:gym/(\d+)/problem|problemset/gymProblem/(\d+))/([A-Za-z][A-Za-z0-9]*)", "cf-gym:")
    if host in {"open.kattis.com", "icpc.kattis.com"}:
        paths[host] = (r"/problems/([\w-]+)", "kattis:")
    if host in paths:
        regex, prefix = paths[host]
        match = re.fullmatch(regex, path)
        if match:
            return prefix + "".join(filter(None, match.groups()))
    by_query = {
        ("usaco.org", "/index.php"): ("cpid", "usaco:"),
        ("onlinejudge.org", "/index.php"): ("problem", "uva-internal:"),
        ("uva.onlinejudge.org", "/index.php"): ("problem", "uva-internal:"),
        ("poj.org", "/problem"): ("id", "poj:"),
        ("acm.hdu.edu.cn", "/showproblem.php"): ("pid", "hdu:"),
        ("acm.timus.ru", "/problem.aspx"): ("num", "timus:"),
    }
    if (host, path) in by_query:
        field, prefix = by_query[host, path]
        values = [v for k, v in parse_qsl(parsed.query, keep_blank_values=True) if k == field]
        if len(values) == 1 and re.fullmatch("[0-9]+", values[0]):
            return prefix + values[0]
    return None


def exact(db, query):
    """Return all matching IDs. Never choose a title collision or conflate unknown and ambiguous."""
    s = query.strip()
    if not s:
        return []
    if re.match(r"^https?://", s, re.I):
        ids = db.execute("SELECT DISTINCT id FROM site WHERE url=? ORDER BY id", (s,)).fetchall()
        if ids:
            return [r[0] for r in ids]
        s = url_handle(s)
        if not s:
            return []
    return [r[0] for r in db.execute("SELECT id FROM lookup WHERE term=? ORDER BY id", (normalize(s),))]


def search(db, query, limit):
    ids = exact(db, query)
    if ids:
        return [{"id": i, "title": db.execute("SELECT title FROM problem WHERE id=?", (i,)).fetchone()[0]} for i in ids[:limit]]
    if not query.strip() or re.match(r"^https?://", query, re.I):
        return []
    return [dict(row) for row in db.execute("""
        SELECT p.id,p.title FROM problem p JOIN site s ON p.id=s.id
        WHERE instr(lower(s.title),lower(?))>0 GROUP BY p.id
        ORDER BY max(lower(s.title)=lower(?)) DESC, min(length(s.title)),p.id LIMIT ?""",
        (query.strip(), query.strip(), limit))]


def contest(db, event):
    key = normalize(event)
    if re.fullmatch(r"(abc|arc|agc|ahc)\d+", key):
        key = "atcoder" + key
    if re.fullmatch(r"codeforces\d+", key):
        key = "cf" + key[10:]
    # A full name wins. A family or year may expand to several divisions, e.g. NOIP 2016.
    names = [r[0] for r in db.execute("SELECT DISTINCT event FROM contest")]
    by_name = [n for n in names if normalize(n) == key]
    if not by_name and key:
        by_name = [n for n in names if any(normalize(n[:i]) == key for i, c in enumerate(n) if c == " ")]
    matches = []
    for name in by_name:
        matches.extend(rows(db, """SELECT a.event, a.day, a.task, a.id, p.title, a.source
                          FROM appearances a JOIN problem p ON p.id=a.id WHERE a.event=?""", name))
    return sorted(matches, key=lambda r: (ordering(r["event"]), ordering(r["day"]),
                                          r["task"] == "-", ordering(r["task"]), r["id"]))


def render(value):
    if isinstance(value, dict) and "sites" in value:
        print(value["title"], "·", value["id"])
        for s in value["events"]:
            location = " ".join(t for t in (s["day"], "T" + s["task"] if s["task"].isdigit() else s["task"]) if t != "-")
            print("  ", (s["event"] + " " + location).strip())
        print("  ", " · ".join(s["handle"] for s in value["sites"]))
        daily = 0
        for s in value["references"]:
            if s["work"] == "AtCoder" and s["section"].startswith("adt_"):
                daily += 1
                continue
            print("  ", s["work"], s["section"], s["locator"])
        if daily:
            print("  ", f"AtCoder Daily Training × {daily}")
        for s in value["variants"]:
            print("  ", s["handle"], s["relation"], s["original"])
        if value["topics"]:
            print("  ", " · ".join(sorted({s["topic"] for s in value["topics"]})))
    elif isinstance(value, list):
        for row in value:
            print("\t".join(str(v) for k, v in row.items() if k != "source"))
    else:
        print(json.dumps(value, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="SQLite file (default: dist/oi.sqlite)")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    cmds = parser.add_subparsers(dest="cmd", required=True)
    make = cmds.add_parser("build", help="compile and validate all tables locally")
    make.add_argument("--core", action="store_true", help="omit the separately licensed OI Wiki reference table")
    make.add_argument("--extra-refs", action="append", type=Path, default=[])
    cmds.add_parser("check", help="validate the source TSVs in memory")
    cmds.add_parser("stats", help="show counts for a compiled database")
    for v in ("show", "search", "contest"):
        sub = cmds.add_parser(v)
        sub.add_argument("query", nargs="+")
        if v == "search":
            sub.add_argument("--limit", type=int, default=20)
    cmds.add_parser("batch", help="resolve one handle, URL or contest position per line on stdin")
    args = parser.parse_args()
    if args.cmd == "build":
        render(build(args.db, optional=args.extra_refs, core=args.core))
        return 0
    if args.cmd == "check":
        db = sqlite3.connect(":memory:")
        try:
            render(load_data(db))
        finally:
            db.close()
        return 0
    if not args.db.is_file():
        parser.error("run 'python3 index.py build' first or pass --db PATH")
    db = sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        if args.cmd == "batch":
            for line in sys.stdin:
                s = line.rstrip("\r\n")
                try:
                    matches = exact(db, s)
                except ValueError:
                    matches = []
                status = "unknown" if not matches else "ok" if len(matches) == 1 else "ambiguous"
                print(json.dumps({"input": s, "status": status, "ids": matches}, ensure_ascii=False))
            return 0
        q = " ".join(getattr(args, "query", []))
        if args.cmd == "stats":
            result = counts(db)
        elif args.cmd == "show":
            ids = exact(db, q)
            if len(ids) != 1:
                print(json.dumps({"status": "ambiguous" if ids else "unknown", "ids": ids}, ensure_ascii=False))
                return 2
            result = entry(db, ids[0])
        elif args.cmd == "contest":
            result = contest(db, q)
        else:
            if not 1 <= args.limit <= 1000:
                parser.error("--limit must be between 1 and 1000")
            result = search(db, q, args.limit)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            render(result)
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, csv.Error, sqlite3.Error) as error:
        sys.exit(str(error))
