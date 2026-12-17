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
from tools import catalog_delta, import_refs, release


class Corpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = tempfile.TemporaryDirectory()
        cls.path = Path(cls.work.name) / "test.sqlite"
        cls.counts = index.build(cls.path)
        cls.db = sqlite3.connect(cls.path)
        cls.db.row_factory = sqlite3.Row

    @classmethod
    def tearDownClass(cls):
        cls.db.close()
        cls.work.cleanup()

    def lookup(self, name):
        result = index.exact(self.db, name)
        self.assertEqual(len(result), 1, name)
        return result[0]

    def test_running(self):
        for name in ("洛谷 P1600", "luogu:p1600", "LG P1600", "UOJ 261", "LibreOJ 2359", "BZOJ 4719",
                     "ch:6303", "NOIP 2016 提高组 D1 T2", "NOIP２０１６提高组Day1T2",
                     "https://www.luogu.com.cn/problem/P1600?lang=zh#example"):
            self.assertEqual(self.lookup(name), "luogu:P1600")
        record = index.entry(self.db, "luogu:P1600")
        self.assertTrue({"OI Wiki", "算法竞赛进阶指南", "深入浅出程序设计竞赛"}
                        <= {r["work"] for r in record["references"]})
        self.assertNotEqual(self.lookup("luogu:B3655"), record["id"])
        self.assertTrue({"luogu:P1600", "luogu:B3655"}
                        <= {x["id"] for x in index.search(self.db, "天天爱跑步", 20)})
        self.assertEqual([r["id"] for r in index.search(self.db, "UOJ 261", 10)], ["luogu:P1600"])

    def test_divisions(self):
        self.assertNotEqual(self.lookup("NOIP 1997 提高组 T1"), self.lookup("NOIP 1997 普及组 T1"))
        self.assertEqual(self.lookup("NOIP 1995 提高组 T1"), self.lookup("NOIP 1995 普及组 T4"))
        self.assertEqual(self.lookup("USACO 2018-open Silver T1"), self.lookup("LG P4378"))
        self.assertEqual(self.lookup("usaco:837"), self.lookup("LG P4375"))
        self.assertNotEqual(self.lookup("LG P4375"), self.lookup("LG P4378"))
        self.assertEqual(self.lookup("CSP-S 2019 Day1 T2"), self.lookup("LG P5658"))

    def test_incomplete_sources(self):
        for q in ("P1600", "261", "", "   ", "NOIP 1996 提高组 T5", "NOI 1995 D1 T4",
                  "https://loj.ac.example.org/p/2359", "https://example.org/contest/4/problem/A",
                  "https://codeforces.com:abc/contest/4/problem/A", "https://[bad",
                  "https://usaco.org/index.php?cpid=834&cpid=837"):
            self.assertEqual(index.exact(self.db, q), [], q)
        old_paper = index.contest(self.db, "NOIP1996提高组")
        self.assertEqual([r["task"] for r in old_paper], ["1", "2", "3", "4"])
        self.assertEqual(self.lookup("NOIP 1996 提高组 T3"), self.lookup("洛谷 P2196"))
        self.assertEqual(self.lookup("NOIP 1996 提高组 T4"), self.lookup("洛谷 P2347"))
        ambiguous = self.db.execute("SELECT url FROM site WHERE handle='noip:1995/senior/1'").fetchone()[0]
        self.assertGreater(len(index.exact(self.db, ambiguous)), 1)

    def test_original_slots_and_cross_language(self):
        self.assertEqual(self.lookup("IOI 2008 D1 T2"), "ioi:2008/fsh")
        self.assertEqual(self.lookup("dmoj:ioi08p3"), "ioi:2008/fsh")
        self.assertEqual(self.lookup("ioi:2008/isl"), self.lookup("dmoj:ioi08p2"))
        self.assertEqual(self.lookup("NOI 2001 D1 T1"), self.lookup("poj:1182"))
        self.assertEqual(self.lookup("loj:4750"), self.lookup("oj.uz:eJOI24_sweets"))
        self.assertEqual(self.lookup("loj:4751"), self.lookup("oj.uz:eJOI24_hora"))
        self.assertEqual(self.lookup("APIO 2017 T2"), self.lookup("luogu:P3778"))
        self.assertEqual(self.lookup("APIO 2017 T2"), self.lookup("ojuz:APIO17_merchant"))
        self.assertEqual(self.lookup("APIO 2026 T1"), self.lookup("loj:5781"))
        self.assertNotEqual(self.lookup("APIO 2026 T1"), self.lookup("loj:5741"))

    def test_one_task_in_two_contests(self):
        for query in ("ABC042 C", "ARC058 C", "atcoder:arc058_a", "at:arc058_a",
                      "https://atcoder.jp/contests/abc042/tasks/arc058_a"):
            self.assertEqual(self.lookup(query), "atcoder:arc058_a")
        self.assertEqual({e["event"] for e in index.entry(self.db, "atcoder:arc058_a")["events"]},
                         {"AtCoder abc042", "AtCoder arc058"})
        self.assertEqual(len(index.contest(self.db, "ABC042")), 4)
        self.assertEqual(len(index.contest(self.db, "NOIP2016")), 10)
        self.assertEqual({r["event"] for r in index.contest(self.db, "CF4")}, {"CF 4"})
        self.assertEqual(len(index.contest(self.db, "Codeforces 4")), 4)

    def test_aliases_and_urls(self):
        for key in ("Codeforces 4A", "CF4A", "CF 4 A", "洛谷 CF4A",
                    "https://codeforces.com/contest/4/problem/A", "http://codeforces.com/problemset/problem/4/A"):
            self.assertEqual(self.lookup(key), "cf:4A")
        self.assertEqual(self.lookup("loj:180"), "loj:180")
        self.assertEqual(self.lookup("https://loj.ac/p/180"), "loj:180")
        self.assertEqual(self.lookup("https://onlinejudge.org/external/1/100.pdf"), self.lookup("UVA 100"))
        self.assertEqual(self.lookup("luogu:UVA100"), self.lookup("UVA 100"))
        self.assertEqual(self.lookup("luogu:SP2"), self.lookup("spoj:PRIME1"))
        self.assertEqual(self.lookup("http://www.usaco.org/index.php?page=viewproblem2&cpid=837"), self.lookup("USACO 837"))

    def test_variants_both_directions(self):
        for alternate, original, label in [("uoj:151", "luogu:P2668", "strengthened"),
                                           ("loj:3178", "ioi:2019/line", "part-1"),
                                           ("luogu:P13553", "ioi:2025/triples", "part-2")]:
            a, b = self.lookup(alternate), self.lookup(original)
            self.assertNotEqual(a, b)
            for root in (a, b):
                relations = index.entry(self.db, root)["variants"]
                self.assertIn((alternate, original, label), [(s["handle"], s["original"], s["relation"])
                                                           for s in relations])

    def test_lookup_budget(self):
        # Catch accidental Cartesian products, independently of machine speed.
        remaining = 100
        def tick():
            nonlocal remaining
            remaining -= 1
            return int(remaining < 0)
        self.db.set_progress_handler(tick, 1000)
        try:
            index.entry(self.db, self.lookup("UOJ 261"))
        finally:
            self.db.set_progress_handler(None, 0)

    def test_cli(self):
        def cli(*args, stdin=""):
            return subprocess.run([sys.executable, str(index.ROOT / "index.py"), "--db", str(self.path), *args],
                                  input=stdin, capture_output=True, text=True, timeout=15)
        result = cli("--json", "show", "CF4A")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["id"], "cf:4A")
        self.assertIn("UOJ".lower(), cli("show", "洛谷", "P1600").stdout)
        self.assertEqual(cli("show", "P1600").returncode, 2)
        self.assertNotEqual(cli("search", "--limit", "0", "a").returncode, 0)
        batch = cli("batch", stdin="UOJ 261\nP1600\nABC042 C\n")
        self.assertEqual([json.loads(line)["status"] for line in batch.stdout.splitlines()], ["ok", "unknown", "ok"])

    def test_whole_catalog(self):
        total = self.counts
        self.assertEqual(total["site"] - total["same"], total["problem"])
        self.assertEqual(self.db.execute("""SELECT count(*) FROM site s LEFT JOIN lookup k
                       ON lower(s.handle)=k.term AND s.id=k.id WHERE k.id IS NULL""").fetchone()[0], 0)
        self.assertFalse(self.db.execute("SELECT 1 FROM contest WHERE event LIKE 'AtCoder adt_%'").fetchone())
        self.assertFalse(self.db.execute("SELECT 1 FROM citation WHERE work IN ('SFOI', 'USACO Guide')").fetchone())
        self.assertFalse(self.db.execute("SELECT 1 FROM contest WHERE event LIKE 'YNOI %'").fetchone())
        for first, last, count, prefix in [(1989, 2026, 215, "IOI"), (1991, 2026, 208, "NOI")]:
            names = [f"{prefix} {year}" for year in range(first, last + 1)]
            results = [self.db.execute("SELECT count(*) FROM contest WHERE event=?", (n,)).fetchone()[0] for n in names]
            self.assertTrue(all(results))
            self.assertEqual(sum(results), count)

    def test_historical_handles(self):
        for term in ("uva:455", "uva-internal:396", "洛谷 UVA455",
                     "https://onlinejudge.org/index.php?option=com_onlinejudge&page=show_problem&problem=396"):
            self.assertEqual(self.lookup(term), "uva:455")
        self.assertNotEqual(self.lookup("uva:396"), self.lookup("uva-internal:396"))
        self.assertEqual(self.lookup("cf:802I"), self.lookup("cf:802G3"))
        self.assertNotEqual(self.lookup("cf:802I"), self.lookup("cf:802G2"))
        self.assertEqual(self.lookup("CF 1008 C"), self.lookup("cf:1007A"))
        self.assertEqual(self.lookup("https://vjudge.net/problem/HDU-5608"), self.lookup("hdu:5608"))

    def test_update_review(self):
        problems = {"status": "OK", "result": {"problems": [
            {"contestId": 4, "index": "A", "name": "Watermelon"},
            {"contestId": 4, "index": "B", "name": "changed"},
            {"contestId": 4, "index": "Z", "name": "New"},
            {"contestId": 5, "index": "Z", "name": "Ignore"}]}}
        contests = {"status": "OK", "result": [{"id": 4, "phase": "FINISHED"}, {"id": 5, "phase": "CODING"}]}
        changes = list(catalog_delta.compare(self.db, catalog_delta.cf_rows(problems, contests)))
        self.assertEqual([r[0] for r in changes], ["title", "new-handle,new-position"])
        tasks = [{"id": "arc058_a", "name": "Iroha's Obsession"}]
        positions = [{"contest_id": k, "problem_id": "arc058_a", "problem_index": "C"}
                     for k in ["abc042", "arc058", "adt_sample"]]
        self.assertEqual(list(catalog_delta.compare(self.db, catalog_delta.at_rows(tasks, positions))), [])
        with self.assertRaisesRegex(ValueError, "repeated position"):
            list(catalog_delta.compare(self.db, catalog_delta.at_rows(tasks, positions * 2)))

    def test_local_reference_layer(self):
        self.assertEqual(import_refs.match(self.db, "https://www.luogu.com.cn/problem/CF4A"), "luogu:CF4A")
        self.assertIsNone(import_refs.match(self.db, "https://example.com/problem/CF4A"))
        with tempfile.TemporaryDirectory() as t:
            path = Path(t)
            (path / "fixture.problems.json").write_text(json.dumps({
                "MODULE_ID": "module1", "sample": [{"url": "https://codeforces.com/contest/4/problem/A"}, {}]
            }), encoding="utf-8")
            (path / "list.md").write_text("## Part 1\n[Example](https://www.luogu.com.cn/problem/solution/P1600)\n",
                                         encoding="utf-8")
            rows, totals = import_refs.collect(self.db, import_refs.usaco(path, "v1"))
            self.assertEqual(totals["unresolved"], 1)
            self.assertEqual(rows[0][3], "cf:4A")
            refs, _ = import_refs.collect(self.db, import_refs.sfoi(path / "list.md", "main"))
            self.assertEqual(refs[0][3], "luogu:P1600")


