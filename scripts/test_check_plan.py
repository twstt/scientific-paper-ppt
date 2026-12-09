
"""Plan-layout regression checks; uses an illustrative plan, not a rendered deck."""
import copy
import json
import unittest
from pathlib import Path
from check_plan import check


class LayoutTests(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads(
            (Path(__file__).resolve().parents[1] / 'references' / 'plan-example.json')
            .read_text(encoding='utf-8')
        )
        self.slide = self.plan['slides'][0]
        self.figures = self.slide['groups'][0]['figures']

    def test_valid(self):
        self.assertEqual(check(self.plan), [])

    def test_half_slide_rejected(self):
        self.figures[0]['box'] = [0, 0, .5, 1]
        self.assertTrue(any('半页' in x for x in check(self.plan)))

    def test_combined_can_exceed_half(self):
        self.figures[0]['box'] = [.05, .1, .4, .7]
        other = copy.deepcopy(self.figures[0])
        other.update(panel='Test panel B', box=[.5, .1, .4, .7], priority='support')
        self.figures.append(other)
        self.assertEqual(check(self.plan), [])

    def test_duplicate_panel(self):
        self.figures.append(copy.deepcopy(self.figures[0]))
        self.assertTrue(any('编号缺失或重复' in x for x in check(self.plan)))

    def test_outside_bounds(self):
        self.figures[0]['box'] = [.7,.2,.4,.4]
        self.assertTrue(any('越界' in x for x in check(self.plan)))

    def test_missing_read_order_and_contribution(self):
        self.slide['layout']['reading_order'] = ['unrelated group']
        self.figures[0].pop('contribution')
        issues = check(self.plan)
        self.assertTrue(any('reading_order' in issue for issue in issues))
        self.assertTrue(any('独立贡献' in issue for issue in issues))

    def test_legacy_opt_in(self):
        del self.slide['layout']
        self.assertTrue(check(self.plan))
        self.assertEqual(check(self.plan, legacy=True), [])


if __name__ == '__main__':
    unittest.main()
