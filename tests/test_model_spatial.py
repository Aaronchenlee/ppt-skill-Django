"""Geometry, editable copy and composition checks for the positioning diagrams."""
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from ink import Sheet
from model_spatial import KINDS, draw
from ppt import check_svg
from spatial import surface
from visual_gate import require_diagram


def example(kind, count, rich=True):
    items = [dict(title='服务渠道'+str(i+1)) for i in range(count)]
    data = dict(type=kind, items=items)
    if rich:
        for it in items:
            it.update(detail='核对库存和交期', icon='review')
        data['center'] = dict(title='订单履约', subtitle='直营门店',
                              detail='确认交付日', icon='strategy')
    if kind == 'matrix':
        data['axes'] = ['技术可行性', '业务价值']
    return data


class Spatial(unittest.TestCase):
    def verify(self, sheet, m, rect, prefix):
        raw = ET.tostring(sheet.root, encoding='utf-8')
        require_diagram(raw, m['type'])
        marks = check_svg(raw, sheet.profile, False)[1]
        x, y, w, h = rect
        copy = {}
        for mark in marks:
            group = mark['id']
            if not group.startswith(prefix):
                continue
            l, t, r, b = mark['box']
            self.assertTrue(x-1 <= l <= r <= x+w+1 and y-1 <= t <= b <= y+h+1, mark)
            self.assertNotIn(mark['kind'], ('image', 'line', 'rect'))
            if mark['kind'] == 'text':
                self.assertGreaterEqual(mark['z'], 22)
                copy[group] = copy.get(group, '') + mark['s']
        for i, it in enumerate(m['items']):
            self.assertEqual(copy[prefix+'Item'+str(i)],
                             (it['title']+it.get('detail', '')).replace('\n', ''))
        if m.get('center'):
            centre = ''.join(m['center'].get(k, '') for k in ('title', 'subtitle', 'detail'))
            self.assertEqual(copy[prefix+'Center'], centre.replace('\n', ''))
        if m.get('axes'):
            self.assertEqual(copy[prefix+'Axes'], ''.join(m['axes']))
        fills = [el.get('fill') for g in sheet.root if g.get('id', '').startswith(prefix)
                 for el in g if el.get('fill', '').startswith('url(')]
        self.assertTrue(fills and all(fill.startswith('url(#'+prefix) for fill in fills))
        return marks

    def test_counts_profiles_and_sizes(self):
        for kind, (lo, hi) in KINDS.items():
            for n in range(lo, hi+1):
                for profile, size in [('ict', (830, 480)), ('stage', (1120, 450)),
                                      ('strategy', (1744, 600))]:
                    with self.subTest(kind=kind, n=n, size=size):
                        s, m, rect = Sheet(profile), example(kind, n), (88, 240, *size)
                        draw(s, m, rect, 'map')
                        self.verify(s, m, rect, 'map')

    def test_missing_optional_fields_and_local_ids(self):
        for kind, sizes in KINDS.items():
            with self.subTest(kind=kind):
                s = Sheet('bnc')
                for i, n in enumerate(sizes):
                    rect = (93+i*877, 250, 830, 480)
                    m = example(kind, n, False)
                    prefix = 'diagram'+str(i)
                    draw(s, m, rect, prefix)
                    self.verify(s, m, rect, prefix)
                names = [e.get('id') for e in s.root.iter() if e.get('id') and e.get('id') != '_paper']
                self.assertEqual(len(set(names)), len(names))
                self.assertTrue(all(k.startswith('diagram') for k in names))

    def test_exclusive_and_common_areas(self):
        for n in (2, 3):
            s, m, box = Sheet(), example('venn', n), (110, 240, 1120, 450)
            m['items'][0]['detail'] = '核对库存\n复核排期'
            draw(s, m, box, 'sets')
            marks = self.verify(s, m, box, 'sets')
            ellipses = [k['box'] for k in marks if k['kind'] == 'ellipse']
            self.assertEqual(len(ellipses), n)
            for mark in marks:
                if mark['kind'] != 'text':
                    continue
                l, t, r, b = mark['box']
                for i, (x1, y1, x2, y2) in enumerate(ellipses):
                    cx, cy = (x1+x2)*.5, (y1+y2)*.5
                    def d(x, y):
                        return ((x-cx)/(cx-x1))**2 + ((y-cy)/(cy-y1))**2
                    if mark['id'] in ('setsCenter', 'setsItem'+str(i)):
                        self.assertLess(max(d(x, y) for x in (l, r) for y in (t, b)), 1)
                    else:
                        self.assertGreater(d(min(max(cx, l), r), min(max(cy, t), b)), 1)

    def test_house_inside_a_wider_operating_foundation(self):
        s, m = Sheet(), example('house', 4)
        s.group('floor')
        surface(s, 'terrace', 88, 843, 1744, 124)
        rect = (88, 260, 851, 480)
        draw(s, m, rect, 'house')
        self.verify(s, m, rect, 'house')

    def test_matrix_row_major_relative_to_its_axes(self):
        s, m, rect = Sheet(), example('matrix', 4), (130, 260, 830, 480)
        draw(s, m, rect, 'map')
        marks = self.verify(s, m, rect, 'map')
        x_axis, y_axis = (mark['box'] for mark in marks if mark['id'] == 'mapAxes'
                          and mark['kind'] == 'polygon')
        cx, cy = (y_axis[0]+y_axis[2])/2, (x_axis[1]+x_axis[3])/2
        for mark in marks:
            if mark['id'].startswith('mapItem'):
                n = int(mark['id'][-1])
                l, t, r, b = mark['box']
                self.assertTrue(l > cx if n%2 else r < cx)
                self.assertTrue(t > cy if n >= 2 else b < cy)

    def test_odd_radial_uses_centered_apex_and_mirrored_pairs(self):
        for n, size in [(3,(1744,780)),(3,(851,300)),(5,(831,462))]:
            with self.subTest(n=n, size=size):
                m=example('radial',n,False)
                m['center']={'title':'交付验收'}
                s, box=Sheet(),(88,202,*size)
                draw(s,m,box,'peers')
                self.verify(s,m,box,'peers')
                groups={g.get('id'):g for g in s.root.findall('g')}
                axis=box[0]+box[2]/2
                self.assertEqual(len(groups['peersSpokes']),n)
                nodes=[groups[f'peersItem{j}'].find('text') for j in range(n)]
                self.assertAlmostEqual(float(nodes[0].get('x')),axis,delta=1)
                for j in range(1,n,2):
                    a,b=nodes[j:j+2]
                    self.assertEqual(a.get('y'),b.get('y'))
                    self.assertGreater(float(a.get('y')),float(nodes[0].get('y')))
                    self.assertAlmostEqual(float(a.get('x'))+float(b.get('x')),2*axis,delta=1)

    def test_reject_without_leaving_shapes_or_gradients(self):
        for kind, (lo, hi) in KINDS.items():
            with self.subTest(kind=kind):
                s, m = Sheet(), example(kind, lo)
                before = ET.tostring(s.root), s.ids.copy()
                m['items'][-1]['title'] = 'SKU'*240
                with self.assertRaises(ValueError):
                    draw(s, m, (100, 250, 830, 480), 'failed')
                self.assertEqual((ET.tostring(s.root), s.ids), before)


if __name__ == '__main__':
    unittest.main()
