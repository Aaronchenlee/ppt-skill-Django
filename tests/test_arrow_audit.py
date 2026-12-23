"""Legacy arrow checks, independent of slide labels and shape IDs."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from arrow_audit import hand_drawn, require_clear


def flow(y, v):
    return (f'<path stroke="#aaa" fill="none" d="M240 {y} C300 {y} 320 {v} 380 {v}"/>'
            f'<polygon fill="#AAA" points="400,{v} 376,{v-10} 376,{v+10}"/>')


def wedge(y):
    return f'<polygon fill="url(#tone)" points="70,{y-8} 120,{y-8} 120,{y-20} 150,{y} 120,{y+20} 120,{y+8} 70,{y+8}"/>'


def check(content):
    svg = f'<svg><defs><linearGradient id="tone"/></defs><g>{content}</g></svg>'
    return [s.split()[0] for s in hand_drawn(svg.encode())]


class ArrowAudit(unittest.TestCase):
    def test_merge_and_mixed_style(self):
        pair = flow(100,186)+flow(300,214)
        self.assertEqual(check(wedge(100)+pair), ['crowded_arrowheads','mixed_arrow_styles'])
        self.assertEqual(check(wedge(600)+pair), ['crowded_arrowheads'])
        self.assertEqual(check(wedge(100).replace('url(#tone)','red')+pair), ['crowded_arrowheads'])

    def test_double_warning_stops_new_drafts_only(self):
        pair=flow(100,186)+flow(300,214)
        def check_draft(body):
            require_clear(('<svg><defs><linearGradient id="tone"/></defs><g>'+body+'</g></svg>').encode())
        check_draft(pair)
        with self.assertRaisesRegex(ValueError,'mixed_arrow_styles'):
            check_draft(wedge(100)+pair)

    def test_separated_and_single_arrivals(self):
        self.assertEqual(check(flow(200,100)+flow(200,300)), [])
        self.assertEqual(check(flow(100,100)+flow(200,200)+wedge(100)), [])
        self.assertEqual(check(flow(250,200)+wedge(250)), [])

    def test_ignore_detached_heads_and_marked_routes(self):
        first, second = flow(100,186), flow(300,214)
        for other in (second.replace('380 214','300 214'), second.replace('#aaa','red'),
                      second.replace('<polygon','<polygon data-flow-part="head"'),
                      f'<g data-flow-part="route" stroke="red">{second}</g>',
                      second[second.index('<polygon'):]):
            self.assertEqual(check(first+other+wedge(100)), [])

    def test_vertical_lines_and_relative_heads(self):
        def down(x):
            return (f'<line x1="{x}" x2="{x}" y2="90" stroke="black"/>'
                    f'<path d="M{x} 100 l-8 -14 h16 Z"/>')
        self.assertEqual(check(down(20)+down(40)), ['crowded_arrowheads'])
        self.assertEqual(check(down(20)+down(70)), [])


if __name__ == '__main__':
    unittest.main()
