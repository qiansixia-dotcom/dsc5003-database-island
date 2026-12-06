import itertools
import unittest

from er_gap_questions import COLLECTION
from questions import QUESTIONS


class ERGapTests(unittest.TestCase):
    def setUp(self):
        self.items = {item["id"].removeprefix("er-gap-"): item
                      for item in QUESTIONS if item.get("collection") == COLLECTION}

    def chosen(self, identifier):
        item = self.items[identifier]
        return item["options"][item["answer"]]

    def test_curated_batch_and_existing_bank(self):
        self.assertEqual(len(self.items), 22)
        self.assertEqual(len({item["skill"] for item in self.items.values()}), 22)
        self.assertEqual(sum(item["chapter"] == 1 and not item.get("collection")
                             for item in QUESTIONS), 28)
        for item in self.items.values():
            with self.subTest(id=item["id"]):
                self.assertEqual(item["chapter"], 1)
                self.assertTrue(item["pages"])
                self.assertEqual(len(set(item["options"])), 4)
                self.assertEqual(len(item["reasons"]), 4)
                self.assertGreaterEqual(len(item["steps"]), 3)
                self.assertTrue(all(len(reason) > 10 for reason in item["reasons"]))

    def test_product_answers_by_enumeration(self):
        numbers, letters = (1, 2, 3), ("x", "y")
        swapped = set(itertools.product(letters, numbers))
        squared = set(itertools.product(numbers, repeat=2))
        self.assertEqual((len(swapped), len(squared)), (6, 9))
        self.assertIn((1, 1), squared)
        self.assertIn("6个，以及A／A；9个", self.chosen("ordered-products"))
        mixed = set(itertools.product(letters, numbers, letters))
        cube = set(itertools.product(letters, repeat=3))
        self.assertEqual((len(mixed), len(cube)), (12, 8))
        self.assertIn(("x", 2, "y"), mixed)
        self.assertNotIn((2, "x", "y"), mixed)
        self.assertIn(("x", "x", "x"), cube)
        self.assertIn("前者12个", self.chosen("triple-products"))
        for size in range(4):
            for dimensions in range(1, 5):
                self.assertEqual(len(list(itertools.product(range(size), repeat=dimensions))),
                                 size ** dimensions)
        self.assertEqual(list(itertools.product(numbers, ())), [])
        self.assertIn("n^k", self.chosen("power-empty"))
        candidates = list(itertools.product(range(2), repeat=3))
        subsets = sum(1 for choices in itertools.product((False, True), repeat=len(candidates)))
        self.assertEqual((len(candidates), subsets), (8, 256))
        self.assertIn("最多8条，共256种", self.chosen("relationship-space"))

    def test_teaching_constraints_by_enumeration(self):
        professors, courses = ("P1", "P2"), ("C1", "C2", "C3")
        pairs = list(itertools.product(professors, courses))
        legal = []
        for mask in itertools.product((False, True), repeat=len(pairs)):
            relations = {pair for pair, include in zip(pairs, mask) if include}
            exact = all(sum(pair[0] == professor for pair in relations) == 1
                        for professor in professors)
            covered = {pair[1] for pair in relations} == set(courses)
            if exact and covered:
                legal.append(relations)
        self.assertEqual(legal, [])
        self.assertIn("不存在", self.chosen("teaches-surjective"))
        example = {("P1", "C1"), ("P1", "C2"), ("P2", "C1")}
        self.assertEqual({pair[0] for pair in example}, set(professors))
        self.assertNotIn("C3", {pair[1] for pair in example})
        self.assertIn("(P1,C2)", self.chosen("teaches-atleast"))

    def test_actual_spurious_tuple(self):
        original = {("Bob", "manager", "A"), ("Bob", "dev", "B"),
                    ("Ann", "manager", "B")}
        sr = {(student, role) for student, role, team in original}
        st = {(student, team) for student, role, team in original}
        rt = {(role, team) for student, role, team in original}
        joined = {(student, role, team) for student, role in sr
                  for other, team in st if student == other and (role, team) in rt}
        self.assertNotIn(("Bob", "manager", "B"), original)
        self.assertIn(("Bob", "manager", "B"), joined)
        self.assertEqual(joined - original, {("Bob", "manager", "B")})
        self.assertTrue(self.chosen("ternary-spurious").startswith("会："))

    def test_serial_results_and_recovery_targets(self):
        initial = 10
        first_read, second_read = initial, initial
        actual = first_read + 10
        actual = second_read * 2
        serial = {(initial + 10) * 2, initial * 2 + 10}
        self.assertEqual(serial, {30, 40})
        self.assertNotIn(actual, serial)
        self.assertIn("实际结果20", self.chosen("serial-effects"))
        self.assertEqual(self.chosen("log-recovery"), "x=10，y=9：撤销U、重做C")


if __name__ == "__main__":
    unittest.main()
