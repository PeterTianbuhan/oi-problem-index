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

import registry
import selection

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
            files = [f for f in files if f.name not in {"oi-wiki.tsv", "cp-algorithms.tsv"}]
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
                    if group == "variants" and row[2] not in ("strengthened", "simplified", "part-1", "part-2", "standard-io", "subtask",
                                                              "modified-limits", "modified-grader", "modified-input",
                                                              "modified-output", "modified-format"):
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
    elif site in {"cf", "loj", "uoj", "bzoj", "cses", "poj", "hdu", "acwing", "usaco", "uva", "spoj", "qoj", "ybt"}:
        yield site + n.casefold()
        if site == "ybt":
            yield "一本通" + n
        if site == "poj":
            yield "pku" + n.casefold()
            yield "pku:" + n.casefold()
        if site == "cf":
            yield "codeforces" + n.casefold()
        if site == "loj":
            yield "libreoj" + n.casefold()
    elif site == "atcoder":
        yield "atcoder" + n.casefold()
        yield "at:" + n.casefold()
        yield n.casefold()
    elif site in {"timus", "ch", "dmoj", "ioi", "ojuz", "yosupo", "aoj", "tioj", "lightoj", "codechef", "sgu", "kattis", "yukicoder", "hkoi", "baekjoon", "topcoder", "leetcode", "uva-internal"}:
        yield site + n.casefold()
    if site in {"biko", "cses-poi", "wzoi", "uvalive", "projecteuler", "kilonova"}:
        yield site + n.casefold()
    if site == "cf-gym":
        yield "cfgym" + n.casefold()
        yield "codeforcesgym" + n.casefold()
    if site == "ojuz":
        yield "oj.uz" + n.casefold()
        yield "oj.uz:" + n.casefold()


def event_names(event):
    """Shared spelling rules for whole contests and individual positions."""
    prefix = normalize(event)
    yield prefix
    if prefix.startswith(("yukicoder#", "timus")) and "·" in prefix:
        key, title = prefix.split("·", 1)
        yield key
        if title.startswith("yukicodercontest"):
            match = re.match(r"yukicodercontest\d+", title)
            if match:
                yield match[0]
    if prefix.startswith("joisc"):
        yield "joist" + prefix[5:]
    if re.fullmatch(r"balticoi\d{4}", prefix):
        yield "boi" + prefix[-4:]
    match = re.fullmatch(r"ccc(\d{4})(junior|senior)", prefix)
    if match:
        yield "ccc" + match[1] + match[2][0]
        yield "ccc" + match[1][-2:] + match[2][0]
    match = re.fullmatch(r"coci(\d{4})/(\d{4})#(\d+)", prefix)
    if match:
        yield prefix.replace("/", "-")
        yield f"coci{match[1]}/{match[2][-2:]}#{match[3]}"
        yield f"coci{match[1][-2:]}c{match[3]}"
    if prefix == "joi2026final":
        yield from ("joisc2026", "joist2026", "joifinal2026")
    if prefix == "joig2026final":
        yield "joigst2026"
    if prefix.startswith("联合省选"):
        yield prefix.replace("联合省选", "省选联考")
    if prefix == "noi春季测试2023":
        yield "春季测试2023"
    if re.fullmatch(r"joi\d{4}open", prefix):
        yield "joiopen" + prefix[3:7]
    if prefix.startswith("atcoder"):
        yield prefix[7:]
    if re.fullmatch(r"cf\d+", prefix):
        yield "codeforces" + prefix[2:]
    if re.fullmatch(r"icpcworldfinals\d{4}", prefix):
        year = prefix[-4:]
        yield from ("icpcwf" + year, "icpc" + year + "wf", "wf" + year)
    m = re.fullmatch(r"(codejam|kickstart)(\d{4})-(?:round)?(\w+)", prefix)
    if m:
        short = "gcj" if m[1] == "codejam" else "gks"
        phase = {"qualificationround": "qr", "worldfinals": "wf"}.get(m[3], m[3])
        yield short + m[2] + phase
        yield short + m[2] + "#" + phase
        yield m[1] + m[2] + phase
    m = re.fullmatch(r"gesp(\d{4})-(\d{2})([一二三四五六七八])级", prefix)
    if m:
        yield "gesp" + m[1] + m[2] + m[3] + "级"
        yield f"gesp{m[1]}年{int(m[2])}月{m[3]}级"
    m = re.fullmatch(r"(sdoi|jsoi|ktsc|pa)(\d{4})r(\d+)", prefix)
    if m:
        yield m[1] + m[2] + "round" + m[3]


