"""Exercise the same semantic receipt under the two writers, including damaged outputs."""
import json
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from consulting_icons import icon
from frame import estimate
from ink import Sheet
from lite import slide, package
from spatial import surface
from visual_gate import require_diagram, verify, verify_export


def fixture():
    s = Sheet()
    s.header('01', '', '低风险工单可以由系统直接处理')
    s.group('logicCore')
    surface(s, 'hub', 810, 350, 300, 300)
    s.text(960, 506, '处理权限', 32, a='middle', id='centre')
    s.group('logicLeft')
    s.text(400, 460, '低风险', 29, a='middle', id='low')
    s.text(400, 515, '系统执行', 26, a='middle', id='autoStep')
    s.group('logicRight')
    s.text(1500, 460, '高风险', 29, a='middle', id='high')
    s.text(1500, 515, '人工复核', 26, a='middle', id='manual')
    s.group('bottom')
    surface(s, 'terrace', 120, 800, 1680, 160)
    s.text(960, 891, '覆盖37%的工单', 30, a='middle', id='condition')
    s.foot('假设数据，参见 S1（4）')
    plan = dict(mode='hub', items=2, heading='低风险工单可以由系统直接处理', source='假设数据，参见S1（4）',
                texts=['高风险', '人工复核', '低风险', '系统执行', '37%'],
                regions=[dict(prefix='logic', box=[90, 300, 1740, 450], visual=True, gradient=True),
                         dict(prefix='bottom', box=[110, 780, 1700, 190], visual=True, gradient=True)],
                align=[['centre', 960], ['high', 1500], ['low', 400]])
    s.root.set('data-brief', json.dumps(plan, ensure_ascii=False))
    return s


def serialize(s):
    return ET.tostring(s.root, encoding='utf-8')


def sample(s):
    raw = serialize(s)
    marks, issues = estimate(raw)
    if issues:
        raise AssertionError(issues)
    return raw, marks


