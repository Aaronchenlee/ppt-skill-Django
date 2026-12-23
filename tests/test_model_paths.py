"""Evidence preservation, geometry and native-safe outlines for the path models."""
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from ink import Sheet
from model_paths import draw, KINDS
from ppt import check_svg
from visual_gate import require_diagram


def sample(kind, n, detail=True):
    items = []
    for i in range(n):
        item = dict(title='渠道'+str(i+1))
        if detail:
            item.update(detail='核对库存和交期', icon='review')
            if kind == 'tree':
                item['children'] = ['复核库存', '确认交期', '回访客户'][:1+i%3]
        items.append(item)
    data = {'items': items, 'type': kind}
    if detail:
        data['center'] = dict(title='订单履约', subtitle='交付承诺',
                              detail='覆盖直营门店', icon='strategy')
        if kind in ('bridge', 'split_merge'):
            data['end'] = dict(title='按期交付', subtitle='核验结果',
                               detail='记录例外原因', icon='quality')
    return data


class Paths(unittest.TestCase):
    def verify(self, s, prefix, data, box):
        raw = ET.tostring(s.root, encoding='utf-8')
        require_diagram(raw, data['type'])
        marks = check_svg(raw, s.profile, False)[1]
        x, y, w, h = box
        copy = {}
        for m in marks:
            if not m['id'].startswith(prefix):
                continue
            l, t, r, b = m['box']
            self.assertTrue(x-1 <= l <= r <= x+w+1 and y-1 <= t <= b <= y+h+1, m)
            self.assertNotIn(m['kind'], ('image', 'line', 'rect'))
            if m['kind'] == 'text':
                self.assertGreaterEqual(m['z'], 22)
                copy[m['id']] = copy.get(m['id'], '') + m['s']
        def check(name, item):
            if item:
                actual = copy.get(prefix+name)
                fields = [item.get(k, '') for k in ('title', 'subtitle', 'detail')]
                expected = ''.join(fields+item.get('children', [])).replace('\n', '')
                self.assertEqual(actual, expected)
        for i, it in enumerate(data['items']):
            check('Item'+str(i), it)
        check('Center', data.get('center'))
        check('End', data.get('end'))
        fills = [e.get('fill', '') for g in s.root if g.get('id', '').startswith(prefix)
                 for e in g if e.get('fill', '').startswith('url(')]
        self.assertTrue(fills)
        self.assertTrue(all(v.startswith('url(#'+prefix) for v in fills))

    def test_sizes_and_counts(self):
        for kind, (lo, hi) in KINDS.items():
            for n in range(lo, hi+1):
                for profile, size in [('ict', (830, 480)), ('stage', (1120, 450)),
                                      ('strategy', (1744, 600))]:
                    with self.subTest(kind=kind, n=n, size=size):
                        box = (88, 250, *size)
                        page = sample(kind, n)
                        s = Sheet(profile)
                        draw(s, page, box, 'model')
                        self.verify(s, 'model', page, box)

    def test_two_diagrams_and_optional_nodes(self):
        for kind, (lo, hi) in KINDS.items():
            with self.subTest(kind=kind):
                s = Sheet('bnc')
                for i, count in enumerate((lo, hi)):
                    data = sample(kind, count, False)
                    box = (95+i*872, 285, 830, 480)
                    key = 'block'+str(i)
                    draw(s, data, box, key)
                    self.verify(s, key, data, box)
                self.assertTrue(all(g.get('id').startswith('block') for g in s.defs))
                self.assertTrue(all(g.get('id').startswith('block')
                                    for g in s.root.findall('g') if g.get('id') != '_paper'))

    def test_dense_multiline_and_failed_layout(self):
        for kind, (lo, hi) in KINDS.items():
            with self.subTest(kind=kind):
                s = Sheet()
                data = sample(kind, lo)
                data['items'][0]['detail'] = '先核对实际库存\n再核验交付期限'
                box = (88, 258, 1744, 580)
                draw(s, data, box, 'full')
                self.verify(s, 'full', data, box)
                before = ET.tostring(s.root), s.ids.copy()
                data['items'][0]['title'] = 'XXL'*250
                with self.assertRaises(ValueError):
                    draw(s, data, (100, 290, 830, 450), 'rejected')
                self.assertEqual((ET.tostring(s.root), s.ids), before)

    def test_shared_neck_and_one_receiving_tip(self):
        for n in (2, 3, 4):
            s, data = Sheet(), sample('split_merge', n)
            # Restrict the route when adjacent labels have very different widths.
            data['items'][0]['detail'] = '核对客户提交申请中记录的拟交货日期'
            data['items'][1] = {'title': '复核'}
            box = (110, 260, 1120, 450)
            draw(s, data, box, 'flow')
            self.verify(s, 'flow', data, box)
            for group, tips in [('Split', n), ('Merge', 1)]:
                routes = s.root.findall(f"g[@id='flow{group}']/path")
                self.assertEqual(len(routes), 1)
                route = routes[0]
                self.assertEqual(route.get('fill'), 'url(#flowForward)')
                self.assertNotIn('stroke', route.attrib)
                self.assertTrue(route.get('d').endswith('Z'))
                self.assertEqual(route.get('d').count('C'), n*2)
                self.assertEqual(route.get('d').count('L'), n+3*tips)

    def test_outlet_follows_filter_and_levels_do_not_encode_values(self):
        widths = []
        for trial in (['870家', '620家', '380家'], ['870家', '280家', '120家']):
            s, data = Sheet(), sample('funnel', 3)
            for it, amount in zip(data['items'], trial):
                it['detail'] = amount
            box = (88, 240, 830, 480)
            draw(s, data, box, 'qual')
            self.verify(s, 'qual', data, box)
            opening = s.root.find("g[@id='qualOpening']/ellipse")
            title = s.root.find("g[@id='qualCenter']/text")
            # The centered outlet comprises both text and its leading icon.
            self.assertLess(abs(float(opening.get('cx'))-float(title.get('x'))), 36)
            widths.append([s.root.find(f"g[@id='qualItem{i}']/path").get('d') for i in range(3)])
        self.assertEqual(*widths)


if __name__ == '__main__':
    unittest.main()
