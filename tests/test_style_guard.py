"""Standalone geometric regressions. All scenes are built in memory."""
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from business import fan
from ink import Sheet
from style_guard import enforce, violations
from technical import equipment, subject


def page():
    return Sheet().group('content')


def data(s):
    return ET.tostring(s.root, encoding='utf-8')


class StyleGuard(unittest.TestCase):
    def rejected(self, s, family):
        svg = data(s)
        self.assertIn(family, {v.split()[0] for v in violations(svg)})
        with self.assertRaisesRegex(ValueError, family):
            enforce(svg)

    def accepted(self, s):
        svg = data(s)
        self.assertEqual(violations(svg), [])
        self.assertIsNone(enforce(svg))

    def test_side_accents(self):
        for x in (112, 686):
            s = page()
            s.box(112, 200, 580, 85, '#EFEFEF')
            s.text(138, 252, '业务数据')
            s.box(x, 200, 6, 85, '#C7000B')
            self.rejected(s,'side_accent')
        s = page()
        s.line(99, 100, 99, 182, '#C7000B', 10)
        self.rejected(s,'side_accent')
        s = page()
        s.path('m100 100h8v76h-8z', None, None, '#C7000B')
        self.rejected(s,'side_accent')
        s = page()
        s.box(100, 180, 510, 155, '#ECECEC')
        s.box(577, 180, 33, 155, '#C7000B')
        self.rejected(s,'side_accent')

    def test_rules_including_heading_and_grid(self):
        for draw in (
            lambda s: s.line(69, 100, 1840, 100, w=1.3),
            lambda s: s.line(69, 100, 1840, 101, w=1.3),
            lambda s: s.box(69, 100, 76, 6),
            lambda s: s.path('M80,205 h700 M80 340 H780 m-405 -135 v300', w=2),
            lambda s: s.path('M80 200H1200v80H80v80H1200', w=2),
            lambda s: s.add('polyline', points='900,200 900,350 900,800', stroke='black'),
            lambda s: s.poly([(0,0),(1300,0),(1300,2),(0,2)]),
        ):
            s = page().group('_heading')
            draw(s)
            self.rejected(s,'thin_divider')
        s = page()
        for x in (100, 300):
            s.box(x, 250, 200, 70, 'none', 'black', 1)
            s.text(x+80, 295, '对象')
        self.rejected(s,'thin_divider')
        s = page()
        s.box(100, 300, 900, 500)
        s.line(100, 500, 1000, 500)
        self.rejected(s,'thin_divider')

    def test_bars_without_ids(self):
        for boxes in (
            [(100,300,430,40),(100,400,210,40)],
            [(100,300,430,40),( 20,400, 80,40)],
            [(100,300,134,315),(300,410,134,205)],
            [(100,300,134,315),(300,210,134,90),(500,210,134,35)],
            [(100,300,440,24),(100,300,170,24)],
        ):
            s = page()
            for i,box in enumerate(boxes):
                s.box(*box, '#333333' if i else '#AAAAAA')
            self.rejected(s,'bar_chart')
        s = page()
        s.path('m80 100 h120 v30 h-120z M80 160 h270 v30 H80Z',None,None,'#C7000B')
        self.rejected(s,'bar_chart')
        s = page()
        s.line(100, 200, 540, 200, w=16)
        s.line(100, 250, 800, 250, w=16)
        self.rejected(s,'bar_chart')

    def test_stacked_amounts(self):
        s = page()
        for x,w,v,f in [(300,150,'2天','#CCCCCC'),(450,600,'8天','#C7000B'),
                        (1050,375,'5天','#444444')]:
            s.poly([(x,300),(x+w,300),(x+w,388),(x,388)],f)
            s.text(x+w/2,356,v,a='middle')
        self.rejected(s,'bar_chart')

    def test_semantic_names(self):
        for name, family in [('waterfall','bar_chart'), ('columnChart','bar_chart'),
                             ('firstBar1','bar_chart'), ('sideAccent','side_accent'),
                             ('gridLine2','thin_divider')]:
            s = page().group(name)
            s.box(106, 301, 105, 93)
            self.rejected(s, family)
        s = page().group('barcode')
        s.text(100,200,'柱形图和条形图的区别',id='column1')
        self.accepted(s)

    def test_semantic_links(self):
        s = page()
        s.arrow(95,131,780,131)
        s.arrow(1180,780,1180,230,w=2)
        s.path('M640 775H733V512H1030')
        s.tip(1044,512)
        fan(s,(100,395),[(370,310),(370,440)])
        fan(s,(480,395),[(750,310),(750,440)],reverse=True)
        s.dot(920, 670, 27)
        s.dot(1610, 670, 27)
        s.line(947, 670, 1583, 670)
        s.box(100,880,160,60)
        s.box(510,880,160,60)
        s.line(260,910,510,910)
        self.accepted(s)
        s.line(85, 190, 1830, 190)
        self.rejected(s,'thin_divider')

    def test_equipment_parts_and_links(self):
        s = page()
        s.line(225,260,1575,260,w=4)
        for i,kind in enumerate(('home','split','olt','switch')):
            equipment(s,kind,225+450*i,268,1.18)
            if i:
                s.dot(450*i,260,5)
        for i,kind in enumerate(('board','carton','frame','samples','lineSample','model')):
            subject(s,kind,190+300*i,745,1.24)
        self.accepted(s)
        s = page()
        for i,kind in enumerate(('home','split','olt','switch')):
            y = 400 + i*147
            if i:
                s.line(186,y-130,186,y-15,w=3)
            equipment(s,kind,186,y,.74)
        self.accepted(s)

    def test_plates_process_and_number_array(self):
        s = page()
        for x,w,name in [(100,210,'立项'),(310,480,'复核'),(790,660,'交付')]:
            s.box(x,240,w,68,'#EEEEEE' if x!=310 else '#DDDDDD')
            s.text(x+w/2,284,name,a='middle')
        for i in range(4):
            s.box(130,390+i*110,1470,77,'#DDDDDD')
            for j in range(4):
                s.text(252+j*300,442+i*110,str(i*100+j),a='middle')
        self.accepted(s)


if __name__ == '__main__':
    unittest.main()
