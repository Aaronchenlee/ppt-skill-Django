"""All cycle-family models keep their editable copy, paths and local bounds."""
import sys
import unittest
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from frame import estimate
from ink import Sheet
from model_cycles import KINDS, draw
from style_guard import violations


class ModelCycles(unittest.TestCase):
    def check_scene(self, model, size, profile='ict'):
        s = Sheet(profile)
        rect = (95, 245, *size)
        draw(s, model, rect, 'test')
        svg = ET.tostring(s.root)
        marks, errors = estimate(svg)
        self.assertFalse(errors)
        self.assertFalse(violations(svg))
        self.assertTrue(all(e.get('id').startswith('test') for e in list(s.root)[2:]))
        self.assertTrue(all(g.get('id').startswith('test') or g.get('id') == 'stageTone' for g in s.defs))
        read = ''
        for obj in marks:
            if obj['id'] == '_paper':
                continue
            l, t, r, b = obj['box']
            self.assertGreaterEqual(min(l-rect[0], t-rect[1], rect[0]+size[0]-r, rect[1]+size[1]-b),
                                    -.1, obj)
            if obj['kind'] == 'text':
                self.assertGreaterEqual(obj['z'], 22)
                read += obj['s']
        copy = ''.join(i.get(k, '') for i in [*model['items'], model.get('center', {})]
                       for k in ('title', 'subtitle', 'detail'))
        self.assertEqual(Counter(''.join(copy.split())), Counter(''.join(read.split())))
        return s

    def test_dual_governor(self):
        m = dict(type='dual_flywheel', items=[
            dict(title='计划环', detail='汇总本周有效采购订单\n及时修订物料计划\n保持齐套率'),
            dict(title='执行环', detail='检查到货物料的质量\n缺料时重新排产\n复核交货时间')],
            center=dict(title='共同调节', subtitle='Flywheel Governor',
                        detail='结合交付期限和库存的情况\n决定每轮采购的批量'))
        for size in [(1120, 370), (1145, 399), (830, 480), (1744, 600)]:
            with self.subTest(size=size):
                s = self.check_scene(m, size)
                self.assertEqual([e.get('x1') for e in s.defs], ['0', '1', '1', '0'])
                self.assertEqual([e[-1].get('stop-color') for e in s.defs], ['#C7000B', '#989898']*2)
                if size[0] >= 1120:
                    self.assertEqual(len(s.root.findall("g[@id='testRegulator']/path")), 2)
                    labels = [e.text for e in s.root.iter('text')]
                    self.assertIn('Flywheel Governor', labels)
                    for line in m['center']['detail'].splitlines():
                        self.assertIn(line, labels)

    def test_full_and_split(self):
        for kind, (lo, hi) in KINDS.items():
            for n in range(lo, hi+1):
                for size in [(1744, 600), (830, 480)]:
                    with self.subTest(kind=kind, count=n, size=size):
                        m = dict(type=kind, items=[dict(title=f'协同机制{i}', icon='review',
                                 detail='核对本次交付时限\n评估计划执行情况\n记录人工核验结果')
                                 for i in range(n)], center=dict(title='交付计划', icon='quality',
                                  subtitle='Delivery plan', detail='确认本周交付优先级\n重新安排发货顺序'))
                        s = self.check_scene(m, size)
                        paths = [e for e in s.root.iter('path') if e.get('fill', '').startswith('url(')]
                        self.assertTrue(all(e.get('d').endswith('Z') for e in paths))
                        self.assertEqual(len(paths), n*2 if 'flywheel' in kind else n)
                        if kind == 'gears':
                            self.assertTrue(all(e.get('d').count('M') == 2 for e in paths))
                        if kind == 'feedback':
                            self.assertEqual([e.get('data-cycle-part') for e in paths], ['outbound', 'return'])

    def test_minimal_and_dark(self):
        for kind, (lo, _) in KINDS.items():
            m = dict(type=kind, items=[{'title': '会商'}]*lo)
            self.check_scene(m, (810, 340), 'stage')

    def test_bad_fit_is_atomic(self):
        for kind, (lo, _) in KINDS.items():
            s = Sheet()
            m = dict(type=kind, items=[dict(title='过长的内容'*10)]*lo)
            before = ET.tostring(s.root)
            with self.assertRaises(ValueError):
                draw(s, m, (110, 260, 580, 220), 'test')
            self.assertEqual(ET.tostring(s.root), before)


if __name__ == '__main__':
    unittest.main()
