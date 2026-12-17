"""Permanent OPI numbers. The frozen starting assignments and subsequent decisions
are independent of which public judge handle is currently used as a display key.
"""
import csv
from collections import defaultdict
import hashlib
from itertools import groupby
import re
import unicodedata


GENESIS = "08e013ced374e08b57b7f5beb8e186ecbc323ba8b2b29a210fee09182a534285"
NUMBER = re.compile(r"OPI-[0-9]{8}")
FIELDS = {
    "assignments": "pid handle",
    "changes": "seq action before_pid after_pid handle witness evidence source note",
    "checksums": "version through digest",
    "separate": "left_handle right_handle status source note",
}
EVIDENCE = {"official", "samples", "statement", "reprint", "archive", "correction", "source"}
TABLES = {"identity", "redirect", "identity_change", "separation", "checkpoint"}
SCHEMA = """
PRAGMA user_version=2;
CREATE TABLE identity(pid TEXT PRIMARY KEY COLLATE NOCASE,
                      id TEXT NOT NULL UNIQUE REFERENCES problem) WITHOUT ROWID;
CREATE TABLE redirect(old_pid TEXT COLLATE NOCASE,
                      pid TEXT COLLATE NOCASE REFERENCES identity,
                      PRIMARY KEY(old_pid,pid)) WITHOUT ROWID;
CREATE INDEX redirect_target ON redirect(pid,old_pid);
CREATE TABLE identity_change(
    seq INTEGER NOT NULL,
    action TEXT NOT NULL, before_pid TEXT NOT NULL, after_pid TEXT NOT NULL,
    handle TEXT NOT NULL COLLATE NOCASE REFERENCES site, witness TEXT COLLATE NOCASE REFERENCES site,
    evidence TEXT NOT NULL, source TEXT NOT NULL, note TEXT NOT NULL,
    PRIMARY KEY(seq,handle)
) WITHOUT ROWID;
CREATE INDEX change_before ON identity_change(before_pid,seq);
CREATE INDEX change_after ON identity_change(after_pid,seq);
CREATE TABLE separation(
    left_handle TEXT COLLATE NOCASE REFERENCES site, right_handle TEXT COLLATE NOCASE REFERENCES site,
    status TEXT NOT NULL, source TEXT NOT NULL, note TEXT NOT NULL,
    PRIMARY KEY(left_handle,right_handle)
) WITHOUT ROWID;
CREATE INDEX separation_right ON separation(right_handle);
CREATE TABLE checkpoint(version TEXT PRIMARY KEY, through_seq INTEGER NOT NULL, digest TEXT NOT NULL)
    WITHOUT ROWID;
CREATE VIEW catalog AS SELECT s.handle, i.pid, s.id, s.title, s.url FROM site s JOIN identity i USING(id);
CREATE VIEW resolved AS
 SELECT pid AS requested, pid, id FROM identity
 UNION ALL SELECT r.old_pid, r.pid, i.id FROM redirect r JOIN identity i USING(pid);
"""


def read(folder, name, *, verify_seed=False, fields=FIELDS):
    """Small, canonical, line-oriented TSV format. Digests use LF including the header."""
    path = folder / (name + ".tsv")
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"missing or linked registry file: {path}")
    raw = path.read_bytes()
    if verify_seed and name == "assignments" and hashlib.sha256(raw).hexdigest() != GENESIS:
        raise ValueError("initial registry changed; append to changes.tsv instead")
    if not raw.endswith(b"\n") or b"\r" in raw:
        raise ValueError(f"{path}: expected LF line endings and final newline")
    rows = csv.reader(raw.decode("utf-8").split("\n")[:-1], delimiter="\t", strict=True)
    header = fields[name].split()
    if next(rows, []) != header:
        raise ValueError(f"{path}: expected {header}")
    for n, row in enumerate(rows, 2):
        if rows.line_num != n or len(row) != len(header):
            raise ValueError(f"{path}:{n}: malformed record")
        for k, v in zip(header, row):
            if (not v or v.strip() != v or any(unicodedata.category(c) in ("Cc", "Cf", "Cs") for c in v)
                    or (v != "-" and v.startswith(("=", "@", "+", "-")))):
                raise ValueError(f"{path}:{n}: invalid {k}")
        yield tuple(row)


def digest_changes(folder):
    """Map completed decision numbers to byte-prefix digests, including the header."""
    raw = (folder / "changes.tsv").read_bytes().splitlines(keepends=True)
    if not raw:
        raise ValueError("missing changes header")
    state = hashlib.sha256(raw[0])
    digests = {0: state.hexdigest()}
    for line in raw[1:]:
        seq = int(line.split(b"\t", 1)[0])
        state.update(line)
        digests[seq] = state.hexdigest()
    return digests


