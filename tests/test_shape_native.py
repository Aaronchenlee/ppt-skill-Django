"""Round trip only a synthetic diagram in memory. No publications or approvals."""
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
import sys
import unittest

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE_TYPE

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from cycle_bands import cycle
from ink import Sheet
from native import _emu, _place, geometry
from proof import Press


def synthetic_sheet():
    s = Sheet().group('handoff')
    s.text(262, 492, '起草简报', id='draft', a='middle')
    s.text(792, 492, '审阅文稿', id='review', a='middle')
    f = s.flow().node('draft').node('review')
    f.send('draft', 'review', '送审', when='初稿完成')
    f.back('review', 'draft', '补正', when='缺项').draw()
    s.group('rotation')
    cycle(s, 1385, 542, 184, ['拟定', '试行', '回顾'], center='月度调整')
    return ET.tostring(s.root, encoding='utf-8')


def reopen(deck):
    buf = BytesIO()
    deck.save(buf)
    buf.seek(0)
    return Presentation(buf)


class NativeArrows(unittest.TestCase):
    def check_shapes(self, deck, edits):
        slide = deck.slides[0]
        self.assertFalse(slide.element.xpath('.//p:pic|.//a:blip|.//p:cxnSp|.//p:graphicFrame'))
        groups = {g.name: g for g in slide.shapes}
        for name, count in [('handoff', 2), ('rotation', 3)]:
            group = groups[name]
            self.assertEqual(group.shape_type, MSO_SHAPE_TYPE.GROUP)
            arrows = [a for a in group.shapes if a.shape_type == MSO_SHAPE_TYPE.FREEFORM]
            labels = [a for a in group.shapes if a.shape_type == MSO_SHAPE_TYPE.TEXT_BOX]
            self.assertEqual(len(arrows), count)
            self.assertEqual(len(group.shapes), len(arrows) + len(labels))
            old, new = ('初稿完成', '初稿就绪') if name == 'handoff' else ('拟定', '编制')
            self.assertCountEqual([a.text for a in labels], [
                new if edits and t == old else t for t in self.texts[name]])
            for arrow in arrows:
                paths = arrow._element.xpath('p:spPr/a:custGeom/a:pathLst/a:path')
                self.assertEqual(len(paths), 1)
                self.assertTrue(arrow._element.xpath('.//a:path/a:close'))
                self.assertEqual(paths[0].get('stroke'), '0')
                self.assertTrue(arrow._element.xpath('p:spPr/a:ln/a:noFill'))
                if name == 'rotation':
                    self.assertTrue(arrow._element.xpath('.//a:path/a:cubicBezTo'))
                (angle, stops), opacity = self.paints[arrow.name]
                grad = arrow._element.xpath('p:spPr/a:gradFill')
                self.assertEqual(len(grad), 1)
                self.assertEqual(int(grad[0].xpath('a:lin')[0].get('ang')), angle * 60000)
                points = grad[0].xpath('a:gsLst/a:gs')
                self.assertEqual(len(points), len(stops))
                for j, (pos, color, alpha) in enumerate(stops):
                    point = points[j]
                    if edits and arrow == arrows[0] and j == 0:
                        color = '446688'
                    self.assertEqual(int(point.get('pos')), round(pos * 100000))
                    self.assertEqual(point.xpath('a:srgbClr')[0].get('val'), color)
                    a = point.xpath('a:srgbClr/a:alpha')
                    self.assertEqual(int(a[0].get('val')) if a else 100000, round(opacity * alpha * 100000))
            if not edits:
                next(t for t in labels if t.text == old).text = new
                arrows[0].fill.gradient_stops[0].color.rgb = RGBColor(68, 102, 136)

    def test_edit_shapes_and_text_after_reopen(self):
        svg = synthetic_sheet()
        with Press() as press:
            _, _, metrics, issues = press.draw(svg)
        self.assertFalse(issues)
        nodes = geometry(svg)
        self.paints = {a['id']: a['fill'] for g in nodes for a in g['children'] if a['kind'] == 'path'}
        self.texts = {g['id']: [e['value']['value'] for e in g['children'] if e['kind'] == 'text']
                      for g in nodes}
        deck = Presentation()
        deck.slide_width, deck.slide_height = _emu(1920), _emu(1080)
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        texts = iter(m for m in metrics if m['kind'] == 'text')
        _place(slide.shapes, nodes, texts, {})
        self.assertIsNone(next(texts, None))
        opened = reopen(deck)
        self.check_shapes(opened, edits=False)
        self.check_shapes(reopen(opened), edits=True)


if __name__ == '__main__':
    unittest.main()
