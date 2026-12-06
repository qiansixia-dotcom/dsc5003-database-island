import json
import unittest
from pathlib import Path

from questions import QUESTIONS
from storage_gap_questions import COLLECTION


class StorageGapTests(unittest.TestCase):
    def setUp(self):
        self.items = {item['id'].removeprefix('storage-gap-'): item
                      for item in QUESTIONS if item.get('collection') == COLLECTION}

    def answer(self, identifier):
        item = self.items[identifier]
        return item['options'][item['answer']]

    def test_batch_and_explanations(self):
        self.assertEqual(len(self.items), 30)
        self.assertEqual(sum(item['chapter'] == 9 for item in QUESTIONS), 63)
        self.assertEqual(len({item['skill'] for item in self.items.values()}), 30)
        self.assertEqual({item['answer'] for item in self.items.values()}, {0, 1, 2, 3})
        for item in self.items.values():
            with self.subTest(id=item['id']):
                self.assertEqual(item['chapter'], 9)
                self.assertEqual(item['level'], '困难')
                self.assertEqual(len(set(item['options'])), 4)
                self.assertTrue(all(len(reason) > 15 for reason in item['reasons']))
                self.assertGreater(len(item['hint']), 20)
                self.assertGreaterEqual(len(item['steps']), 2)
                self.assertTrue(all(1 <= page <= 54 for page in item['pages']))

    def test_routing_and_split_invariants(self):
        keys = [20, 40]
        self.assertEqual([sum(value >= key for key in keys) for value in (19, 20, 40)], [0, 1, 2])
        self.assertTrue(self.answer('pointer-routing').startswith('P0、P1、P2'))
        leaf = sorted([2, 3, 5, 7] + [8])
        left, right = leaf[:2], leaf[2:]
        self.assertEqual(right[0], 5)
        self.assertEqual(left + right, leaf)
        self.assertTrue(all(2 <= len(node) <= 4 for node in (left, right)))
        self.assertIn('共5个', self.answer('leaf-copy'))
        internal = [5, 13, 17, 24, 30]
        self.assertEqual((internal[:2], internal[2], internal[3:]), ([5, 13], 17, [24, 30]))
        self.assertEqual((len(internal[:2]) + 1) + (len(internal[3:]) + 1), 6)
        self.assertIn('前3个孩子', self.answer('internal-push'))

    def test_root_shrink_preserves_data_and_depth(self):
        original = next(item for item in QUESTIONS if item['id'] == 'extra-t9-14')
        remaining = sorted([5, 10] + [value for value in [15, 20] if value != 20])
        self.assertEqual(remaining, [5, 10, 15])
        self.assertTrue(2 <= len(remaining) <= 4)
        self.assertIn('3条记录仍在', original['options'][original['answer']])
        old_paths = [('R', 'C', leaf) for leaf in ('L1', 'L2', 'L3', 'L4')]
        new_paths = [path[1:] for path in old_paths]
        self.assertEqual({len(path) for path in old_paths}, {3})
        self.assertEqual({len(path) for path in new_paths}, {2})
        self.assertEqual([path[-1] for path in old_paths], [path[-1] for path in new_paths])
        self.assertIn('统一从3层降为2层', self.answer('root-proof'))

    def test_page_io_and_units(self):
        locations = {1: 1, 4: 1, 2: 1, 5: 2, 3: 2, 6: 2}
        self.assertEqual(len({locations[rid] for rid in (1, 2, 3)}), 2)
        self.assertIn('B不按color聚簇，读2页', self.answer('alt2-layout'))
        self.assertEqual(1 + 133 + 133 ** 2, 17823)
        self.assertTrue(self.answer('buffer-path').startswith('2次读'))
        self.assertEqual((133 ** 3, 133 ** 4), (2352637, 312900721))
        self.assertIn(str(133 ** 4), self.answer('capacity-audit').replace(',', ''))
        self.assertEqual(15e6 / 100, 150000)
        self.assertEqual(100000 * 100 / 1e6, 10)
        self.assertIn('少5毫秒', self.answer('time-units'))
        self.assertEqual((1000 * .015, 1500 * .015, 100000 * .015), (15, 22.5, 1500))
        self.assertIn('大于1500秒', self.answer('scan-io'))
        self.assertEqual(sum(range(1, 1001)) / 1000, 500.5)
        self.assertIn('成功500.5页', self.answer('heap-equality'))
        self.assertEqual((1000 - 201 + 1) * 2, 1600)
        self.assertIn('有序1600次', self.answer('insert-moving'))
        self.assertEqual((3 + 3, 3 + 300), (6, 303))
        self.assertIn('B共303页', self.answer('range-locality'))

    def test_workload_and_composite_ranges(self):
        self.assertEqual(100 * 90 - 1000 * 2, 7000)
        self.assertLess(100 * 90 - 10000 * 2, 0)
        self.assertIn('净省7000页', self.answer('workload-total'))
        values = [(20, 5), (20, 15), (20, 30), (21, 12), (21, 40)]
        matches = [value for value in sorted(values) if value[0] == 20 and value[1] > 10]
        salary_candidates = [value for value in sorted(values, key=lambda value: (value[1], value[0]))
                             if value[1] > 10]
        self.assertEqual(matches, [(20, 15), (20, 30)])
        self.assertEqual(len(salary_candidates), 4)
        self.assertIn((21, 12), salary_candidates)
        self.assertIn('夹入age=21', self.answer('lexicographic'))

    def test_covering_answers_and_generated_data(self):
        self.assertTrue(self.answer('cover-count').startswith('A可用I或J；B需J'))
        self.assertTrue(self.answer('cover-average').startswith('两者都可仅索引求值'))
        self.assertIn('Dept侧仍要读取记录', self.answer('cover-join'))
        self.assertIn('不再由该索引覆盖', self.answer('cover-change'))
        root = Path(__file__).resolve().parent
        public = json.loads((root / 'data.js').read_text().removeprefix('window.COURSE_DATA=').rstrip(';\n'))
        generated = {item['id']: item for item in public['questions']}
        for item in self.items.values():
            self.assertEqual(generated[item['id']], item)
        self.assertEqual(public['report']['questions'], 582)
        self.assertEqual(public['report']['chapters'][8]['questions'], 63)


if __name__ == '__main__':
    unittest.main()
