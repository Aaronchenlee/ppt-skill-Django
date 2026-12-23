"""Review hints are local, optional and independent of approval."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from composition import inspect_layout


def text(key, s, x=100, y=300, width=320, group='region', z=26):
    return dict(kind='text', key=key, s=s, box=[x, y, x+width, y+z], id=group, z=z)


def report(*marks, encoding='section', **kwargs):
    unit = dict(encoding=encoding, groups=['region'], crop=[80, 220, 1820, 960])
    plan = dict(units=[unit], questions=[], **kwargs)
    return inspect_layout(marks, plan)['presentation']


class Speech(unittest.TestCase):
    def test_alternate_forms(self):
        for a, b in [('九成', '约90%'), ('一半', '５０％'), ('两成', '20.0%'),
                     ('续费率约为八成半', '续费率85%'), ('四成订单', '40%的订单')]:
            with self.subTest(a=a, b=b):
                pair = [text('a', a), text('b', b, y=350)]
                original = deepcopy(pair)
                self.assertEqual(report(*pair)['equivalent_shares'], [['a', 'b']])
                self.assertEqual(pair, original)
                self.assertNotIn('presentation', inspect_layout(pair))

    def test_different_measures_and_qualifications(self):
        for a, b in [('覆盖率九成', '命中率90%'), ('一半订单', '50%收入'),
                     ('九成', '90%以上'), ('超过九成', '90%'), ('九成', '≥90%'),
                     ('九成', '190%'), ('九成', '9.90%'), ('九成', '90%至95%'),
                     ('一半', '51%'), ('90%', '约90%'), ('九成', '九成')]:
            with self.subTest(a=a, b=b):
                self.assertFalse(report(text('a', a), text('b', b, y=350))['equivalent_shares'])

    def test_separate_metric_labels(self):
        numbers = [text('a', '六成', x=430), text('b', '60%', x=430, y=340)]
        left = text('reach', '覆盖率')
        right = text('hit', '命中率', y=340)
        self.assertFalse(report(left, right, *numbers)['equivalent_shares'])
        right['s'] = '覆盖率'
        self.assertEqual(report(left, right, *numbers)['equivalent_shares'], [['a', 'b']])

    def test_other_regions(self):
        for change in [dict(x=900), dict(y=700), dict(group='other'), dict(group='_heading')]:
            self.assertFalse(report(text('a', '九成'), text('b', '90%', **change))['equivalent_shares'])

    def test_paragraph(self):
        first = text('a', '如果排班空缺，')
        second = text('b', '需要先询问意愿，', y=340)
        third = text('c', '才能跨区安排。', y=379, width=220)
        lines = [third, first, second]
        self.assertEqual(report(*lines)['prose_runs'], [['a', 'b', 'c']])
        self.assertEqual(report(*lines, encoding='matrix')['prose_runs'], [['a', 'b', 'c']])
        self.assertFalse(report(*lines, subheads={'a': ['b']})['prose_runs'])
        cells = [text(str(i), '日期', x=600, y=y) for i, y in enumerate([300, 340, 380])]
        self.assertFalse(report(*lines, *cells, encoding='matrix')['prose_runs'])
        for change in [dict(x=800), dict(y=500), dict(z=39), dict(group='elsewhere')]:
            last = text('c', '才能跨区安排。', **({'y': 380} | change))
            self.assertFalse(report(first, second, last)['prose_runs'])

    def test_independent_labels(self):
        labels = [text(str(i), word, y=300+40*i) for i, word in enumerate(['待完成订单', '已发货订单', '已取消订单'])]
        self.assertFalse(report(*labels)['prose_runs'])


if __name__ == '__main__':
    unittest.main()