def event_keys(event, day, task):
    if task == "-":
        return
    for name in event_names(event):
        if name.startswith("coci") and task.isdigit():
            yield name + "p" + task
        # The 2018 PDFs print letters. The organiser's web list displays B
        # and C in the opposite order, which we retain as a separate reference.
        if event == "eJOI 2018" and day in {"D1", "D2"} and task in {"1", "2", "3"}:
            yield name + chr(ord("a") + 3 * (int(day[1:]) - 1) + int(task) - 1)
        # Also accept the Canadian and Baltic archives' continuous
        # numbering for known two-day, three-task papers.
        if re.fullmatch(r"(?:CCO|BalticOI) \d{4}", event) and task.isdigit():
            number = None
            if (day in ("D1", "D2") and 1 <= int(task) <= 3 and
                    (event.startswith("CCO ") or event >= "BalticOI 2013")):
                number = 3 * (int(day[1:]) - 1) + int(task)
                yield name + "t" + str(number)
            elif day == "-" and 1 <= int(task) <= 6:
                number = int(task)
            if number is not None:
                yield name + "p" + str(number)
        if day == "-":
            if event.startswith("yukicoder #") and task.isdigit() and 1 <= int(task) <= 26:
                yield name + chr(96 + int(task))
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
    # External numbering is qualified by its publisher. Never overwrite the
    # official paper with a mirror's letter or a web directory's table order.
    for publisher, event, loc, h in db.execute("""
            SELECT work, section, locator, handle FROM citation
            WHERE work IN ('LibreOJ 译题题号', 'eJOI 官网目录')"""):
        prefix = "LOJ " if publisher == "LibreOJ 译题题号" else "官网目录 "
        db.execute("INSERT OR IGNORE INTO lookup VALUES (?,?)",
                   (normalize(prefix + event + loc), roots[h]))
    # Existing third-party fixtures without an OPI registry remain local, unnumbered data.
    if data.resolve() == BASE.resolve() or (data / "identity").exists():
        registry.install(db, data / "identity", roots, check_url, verify_seed=data.resolve() == BASE.resolve())
        selection.install(db, data / "scope", roots, check_url, required=data.resolve() == BASE.resolve())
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
    ret["multiple_handles"] = db.execute(
        "SELECT count(*) FROM (SELECT id FROM site GROUP BY id HAVING count(*)>1)").fetchone()[0]
    ret["daily_training"] = db.execute(
        "SELECT count(*) FROM citation WHERE work='AtCoder' AND section GLOB 'adt_*'").fetchone()[0]
    ret["cp_algorithms"] = db.execute("SELECT count(*) FROM citation WHERE work='CP-Algorithms'").fetchone()[0]
    ret["oi_wiki"] = db.execute("SELECT count(*) FROM citation WHERE work='OI Wiki'").fetchone()[0]
    if registry.enabled(db):
        ret["selected_sources"] = db.execute("SELECT count(*) FROM selected_source").fetchone()[0]
        ret["selected_positions"] = db.execute("SELECT count(*) FROM source_position").fetchone()[0]
        ret["targets"] = db.execute("SELECT count(*) FROM target").fetchone()[0]
        ret["identity_holds"] = db.execute("SELECT count(*) FROM separation WHERE status='hold'").fetchone()[0]
        ret["active_pids"] = db.execute("SELECT count(*) FROM identity").fetchone()[0]
        ret["retired_pids"] = db.execute("SELECT count(DISTINCT old_pid) FROM redirect").fetchone()[0]
        ret["decisions"] = db.execute("SELECT count(DISTINCT seq) FROM identity_change").fetchone()[0]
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
            expected = {"site", "same", "variant", "citation", "lookup", "contest", "problem", "topic"}
            if registry.enabled(old):
                expected |= registry.TABLES
                if old.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='selected_source'").fetchone():
                    expected |= selection.TABLES
            if {r[0] for r in old.execute("SELECT name FROM sqlite_master WHERE type='table'")} != expected:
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
    cursor = db.execute(sql, (param,))
    fields = [col[0] for col in cursor.description]
    return [dict(zip(fields, r)) for r in cursor]