class Validation(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name)
        self.dest = self.data / "example.sqlite"
        self.valid = [("demo:1", "Example", "https://example.org/1"), ("demo:2", "'+test", "https://example.org/2")]
        self.write("sites", self.valid)

    def write(self, group, rows, name="demo"):
        folder = self.data / group
        folder.mkdir(exist_ok=True)
        path = folder / (name + ".tsv")
        with path.open("w", newline="", encoding="utf-8") as fp:
            writer = csv.writer(fp, delimiter="\t", lineterminator="\n")
            writer.writerow(index.FIELDS[group].split())
            writer.writerows(rows)
        return path

    def reject(self, group, rows, message):
        self.write(group, rows)
        with self.assertRaisesRegex(ValueError, message):
            index.build(self.dest, data=self.data)

    def test_identities(self):
        self.assertEqual(index.identities(["x", "y", "z"], [("x", "y", "a"), ("y", "z", "b")]),
                         {"x": "z", "y": "z", "z": "z"})
        self.reject("same", [("demo:1", "demo:2", "x"), ("demo:2", "demo:1", "x")], "cycle")
        self.reject("same", [("demo:1", "demo:2", "x")] * 2, "two parents")
        self.reject("same", [("demo:1", "demo:3", "x")], "unknown")
        self.write("same", [("demo:1", "demo:2", "x")])
        self.reject("variants", [("demo:1", "demo:2", "part-1", self.valid[0][2])], "distinct")

    def test_handle_and_input_validation(self):
        self.reject("sites", self.valid * 2, "duplicate")
        self.reject("sites", [("demo:1", "=unsafe", "https://example.org/1")], "unescaped")
        self.reject("sites", [("demo:3", "Title", "https://example.org/1?extra=2")], "unexpected URL")
        self.reject("sites", [("other:1", "Title", "https://example.org/1")], "namespace")
        self.reject("sites", [("demo:1", "Title", "http://localhost/1")], "public source")
        self.reject("sites", [("demo:1", "a\nb", "https://example.org/1")], "whitespace")

    def test_slots(self):
        link = self.valid[0][-1]
        a, b = ("Demo 2020", "D1", "A", "demo:1", link), ("Demo2020", "D1", "a", "demo:2", link)
        self.reject("contests", [a, b], "conflicting")
        self.reject("contests", [a, ("Demo 2020", "D2", "C", "demo:1", link)], "repeated")
        self.reject("contests", [("Demo", "D0", "1", "demo:1", link)], "expected D1")
        self.write("contests", [("Demo", "-", "-", h, link) for h, _, _ in self.valid])
        self.assertEqual(index.build(self.dest, self.data)["positioned"], 0)

    def test_isolation_and_export(self):
        link = self.valid[0][-1]
        self.write("refs", [("OI Wiki", "Group", "L3", "demo:1", link)], name="oi-wiki")
        self.assertEqual(index.build(self.dest, self.data)["citation"], 1)
        self.assertEqual(index.build(self.dest, self.data, core=True)["citation"], 0)
        con = sqlite3.connect(self.dest)
        con.row_factory = sqlite3.Row
        target = self.data / "sample.jsonl.gz"
        try:
            self.assertEqual(release.export(con, target), 2)
            with gzip.open(target, "rt", encoding="utf-8") as fp:
                items = [json.loads(s) for s in fp]
            self.assertEqual(items[1]["title"], "+test")
            self.assertEqual(items[0], index.entry(con, "demo:1"))
        finally:
            con.close()

    def test_protect_output(self):
        index.build(self.dest, self.data)
        before = self.dest.read_bytes()
        self.reject("same", [("demo:1", "unknown:3", "x")], "unknown")
        self.assertEqual(before, self.dest.read_bytes())
        other = self.data / "other.sqlite"
        other.write_text("preserve", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "non-database"):
            index.build(other, self.data)
        self.assertEqual(other.read_bytes(), b"preserve")
        foreign = self.data / "unrelated.db"
        db = sqlite3.connect(foreign)
        db.execute("CREATE TABLE other(id integer)")
        db.close()
        with self.assertRaisesRegex(ValueError, "unrelated"):
            index.build(foreign, self.data)


if __name__ == "__main__":
    unittest.main()
