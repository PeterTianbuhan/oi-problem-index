#!/usr/bin/env python3
"""Generate compact, browsable Markdown from the same public SQLite index."""
from collections import defaultdict
from html import escape
from pathlib import Path
import re
import sqlite3
import sys
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import index

SERIES = [
    ("IOI", r"IOI \d{4}"),
    ("NOI", r"NOI \d{4}"),
    ("NOIP", r"NOIP \d{4}.*"),
    ("CSP", r"CSP-[JS] \d{4}.*"),
    ("APIO", r"APIO \d{4}.*"),
    ("USACO", r"USACO \d{4}.*"),
    ("联合省选", r"联合省选 \d{4}.*"),
    ("JOISC", r"JOISC \d{4}|JOI 2026 Final"),
    ("JOI", r"JOI \d{4} (?:Open|Final|Semifinal)"),
    ("CCO", r"CCO \d{4}"),
    ("NOISG", r"NOISG \d{4} Final"),
    ("CCC", r"CCC \d{4} (?:Junior|Senior)"),
    ("COCI", r"COCI \d{4}/\d{4} #\d+"),
    ("JOIG", r"JOIG(?:ST)? \d{4}.*"),
    ("HKOI", r"HKOI \d{4} .*"),
    ("GESP", r"GESP \d{4}-\d{2} .*"),
    ("ICPC-WF", r"ICPC World Finals \d{4}"),
    ("省选", r"(?:ZJ|HN|SD|JS|AH|SH|TJ|HE|SC|CQ|HA|JL|BJ|FJ|GD|SN|LN|GZ|JX)OI \d{4}.*"),
    ("KTSC", r"KTSC \d{4} R\d+"),
    ("BOI", r"BalticOI \d{4}"),
    ("CEOI", r"CEOI \d{4}"),
    ("EGOI", r"EGOI \d{4}"),
    ("eJOI", r"eJOI \d{4}"),
    ("BIO", r"BIO \d{4} Round 1"),
]
DISPLAY = {"luogu": "洛谷 ", "uoj": "UOJ ", "loj": "LOJ ", "bzoj": "BZOJ ", "usaco": "USACO ",
           "ojuz": "oj.uz ", "dmoj": "DMOJ ", "ch": "CH ", "acwing": "AcWing ", "poj": "POJ ",
           "ioi": "IOI ", "noi": "NOI ", "noip": "NOIP ", "atcoder": "AtCoder ",
           "uva": "UVa ", "kattis": "Kattis ", "qoj": "QOJ ", "wzoi": "温中 OI ",
           "noisg": "NOISG ", "ejoi": "eJOI ",
           "biko": "BIKO ", "timus": "Timus ", "bio": "BIO ", "hkoi": "HKOI ",
           "ybt": "一本通 ", "boi": "BOI ", "wcipeg": "PEG "}
ORDER = list(DISPLAY)


def md(value):
    return re.sub(r"([\\|*\[\]_\x60])", r"\\\1", escape(value, quote=False))


def code(handle):
    site, name = handle.split(":", 1)
    return md(DISPLAY.get(site, site + ":") + name)


def link(label, url):
    return "[" + label + "](" + quote(url, safe=":/?&=%+.#-_") + ")"


def order_site(s):
    site = s["handle"].split(":")[0]
    return (ORDER.index(site) if site in ORDER else len(ORDER), s["handle"])


def label(text):
    text = re.sub(r"^[【「\[][^】」\]]+[】」\]]\s*", "", text).strip()
    return md(text)


def edition(db, name):
    rows = index.rows(db, "SELECT * FROM appearances WHERE event=?", name)
    result = ["### " + md(name), "", "位置 | 题目 | 题号", "--- | --- | ---"]
    for r in sorted(rows, key=lambda row: (row["day"] == "-", row["day"], row["task"] == "-",
                                           index.ordering(row["task"]), index.ordering(row["id"]))):
        sites = sorted(index.rows(db, "SELECT * FROM site WHERE id=?", r["id"]), key=order_site)
        titles = {s["handle"]: s["title"] for s in sites}
        title = label(titles[r["handle"]])
        if name.startswith(("IOI ", "APIO ", "JOI", "ICPC ", "COCI ", "CCC ", "CCO ", "NOISG ", "BalticOI ", "CEOI ",
                            "EGOI ", "eJOI ", "KTSC ")):
            title = re.sub(r"^(?:APIO|CCO|CCC) '\d+ [PJS]\d+ - ", "", title)
            title = re.sub(r"^COCI '\d+ Contest \d+ #\d+ (?:- )?", "", title)
            cn = next((label(s["title"]) for s in sites if s["handle"].startswith(("luogu:", "loj:", "uoj:"))
                       and re.search("[一-龥]", label(s["title"]))), None)
            if cn and cn != title and cn.casefold().find(title.casefold()) < 0:
                title = cn + " · " + title
        location = " ".join(v for v in (r["day"], "T" + r["task"] if r["task"].isdigit() else r["task"])
                            if v != "-") or "—"
        # Internal IDs remain searchable in SQLite. Prefer the numbers printed by a judge.
        display = [s for s in sites if not s["handle"].startswith(
            ("uva-internal:", "icpc-wf:", "luogu:AT_", "yukicoder-internal:"))]
        ids = " · ".join(link(code(s["handle"]), s["url"]) for s in display or sites)
        result.append(" | ".join((location, link(title, r["source"]), ids)))
    return result + [""]


def generate(db, dest):
    dest.mkdir(parents=True, exist_ok=True)
    events = [r[0] for r in db.execute("SELECT DISTINCT event FROM contest ORDER BY event")]
    for key, regex in SERIES:
        years = defaultdict(list)
        for event in events:
            if re.fullmatch(regex, event):
                years[re.search(r"\d{4}", event)[0]].append(event)
        if not years:
            raise ValueError("no events for " + key)
        title = {"BOI": "Baltic Olympiad in Informatics", "ICPC-WF": "ICPC World Finals",
                 "省选": "各省选拔赛", "JOISC": "JOISC 与 JOI 2026 Final"}.get(key, key)
        lines = ["# " + title, "", "[首页与全部赛事](../README.md#按年份翻比赛)", "",
                 "点题名看出处，点题号去对应站点或存档。横线表示暂未确定题序，收录可能不全。", ""]
        dates = sorted(years, reverse=True)
        for i in range(0, len(dates), 10):
            lines.extend([" · ".join(f"[{y}](#{y})" for y in dates[i:i + 10]), ""])
        for year in dates:
            lines += ["## " + year, ""]
            for event in sorted(years[year], key=index.ordering):
                lines += edition(db, event)
        (dest / (key + ".md")).write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


if __name__ == "__main__":
    db = sqlite3.connect(index.DEFAULT_DB.resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        generate(db, index.ROOT / "browse")
    finally:
        db.close()
