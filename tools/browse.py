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
]
DISPLAY = {"luogu": "洛谷 ", "uoj": "UOJ ", "loj": "LOJ ", "bzoj": "BZOJ ", "usaco": "USACO ",
           "ojuz": "oj.uz ", "dmoj": "DMOJ ", "ch": "CH ", "acwing": "AcWing ", "poj": "POJ ",
           "ioi": "IOI ", "noi": "NOI ", "noip": "NOIP "}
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
        if name.startswith(("IOI ", "APIO ")):
            title = re.sub(r"^APIO '\d+ P\d+ - ", "", title)
            cn = next((label(s["title"]) for s in sites if s["handle"].startswith(("luogu:", "loj:", "uoj:"))
                       and re.search("[一-龥]", label(s["title"]))), None)
            if cn and cn != title and cn.casefold().find(title.casefold()) < 0:
                title = cn + " · " + title
        location = " ".join(v for v in (r["day"], "T" + r["task"] if r["task"].isdigit() else r["task"])
                            if v != "-") or "—"
        ids = " · ".join(link(code(s["handle"]), s["url"]) for s in sites)
        result.append(" | ".join((location, link(title, r["source"]), ids)))
    return result + [""]


def generate(db, dest):
    dest.mkdir(parents=True, exist_ok=True)
    events = [r[0] for r in db.execute("SELECT DISTINCT event FROM contest ORDER BY event")]
    nav = " · ".join(f"[{key}]({key}.md)" for key, _ in SERIES)
    for key, regex in SERIES:
        years = defaultdict(list)
        for event in events:
            if re.fullmatch(regex, event):
                years[re.search(r"\d{4}", event)[0]].append(event)
        if not years:
            raise ValueError("no events for " + key)
        lines = ["# " + key, "", "[首页](../README.md) · " + nav, "",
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