def checkpoints(folder):
    digests = digest_changes(folder)
    previous = -1
    previous_version = ()
    for version, n, digest in read(folder, "checksums"):
        if not re.fullmatch(r"v[0-9]+(?:\.[0-9]+)+", version):
            raise ValueError("invalid or duplicate registry version")
        current_version = tuple(map(int, version[1:].split(".")))
        if current_version <= previous_version:
            raise ValueError("checkpoint versions must increase")
        if (not n.isascii() or not n.isdigit() or str(int(n)) != n or int(n) < previous
                or digests.get(int(n)) != digest):
            raise ValueError(f"registry history mismatch at {version}")
        previous = int(n)
        previous_version = current_version
        yield version, previous, digest


class Registry:
    """Each handle has one current PID. Retired PIDs can only point forward in time."""

    def __init__(self, seed):
        self.current = {}
        self.live = defaultdict(set)
        self.retired = {}
        self.highest = 0
        for pid, handle in seed:
            if handle in self.current:
                raise ValueError("repeated initial handle " + handle)
            if pid not in self.live:
                self._issue(pid)
            self._assign(pid, handle)

    def _issue(self, pid):
        if not NUMBER.fullmatch(pid) or int(pid[4:]) != self.highest + 1:
            raise ValueError(f"expected the next unused PID OPI-{self.highest + 1:08d}, got {pid}")
        self.highest += 1

    def _assign(self, pid, handle):
        self.current[handle] = pid
        self.live[pid].add(handle)

    def _member(self, pid, handle):
        if pid not in self.live or self.current.get(handle) != pid:
            raise ValueError(f"{handle} is not a current member of {pid}")

    def replay(self, changes, handles, check_url):
        for step, (seq, part) in enumerate(groupby(changes, key=lambda r: r[0]), 1):
            rows = list(part)
            _, action, old, new, handle, witness, proof, source, note = rows[0]
            if seq != str(step):
                raise ValueError(f"out-of-order decision {seq}, expected {step}")
            try:
                if proof not in EVIDENCE or note == "-" or note == source:
                    raise ValueError("missing evidence or decision note")
                check_url(source)
                if any(r[1:3] != (action, old) or r[6:] != (proof, source, note) for r in rows):
                    raise ValueError("inconsistent rows in one decision")
                if len(rows) != 1 and action != "split":
                    raise ValueError("only split decisions can have multiple rows")
                if action == "split":
                    self._split(old, rows)
                elif action == "merge":
                    self._member(old, handle)
                    self._member(new, witness)
                    if old == new:
                        raise ValueError("self merge")
                    for h in self.live.pop(old):
                        self._assign(new, h)
                    self.retired[old] = (new,)
                elif action in ("issue", "attach"):
                    if old != "-" or handle in self.current or handle not in handles:
                        raise ValueError("expected a new source handle")
                    if action == "issue":
                        if witness != "-":
                            raise ValueError("issue must not have a witness")
                        self._issue(new)
                    else:
                        self._member(new, witness)
                    self._assign(new, handle)
                else:
                    raise ValueError("unknown identity action " + action)
            except ValueError as exc:
                raise ValueError(f"identity decision {seq}: {exc}") from exc

    def _split(self, old, rows):
        # Partition the entire old identity. Assigning the old number to just
        # one descendant would silently transfer historical references.
        if old not in self.live or len(rows) != len(self.live[old]):
            raise ValueError("split must cover every member exactly once")
        if {r[4] for r in rows} != self.live[old] or any(r[5] != "-" for r in rows):
            raise ValueError("split partition does not match current members")
        new = sorted({r[3] for r in rows})
        if len(new) < 2:
            raise ValueError("a split requires at least two new identities")
        for pid in new:
            self._issue(pid)
        del self.live[old]
        self.retired[old] = tuple(new)
        for r in rows:
            self._assign(r[3], r[4])

    def redirects(self):
        # Reversing retirement order resolves chains, including split then re-merge.
        resolved = {}
        for pid in reversed(self.retired):
            destinations = set()
            for child in self.retired[pid]:
                if child in self.live:
                    destinations.add(child)
                else:
                    destinations.update(resolved[child])
            resolved[pid] = destinations
        return resolved

    def verify(self, roots):
        for h in self.current:
            if h not in roots:
                raise ValueError("registered handle disappeared: " + h)
        for h, root in roots.items():
            if h not in self.current:
                raise ValueError(f"unregistered handle {h}; record issue or attach")
            if self.current[h] != self.current.get(root):
                raise ValueError(f"unrecorded join of {h} and {root}")
        for pid, group in self.live.items():
            if len({roots[h] for h in group}) != 1:
                raise ValueError("unrecorded split of " + pid)


