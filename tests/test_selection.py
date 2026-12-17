import csv
import gzip
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

import index
import registry
import selection
from tools import targets, release

A, B, C, D, E = [f"OPI-{n:08d}" for n in range(1, 6)]
URL = "https://example.org/library"


class Selection(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.path = self.base / "index.sqlite"
        seed = [(A, "x:1"), (A, "y:7"), (B, "x:2"), (C, "x:3"), (D, "x:4"), (E, "x:5")]
        self.write("sites", [(h, "Title", URL + "/" + h[-1]) for _, h in seed if h.startswith("x:")])
        self.write("sites", [("y:7", "Translation", URL + "/7")], name="y")
        self.write("same", [("y:7", "x:1", "same question")])
        self.write("variants", [("x:4", "x:1", "modified-output", URL)])
        self.write("assignments", seed)
        for k in ("changes", "checksums", "separate"):
            self.write(k, [])
        self.contests = [
            ("Cup 2020 A", "D1", "1", "y:7", URL),
            ("Cup 2020 A", "D1", "2", "x:2", URL),
            ("Cup 2020 B", "D1", "2", "x:1", URL),
            ("Open 2020", "-", "1", "x:5", URL),
        ]
        self.refs = [
            ("Guide", "Ch 1", "p 8", "x:1", URL + "/a"),
            ("Guide", "Ch 1", "p 8", "x:2", URL + "/b"),
            ("Guide", "Ch 2", "p 9", "x:1", URL + "/c"),
            ("Series", "DP", "3", "x:3", URL),
            ("Series", "Extras", "4", "x:4", URL),
        ]
        self.sources = [
            ("cup", "contest", "Cup", "all papers", URL, "3", "Cup *"),
            ("guide", "reference", "Guide", "whole book", URL, "3", "Guide/*"),
            ("dp", "reference", "DP", "single chapter", URL, "1", "Series/DP"),
        ]
        self.positions = [
            ("cup", "Cup 2020 A", "D1", "1", "x:1"),
            ("cup", "Cup 2020 A", "D1", "2", "x:2"),
            ("cup", "Cup 2020 B", "D1", "2", "x:1"),
            ("guide", "Guide", "Ch 1", "p 8", "y:7"),
            ("guide", "Guide", "Ch 1", "p 8", "x:2"),
            ("guide", "Guide", "Ch 2", "p 9", "x:1"),
            ("dp", "Series", "DP", "3", "x:3"),
        ]

    def write(self, group, values, name="x"):
        if group in selection.FIELDS:
            folder, name, fields = "scope", group, selection.FIELDS
        elif group in registry.FIELDS:
            folder, name, fields = "identity", group, registry.FIELDS
        else:
            folder, fields = group, index.FIELDS
        (self.base / folder).mkdir(exist_ok=True)
        path = self.base / folder / (name + ".tsv")
        with path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f, delimiter="\t", lineterminator="\n")
            writer.writerow(fields[group].split())
            writer.writerows(values)

    def build(self):
        for name, rows in (("contests", self.contests), ("refs", self.refs),
                           ("sources", self.sources), ("positions", self.positions)):
            self.write(name, rows)
        stats = index.build(self.path, self.base)
        db = sqlite3.connect(self.path)
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        return db, stats

    def test_one_target_keeps_all_positions_and_actual_sources(self):
        db, stats = self.build()
        self.assertEqual((stats["targets"], stats["selected_positions"]), (3, 7))
        result = targets.reconcile(db)
        self.assertEqual(result["summary"], {"targets": 3, "positions": 7, "multi_source": 2, "identity_review": 0})
        self.assertEqual([t["pid"] for t in result["items"]], [A, B, C])
        first = result["items"][0]
        self.assertNotIn("status", first)
        self.assertEqual(first["sources"], ["cup", "guide"])
        self.assertEqual(first["selected_by"], index.entry(db, "x:1")["selected_by"])
        self.assertEqual(len(first["selected_by"]), 4)
        seat, _, page, _ = first["selected_by"]
        self.assertEqual((seat["handle"], seat["listed_handle"]), ("x:1", "y:7"))
        self.assertEqual((page["handle"], page["listed_handle"], page["source"]), ("y:7", "x:1", URL + "/a"))
        self.assertEqual([tuple(r) for r in db.execute("SELECT pid,sources,positions FROM target ORDER BY 1")],
                         [(A, 2, 4), (B, 2, 2), (C, 1, 1)])
        self.assertEqual(index.entry(db, "x:4")["selected_by"], [])
        scoped = targets.reconcile(db, ["guide", "guide", "dp"])
        self.assertEqual(scoped["summary"]["positions"], 4)
        self.assertEqual(scoped["summary"]["multi_source"], 0)
        with self.assertRaisesRegex(ValueError, "unknown selection"):
            targets.reconcile(db, ["unknown"])
        path = self.base / "public.jsonl.gz"
        self.assertEqual(release.export(db, path), 5)
        with gzip.open(path, "rt", encoding="utf-8") as f:
            entries = {row["pid"]: row for row in map(json.loads, f)}
        self.assertEqual(entries[A]["selected_by"], first["selected_by"])

    def test_same_page_multiple_numbers_preserve_exact_link(self):
        self.refs[1] = ("Guide", "Ch 1", "p 8", "y:7", URL + "/b")
        self.positions[4] = ("guide", "Guide", "Ch 1", "p 8", "x:1")
        db, _ = self.build()
        pages = db.execute("""SELECT handle,listed_handle,source FROM source_position
                            WHERE section='Ch 1' ORDER BY handle""")
        self.assertEqual([tuple(r) for r in pages], [("x:1", "x:1", URL + "/a"), ("y:7", "y:7", URL + "/b")])

    def test_reject_missing_extra_and_swapped_tasks_even_with_equal_counts(self):
        self.build()[0].close()
        saved = self.path.read_bytes()
        original = list(self.contests)
        wrong = [(*original[0][:3], "x:2", URL), (*original[1][:3], "y:7", URL), *original[2:]]
        for change in [wrong, original[1:], original + [("Cup 2021 A", "D1", "1", "x:1", URL)],
                       original + [("Cup 2020 A", "D1", "3", "x:3", URL)]]:
            self.contests = change
            with self.assertRaisesRegex(ValueError, "positions disagree"):
                self.build()
            self.assertEqual(self.path.read_bytes(), saved)
        self.contests = original
        self.refs.append(("Guide", "New chapter", "p 10", "x:4", URL))
        with self.assertRaisesRegex(ValueError, "positions disagree"):
            self.build()
        self.refs.pop()
        self.refs[0] = (*self.refs[0][:3], "x:4", URL)
        with self.assertRaisesRegex(ValueError, "positions disagree"):
            self.build()

    def test_bad_manifest_or_overlapping_scope(self):
        original = self.sources[0]
        cases = [("wrong", "Cup *", "invalid selection"), ("4", "Cup *", "count changed"),
                 ("3", "Cup *|Missing", "without positions"), ("3", "Cup *|Cup 2020 A", "overlapping"),
                 ("3", "Open *", "outside"), ("3", "Cup *|", "invalid selection pattern")]
        for n, pattern, msg in cases:
            self.sources[0] = (*original[:5], n, pattern)
            with self.subTest(pattern=pattern), self.assertRaisesRegex(ValueError, msg):
                self.build()
        self.sources[0] = original
        self.positions[1] = self.positions[0]
        with self.assertRaisesRegex(ValueError, "repeated selected position"):
            self.build()

    def test_inventory_counts_exact_matches_and_keeps_conflicts_out(self):
        db, _ = self.build()
        def reconcile(rows):
            result = targets.reconcile(db, records=rows)
            return {row["pid"]: row for row in result["items"]}
        rows = [("l.1", "x:1", "exact"), ("l.1", "y:7", "exact"), ("l.2", "x:2", "candidate")]
        items = reconcile(rows)
        self.assertEqual([items[k]["status"] for k in [A, B, C]], ["covered", "review", "unmatched"])
        self.assertEqual(items[A]["local"], {"exact": ["l.1"]})
        self.assertEqual(items[B]["flags"], ["possible_match"])
        conflict = reconcile(rows + [("l.1", "x:5", "exact"), ("l.3", A, "exact")])
        self.assertEqual(conflict[A]["status"], "review")
        self.assertEqual(set(conflict[A]["flags"]), {"multiple_local_ids", "local_id_collision"})
        self.assertEqual(reconcile(rows + [("l.1", A, "related")])[A]["flags"], ["conflicting_relations"])
        versions = reconcile([("l.4", D, "exact")])
        self.assertEqual(versions[A]["status"], "review")
        self.assertEqual(versions[A]["other_versions"][0]["local_ids"], ["l.4"])
        self.assertEqual(versions[A]["local"], {})
        for relation in ("related", "variant"):
            self.assertEqual(reconcile([("l.3", A, relation)])[A]["flags"], ["non_equivalent"])
        self.assertEqual(targets.reconcile(db, records=[])["summary"]["unmatched"], 3)
        self.assertEqual(targets.reconcile(db, records=[("r", "Title", "exact")])["unresolved"][0]["status"], "unknown")

    def test_select_exact_papers_and_preserve_multiple_credits(self):
        db, _ = self.build()
        rows = [("1", "y:7", "exact"), ("2", "https://[", "exact")]
        result = targets.reconcile(db, records=rows, editions=["cup2020a", "Cup 2020 B"])
        self.assertEqual(result["summary"]["covered"], 1)
        self.assertEqual(result["summary"]["unmatched"], 1)
        self.assertEqual(result["summary"]["positions"], 3)
        self.assertEqual(result["summary"]["unresolved_inputs"], 1)
        self.assertEqual(result["items"][0]["sources"], ["cup"])
        self.assertEqual(len(result["items"][0]["selected_by"]), 2)
        self.assertEqual(targets.reconcile(db, ["cup"], editions=["Cup 2020 B"])["summary"]["positions"], 3)
        for name in ["Cup 2020", "Open 2020", "Guide"]:
            with self.assertRaisesRegex(ValueError, "unselected contest"):
                targets.reconcile(db, editions=[name])

    def test_split_pid_is_review_only(self):
        self.write("changes", [
            ("1", "split", A, "OPI-00000006", "x:1", "-", "correction", URL, "other output"),
            ("1", "split", A, "OPI-00000007", "y:7", "-", "correction", URL, "other output"),
        ])
        self.write("same", [])
        self.positions[0] = (*self.positions[0][:4], "y:7")
        self.positions[3] = (*self.positions[3][:4], "x:1")
        db, _ = self.build()
        result = targets.reconcile(db, records=[("l.1", A, "exact")])
        self.assertEqual(result["summary"]["covered"], 0)
        self.assertEqual(result["summary"]["review"], 2)
        self.assertEqual(result["unresolved"][0]["status"], "ambiguous")
        self.assertEqual(set(result["unresolved"][0]["pids"]), {"OPI-00000006", "OPI-00000007"})

    def test_hold_is_visible_even_when_an_exact_copy_exists(self):
        self.write("separate", [("x:1", "x:5", "hold", URL, "missing statement")])
        db, _ = self.build()
        first = targets.reconcile(db, records=[])["items"][0]
        self.assertEqual(first["flags"], ["unresolved_identity"])
        first = targets.reconcile(db, records=[("1", "x:1", "exact")])["items"][0]
        self.assertEqual((first["status"], first["identity_review"][0]["other"]), ("covered", E))

    def test_cli_inventory_stays_private(self):
        self.build()[0].close()
        data = self.base / "inventory.tsv"
        header = "local_id\treference\trelation\n"
        for bad in ["", "x\tx:1\texact\n", header + "t\tx:1\tpossible\n", header + "=x\tx:1\texact\n"]:
            data.write_text(bad)
            with self.assertRaises(ValueError):
                list(targets.read_inventory(data))
        data.write_text(header + "my-judge/198\ty:7\texact\n", encoding="utf-8-sig")
        cmd = [sys.executable, str(index.ROOT / "tools/targets.py"), "--db", str(self.path), "--source", "cup"]
        before = self.path.read_bytes()
        local = json.loads(subprocess.check_output(cmd + ["--inventory", str(data), "--json"]))
        self.assertEqual(local["summary"]["covered"], 1)
        self.assertEqual(local["summary"]["unmatched"], 1)
        self.assertEqual(self.path.read_bytes(), before)
        public = subprocess.check_output(cmd + ["--json"])
        self.assertNotIn(b"my-judge", public)
        self.assertNotIn(b"covered", public)


if __name__ == "__main__":
    unittest.main()