def entry(db, root):
    title = db.execute("SELECT title FROM problem WHERE id=?", (root,)).fetchone()[0]
    return {
        "id": root, "title": title,
        **({**registry.describe(db, root), "selected_by": selection.reasons(db, root)}
           if registry.enabled(db) else {}),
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
        "wcipeg.com": (r"/problem/([a-zA-Z0-9_]+)", "wcipeg:"),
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
        "spoj.com": (r"/problems/([\w-]+)(?:/en)?", "spoj:"),
        "wzoi.cn": (r"/s/28/(\d+)", "wzoi:"),
        "tioj.ck.tp.edu.tw": (r"/problems/(\d+)", "tioj:"),
        "yukicoder.me": (r"/problems/no/(\d+)", "yukicoder:"),
        "biko.kr": (r"/problem/(\d+)", "biko:"),
        "archive.topcoder.com": (r"/ProblemStatement/pm/(\d+)", "topcoder:"),
        "kilonova.ro": (r"/problems/(\d+)", "kilonova:"),
        "projecteuler.net": (r"/problem=(\d+)", "projecteuler:"),
        "csacademy.com": (r"/contest/[\w-]+/task/([\w-]+)(?:/statement)?", "csacademy:"),
        "qoj.ac": (r"/(?:contest/\d+/)?problem/([0-9]+)", "qoj:"),
        "acmicpc.net": (r"/problem/(\d+)", "baekjoon:"),
        "leetcode.com": (r"/problems/([\w-]+)(?:/description)?", "leetcode:"),
        "stats.ioinformatics.org": (r"/tasks/(\d{4}/[\w-]+)", "ioi:"),
        "acwing.com": (r"/problem/content/(\d+)", "acwing-page:"),
        "codechef.com": (r"/(?:[\w-]+/|practice/course/[\w-]+/[\w-]+/)?problems/([\w-]+)", "codechef:"),
        "github.com": (r"/google/coding-competitions-archive/blob/(?:main|[a-f0-9]{40})/"
                       r"((?:(?:codejam|kickstart|codejam_to_io)/\d{4}|kickstart/coding_practice/\d{4}|farewell)"
                       r"/[\w-]+/[\w-]+)/statement\.pdf", "google:"),
        "codebreaker.xyz": (r"/problem/([\w-]+)", "codebreaker:"),
        "tlx.toki.id": (r"/(?:contests/([\w-]+)/problems|problems/([\w-]+))/([A-Za-z0-9]+)", "tlx:"),
        "orac2.info": (r"/problem/([\w-]+)", "orac:"),
        "hackerearth.com": (r"/(?:practice/[\w/-]+/practice-problems|problem)/algorithm/([\w-]+)(?:/description)?", "hackerearth:"),
        "eolymp.com": (r"/(?:[a-z]{2}/)?problems/(\d+)", "eolymp:"),
        "basecamp.eolymp.com": (r"/(?:[a-z]{2}/)?problems/(\d+)", "eolymp:"),
        "hackerrank.com": (r"/(?:contests/[\w-]+/)?challenges/([\w-]+)(?:/problem)?", "hackerrank:"),
    }
    if host == "yukicoder.me" and not path.startswith("/problems/no/"):
        paths[host] = (r"/problems/(\d+)", "yukicoder-internal:")
    if host == "ioi.contest.codeforces.com":
        paths[host] = (r"/group/32KGsXgiKA/contest/(\d+)/problem/([A-Za-z])", "cf-ioi:")
    if host == "zibada.guru":
        m = re.fullmatch(r"/gcj/([a-z0-9]+)/problems", path)
        if m and re.fullmatch("[A-Z]", parsed.fragment):
            return "zibada:" + m[1] + "/" + parsed.fragment
    if host == "cses.fi" and path.startswith("/poi/task/"):
        paths[host] = (r"/poi/task/(\d+)", "cses-poi:")
    if host == "codeforces.com" and path.startswith("/problemsets/acmsguru/"):
        paths[host] = (r"/problemsets/acmsguru/problem/99999/(\d+)", "sgu:")
    if host == "onlinejudge.u-aizu.ac.jp":
        paths[host] = (r"/(?:problems|challenges/sources/[\w/-]+|courses/(?:lesson|library)/[\w/-]+)/([\w-]+)", "aoj:")
    if host == "vjudge.net":
        match = re.fullmatch(r"/problem/(Baekjoon|HDU|POJ|洛谷|UVA|CodeForces|UVALive|LightOJ|SPOJ|Kattis|AOJ|SGU|AtCoder)-([A-Za-z0-9_]+)", unquote(path), re.I)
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
            separator = "/" if prefix == "tlx:" else ""
            return prefix + separator.join(filter(None, match.groups()))
    if host in {"judge.u-aizu.ac.jp", "onlinejudge.u-aizu.ac.jp"} and path == "/onlinejudge/description.jsp":
        ids = [v for k, v in parse_qsl(parsed.query, keep_blank_values=True) if k == "id"]
        if len(ids) == 1 and re.fullmatch(r"[A-Za-z0-9_]+", ids[0]):
            return "aoj:" + ids[0]
        return None
    if host == "acm.timus.ru" and path == "/problem.aspx":
        params = parse_qsl(parsed.query, keep_blank_values=True)
        spaces = [v for k, v in params if k == "space"]
        if spaces and spaces != ["1"]:
            nums = [v for k, v in params if k == "num"]
            if len(spaces) == len(nums) == 1 and all(re.fullmatch("[0-9]+", x) for x in spaces + nums):
                return "timus-contest:" + spaces[0] + "/" + nums[0]
            return None
    by_query = {
        ("icpcarchive.ecs.baylor.edu", "/index.php"): ("problem", "livearchive-internal:"),
        ("livearchive.onlinejudge.org", "/index.php"): ("problem", "livearchive-internal:"),
        ("lightoj.com", "/volume_showproblem.php"): ("problem", "lightoj:"),
        ("acm.sgu.ru", "/problem.php"): ("problem", "sgu:"),
        ("community.topcoder.com", "/stat"): ("pm", "topcoder:"),
        ("topcoder.com", "/stat"): ("pm", "topcoder:"),
        ("usaco.org", "/index.php"): ("cpid", "usaco:"),
        ("onlinejudge.org", "/index.php"): ("problem", "uva-internal:"),
        ("uva.onlinejudge.org", "/index.php"): ("problem", "uva-internal:"),
        ("ybt.ssoier.cn", "/problem_show.php"): ("pid", "ybt:"),
        ("poj.org", "/problem"): ("id", "poj:"),
        ("acm.pku.edu.cn", "/JudgeOnline/problem"): ("id", "poj:"),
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
        try:
            s = url_handle(s)
        except ValueError:  # Malformed URL in a batch should not discard the other inputs.
            return []
        if not s:
            return []
    return [r[0] for r in db.execute("SELECT id FROM lookup WHERE term=? ORDER BY id", (normalize(s),))]


def search(db, query, limit):
    return with_numbers(db, _search(db, query, limit))


def with_numbers(db, result):
    if registry.enabled(db):
        for item in result:
            item["pid"] = registry.pid_for(db, item["id"])
    return result


def _search(db, query, limit):
    ids = exact(db, query)
    if ids:
        return [{"id": i, "title": db.execute("SELECT title FROM problem WHERE id=?", (i,)).fetchone()[0]} for i in ids[:limit]]
    if not query.strip():
        return []
    if re.match(r"^https?://", query, re.I):
        # Old training notes sometimes put the displayed contest letter where a task code goes.
        # Only search may suggest a problem by its declared contest position. Exact stays strict.
        handle = url_handle(query)
        if handle and handle.startswith("atcoder:"):
            path = urlsplit(query).path.rstrip("/")
            m = re.fullmatch(r"/contests/((?:abc|arc|agc)\d+)/tasks/\1_([a-z]|Ex)", path, re.I)
            if m:
                key = normalize(m[1] + m[2])
                return [dict(r) for r in db.execute("""
                    SELECT p.id, p.title FROM lookup l JOIN problem p USING(id)
                    WHERE l.term=? ORDER BY p.id LIMIT ?""", (key, limit))]
        return []
    return [dict(row) for row in db.execute("""
        SELECT p.id,p.title FROM problem p JOIN site s ON p.id=s.id
        WHERE instr(lower(s.title),lower(?))>0 GROUP BY p.id
        ORDER BY max(lower(s.title)=lower(?)) DESC, min(length(s.title)),p.id LIMIT ?""",
        (query.strip(), query.strip(), limit))]


def contest(db, event):
    key = normalize(event)
    # A full name wins. A family or year may expand to several divisions, e.g. NOIP 2016.
    names = [r[0] for r in db.execute("SELECT DISTINCT event FROM contest")]
    by_name = [n for n in names if normalize(n) == key]
    if key and not by_name:
        aliases = [n for n in names if key in event_names(n)]
        # An official series and its AtCoder mirror may use the same short name.
        by_name = [n for n in aliases if not n.startswith("AtCoder ")] or aliases
    if not by_name and key:
        by_name = [n for n in names if any(normalize(n[:i]) == key for i, c in enumerate(n) if c == " ")]
    matches = []
    for name in by_name:
        matches.extend(rows(db, """SELECT a.event, a.day, a.task, a.id, p.title, a.source
                          FROM appearances a JOIN problem p ON p.id=a.id WHERE a.event=?""", name))
    matches.sort(key=lambda r: (ordering(r["event"]), ordering(r["day"]),
                                r["task"] == "-", ordering(r["task"]), r["id"]))
    return with_numbers(db, matches)


def dedup(db, lines):
    """Group only unambiguous, exact references. Keep every source line for later corrections."""
    items, review = {}, []
    for line, raw in enumerate(lines, 1):
        query = raw.rstrip("\r\n")
        ids = exact(db, query)
        source = {"line": line, "input": query}
        if len(ids) != 1:
            review.append({**source, "status": "ambiguous" if ids else "unknown",
                           "pids": [registry.pid_for(db, h) for h in ids]})
            continue
        root = ids[0]
        if root not in items:
            title = db.execute("SELECT title FROM problem WHERE id=?", (root,)).fetchone()[0]
            items[root] = {"pid": registry.pid_for(db, root), "title": title, "inputs": []}
        items[root]["inputs"].append(source)
    return {"items": list(items.values()), "review": review}


def compare(db, left, right):
    """Compare confirmed identities only. Different IDs alone do not establish non-equivalence."""
    ids = [exact(db, term) for term in (left, right)]
    result = {"left": [registry.pid_for(db, i) for i in ids[0]],
              "right": [registry.pid_for(db, i) for i in ids[1]]}
    if not all(ids):
        return {**result, "relation": "unknown"}
    if any(len(side) != 1 for side in ids):
        return {**result, "relation": "ambiguous"}
    a, b = ids[0][0], ids[1][0]
    if a == b:
        evidence = rows(db, """SELECT m.handle,m.same_as,m.basis,s.url,t.url AS target_url
                          FROM site s JOIN same m USING(handle) JOIN site t ON t.handle=m.same_as
                          WHERE s.id=? ORDER BY m.handle""", a)
        return {**result, "relation": "same", "links": evidence}
    for table, first, second in (("variant", "handle", "original"),
                                 ("separation", "left_handle", "right_handle")):
        for x, y in ((a, b), (b, a)):
            cur = db.execute(f"""SELECT r.* FROM site s JOIN {table} r ON s.handle=r.{first}
                               JOIN site t ON t.handle=r.{second}
                               WHERE s.id=? AND t.id=? ORDER BY r.{first},r.{second}""", (x, y))
            fields = [col[0] for col in cur.description]
            evidence = [dict(zip(fields, r)) for r in cur]
            if evidence:
                kind = "variant" if table == "variant" else (
                    "different" if evidence[0]["status"] == "different" else "unresolved")
                return {**result, "relation": kind, "links": evidence}
    return {**result, "relation": "unresolved"}


def render(value):
    if isinstance(value, dict) and "sites" in value:
        print(value["title"], "·", value.get("pid", value["id"]))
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
    make.add_argument("--core", action="store_true", help="omit separately licensed reference tables")
    make.add_argument("--extra-refs", action="append", type=Path, default=[])
    cmds.add_parser("check", help="validate the source TSVs in memory")
    cmds.add_parser("stats", help="show counts for a compiled database")
    for v in ("show", "search", "contest"):
        sub = cmds.add_parser(v)
        sub.add_argument("query", nargs="+")
        if v == "search":
            sub.add_argument("--limit", type=int, default=20)
    cmds.add_parser("batch", help="resolve one handle, PID, URL or contest position per line on stdin")
    cmds.add_parser("dedup", help="group exact stdin references by PID and preserve uncertain inputs")
    hist = cmds.add_parser("history", help="look up a permanent ID and its decisions")
    hist.add_argument("pid")
    pair = cmds.add_parser("compare", help="compare two exact problem references")
    pair.add_argument("left")
    pair.add_argument("right")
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
        has_numbers = registry.enabled(db)
        if args.cmd in {"history", "compare", "dedup"} and not has_numbers:
            parser.error("this database has no permanent IDs; use a registry-enabled release")
        if args.cmd == "dedup":
            print(json.dumps(dedup(db, sys.stdin), ensure_ascii=False, indent=2))
            return 0
        if args.cmd == "history":
            result = registry.history(db, normalize(args.pid))
            print(json.dumps(result, indent=2, ensure_ascii=False))
            return 0 if len(result["targets"]) == 1 else 2
        if args.cmd == "compare":
            result = compare(db, args.left, args.right)
            print(json.dumps(result, indent=2, ensure_ascii=False))
            return 2 if result["relation"] in {"unknown", "ambiguous", "unresolved"} else 0
        if args.cmd == "batch":
            for line in sys.stdin:
                s = line.rstrip("\r\n")
                try:
                    matches = exact(db, s)
                except ValueError:
                    matches = []
                status = "unknown" if not matches else "ok" if len(matches) == 1 else "ambiguous"
                reply = {"input": s, "status": status, "ids": matches}
                if has_numbers:
                    reply["pids"] = [registry.pid_for(db, i) for i in matches]
                print(json.dumps(reply, ensure_ascii=False))
            return 0
        q = " ".join(getattr(args, "query", []))
        if args.cmd == "stats":
            result = counts(db)
        elif args.cmd == "show":
            ids = exact(db, q)
            if len(ids) != 1:
                reply = {"status": "ambiguous" if ids else "unknown", "ids": ids}
                if has_numbers:
                    reply["pids"] = [registry.pid_for(db, i) for i in ids]
                print(json.dumps(reply, ensure_ascii=False))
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
