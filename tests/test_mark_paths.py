"""Synthetic shapes only. No local assets or network access required."""
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from ink import Sheet
from mark_paths import fit_mark, MAX_BYTES
from native import geometry
from proof import guard

BOX = (10, 20, 100, 100)


def svg(body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 10">{body}</svg>'.encode()


class MarkPaths(unittest.TestCase):
    def test_native(self):
        raw = svg('''<g fill="#aB0" transform="translate(1,1) scale(2)">
          <rect width="2" height="3"/>
          <g transform="translate(3)"><polygon points="0,0 2,1 1,4" fill="#dd2200"/></g>
          <circle cx="7" cy="2" r="1"/></g>
          <ellipse cx="10" cy="5" rx="3" ry="2"/>
          <path d="m1 1q1 2 3 1t3 0c1 0 1 2 2 2s2 1 3 1v2h-12z" fill="white"/>''')
        s = Sheet().group('synthetic')
        for d, fill in fit_mark(raw, BOX):
            s.path(d, None, None, fill)
        data = ET.tostring(s.root, encoding='utf-8')
        guard(data)
        nodes = geometry(data)[-1]['children']
        self.assertEqual([n['fill'][0] for n in nodes],
                         ['AABB00','DD2200','AABB00','000000','FFFFFF'])
        self.assertTrue(all(n['kind'] == 'path' and not n['stroke'] for n in nodes))
        self.assertEqual([n['box'] for n in nodes[:4]], [
            (15,50,20,30),(45,50,20,40),(75,60,20,20),(45,60,30,20)])

    def test_viewbox(self):
        raw = b'''<?xml version="1.0" encoding="UTF-8"?>
        <svg viewBox="-5 -10 10 20" width="10px" height="20" fill="none">
        <path fill="#888" d="M-4-9 4-9 4 9 -4 9"/></svg>'''
        d, fill = fit_mark(raw, BOX)[0]
        self.assertTrue(d.startswith('M40.0 25.0 '))
        self.assertTrue(d.endswith('Z'))
        self.assertEqual(fill, '#888888')

    def test_arc_and_description(self):
        raw = svg('<title>合成样例</title><g><desc id="d">Two arcs</desc>'
                  '<path d="M2 5A3 3 0 0 1 8 5a3 3 0 01-6 0Z"><title>sector</title></path></g>')
        d, fill = fit_mark(raw, BOX)[0]
        self.assertEqual(d.count('C'), 4)
        self.assertEqual(fill, '#000000')
        self.assertNotIn('Two arcs', d)
        self.assertNotIn('合成样例', d)

    def test_reject(self):
        cases = ['<svg/>', '<g>text</g>', '<style/>', '<image href="file:///tmp/a"/>',
                 '<script/>', '<text/>', '<use/>', '<foreignObject/>', '<g xmlns="urn:x"/>',
                 '<path d="M0 0L20 10"/>', '<rect width="30" height="1"/>',
                 '<title><script/></title>', '<desc onload="x">x</desc>',
                 '<title>' + 'x'*513 + '</title>', '<g>'*13 + '</g>'*13, '<g/>'*256, '<rect width="1" height="1"/>'*129,
                 '<path d="M1 1' + 'h1 -1'*2050 + 'Z"/>']
        for attr in ['onload="x"', 'style="fill:red"', 'fill="url(#id)"', 'fill="#FF000080"',
                     'fill-rule="evenodd"', 'opacity=".5"', 'display="none"', 'stroke="black"',
                     'transform="rotate(20)"', 'transform="scale(-1)"', 'clip-path="url(#id)"']:
            cases.append(f'<rect width="1" height="1" {attr}/>')
        for d in ['M1 1L2', 'M0 0,', 'M0 0L1e100 5 2 3', 'M0 0L1,,2 3 4',
                  'M1 1a1 1 0 2 0 2 3Z', 'M1 1A0 2 0 0 1 3 1Z', 'M0 0ZZ', 'M0 0LNaN 4', 'M0 0Q1 1 2 3X']:
            cases.append(f'<path d="{d}"/>')
        for body in cases:
            with self.subTest(body=body[:60]), self.assertRaises(ValueError):
                fit_mark(svg(body + '<rect width="1" height="1"/>'), BOX)

    def test_xml_and_limits(self):
        valid = svg('<rect width="1" height="1"/>')
        for raw in [None, svg(''), 'file.svg', b'x'*(MAX_BYTES+1), b'\xff', b'<!DOCTYPE svg>'+valid,
                    b'<?xml-stylesheet href="foo"?>'+valid, valid.decode().encode('utf-16'),
                    valid.replace(b'1"',b'&#49;"'), valid.replace(b'20 10',b'20 0')]:
            with self.assertRaises(ValueError):
                fit_mark(raw, BOX)
        for box in [(1,2,3), (0,0,1,0), (1,1,1920,10), (1,1,float('nan'),3)]:
            with self.assertRaises(ValueError):
                fit_mark(valid, box)


if __name__ == '__main__':
    unittest.main()
