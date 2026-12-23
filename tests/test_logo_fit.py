"""A wide wordmark and a compact mark share an axis, not a fixed scale."""
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from ink import Sheet
from organization_marks import place_logos
from design_check import assess
from native import geometry


LABELS = {'compact': '甲机构', 'wide': '乙机构'}
ASSETS = {
    '甲机构': (b'<svg viewBox="0 0 20 20"><circle cx="10" cy="10" r="8"/></svg>', 'synthetic A'),
    '乙机构': (b'<svg viewBox="0 0 60 20"><polygon points="0,0 60,10 0,20"/></svg>', 'synthetic B'),
}


def make_sheet(axis):
    sheet = Sheet()
    sheet.header('01', '模拟', '两家机构采用不同的协同方式')
    sheet.group('orgs')
    for i, (key, name) in enumerate(LABELS.items()):
        if axis == 'row':
            sheet.text(480+i*900, 490, name, 30, a='middle', id=key)
        else:
            sheet.text(440, 442+i*160, name, 30, id=key)
    return sheet


class LogoFit(unittest.TestCase):
    def test_per_id_alignment_and_proportion(self):
        for axis in ('row', 'column'):
            with self.subTest(axis=axis):
                sheet = make_sheet(axis)
                sources = place_logos(sheet, LABELS, ASSETS, axis=axis, center=300,
                                      size={'wide': (126, 50), 'compact': [60, 72]})
                data = ET.tostring(sheet.root, encoding='utf-8')
                report = assess(data, plan=dict(questions=[], units=[], logo_sources=sources))
                self.assertFalse(report['ink_issues'] + report['style_issues'] + report['review'])
                paths = [p for p in geometry(data)[-1]['children'] if p['kind']=='path']
                self.assertEqual(len(paths), 2)
                for path, expected in zip(paths, [(48, 48), (126, 42)]):
                    x, y, w, h = path['box']
                    self.assertEqual((w, h), expected)
                    self.assertAlmostEqual(y+h/2 if axis=='row' else x+w/2, 300)

    def test_uniform_sizes_preserve_shared_api(self):
        def place(size):
            sheet = make_sheet('row')
            sources = place_logos(sheet, LABELS, ASSETS, axis='row', center=300, size=size)
            return sources, ET.tostring(sheet.root)
        self.assertEqual(place((130, 50)), place(dict.fromkeys(LABELS, (130, 50))))

    def test_malformed_or_overlapping_sizes_are_atomic(self):
        shared = dict.fromkeys(LABELS, (80, 56))
        invalid = [{'compact': (74, 46)}, dict(shared, extra=(74, 46))]
        for dims in [None, (12,), (1, 2, 3), ('a', 8), (5, True), (80, float('nan')),
                     (26, 0), (400, -1), (700, 60), (96, 310)]:
            invalid.append(dict(shared, wide=dims))
        for sizes in invalid:
            with self.subTest(size=sizes):
                sheet = make_sheet('column')
                before = ET.tostring(sheet.root)
                with self.assertRaises(ValueError):
                    place_logos(sheet, LABELS, ASSETS, axis='column', center=300, size=sizes)
                self.assertEqual(ET.tostring(sheet.root), before)


if __name__ == '__main__':
    unittest.main()
