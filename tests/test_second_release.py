import io
from pathlib import Path
import sqlite3
import tarfile
import tempfile
import unittest

import index
import registry
from tools import coverage, duplicates, targets


class SecondRelease(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.path = Path(cls.temp.name) / "snapshot.sqlite"
        cls.stats = index.build(cls.path)
        cls.db = sqlite3.connect(cls.path)
        cls.db.row_factory = sqlite3.Row

    @classmethod
    def tearDownClass(cls):
        cls.db.close()
        cls.temp.cleanup()

    def one(self, key):
        matches = index.exact(self.db, key)
        self.assertEqual(len(matches), 1, key)
        return matches[0]

    def same(self, first, *other):
        expected = self.one(first)
        for key in other:
            self.assertEqual(self.one(key), expected, key)

    def test_shared_papers(self):
        self.same("联合省选 2020 A D1 T1", "省选联考2020B Day1 T3", "LG P6619", "UOJ 539", "LOJ 3299")
        self.assertNotEqual(self.one("联合省选 2020 B D1 T1"), self.one("LG P6619"))
        self.same("HNOI 2018 D1 T1", "AHOI 2018 D1 T1", "UOJ 384")
        self.same("ZJOI 2018 D2 T1", "LG P4500", "UOJ 411", "BZOJ 5307")
        self.same("HNOI 2019 D1 T1", "LG P5286", "LOJ 3054")
        self.same("GESP 2023年3月一级 T1", "LG B3835", "GESP 202303 一级 T1")
        self.same("GESP 2023-03 二级 T1", "LG B3837")
        self.same("春季测试 2023 T1", "NOI 春季测试 2023 T1", "LG P9117", "UOJ 795", "LOJ 3945")

    def test_joisc_multilingual(self):
        self.same("JOISC 2024 D1 T1", "oj.uz:JOI24_fish3", "joisp2024_a", "LG P10430", "LOJ 4148", "UOJ 871")
        self.same("JOISC 2025 D1 T1", "oj.uz:JOI25_exhibition3", "joisp2025_a", "LG P11983", "LOJ 5044")
        self.same("JOISC 2026 D2 T2", "JOI 2026 Final Day2 T2", "JOIST 2026 D2T2")
        self.same("JOI Open 2021 T1", "JOI 2021 Open T1")
        self.assertEqual(len(index.contest(self.db, "JOI Open 2021")), 3)
        self.assertEqual(len(index.contest(self.db, "AtCoder joiopen2021")), 3)
        self.same("JOIGST 2026 D2 T2", "JOIG 2026 Final D2 T2", "joig2026final_f")
        ids = set()
        for year in (2024, 2025):
            for day in range(1, 5):
                for task in range(1, 4):
                    key = self.one(f"JOISC {year} D{day} T{task}")
                    handles = [r[0] for r in self.db.execute("SELECT handle FROM site WHERE id=?", (key,))]
                    for prefix in ("luogu:P", "atcoder:", "ojuz:"):
                        self.assertTrue(any(h.startswith(prefix) for h in handles), (key, prefix))
                    ids.add(key)
        self.assertEqual(len(ids), 24)

    def test_original_positions(self):
        self.same("APIO 2013 T3", "LG P3640", "tlx:apio-2013/C", "https://tlx.toki.id/problems/apio-2013/C/")
        self.same("CEOI 2025 D1 T2", "LOJ 5315", "ojuz:CEOI25_highest")
        self.same("CEOI 2025 D2 T1", "LOJ 5317", "ojuz:CEOI25_equalmex")
        self.same("eJOI 2024 D2 T2", "ojuz:eJOI24_sweets", "LOJ 4750")
        self.same("eJOI 2024 D2 T3", "ojuz:eJOI24_hora", "LOJ 4751")
        self.same("UOI 2016 Stage 4 D2T1", "LOJ 5481")
        self.same("KTSC 2024 Round 1 T1", "ioitst:2024/1/average", "LOJ 4256", "BIKO 1805", "LG P11235")
        self.same("HKOI 2026 Junior T1", "HKOI J261")
        self.same("POI 2014 pta", "cses-poi:527", "https://cses.fi/poi/task/527/")
        self.assertNotIn(self.one("cses-poi:527"), index.exact(self.db, "cses:527"))

    def test_world_finals(self):
        self.same("WF 1996 C", "UVA 248", "icpc-wf:1996/C")
        self.same("ICPC WF 2022 W", "ICPC 2023 WF A", "Kattis:riddleofthesphinx", "LG P12295", "LOJ 6928")
        self.assertEqual(len(index.contest(self.db, "WF 2022")), 11)
        self.assertEqual(len(index.contest(self.db, "ICPC 2025 WF")), 12)
        n, ids, placed = self.db.execute("""
            SELECT count(*), count(DISTINCT id), sum(task!='-')
            FROM appearances WHERE event GLOB 'ICPC World Finals ????'
                AND substr(event,-4) BETWEEN '1990' AND '2025'""").fetchone()
        self.assertEqual((n, ids, placed), (365, 360, 365))

    def test_mirrors_and_contest_scopes(self):
        self.same("CF 699 C", "CF 698 A", "https://codeforces.com/contest/699/problem/C")
        self.same("CF834D", "CF833B")
        self.same("CF Gym 100551D", "https://codeforces.com/problemset/gymProblem/100551/D")
        self.same("GCJ 2019 1C C", "LG P13114", "https://zibada.guru/gcj/2019r1c/problems/#C",
                  "https://github.com/google/coding-competitions-archive/blob/main/"
                  "codejam/2019/round_1c/bacterial_tactics/statement.pdf")
        self.same("GKS 2021 H D", "LG P16868")
        self.same("IOI 2002 D2 T1", "cf-ioi:103700D", "LOJ 10185", "POJ 1180")
        self.assertNotEqual(self.one("IOI 2002 D2 T1"), self.one("LG P2365"))
        for url in ("https://codeforces.com/gym/100551", "https://cses.fi/112/list/",
                    "https://zibada.guru/gcj/2019r1c/problems/", "https://zibada.guru/gcj/2019r1c/problems/#AB",
                    "https://github.com/other/coding-competitions-archive/blob/main/"
                    "codejam/2019/round_1c/bacterial_tactics/statement.pdf"):
            self.assertEqual(index.exact(self.db, url), [], url)

    def test_internal_id_is_not_problem_no(self):
        self.same("yukicoder 515", "https://yukicoder.me/problems/1408", "yukicoder-internal:1408")
        self.same("yukicoder 453", "https://yukicoder.me/problems/771/")
        self.assertNotEqual(self.one("https://yukicoder.me/problems/no/1408"), self.one("yukicoder 515"))
        self.same("yukicoder #637 T1", "yukicoder contest 527 A", "yukicoder 3871")
        self.same("Timus 1283", "https://acm.timus.ru/problem.aspx?num=1&space=10")
        self.assertEqual(index.exact(self.db, "https://acm.timus.ru/problem.aspx?space=10&num=1000"), [])
        self.assertEqual(index.exact(self.db, "https://acm.timus.ru/problem.aspx?num=1000&space=1&space=2"), [])
        self.same("AOJ NTL_2_A", "https://onlinejudge.u-aizu.ac.jp/courses/library/6/NTL/all/NTL_2_A")
        self.same("AOJ DSL_2_A", "https://judge.u-aizu.ac.jp/onlinejudge/description.jsp?id=DSL_2_A&lang=en")

    def test_inexact_atcoder_urls(self):
        for key, bad, real in (("ABC235 Ex", "abc235_Ex", "abc235_h"), ("ARC069 F", "arc069_f", "arc069_d")):
            prefix = "https://atcoder.jp/contests/" + bad.split("_")[0] + "/tasks/"
            self.same(key, prefix + real)
            self.assertEqual(index.exact(self.db, prefix + bad), [])
            self.assertEqual([x["id"] for x in index.search(self.db, prefix + bad, 10)], [self.one(key)])
        for url in ("https://atcoder.jp/contests/abc235/tasks/abc999_Ex",
                    "https://atcoder.jp.example.org/contests/abc235/tasks/abc235_Ex"):
            self.assertEqual(index.search(self.db, url, 10), [])

    def test_different_versions_and_retired_handles(self):
        self.same("LG P6558", "LG P3777")
        self.same("LG P4680", "LG P4118")
        self.same("LOJ 10184", "LG P2365")
        self.same("LOJ 10044", "LOJ 10035", "POJ 2406")
        self.assertEqual(len({self.one(h) for h in ("LOJ 10184", "LOJ 10185", "LG P10979", "LG P5785")}), 4)
        for a, b, label in (("atcoder:joisc2012_broadcasting1", "luogu:P18167", "subtask"),
                            ("luogu:P14303", "google:codejam/2011/world_finals/runs", "strengthened"),
                            ("luogu:P10979", "luogu:P5785", "simplified")):
            self.assertNotEqual(self.one(a), self.one(b))
            record = index.entry(self.db, self.one(a))
            self.assertIn((a, b, label), [(r["handle"], r["original"], r["relation"]) for r in record["variants"]])

    def test_shared_usaco_and_different_editions(self):
        for a, b in ((97, 100), (192, 193), (264, 265), (342, 343),
                     (377, 379), (395, 397), (398, 400)):
            self.same(f"USACO {a}", f"USACO {b}")
            record = index.entry(self.db, self.one(f"USACO {a}"))
            self.assertEqual({r["handle"] for r in record["selected_by"] if r["source_id"] == "usaco"},
                             {f"usaco:{a}", f"usaco:{b}"})
        self.same("USACO 2014-02 Gold T1", "USACO 2014-02 Silver T2", "USACO 400")
        self.same("USACO 577", "BZOJ 4391", "LG P3129")
        self.same("USACO 573", "LG P4816")
        self.same("USACO 493", "BZOJ 3893")
        self.same("USACO 496", "BZOJ 3826")
        for a, b in [(577, 573), (599, 602), (493, 496), (95, 97)]:
            self.assertEqual(index.compare(self.db, f"USACO {a}", f"USACO {b}")["relation"], "different")
        self.assertEqual(index.compare(self.db, "USACO 98", "USACO 400")["relation"], "variant")
        self.assertEqual(len(index.contest(self.db, "USACO 2017-open Gold")), 2)

    def test_target_identity_and_full_credits(self):
        self.same("ZJOI 2022 D1 T1", "UOJ 740", "LG P8329", "LOJ 3706",
                  "OPI-00064090", "OPI-00092875", "OPI-00078710")
        for source in ("OPI-00064090", "OPI-00092875"):
            result = registry.history(self.db, source)
            self.assertEqual(result["status"], "merged")
            self.assertEqual(result["targets"], [{"pid": "OPI-00078710", "id": "luogu:P8329"}])
        self.same("HNOI 2016 D2 T1", "LG P3246", "BZOJ 4540", "LOJ 2051")
        self.assertEqual(len(index.contest(self.db, "HNOI 2016")), 6)
        self.assertEqual(len(index.contest(self.db, "ZJOI 2022")), 6)
        self.assertEqual(index.compare(self.db, "LG P6604", "LOJ 6057")["relation"], "different")
        self.assertEqual(index.compare(self.db, "LOJ 6376", "LOJ 6057")["relation"], "variant")
        self.same("APIO 2008 T1", "TIOJ 1739")
        self.assertEqual(index.compare(self.db, "TIOJ 1739", "APIO 2014 T3")["relation"], "different")
        self.assertEqual([len(index.contest(self.db, f"APIO {y}")) for y in range(2007, 2027)], [3] * 20)
        record = index.entry(self.db, self.one("LG P1074"))
        self.assertEqual({r["source_id"] for r in record["selected_by"]}, {"noip", "tedukuri", "srqc", "ybt"})
        self.assertEqual(len(index.entry(self.db, self.one("CH 0302"))["selected_by"]), 2)
        self.same("tedukuri:6/484/5", "ch:5A04")
        records = index.entry(self.db, self.one("ICPC WF 2022 W"))
        self.assertEqual({r["position"] for r in records["selected_by"] if r["source_id"] == "icpc-wf"}, {"A", "W"})

    def test_changed_contracts_and_legacy_splits(self):
        for lhs, rhs in [("LOJ 10107", "LOJ 10105"), ("LOJ 10033", "LOJ 103"),
                         ("LOJ 10113", "LOJ 130"), ("LOJ 10125", "LOJ 130"),
                         ("LG P3052", "USACO 129"), ("LG P2730", "IOI 1996 D2T3"),
                         ("LG P3225", "WF 2011 H"), ("POJ 3764", "LOJ 10056"),
                         ("BZOJ 1994", "PKU 2238"), ("BZOJ 2188", "PKU2989")]:
            self.assertEqual(index.compare(self.db, lhs, rhs)["relation"], "variant", (lhs, rhs))
        self.same("LOJ 10027", "LG P2730")
        self.same("PKU 3460", "POJ 3460", "BZOJ 1332", "http://acm.pku.edu.cn/JudgeOnline/problem?id=3460")
        self.assertEqual(len({self.one(q) for q in ["PKU:3764", "AcWing 144", "LOJ 10056"]}), 3)
        previous = registry.history(self.db, "OPI-00056548")
        self.assertEqual(previous["status"], "split")
        self.assertEqual({r["id"] for r in previous["targets"]}, {self.one("IOI 2002 D2 T1"), self.one("LG P2365")})
        split = index.dedup(self.db, ["OPI-00056548", "POJ 1180", "LG P2365", "LOJ 10185", "LOJ 10184"])
        self.assertEqual(len(split["items"]), 2)
        self.assertEqual(split["review"][0]["status"], "ambiguous")

    def test_official_positions_and_mirror_order(self):
        self.same("eJOI 2018 D1 T3", "eJOI 2018 C", "LOJ eJOI 2018 C", "LOJ 2815",
                  "官网目录 eJOI 2018 D1 #2", "https://ejoi.eu/Problems/DownloadTaskFile/1063")
        self.same("eJOI 2018 D1 T2", "eJOI 2018 B", "LOJ 2814", "官网目录 eJOI 2018 D1 #3")
        self.assertNotEqual(self.one("eJOI 2018 B"), self.one("eJOI 2018 C"))
        self.same("eJOI 2019 D2 T2", "LOJ eJOI 2019 F", "LOJ 3200", "LG P6233")
        self.same("eJOI 2019 D2 T3", "LOJ eJOI 2019 E", "LOJ 3199", "LG P6235")
        self.assertEqual(index.exact(self.db, "eJOI 2019 F"), [])
        self.same("eJOI 2020 D2 T2", "ejoi:2020/D2/2", "https://ejoi.eu/Problems/DownloadTaskFile/1054")
        self.same("NOISG 2021 Final T2", "LG P11300", "noisg:2021/final/2")
        self.same("NOISG 2026 Final T5", "LG P15851", "noisg:2026/final/5")
        for year in range(2017, 2027):
            self.assertEqual(len(index.contest(self.db, f"eJOI {year}")), 6)
            if year >= 2018:
                self.assertEqual(len(index.contest(self.db, f"NOISG {year} Final")), 5)
        self.assertEqual(index.compare(self.db, "LOJ 2817", "LOJ 6726")["relation"], "variant")

    def test_same_title_across_years_and_divisions(self):
        for x, y, relation in [(644, 646, "variant"), (1591, 1546, "different"),
                               (126, 650, "variant"), (1037, 1356, "different")]:
            self.assertEqual(index.compare(self.db, f"USACO {x}", f"USACO {y}")["relation"], relation)
        self.same("NOI 1999 D1 T3", "POJ 1190", "LOJ 10019")
        self.assertEqual(index.compare(self.db, "LG P1731", "POJ 1190")["relation"], "variant")
        self.same("AHOI 2017 D2 T2", "HNOI 2017 D2 T2", "LG P3725", "LOJ 2022")
        self.assertEqual(len(index.entry(self.db, self.one("LOJ 2022"))["selected_by"]), 2)
        groups = list(duplicates.usaco_names(self.db))
        self.assertIn("milkbuckets", {g["title_key"] for g in groups})
        result = targets.reconcile(self.db, ["usaco"], records=[("mine", "USACO 646", "exact")])
        items = {r["id"]: r for r in result["items"]}
        self.assertEqual(items[self.one("USACO 646")]["status"], "covered")
        self.assertEqual(items[self.one("USACO 644")]["flags"], ["other_version_only"])

    def test_scoped_sources(self):
        data = targets.reconcile(self.db)
        self.assertEqual(len({r["pid"] for r in data["items"]}), self.stats["targets"])
        self.assertEqual(data["summary"]["positions"], self.stats["selected_positions"])
        self.assertEqual(self.stats["targets"], self.db.execute("SELECT count(DISTINCT pid) FROM target_reason").fetchone()[0])
        self.assertTrue(all(t["sources"] and "local" not in t for t in data["items"]))
        self.assertFalse(self.db.execute("""SELECT 1 FROM source_position p JOIN selected_source s USING(source_id)
                           WHERE s.kind='contest' AND p.position='-'""").fetchone())
        self.assertFalse(self.db.execute("""SELECT 1 FROM source_position p
                           JOIN catalog a ON a.handle=p.handle JOIN catalog b ON b.handle=p.listed_handle
                           WHERE a.pid!=b.pid""").fetchone())
        self.assertEqual(self.db.execute("""SELECT count(*),count(DISTINCT position)
                        FROM source_position WHERE source_id='tedukuri'""").fetchone()[:], (356, 330))
        self.assertEqual(self.db.execute("""SELECT count(*) FROM target_reason
                        WHERE source_id='at-practice' AND section GLOB 'adt_*'""").fetchone()[0], 0)
        merged = targets.reconcile(self.db, ["at-practice", "yosupo"])
        self.assertEqual(merged["summary"]["multi_source"], 7)
        for letter, slug in zip("abcfgik", ("unionfind", "point_add_range_sum", "sum_of_floor_of_linear",
                                             "convolution_mod", "scc", "number_of_substrings", "range_affine_range_sum")):
            self.same("practice2_" + letter, "yosupo:" + slug)
        self.assertFalse([p for r in duplicates.inspect(self.db) for p in r["pairs"] if p["status"] == "unreviewed"])

    def test_licensed_reference_layers(self):
        combined = list(index.read_rows(index.BASE, "refs"))
        core = list(index.read_rows(index.BASE, "refs", core=True))
        omitted = [x for x in combined if x[0] in ("OI Wiki", "CP-Algorithms")]
        self.assertTrue(self.stats["cp_algorithms"] > 0 and self.stats["oi_wiki"] > 0)
        self.assertEqual(len(omitted), self.stats["cp_algorithms"] + self.stats["oi_wiki"])
        self.assertEqual(core, [x for x in combined if x[0] not in ("OI Wiki", "CP-Algorithms")])
        self.assertEqual(self.db.execute("SELECT count(DISTINCT id) FROM bibliography WHERE work='网络流 24 题'")
                         .fetchone()[0], 24)

    def test_public_links_and_ids_agree(self):
        known = {h.casefold(): i for h, i in self.db.execute("SELECT handle, id FROM site")}
        for h, i, u in self.db.execute("SELECT handle, id, url FROM site"):
            key = index.url_handle(u)
            if key:
                self.assertEqual(known.get(key.casefold()), i, (h, key, u))

    def test_no_dangling_positions_or_variants(self):
        self.assertIsNone(self.db.execute("""
            SELECT event,id FROM appearances GROUP BY event,id HAVING count(*)>1 LIMIT 1""").fetchone())
        self.assertIsNone(self.db.execute("""
            SELECT v.handle FROM variant v JOIN site s ON s.handle=v.handle JOIN site t ON t.handle=v.original
            WHERE s.id=t.id LIMIT 1""").fetchone())
        self.assertIsNone(self.db.execute("PRAGMA foreign_key_check").fetchone())
        self.assertEqual(self.db.execute("PRAGMA integrity_check").fetchone()[0], "ok")


class Coverage(unittest.TestCase):
    def test_literal_urls_from_archive_and_directory(self):
        payload = (b'// competitive-verifier: PROBLEM https://example.org/1\n'
                   b'#define PROBLEM \\\n    "https://example.org/2"\n'
                   b'#define PROBLEM "https://example.org/3" // DUMMY\n'
                   b'// #define PROBLEM "https://example.org/4"\n')
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            (folder / "x.test.cpp").write_bytes(payload)
            archive = folder / "x.tar.gz"
            with tarfile.open(archive, "w:gz") as tar:
                member = tarfile.TarInfo("x.test.cpp")
                member.size = len(payload)
                tar.addfile(member, io.BytesIO(payload))
            for path in (folder, archive):
                self.assertEqual(coverage.urls(path), {"https://example.org/1", "https://example.org/2"})
