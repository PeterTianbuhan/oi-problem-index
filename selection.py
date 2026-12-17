"""Reconcile an explicit set of desired sources with the broader evidence index."""
from collections import Counter, defaultdict
from fnmatch import fnmatchcase
from functools import lru_cache
import re

import registry

FIELDS = {
    "sources": "source_id kind title scope url expected includes",
    "positions": "source_id edition section position handle",
}
TABLES = {"selected_source", "source_position"}
SCHEMA = """
CREATE TABLE selected_source(
    source_id TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, scope TEXT NOT NULL,
    url TEXT NOT NULL, expected INTEGER NOT NULL, includes TEXT NOT NULL
) WITHOUT ROWID;
CREATE TABLE source_position(
    source_id TEXT REFERENCES selected_source, edition TEXT, section TEXT, position TEXT,
    handle TEXT COLLATE NOCASE REFERENCES site, listed_handle TEXT COLLATE NOCASE NOT NULL REFERENCES site,
    source TEXT NOT NULL,
    PRIMARY KEY(source_id,edition,section,position,handle)
) WITHOUT ROWID;
CREATE INDEX position_by_handle ON source_position(handle);
CREATE VIEW target_reason AS
    SELECT c.pid,s.source_id,s.kind,p.edition,p.section,p.position,p.handle,p.listed_handle,p.source
    FROM source_position p JOIN selected_source s USING(source_id) JOIN catalog c USING(handle);
CREATE VIEW target AS
    SELECT r.pid, i.id, p.title, r.sources, r.positions
    FROM (SELECT pid, count(DISTINCT source_id) AS sources, count(*) AS positions
          FROM target_reason GROUP BY pid) r JOIN identity i USING(pid) JOIN problem p USING(id);
"""


def install(db, folder, roots, check_url, *, required=False):
    """Check both directions for each selected contest and each selected reference section.

    Different reference handles can occur on the same printed page. First match
    the recorded handle, then pair the remaining aliases one-to-one by identity.
    """
    db.executescript(SCHEMA)
    if not folder.exists() and not required:
        return
    if folder.is_symlink() or {p.name for p in folder.glob("*.tsv")} != {k + ".tsv" for k in FIELDS}:
        raise ValueError("missing or unexpected source selection files")
    kinds, expected, filters = {}, {}, {}
    for row in registry.read(folder, "sources", fields=FIELDS):
        key, kind, title, description, url, count, pattern = row
        if not re.fullmatch("[a-z][a-z0-9-]*", key) or key in kinds or kind not in {"contest", "reference"}:
            raise ValueError("invalid or repeated source: " + key)
        if not re.fullmatch("[1-9][0-9]{0,8}", count) or "-" in (title, description):
            raise ValueError("invalid selection size or label: " + key)
        patterns = pattern.split("|")
        if any(p in ("-", "") or p != p.strip() for p in patterns) or len(patterns) != len(set(patterns)):
            raise ValueError("invalid selection pattern: " + key)
        filters[key] = patterns
        check_url(url)
        kinds[key] = kind
        expected[key] = int(count)
        db.execute("INSERT INTO selected_source VALUES (?,?,?,?,?,?,?)", row)
    if not kinds:
        raise ValueError("empty source selection")

    # Each pattern describes a complete contest family or a work/section.
    # A chapter that appears only in the index must also fail reconciliation.
    used = set()

    @lru_cache(maxsize=None)
    def owner(kind, edition, section):
        name = edition if kind == "contest" else edition + "/" + section
        matches = [(k, p) for k in filters if kinds[k] == kind
                   for p in filters[k] if fnmatchcase(name, p)]
        if len(matches) > 1:
            raise ValueError(f"overlapping source selection for {name}: {matches}")
        if matches:
            used.add(matches[0])
            return matches[0][0]
        return None

    wanted, actual = defaultdict(dict), defaultdict(dict)
    counts = Counter()
    for key, edition, section, pos, h in registry.read(folder, "positions", fields=FIELDS):
        if key not in kinds or h not in roots:
            raise ValueError(f"unknown source or task in selection: {key} / {h}")
        kind = kinds[key]
        if kind == "contest" and pos == "-":
            raise ValueError(f"selected contest position must be known: {edition} / {section}")
        if owner(kind, edition, section) != key:
            raise ValueError(f"position outside the selected source: {key} / {edition} / {section}")
        location = (key, edition, section, pos, roots[h])
        if h in wanted[location]:
            raise ValueError(f"repeated selected position: {location} / {h}")
        wanted[location][h] = None
        counts[key] += 1
    if counts != expected:
        raise ValueError("source position count changed: " + ", ".join(
            f"{k} {counts[k]}/{expected[k]}" for k in kinds if counts[k] != expected[k]))

    unused = {(k, p) for k, patterns in filters.items() for p in patterns} - used
    if unused:
        raise ValueError(f"source selection patterns without positions: {sorted(unused)}")

    for kind, sql in (("contest", "SELECT event,day,task,handle,source FROM contest"),
                      ("reference", "SELECT work,section,locator,handle,source FROM citation")):
        for edition, section, pos, h, url in db.execute(sql):
            key = owner(kind, edition, section)
            if key is None:
                continue
            location = (key, edition, section, pos, roots[h])
            if h in actual[location]:
                raise ValueError(f"multiple records for a single selected occurrence: {location} / {h}")
            actual[location][h] = url
    unmatched = [k for k in wanted if len(wanted[k]) != len(actual.get(k, {}))]
    extra = [k for k in actual if k not in wanted]
    if unmatched or extra:
        raise ValueError(f"source positions disagree: missing or changed {unmatched[:3]}, extra {extra[:3]}")
    for location, refs in wanted.items():
        options = actual[location]
        for h in sorted(refs, key=lambda v: (v not in options, v)):
            listed = h if h in options else min(options)
            db.execute("INSERT INTO source_position VALUES (?,?,?,?,?,?,?)",
                       (*location[:4], h, listed, options.pop(listed)))


def reasons(db, root):
    cursor = db.execute("""
        SELECT p.source_id,z.kind,p.edition,p.section,p.position,p.handle,p.listed_handle,p.source
        FROM site s JOIN source_position p ON p.handle=s.handle
        JOIN selected_source z ON z.source_id=p.source_id
        WHERE s.id=? ORDER BY 1,3,4,5,6""", (root,))
    fields = [c[0] for c in cursor.description]
    return [dict(zip(fields, row)) for row in cursor]
