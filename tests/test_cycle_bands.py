"""Arc arrows are closed, individually editable shapes with separate text."""
from pathlib import Path
from xml.etree import ElementTree as ET
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from cycle_bands import cycle
from design_check import assess
from ink import Sheet
from native import preflight
from style_guard import violations


def svg(s):
    return ET.tostring(s.root, encoding='utf-8')


class CycleBands(unittest.TestCase):
    def test_genuine_repetition(self):
        s = Sheet()
        s.header('01', '服务运营', '依据复核结果修订下一轮排班')
        s.group('monthly')
        parts = cycle(s, 830, 550, 217, ['排班', '核算工时', '复核调整'],
                      center='月度排班', emphasis=1)
        arcs = [n for n in parts if n.get('data-cycle-part') == 'arc']
        self.assertEqual(3, len(arcs))
        self.assertTrue(all(n.tag == 'path' and n.get('d').endswith('Z') and
                            n.get('fill').startswith('url(#') and not n.get('stroke') for n in arcs))
        self.assertEqual([n.text for n in parts if n.tag == 'text'],
                         ['排班', '核算工时', '复核调整', '月度排班'])
        self.assertEqual([g[-1].get('stop-color') == s.p['highlight'] for g in s.defs],
                         [False, True, False])
        self.assertNotIn(b'data-flow-', svg(s))
        result = assess(svg(s))
        self.assertEqual(result['native_geometry']['path'], 3)
        self.assertFalse(result['style_issues'] + result['ink_issues'] + result['review'])

    def test_reverse_and_multiple_on_stage(self):
        s = Sheet('stage')
        s.header('02', '质量', '复测结果用于修订下一轮抽样范围')
        s.group('cycles')
        s.gradient('cycle1_0', '#123456', '#CCCCCC')
        steps = ['抽样', '检验', '复核', '追因', '修订方案']
        x = cycle(s, 475, 571, 174, steps, clockwise=False)
        y = cycle(s, 1360, 571, 189, steps, clockwise=True, start=0, emphasis=4)
        self.assertLess(float(x[6].get('x')), 475)
        self.assertAlmostEqual(float(x[5].get('x')), 475)
        self.assertGreater(float(y[5].get('x')), 1360)
        self.assertNotEqual(x[0].get('data-cycle-key'), y[0].get('data-cycle-key'))
        defs = {g.get('id'): g for g in s.defs}
        self.assertEqual(len(s.defs), len(defs))
        self.assertEqual(defs[x[0].get('fill')[5:-1]].get('x1'), '1')
        self.assertEqual(defs[y[0].get('fill')[5:-1]].get('y2'), '1')
        self.assertFalse(violations(svg(s)))
        self.assertEqual(10, preflight(svg(s))['geometry']['path'])

    def test_eight_steps_and_compact_label(self):
        s = Sheet('bnc').group('planning')
        parts = cycle(s, 980, 561, 240, ['立项', '分配', '试作', '核验', '复测', '总结', '提案', '审议'],
                      start=16.5)
        self.assertEqual(len(parts), 16)
        self.assertEqual(8, preflight(svg(s))['geometry']['path'])

    def test_bad_input_or_obstruction_does_not_change_sheet(self):
        s = Sheet().group('occupied')
        steps = ['观察', '决策', '复核']
        for entries, kwargs in [
            (steps[:2], {}), (steps * 3, {}), ('观察决策', {}), (['甲', '乙', ' '], {}),
            (steps, {'clockwise': 1}), (steps, {'emphasis': 3}), (steps, {'emphasis': -1}),
            (steps, {'start': float('nan')}), (steps, {'center': '跨行\n文字'}),
            (steps, {'center': '放不下的长标题' * 6}), (['过长的动作短语' * 10]*4, {}),
        ]:
            with self.assertRaises(ValueError):
                cycle(s, 970, 555, 166, entries, **kwargs)
        self.assertEqual(len(s.g) + len(s.defs), 0)
        s.text(970, 393, '正文位于箭头上', a='middle')
        before = svg(s)
        for x, y, r in [(970, 555, 166), (90, 600, 160), (630, 318, 150), (800, 600, 43)]:
            with self.assertRaises(ValueError):
                cycle(s, x, y, r, steps)
            self.assertEqual(svg(s), before)


if __name__ == '__main__':
    unittest.main()
