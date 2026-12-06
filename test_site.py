import hashlib
import json
import sqlite3
import threading
import unittest
import urllib.error
import urllib.request
from collections import Counter

import algebra
import server
import expansion_traces
from questions import QUESTIONS
from sql_tasks import TASKS


class ContentTests(unittest.TestCase):
    def test_bundled_source_routes(self):
        if not (server.ROOT/"sources"/"manifest.json").exists():
            self.skipTest("Bundled sources are not installed")
        instance = server.ThreadingHTTPServer(("127.0.0.1",0),server.Handler)
        worker = threading.Thread(target=instance.serve_forever,daemon=True)
        worker.start()
        try:
            address = f"http://127.0.0.1:{instance.server_port}"
            for chapter in range(1,13):
                entry,original,visual = server.deck_paths(chapter)
                with server.zipfile.ZipFile(visual) as archive:
                    self.assertEqual(len(archive.namelist()),entry["pages"])
                    self.assertIsNone(archive.testzip())
                for page in (1,entry["pages"]):
                    with urllib.request.urlopen(f"{address}/source/{chapter}/{page}/image") as response:
                        self.assertEqual(response.headers.get_content_type(),"image/webp")
                        self.assertEqual(response.read(4),b"RIFF")
                with urllib.request.urlopen(f"{address}/source/{chapter}/1/pdf") as response:
                    self.assertEqual(hashlib.sha256(response.read()).hexdigest(),entry["sha256"])
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(f"{address}/source/1/999/image")
            self.assertEqual(caught.exception.code,404)
        finally:
            instance.shutdown()
            instance.server_close()
            worker.join()

    def test_expanded_chapter_totals(self):
        bank = QUESTIONS+TASKS+algebra.TASKS
        self.assertEqual(Counter(item["chapter"] for item in bank),
                         {1:50,2:28,3:105,4:118,5:28,6:36,7:40,8:38,9:63,10:28,11:24,12:24})
        self.assertEqual(sum(item["id"].startswith("extra-") for item in bank),257)
        self.assertEqual(sum("stimulus" in item for item in bank),90)
        self.assertEqual(len({item["stimulus"]["program"] for item in bank if "stimulus" in item}),90)

    def test_all_trace_answers_and_visible_inputs(self):
        by_id = {item["id"]:item for item in QUESTIONS}
        self.assertEqual(len(expansion_traces.CASES),90)
        for case in expansion_traces.CASES:
            with self.subTest(id=case["id"]):
                question = by_id[case["id"]]
                stimulus = question["stimulus"]
                visible = {table["name"]:(table["columns"],table["rows"]) for table in stimulus["tables"]}
                self.assertEqual(visible,case["tables"])
                self.assertNotIn("expected",stimulus)
                if case["kind"]=="sql":
                    actual = expansion_traces.run_sql(stimulus["program"],visible)
                else:
                    actual = list(algebra.evaluate(stimulus["program"],visible).rows)
                    self.assertEqual(len(actual),len(set(actual)))
                self.assertEqual(server.normalized(actual),server.normalized(case["expected"]))
                self.assertEqual(question["options"][question["answer"]],expansion_traces.display(case["expected"]))
                self.assertTrue(all("多算" in reason or "漏掉" in reason or "吻合" in reason for reason in question["reasons"]))

    def test_bank_counts_and_distinct_prompts(self):
        bank = QUESTIONS+TASKS+algebra.TASKS
        self.assertEqual(len(bank),582)
        self.assertEqual(Counter(item["type"] for item in bank),{"choice":546,"sql":26,"ra":10})
        self.assertEqual(len({item["id"] for item in bank}),len(bank))
        self.assertEqual(len({item["prompt"] for item in bank}),len(bank))
        self.assertEqual({item["chapter"] for item in bank},set(range(1,13)))
        self.assertTrue(all(item["level"] in ("中级","困难") for item in bank))
        for item in QUESTIONS:
            self.assertEqual(len(item["options"]),len(item["reasons"]))
            self.assertEqual(len(set(item["options"])),4)
            self.assertTrue(all(len(reason)>10 for reason in item["reasons"]))

    def test_source_identity_and_images(self):
        public = json.loads((server.ROOT/"data.js").read_text().removeprefix("window.COURSE_DATA=").strip().removesuffix(";"))
        self.assertEqual(sum(len(module["pages"]) for module in public["modules"]),699)
        self.assertTrue(all(page["chinese"] for module in public["modules"] for page in module["pages"]))
        for module in public["modules"]:
            entry,original,visual = server.deck_paths(module["id"])
            self.assertEqual(hashlib.sha256(original.read_bytes()).hexdigest(),module["sha256"])
            for item in public["questions"]:
                if item["chapter"]==module["id"]:
                    for page in item["pages"]:
                        self.assertTrue(1<=page<=len(module["pages"]))
                        if visual.suffix==".zip":
                            with server.zipfile.ZipFile(visual) as archive:
                                self.assertIn(f"page-{page}.webp",archive.namelist())
                        else:
                            self.assertTrue((visual/f"page-{page}.png").is_file())

    def test_all_reference_programs_on_all_cases(self):
        for item in server.ALL_TASKS.values():
            with self.subTest(id=item["id"]):
                result = server.grade(item,item["solution"])
                self.assertTrue(result["correct"],result)
                self.assertEqual(result["passed"],17)

    def test_hand_computed_public_answers(self):
        expected = {
            "write-red":[(1,),(2,),(4,)],"write-red-green":[(2,),(4,)],
            "write-red-not-green":[(1,)],"write-never":[(5,),(6,)],
            "write-all-boats":[(4,)],"write-all-red":[(1,),(4,)],
            "write-only-red":[(1,)],"write-count-all":[(1,2),(2,2),(3,1),(4,4),(5,0),(6,0)],
            "write-max-rating":[(4,10),(5,10)],
            "write-only-green":[(2,2),(4,1)],
            "write-supplier-max":[(1,11,20),(1,12,20),(2,12,12),(3,10,30),(3,13,30)],
            "write-unprovided":[(14,)],"write-all-parts":[],
            "write-branch-count":[(1,3,50),(2,2,20),(3,2,60),(4,1,0),(5,0,0)],
            "ra-write-maximum":[(4,),(5,)],"ra-write-redblue":[(4,)],
            "ra-write-two-unreserved":[(1,),(2,),(3,),(5,),(6,)],
        }
        for identifier,rows in expected.items():
            item = server.ALL_TASKS[identifier]
            actual = server.ra_query(item["solution"],server.FIXTURES[0][1]) if item["type"]=="ra" else server.query(item["solution"],server.FIXTURES[0][1])
            self.assertEqual(server.normalized(actual["rows"]),server.normalized(rows),identifier)

    def test_distractor_queries_rejected(self):
        wrong = {
            "write-red":"SELECT R.sid FROM Reserves R JOIN Boats B ON B.bid=R.bid WHERE B.color='red'",
            "write-red-green":"SELECT DISTINCT R.sid FROM Reserves R JOIN Boats B ON B.bid=R.bid WHERE B.color='red' AND B.color='green'",
            "write-only-red":"SELECT S.sid FROM Sailors S WHERE NOT EXISTS(SELECT 1 FROM Reserves R JOIN Boats B ON B.bid=R.bid WHERE R.sid=S.sid AND B.color<>'red')",
            "write-all-red":"SELECT sid FROM Reserves R JOIN Boats B ON B.bid=R.bid WHERE B.color='red' GROUP BY sid HAVING COUNT(*)=(SELECT COUNT(*) FROM Boats WHERE color='red')",
            "write-count-all":"SELECT S.sid,COUNT(*) FROM Sailors S LEFT JOIN Reserves R ON R.sid=S.sid GROUP BY S.sid",
            "write-supplier-max":"SELECT sid,pid,cost FROM Catalog ORDER BY cost DESC LIMIT 1",
            "write-cost-above-part":"SELECT sid,pid FROM Catalog WHERE cost>(SELECT AVG(cost) FROM Catalog)",
            "write-only-green":"SELECT C.sid,COUNT(*) FROM Catalog C JOIN Parts P ON P.pid=C.pid WHERE P.color='green' GROUP BY C.sid",
            "write-never":"SELECT 5 AS sid UNION SELECT 6",
            "ra-write-maximum":"pi[A.sid](sigma[A.rating<B.rating](times(rho[A](Sailors),rho[B](Sailors))))",
        }
        for identifier,expression in wrong.items():
            self.assertFalse(server.grade(server.ALL_TASKS[identifier],expression)["correct"],identifier)

    def test_empty_universal_domains(self):
        case = server.FIXTURES[1][1]
        self.assertEqual(len(server.query(server.ALL_TASKS["write-all-boats"]["solution"],case)["rows"]),6)
        self.assertEqual(server.ra_query("divide(pi[sid,bid](Reserves),pi[bid](Boats))",case)["rows"],[])

    def test_sql_three_valued_logic_and_counts(self):
        result=server.query("SELECT 3 NOT IN (1,NULL),NULL=NULL,NULL IS NULL",server.FIXTURES[0][1])
        self.assertEqual(result["rows"],[(None,None,1)])
        result=server.query("SELECT COUNT(*),COUNT(pid),COUNT(cost),SUM(cost) FROM Catalog WHERE sid=4",server.FIXTURES[0][1])
        self.assertEqual(result["rows"],[(1,1,0,None)])

    def test_multiset_comparison_and_empty_columns(self):
        task=server.ALL_TASKS["write-red"]
        self.assertFalse(server.grade(task,"SELECT 1 AS sid,2 AS other WHERE 0")["correct"])
        self.assertFalse(server.grade(task,"SELECT 1 AS sid WHERE 0")["correct"])
        self.assertTrue(server.grade(task,task["solution"].replace("SELECT DISTINCT R.sid","SELECT DISTINCT R.sid AS arbitrary_alias"))["correct"])

    def test_sql_sandbox(self):
        for sql in ["DROP TABLE Sailors","DELETE FROM Sailors","INSERT INTO Boats VALUES(1,'x','red')","ATTACH DATABASE '/tmp/nope' AS x","PRAGMA database_list","SELECT load_extension('x')","SELECT 1; SELECT 2"]:
            with self.subTest(sql=sql),self.assertRaises((sqlite3.Error,ValueError)):
                server.query(sql,server.FIXTURES[0][1])
        with self.assertRaises(sqlite3.OperationalError):
            server.query("WITH RECURSIVE t(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM t) SELECT SUM(x) FROM t",server.FIXTURES[0][1])
        self.assertEqual(server.query("SELECT COUNT(*) FROM Sailors",server.FIXTURES[0][1])["rows"],[(6,)])

    def test_ra_rules(self):
        data={"A":(("x","y"),[(1,"a"),(1,"b"),(2,"a")]),"B":(("y",),[("a",),("b",)])}
        self.assertEqual(algebra.evaluate("pi[x](A)",data).rows,{(1,),(2,)})
        self.assertEqual(algebra.evaluate("divide(A,B)",data).rows,{(1,)})
        self.assertEqual(algebra.evaluate("sigma[x=1 AND y='b'](A)",data).rows,{(1,"b")})
        self.assertEqual(algebra.evaluate("sigma[NOT (x=1)](A)",data).rows,{(2,"a")})
        self.assertEqual(algebra.evaluate("rho[T](A)",data).columns,("T.x","T.y"))
        with self.assertRaises(algebra.AlgebraError):algebra.evaluate("times(A,A)",data)
        with self.assertRaises(algebra.AlgebraError):algebra.evaluate("minus(A,B)",data)
        with self.assertRaises(algebra.AlgebraError):algebra.evaluate("pi[z](A)",data)
        with self.assertRaises(algebra.AlgebraError):algebra.evaluate("sigma[__import__('os')](A)",data)
        with self.assertRaises(algebra.AlgebraError):algebra.evaluate("A; secret",data)


if __name__=="__main__":
    unittest.main()
