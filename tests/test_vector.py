"""No PPT files, signatures, fabricated approvals or issuing endpoints are used here."""
import sys
from pathlib import Path
import unittest
from xml.etree import ElementTree as X

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from native import geometry, preflight, _display_text
from ink import Sheet

def parse(body):
    return geometry(f'<svg xmlns="http://www.w3.org/2000/svg">{body}</svg>'.encode())


class VectorOnly(unittest.TestCase):
    def test_cubic_quadratic_and_arc(self):
        n = parse('<path d="M0,0 h80 v50 q20 10 40 -20 C160 22 180 24 220 40 A10 10 0 0 1 240 40 Z"/>')[0]
        ops = [k for k,_ in n["value"]]
        self.assertIn("qCurveTo",ops)
        self.assertGreater(ops.count("curveTo"),1)
        self.assertEqual(ops[-1],"closePath")
        self.assertAlmostEqual(n["box"][2],240)

    def test_text_and_style(self):
        s=Sheet()
        s.group("plot")
        s.box(10,10,240,100,s.gradient("ink","#136A8D","#fff",True),rx=10)
        s.text(160,70,"核验 24",28,"#222",True,"middle",.5)
        s.line(0,40,100,60,dash="4,6")
        s.ring(50,60,30,45,170,"#000",3)
        nodes = geometry(X.tostring(s.root,encoding="utf-8"))[-1]["children"]
        self.assertEqual(nodes[0]["fill"][0][0],90)
        self.assertEqual(nodes[1]["value"]["anchor"],"middle")
        self.assertEqual(nodes[1]["value"]["spacing"],.5)
        self.assertEqual(nodes[2]["dash"],[4,6])
        self.assertEqual(nodes[3]["kind"],"path")

    def test_layout_preflight_never_implies_permission(self):
        data = b'<svg><g id="x"><circle cx="45" cy="90" r="4"/></g></svg>'
        state = preflight(data)
        self.assertEqual(set(state), {"svg_sha256","geometry","declared_port_links"})
        self.assertEqual(state["geometry"], {"group":1,"ellipse":1})
        self.assertEqual(_display_text("机制   /   条件"), "机制 / 条件")

    def test_unsupported_never_silently_flattened(self):
        for tag in ('<image/>','<g transform="translate(10)"/>','<text><tspan/></text>',
                    '<path d="M0 0 F1 1"/>','<rect width="1" height="2" fill="url(#x)"/>',
                    '<circle r="20" filter="blur(1px)"/>','<g opacity=".5"/>'):
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                parse(tag)

    def test_semantic_ports(self):
        nodes = '<rect id="a" width="20" height="20"/><rect id="b" x="60" width="20" height="20"/>'
        link = '<line x1="20" y1="10" x2="60" y2="10" stroke="#000" data-from="a" data-to="b"/>'
        self.assertEqual(parse(nodes+link)[-1]["ports"],[("a",3),("b",1)])
        for bad in (link.replace('x2="60"','x2="55"'), link.replace('data-to="b"',''),
                    link.replace('data-from="a"','data-from="b"'),'<g>'+link+'</g>'):
            with self.subTest(link=bad), self.assertRaises(ValueError):
                parse(nodes+bad)


if __name__ == "__main__":
    unittest.main()
