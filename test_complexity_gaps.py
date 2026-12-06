import math
import unittest

from complexity_gap_questions import COLLECTION
from questions import QUESTIONS


class ComplexityGapTests(unittest.TestCase):
    def setUp(self):
        self.items = {item['id'].removeprefix('complexity-gap-'): item
                      for item in QUESTIONS if item.get('collection') == COLLECTION}

    def answer(self, identifier):
        item = self.items[identifier]
        return item['options'][item['answer']]

    def test_batch_and_life_explanations(self):
        self.assertEqual(len(self.items), 14)
        self.assertEqual(sum(item['chapter'] == 8 and not item.get('collection')
                             for item in QUESTIONS), 24)
        self.assertEqual(len({item['skill'] for item in self.items.values()}), 14)
        for item in self.items.values():
            with self.subTest(id=item['id']):
                self.assertEqual(item['chapter'], 8)
                self.assertTrue(all(1 <= page <= 23 for page in item['pages']))
                self.assertEqual(len(set(item['options'])), 4)
                self.assertEqual(len(item['reasons']), 4)
                self.assertTrue(all(len(reason) > 15 for reason in item['reasons']))
                self.assertTrue(item['lifeScene'].startswith('想象'))
                self.assertGreater(len(item['hint']), 20)
                self.assertTrue(item['steps'][-1].startswith('一句话：'))

    def test_frequency_and_io_units(self):
        self.assertEqual((12e9 / (2e9 * 2), 12e9 / (3e9 * 1)), (3, 4))
        self.assertIn('甲约3秒', self.answer('clock-throughput'))
        self.assertEqual((1000 + 1e6 / 1e6, 100 + 1e7 / 1e6), (1001, 110))
        self.assertIn('1001ms', self.answer('io-tradeoff'))
        self.assertEqual(math.ceil(1000 / 100), 10)
        self.assertTrue(self.answer('block-units').startswith('10次'))

    def test_bounds_and_crossover(self):
        self.assertLess(10 ** 2, 1000 * 10)
        self.assertEqual(1000 ** 2, 1000 * 1000)
        self.assertGreater(1001 ** 2, 1000 * 1001)
        self.assertTrue(self.answer('asymptotic-crossover').startswith('n=10时B更少'))
        for size in range(1, 101):
            self.assertLessEqual(3 * size + 2, 5 * size)
            self.assertLessEqual(5 * size, 5 * size ** 2)
        self.assertTrue(self.answer('upper-bound').startswith('两者都成立'))

    def test_original_max_loop_comparisons_and_updates(self):
        maximum = -(2 ** 31)
        comparisons, updates = 0, 0
        for value in (9, 7, 5, 3):
            comparisons += 1
            if value > maximum:
                maximum = value
                updates += 1
        self.assertEqual((maximum, comparisons, updates), (9, 4, 1))
        self.assertTrue(self.answer('max-count').startswith('比较4次、更新1次'))

    def test_sort_includes_self_comparison(self):
        for size in range(1, 51):
            count = sum(1 for outer in range(size) for inner in range(outer, size))
            self.assertEqual(count, size * (size + 1) // 2)
        self.assertTrue(self.answer('sort-comparisons').startswith('10次'))

    def test_descending_trial_division_and_invalid_one(self):
        def trace(number):
            checked = []
            for divisor in range(math.isqrt(number), 1, -1):
                checked.append(divisor)
                if number % divisor == 0:
                    return False, checked
            return True, checked

        self.assertEqual(trace(26), (False, [5, 4, 3, 2]))
        self.assertEqual(trace(29), (True, [5, 4, 3, 2]))
        self.assertEqual(trace(1), (True, []))
        self.assertTrue(self.answer('prime-descending').startswith('26测试5,4,3,2共4次'))
        self.assertTrue(self.answer('prime-domain').startswith('返回true，但1不是素数'))

    def test_chain_search_and_resize_total(self):
        buckets = [[] for unused in range(7)]
        for value in (10, 17, 24, 11):
            buckets[value % 7].append(value)
        self.assertEqual(buckets[31 % 7], [10, 17, 24])
        self.assertNotIn(31, buckets[31 % 7])
        self.assertTrue(self.answer('hash-chain').startswith('检查10,17,24共3次'))
        for operations in range(1, 101):
            capacity, copied = 1, 0
            for size in range(operations):
                if size == capacity:
                    copied += size
                    capacity *= 2
            self.assertLessEqual(copied, 2 * operations)
        self.assertTrue(self.answer('amortized-resize').startswith('甲序列总工作≤3m'))


if __name__ == '__main__':
    unittest.main()