class VisualGate(unittest.TestCase):
    def test_header_body_and_export(self):
        page = sample(fixture())
        report = verify(*page)
        self.assertEqual(report['centers'], 3)
        self.assertEqual(report['regions']['logic']['gradients'], 3)
        doc, _ = slide(page[0])
        result = verify_export([page], package([doc]))
        self.assertEqual(result[0]['gradients'], 5)
        self.assertEqual(result[0]['texts'], sum(m['kind']=='text' for m in page[1]))
        json.dumps([report, result], allow_nan=False)

    def test_original_header_not_evidence(self):
        for wrong in ('7%', '系统直接处理', '参见', '执行高风险'):
            s = fixture()
            plan = json.loads(s.root.get('data-brief'))
            plan['texts'].append(wrong)
            s.root.set('data-brief', json.dumps(plan))
            with self.assertRaisesRegex(ValueError, '正文缺少'):
                verify(*sample(s))
        for role in ('heading', 'source'):
            s = fixture()
            plan = json.loads(s.root.get('data-brief'))
            plan[role] = '另一个来源'
            s.root.set('data-brief', json.dumps(plan))
            with self.assertRaisesRegex(ValueError, '标题或来源'):
                verify(*sample(s))

    def test_inside_and_alignment(self):
        for key, coord, n, error in [('low', 'x', '430', '中轴'), ('high', 'y', '270', '所属区域')]:
            s = fixture()
            s.root.find(f".//text[@id='{key}']").set(coord, n)
            with self.assertRaisesRegex(ValueError, error):
                verify(*sample(s))

    def test_no_icon_or_background_substitute(self):
        s = fixture()
        g = s.root.find("g[@id='logicCore']")
        for node in list(g):
            if node.tag != 'text':
                g.remove(node)
        s.g = g
        s.box(100, 310, 1650, 340, s.gradient('face', '#AAAAAA', '#FFFFFF'))
        for x in range(250, 1500, 270):
            icon(s, 'strategy', x, 320, 96)
        with self.assertRaisesRegex(ValueError, '关系图形'):
            verify(*sample(s))
        # An unrelated supporting visual cannot rescue the principal region.
        s.root.remove(s.root.find("g[@id='bottom']"))
        with self.assertRaisesRegex(ValueError, '主图'):
            require_diagram(serialize(s), '主图与佐证')

    def test_flat_colour_with_unused_gradient(self):
        s = fixture()
        for shape in s.root.findall("g[@id='logicCore']/ellipse"):
            shape.set('fill', '#BBB')
        with self.assertRaisesRegex(ValueError, '渐变'):
            verify(*sample(s))

    def test_old_pages_and_assets(self):
        s = fixture()
        del s.root.attrib['data-brief']
        raw, marks = sample(s)
        self.assertFalse(verify(raw, marks))
        self.assertFalse(verify_export([(raw, marks)], b''))
        from compose import diagram
        for file in ('combined', 'flow'):
            deck = json.loads((ROOT / 'assets' / (file+'.json')).read_text(encoding='utf-8'))
            for p in deck['pages']:
                for var in ('draw', 'other'):
                    if var in p:
                        require_diagram(diagram(p, 1, 'ict', var), p.get('relation'))

    def test_missing_relationship_even_with_art(self):
        # An item illustration must not substitute for the common base.
        from brief_input import normalize
        from brief_scene import Canvas
        p = normalize(dict(title='两组共享同一规则', mode='support', center='验收规则',
                           items=[dict(title='团队甲', art='team'), dict(title='团队乙', art='person')]))
        svg = Canvas(p, 1, 'ict').scene(False, 0, False)
        self.assertTrue(verify(svg, estimate(svg)[0]))
        root = ET.fromstring(svg)
        ET.register_namespace('', 'http://www.w3.org/2000/svg')
        for g in root.findall('{*}g'):
            if g.get('id') not in ('logicSurface', 'logicCenter'):
                continue
            for e in list(g):
                if not e.tag.endswith('text'):
                    g.remove(e)
        raw = ET.tostring(root, encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '主图|关系图形'):
            verify(raw, estimate(raw)[0])

    def test_lost_branch_or_transition(self):
        from brief_input import normalize
        from brief_scene import Canvas
        for mode, group in [('branch', 'logicItem0'), ('change', 'logicJoin')]:
            p = normalize(dict(title='缩短审批等待', mode=mode, center='审批方式',
                               items=[dict(title='区域', detail='区内核准'),
                                      dict(title='总部', detail='跨区核准')]))
            raw = Canvas(p, 1, 'ict').scene(False, 0, False)
            self.assertTrue(verify(raw, estimate(raw)[0]))
            root = ET.fromstring(raw)
            ET.register_namespace('', 'http://www.w3.org/2000/svg')
            g = root.find(f"{{*}}g[@id='{group}']")
            for e in list(g):
                if e.tag.endswith('polygon'):
                    g.remove(e)
            raw = ET.tostring(root, encoding='utf-8')
            with self.assertRaisesRegex(ValueError, '分支指向|形状箭头'):
                verify(raw, estimate(raw)[0])

    def test_export_regressions(self):
        page = sample(fixture())
        for field, value, replacement in [
                ('a:t', '人工复核', '自动放行'), ('a:gradFill', None, None),
                ('a:pPr', 'algn', 'r'), ('a:off', 'x', '0')]:
            doc, _ = slide(page[0])
            if field == 'a:off':
                tag = next(n for n in doc.iter('p:sp') if list(n.iter('a:t')))
                next(tag.iter(field)).set(value, replacement)
            elif value is None:
                next(doc.iter(field)).tag = 'a:noFill'
            elif field == 'a:t':
                next(el for el in doc.iter(field) if el.text == value).text = replacement
            else:
                next(doc.iter(field)).set(value, replacement)
            with self.assertRaisesRegex(ValueError, '导出核对失败'):
                verify_export([page], package([doc]))

    def test_writer_with_dependencies(self):
        try:
            from native import build
            from proof import Press
        except ImportError:
            self.skipTest('optional writer unavailable')
        raw = serialize(fixture())
        with Press() as p:
            _, _, marks, _ = p.draw(raw)
        page = [(raw, marks)]
        self.assertEqual(verify_export(page, build(page)[0])[0]['gradients'], 5)


if __name__ == '__main__':
    unittest.main()
