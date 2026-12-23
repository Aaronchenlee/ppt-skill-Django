"""Line-icon geometry, preservation of current group, theme colours and editability."""
from io import BytesIO
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from consulting_icons import icon, KINDS
from ink import Sheet
from native import geometry, _place
from office_art import SYMBOLS
from proof import guard
from style_guard import enforce


class ConsultingIcons(unittest.TestCase):
    def test_geometry(self):
        self.assertFalse(set(KINDS).intersection(SYMBOLS))
        self.assertEqual(len(KINDS), len(set(KINDS.values())))
        for profile in ('ict', 'bnc', 'strategy', 'stage'):
            for size in (24, 36, 48, 60, 72, 96):
                s = Sheet(profile)
                boxes = []
                for i, kind in enumerate(KINDS):
                    s.group(kind)
                    x, y = 99.5 + (i % 6)*235, 212.5 + (i // 6)*240
                    boxes.append((x, y))
                    icon(s, kind, x, y, size, focus=bool(i % 2))
                    self.assertEqual(s.g.get('id'), kind)
                    self.assertEqual([e.get('stroke') for e in s.g],
                                     [s.p['structure'], s.p['accent' if i % 2 else 'structure']])
                raw = ET.tostring(s.root)
                guard(raw)
                enforce(raw)
                groups = [g for g in geometry(raw) if g['id'] != '_paper']
                self.assertEqual([g['id'] for g in groups], list(KINDS))
                for (x, y), group in zip(boxes, groups):
                    for p in group['children']:
                        self.assertEqual(p['kind'], 'path')
                        self.assertIsNone(p['fill'])
                        a, b, w, h = p['box']
                        r = p['width'] / 2
                        self.assertGreaterEqual(min(a - x, b - y), r)
                        self.assertLessEqual(max(a + w - x, b + h - y), size - r)

    def test_native_objects_round_trip(self):
        from pptx import Presentation
        from pptx.enum.shapes import MSO_SHAPE_TYPE
        s = Sheet()
        for i, k in enumerate(KINDS):
            s.group(k)
            icon(s, k, 90 + 90*i, 250, focus=True)
        nodes = [g for g in geometry(ET.tostring(s.root)) if g['id'] != '_paper']
        deck = Presentation()
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        _place(slide.shapes, nodes, iter(()), {})
        out = BytesIO()
        deck.save(out)
        out.seek(0)
        reopened = Presentation(out).slides[0]
        self.assertEqual([g.name for g in reopened.shapes], list(KINDS))
        for g in reopened.shapes:
            self.assertEqual(g.shape_type, MSO_SHAPE_TYPE.GROUP)
            self.assertEqual(len(g.shapes), 2)
            self.assertTrue(all(p.shape_type == MSO_SHAPE_TYPE.FREEFORM for p in g.shapes))

    def test_reject_invalid_input_before_drawing(self):
        s = Sheet().group('scope')
        for args in [('none', 0, 0, 40), ('access', 0, 0, 23),
                     ('value', -1, 0, 48), ('review', 1900, 0, 24),
                     ('strategy', 0, 1050, 46), ('quality', 0, 0, 97),
                     ('exception', 0, float('inf'), 48), ('feedback', 0, 0, float('nan'))]:
            with self.assertRaises(ValueError):
                icon(s, *args)
        self.assertEqual(len(s.g), 0)


if __name__ == '__main__':
    unittest.main()
