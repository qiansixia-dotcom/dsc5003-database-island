import sqlite3
import unittest
from pathlib import Path

from application_gap_questions import COLLECTION
from questions import QUESTIONS


class ApplicationGapTests(unittest.TestCase):
    def setUp(self):
        self.items = {item["id"].removeprefix("app-gap-"): item
                      for item in QUESTIONS if item.get("collection") == COLLECTION}
        self.connection = sqlite3.connect(":memory:")
        self.addCleanup(self.connection.close)
        self.connection.executescript("""
            CREATE TABLE Student(sid INTEGER, name TEXT);
            INSERT INTO Student VALUES (1,'Ada'),(2,'Bo'),(3,'Cy');
            CREATE TABLE Sailors(sid INTEGER PRIMARY KEY, sname TEXT);
            INSERT INTO Sailors VALUES (1,'Ada'),(2,'Bo');
            CREATE TABLE Reserves(sid INTEGER NOT NULL, bid INTEGER);
        """)

    def answer(self, identifier):
        item = self.items[identifier]
        return item["options"][item["answer"]]

    def test_batch_is_bounded_and_preserves_old_chapter(self):
        self.assertEqual(len(self.items), 16)
        self.assertEqual(len({item["skill"] for item in self.items.values()}), 16)
        old = [item for item in QUESTIONS if item["chapter"] == 7 and not item.get("collection")]
        self.assertEqual(len(old), 24)
        original = next(Path("../converted/pdfs").glob("*7application*"))
        self.assertEqual(original.read_text().count("--- page "), 39)
        for item in self.items.values():
            with self.subTest(id=item["id"]):
                self.assertEqual(item["chapter"], 7)
                self.assertTrue(all(1 <= page <= 39 for page in item["pages"]))
                self.assertEqual(len(set(item["options"])), 4)
                self.assertEqual(len(item["reasons"]), 4)
                self.assertTrue(all(len(reason) > 15 for reason in item["reasons"]))
                self.assertGreaterEqual(len(item["steps"]), 3)

    def test_execute_handle_has_row_tuple_not_scalar(self):
        self.connection.execute("DELETE FROM Student WHERE sid=3")
        result = self.connection.execute("SELECT sid,name FROM Student ORDER BY sid")
        self.assertIsInstance(result, sqlite3.Cursor)
        self.assertEqual(result.fetchone(), (1, "Ada"))
        self.assertTrue(self.answer("execute-handle").startswith("foo是游标"))

    def test_fetch_position_and_exhaustion(self):
        cursor = self.connection.execute("SELECT sid FROM Student ORDER BY sid")
        self.assertEqual(cursor.fetchone(), (1,))
        self.assertEqual(cursor.fetchall(), [(2,), (3,)])
        self.assertIsNone(cursor.fetchone())
        self.assertEqual(self.answer("cursor-consumption"), "(1,)；[(2,),(3,)]；None")
        cursor.execute("SELECT NULL")
        self.assertEqual(cursor.fetchone(), (None,))
        self.assertIsNone(cursor.fetchone())

    def test_reexecution_replaces_pending_rows(self):
        cursor = self.connection.cursor()
        cursor.execute("SELECT sid FROM Student ORDER BY sid")
        first = cursor.fetchone()
        cursor.execute("SELECT COUNT(*) FROM Student")
        self.assertEqual((first, cursor.fetchall()), ((1,), [(3,)]))
        self.assertIn("rest=[(3,)]", self.answer("cursor-reexecute"))

    def test_binding_treats_quote_or_and_comment_as_literal(self):
        value = "RHAT' OR True --"
        self.connection.execute("CREATE TABLE stocks(symbol TEXT)")
        self.connection.executemany("INSERT INTO stocks VALUES (?)", [("RHAT",), ("IBM",), (value,)])
        result = self.connection.execute("SELECT symbol FROM stocks WHERE symbol = ?", (value,)).fetchall()
        self.assertEqual(result, [(value,)])
        self.assertIn("结果行数为1", self.answer("bind-literal"))

    def test_quote_boundaries_without_executing_payload(self):
        def outside_literal(text, token):
            inside = False
            position = 0
            while position < len(text):
                if text[position] == "'":
                    if inside and position + 1 < len(text) and text[position + 1] == "'":
                        position += 2
                        continue
                    inside = not inside
                elif not inside and text.startswith(token, position):
                    return True
                position += 1
            return False

        first = "SELECT * FROM stocks WHERE symbol = 'RHAT' OR True -- '"
        second = "SELECT * FROM stocks WHERE symbol = 'RHAT'' OR True -- '"
        for token in ("OR True", "--"):
            self.assertTrue(outside_literal(first, token))
            self.assertFalse(outside_literal(second, token))
        self.assertTrue(self.answer("quote-boundary").startswith("Q1把OR True当作条件结构"))

    def test_rating_threshold_and_counting_rows(self):
        results = {}
        for count in (0, 9, 10, 11):
            self.connection.execute("DELETE FROM Reserves")
            self.connection.executemany("INSERT INTO Reserves VALUES (?,?)",
                                        [(22, index % 2) for index in range(count)])
            actual = self.connection.execute("SELECT COUNT(*) FROM Reserves WHERE sid=?", (22,)).fetchone()[0]
            self.assertEqual(actual, count)
            results[count] = (int(actual > 10), int(actual >= 10))
        self.assertEqual(results, {0: (0, 0), 9: (0, 0), 10: (0, 1), 11: (1, 1)})
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM Reserves WHERE sid=99").fetchall(), [(0,)])
        self.assertEqual(self.connection.execute("SELECT COUNT(DISTINCT bid) FROM Reserves WHERE sid=22").fetchone(), (2,))
        self.assertTrue(self.answer("rating-boundary").startswith("10条"))
        self.assertTrue(self.answer("rating-count").startswith("1与0"))

    def test_original_procedure_query_and_outer_join_correction(self):
        self.connection.executemany("INSERT INTO Reserves VALUES (?,?)", [(1, 8), (1, 9)])
        original = self.connection.execute("""
            SELECT S.sid,S.sname,COUNT(*) FROM Sailors S,Reserves R
            WHERE S.sid=R.sid GROUP BY S.sid,S.sname ORDER BY S.sid
        """).fetchall()
        corrected = self.connection.execute("""
            SELECT S.sid,S.sname,COUNT(R.sid) FROM Sailors S LEFT JOIN Reserves R
            ON S.sid=R.sid GROUP BY S.sid,S.sname ORDER BY S.sid
        """).fetchall()
        incorrect = self.connection.execute("""
            SELECT S.sid,S.sname,COUNT(*) FROM Sailors S LEFT JOIN Reserves R
            ON S.sid=R.sid GROUP BY S.sid,S.sname ORDER BY S.sid
        """).fetchall()
        self.assertEqual(original, [(1, "Ada", 2)])
        self.assertEqual(corrected, [(1, "Ada", 2), (2, "Bo", 0)])
        self.assertEqual(incorrect[-1], (2, "Bo", 1))
        self.assertIn("COUNT(R.sid)", self.answer("aggregate-join"))

    def test_pseudocode_control_flow(self):
        index, total = 1, 0
        while index <= 3:
            total += index
            index += 1
        self.assertEqual((total, index), (6, 4))
        self.assertEqual(self.answer("psm-loop"), "6与4")

    def test_transfer_cardinality_does_not_change_total(self):
        self.connection.execute("CREATE TABLE Orders(amount INTEGER)")
        self.connection.executemany("INSERT INTO Orders VALUES (?)", [(1,)] * 100000)
        details = self.connection.execute("SELECT amount FROM Orders").fetchall()
        aggregate = self.connection.execute("SELECT SUM(amount) FROM Orders").fetchall()
        self.assertEqual((len(details), len(aggregate)), (100000, 1))
        self.assertEqual(sum(row[0] for row in details), aggregate[0][0])
        self.assertIn("不能据此保证", self.answer("server-aggregate"))


if __name__ == "__main__":
    unittest.main()