def install(db, folder, roots, check_url, *, verify_seed):
    expected = {name + ".tsv" for name in FIELDS}
    if folder.is_symlink() or {f.name for f in folder.glob("*.tsv")} != expected:
        raise ValueError("expected the four identity tables in " + str(folder))
    book = Registry(read(folder, "assignments", verify_seed=verify_seed))
    changes = list(read(folder, "changes"))
    book.replay(changes, roots, check_url)
    book.verify(roots)
    db.executescript(SCHEMA)
    db.executemany("INSERT INTO identity VALUES (?,?)",
                   ((book.current[h], h) for h in roots if h == roots[h]))
    redirects = book.redirects()
    db.executemany("INSERT INTO redirect VALUES (?,?)",
                   ((old, pid) for old in sorted(redirects) for pid in sorted(redirects[old])))
    db.executemany("INSERT INTO identity_change VALUES (?,?,?,?,?,?,?,?,?)",
                   ((int(n), action, old, new, h, None if w == "-" else w, evidence, source, note)
                    for n, action, old, new, h, w, evidence, source, note in changes))
    db.executemany("INSERT INTO checkpoint VALUES (?,?,?)", checkpoints(folder))
    if db.execute("SELECT 1 FROM lookup WHERE term GLOB 'opi-[0-9]*' LIMIT 1").fetchone():
        raise ValueError("a source identifier collides with the OPI namespace")
    db.execute("INSERT INTO lookup SELECT lower(requested),id FROM resolved ORDER BY 1,2")
    blocked = {}
    for a, b, status, url, note in read(folder, "separate"):
        if a not in roots or b not in roots or roots[a] == roots[b]:
            raise ValueError(f"separation requires different known identities: {a} / {b}")
        if status not in {"different", "hold"} or note == "-":
            raise ValueError("separation needs a decision and a reason")
        check_url(url)
        key = frozenset((roots[a], roots[b]))
        if key in blocked:
            raise ValueError("repeated or conflicting separation decisions")
        blocked[key] = status
        db.execute("INSERT INTO separation VALUES (?,?,?,?,?)", (a, b, status, url, note))
    for h, original in db.execute("SELECT handle,original FROM variant"):
        if frozenset((roots[h], roots[original])) in blocked:
            raise ValueError("variant also marked as separate: " + h)


def enabled(db):
    return db.execute("PRAGMA user_version").fetchone()[0] == 2


def pid_for(db, root):
    row = db.execute("SELECT pid FROM identity WHERE id=?", (root,)).fetchone()
    return row[0] if row else None


def describe(db, root):
    pid = pid_for(db, root)
    if pid is None:
        raise ValueError("unknown identity " + root)
    aliases = [r[0] for r in db.execute("""
        SELECT old_pid FROM redirect a WHERE pid=? AND NOT EXISTS
          (SELECT 1 FROM redirect b WHERE b.old_pid=a.old_pid AND b.pid!=a.pid)
        ORDER BY old_pid""", (pid,))]
    return {"pid": pid, "former_pids": aliases}


def history(db, requested):
    pid = requested.upper()
    rows = db.execute("SELECT pid,id FROM resolved WHERE requested=? ORDER BY pid", (pid,)).fetchall()
    if not rows:
        return {"requested": pid, "status": "unknown", "targets": [], "changes": []}
    status = "split" if len(rows) > 1 else "current" if rows[0][0] == pid else "merged"
    # Only traverse decisions on actual forward paths and their ancestors.
    pending = [pid] + [r[0] for r in rows]
    seen, changes = set(), {}
    while pending:
        node = pending.pop()
        if node in seen:
            continue
        seen.add(node)
        cursor = db.execute("""SELECT c.*, a.url AS handle_url, b.url AS witness_url
                               FROM identity_change c JOIN site a ON a.handle=c.handle
                               LEFT JOIN site b ON b.handle=c.witness
                               WHERE c.before_pid=? OR c.after_pid=?
                               ORDER BY c.seq,c.handle""", (node, node))
        fields = [col[0] for col in cursor.description]
        for row in cursor:
            item = dict(zip(fields, row))
            changes[item["seq"], item["handle"]] = item
            if item["before_pid"] != "-":
                pending.append(item["before_pid"])
    return {"requested": pid, "status": status,
            "targets": [{"pid": p, "id": i} for p, i in rows],
            "changes": [changes[k] for k in sorted(changes)]}
