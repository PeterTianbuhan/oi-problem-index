import csv
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

import index
import registry
from tools import maintain, release, duplicates
import gzip

A, B, C, D, E = (f"OPI-{n:08d}" for n in range(1, 6))
URL = "https://example.org/p/1"


def change(seq, action, before, after, handle, witness="-", basis="official"):
    return (str(seq), action, before, after, handle, witness, basis, URL, "Contest 2024 D1T1")


class Ledger(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.folder = Path(root.name)
        self.path = self.folder / "registry.sqlite"
        self.base = [(A, "x:1"), (A, "x:2"), (B, "x:3")]
        self.sources = [(h, "Example", "https://example.org/" + h[-1]) for _, h in self.base]
        self.links = [("x:2", "x:1", "D1 T1")]
        self.merge = change(1, "merge", B, A, "x:3", "x:2")
        self.split = [change(2, "split", A, C, "x:1"), change(2, "split", A, D, "x:2"),
                      change(2, "split", A, C, "x:3")]
        self.table("sites", self.sources)
        self.table("same", self.links)
        self.table("assignments", self.base)
        for name in ("separate", "changes", "checksums"):
            self.table(name, [])

    def table(self, group, values):
        permanent = group in registry.FIELDS
        folder = self.folder / ("identity" if permanent else group)
        folder.mkdir(exist_ok=True)
        fields = registry.FIELDS if permanent else index.FIELDS
        path = folder / (group + ".tsv" if permanent else "x.tsv")
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
            writer.writerow(fields[group].split())
            writer.writerows(values)
        return path

    def compile(self):
        index.build(self.path, self.folder)
        db = sqlite3.connect(self.path)
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        return db

    def test_root_can_change_without_changing_number(self):
        db = self.compile()
        self.assertEqual(index.exact(db, A), ["x:1"])
        db.close()
        self.table("same", [("x:1", "x:2", "D1 T1")])
        db = self.compile()
        self.assertEqual(index.exact(db, A), ["x:2"])
        self.assertEqual(index.entry(db, "x:2")["pid"], A)
        self.assertEqual(index.search(db, "Example", 5)[0]["pid"], A)
        self.assertEqual(index.compare(db, "x:1", "x:2")["relation"], "same")

    def test_merge_split_and_reunion(self):
        self.table("same", self.links + [("x:3", "x:2", "D1 T1")])
        self.table("changes", [self.merge])
        db = self.compile()
        self.assertEqual(index.exact(db, B.lower()), ["x:1"])
        self.assertEqual(registry.history(db, B)["status"], "merged")
        self.assertEqual(index.entry(db, "x:1")["former_pids"], [B])
        db.close()
        self.table("changes", [self.merge, *self.split])
        self.table("same", [("x:3", "x:1", "correction")])
        db = self.compile()
        for pid in (A, B):
            self.assertEqual(index.exact(db, pid), ["x:1", "x:2"])
            self.assertEqual(registry.history(db, pid)["status"], "split")
        self.assertEqual(registry.history(db, E)["status"], "unknown")
        self.assertEqual(index.entry(db, "x:1")["former_pids"], [])
        self.assertEqual(index.entry(db, "x:2")["former_pids"], [])
        self.assertEqual(index.compare(db, B, "x:1")["relation"], "ambiguous")
        self.assertEqual(index.compare(db, "x:1", "x:2")["relation"], "unresolved")
        self.assertEqual(index.exact(db, "x:3"), ["x:1"])
        self.assertEqual(index.exact(db, D), ["x:2"])
        args = [sys.executable, str(index.ROOT / "index.py"), "--db", str(self.path)]
        result = subprocess.run(args + ["batch"], input=f"{A}\n{B}\nx:3\n{E}\n",
                                capture_output=True, text=True, check=True)
        out = [json.loads(x) for x in result.stdout.splitlines()]
        self.assertEqual([r["status"] for r in out], ["ambiguous", "ambiguous", "ok", "unknown"])
        self.assertEqual([r["pids"] for r in out], [[C, D], [C, D], [C], []])
        for cmd in ["history", "show"]:
            result = subprocess.run(args + [cmd, A], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
        db.close()
        self.table("changes", [self.merge, *self.split, change(3, "merge", D, C, "x:2", "x:1")])
        self.table("same", self.links + [("x:3", "x:1", "confirmed")])
        db = self.compile()
        self.assertEqual(index.entry(db, "x:1")["former_pids"], [A, B, D])
        self.assertEqual([x["seq"] for x in registry.history(db, B)["changes"]], [1, 2, 2, 2, 3])
        self.assertEqual(registry.history(db, B)["targets"], [{"pid": C, "id": "x:1"}])

    def test_no_guessing_on_import(self):
        self.table("changes", [self.merge, *self.split])
        self.table("same", [("x:3", "x:1", "correction")])
        db = self.compile()
        report = index.dedup(db, [B, "x:1", "x:3", C, "x:2", "Example", ""])
        self.assertEqual([x["pid"] for x in report["items"]], [C, D])
        self.assertEqual([s["line"] for s in report["items"][0]["inputs"]], [2, 3, 4])
        self.assertEqual([x["line"] for x in report["review"]], [1, 6, 7])
        self.assertEqual(report["review"][0]["pids"], [C, D])
        self.assertEqual(index.dedup(db, []), {"items": [], "review": []})
        dest = self.folder / "mapping.gz"
        release.export_map(db, dest)
        with gzip.open(dest, "rt") as f:
            results = list(csv.DictReader(f, delimiter="\t"))
        self.assertEqual([(r["pid"], r["status"]) for r in results if r["reference"] == B],
                         [(C, "split"), (D, "split")])
        self.assertEqual([r["pid"] for r in results if r["reference"] == "x:3"], [C])

    def test_upgrade_and_audit(self):
        old = self.compile()
        before = sqlite3.connect(":memory:")
        self.addCleanup(before.close)
        old.backup(before)
        old.close()
        self.table("changes", [self.merge, *self.split])
        self.table("same", [("x:3", "x:1", "correction")])
        plan = maintain.plan(self.folder)
        self.assertEqual(plan["next_pid"], E)
        self.assertFalse(plan["new_handles"] or plan["missing_handles"] or plan["splits"])
        db = self.compile()
        self.assertEqual(maintain.verify_upgrade(before, db)["ambiguous_pids"], 2)
        with self.assertRaisesRegex(ValueError, "unsealed"):
            maintain.verify_seal(db)
        db.close()
        for _ in range(2):
            maintain.seal(self.folder / "identity", "v1.0")
        db = self.compile()
        maintain.verify_seal(db)
        self.assertEqual(db.execute("SELECT count(*) FROM checkpoint").fetchone()[0], 1)
        with self.assertRaisesRegex(ValueError, "rewritten"):
            maintain.verify_upgrade(db, before)

    def test_duplicate_report_is_not_a_merge(self):
        self.table("sites", [(h, "[OPEN 2024] Same", u) for h,t,u in self.sources])
        db = self.compile()
        self.assertEqual(list(duplicates.inspect(db))[0]["pairs"][0]["status"], "unreviewed")
        with self.assertRaisesRegex(ValueError, "unreviewed"):
            maintain.review(db)
        db.close()
        self.table("separate", [("x:2", "x:3", "hold", URL, "missing original")])
        db = self.compile()
        self.assertEqual(maintain.review(db), {"flagged_groups": 1, "flagged_hold_pairs": 1})
        self.assertEqual(len(index.dedup(db, ["x:1", "x:2", "x:3"])["items"]), 2)

    def test_new_problem_and_new_translation(self):
        self.table("sites", self.sources + [("x:4", "New", URL), ("x:5", "Translation", URL)])
        with self.assertRaisesRegex(ValueError, "unregistered"):
            self.compile()
        self.table("changes", [change(1, "issue", "-", C, "x:4"), change(2, "attach", "-", C, "x:5", "x:4")])
        self.table("same", self.links + [("x:5", "x:4", "translation")])
        db = self.compile()
        self.assertEqual(index.exact(db, C), ["x:4"])
        self.assertEqual(index.compare(db, "x:4", "x:5")["relation"], "same")

    def test_cannot_bypass_identity_review(self):
        self.compile().close()
        before = self.path.read_bytes()
        self.table("same", [])
        with self.assertRaisesRegex(ValueError, "unrecorded split"):
            self.compile()
        self.table("same", self.links + [("x:3", "x:1", "D1 T1")])
        with self.assertRaisesRegex(ValueError, "unrecorded join"):
            self.compile()
        self.table("changes", [self.merge])
        for status in ("different", "hold"):
            self.table("separate", [("x:2", "x:3", status, URL, "distinct constraints")])
            with self.assertRaisesRegex(ValueError, "separation"):
                self.compile()
        self.assertEqual(before, self.path.read_bytes())

    def test_same_title_is_not_proof(self):
        for status, relation in [("different", "different"), ("hold", "unresolved")]:
            self.table("separate", [("x:1", "x:3", status, URL, "different tasks")])
            db = self.compile()
            self.assertEqual(index.compare(db, "x:3", "x:2")["relation"], relation)
            self.assertEqual(index.compare(db, "x:3", "x:99")["relation"], "unknown")
            db.close()
        self.table("separate", [])
        self.table("variants", [("x:3", "x:1", "strengthened", URL)])
        self.assertEqual(index.compare(self.compile(), "x:2", "x:3")["relation"], "variant")

    def test_invalid_decisions(self):
        bad = [
            [change(1, "merge", B, A, "x:2", "x:3")],  # reversed witnesses
            [change(2, "merge", B, A, "x:3", "x:1")],
            [change(1, "merge", B, A, "x:3", "x:1", "title")],
            [change(1, "merge", A, A, "x:2", "x:1")],
            [self.merge, change(2, "merge", A, B, "x:2", "x:3")],
            [self.merge, *self.split[:2]],
            [self.merge, *self.split[:2], self.split[0]],
            [self.merge, *self.split[:2], change(2, "split", A, B, "x:3")],
            [self.merge, change(2, "issue", "-", B, "x:4")],
            [self.merge, change(2, "attach", "-", A, "x:3", "x:2")],
            [change(1, "unknown", "-", A, "x:3")],
        ]
        for rows in bad:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                registry.Registry(self.base).replay(rows, {"x:1", "x:2", "x:3", "x:4"}, index.check_url)
        for seed in ([(B, "x:1")], [(A, "x:1"), (B, "x:1")], [("OPI-001", "x:1")]):
            with self.assertRaises(ValueError):
                registry.Registry(seed)

    def test_recorded_prefix_cannot_be_rewritten(self):
        self.table("same", self.links + [("x:3", "x:1", "D1 T1")])
        file = self.table("changes", [self.merge])
        digest = hashlib.sha256(file.read_bytes()).hexdigest()
        self.table("checksums", [("v1.0", "1", digest)])
        self.compile().close()
        self.table("changes", [(*self.merge[:-1], "rewrite the note")])
        with self.assertRaisesRegex(ValueError, "history mismatch"):
            self.compile()
        self.table("changes", [])
        with self.assertRaisesRegex(ValueError, "history mismatch"):
            list(registry.checkpoints(self.folder / "identity"))

    def test_frozen_start_and_disappearing_handles(self):
        with self.assertRaisesRegex(ValueError, "initial registry changed"):
            list(registry.read(self.folder / "identity", "assignments", verify_seed=True))
        self.table("sites", self.sources[:2])
        with self.assertRaisesRegex(ValueError, "disappeared"):
            self.compile()


if __name__ == "__main__":
    unittest.main()
