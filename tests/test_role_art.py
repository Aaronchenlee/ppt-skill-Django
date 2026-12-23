"""Subject figures stay within the current layout slot in both export modes."""
from io import BytesIO
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from ink import Sheet
from role_art import KINDS, infer, paint
from ppt import check_svg
from lite import slide


def figures(w, h, profile='ict'):
    s = Sheet(profile)
    s.header('01', '', '按可见对象分配职责')
    slots = {}
    for i, name in enumerate(KINDS):
        x, y = 280.3+450*(i % 4), 306.6+275*(i//4)
        g = s.group(name).g
        paint(s, name, x, y, w, h)
        assert s.g is g
        slots[name] = x-w/2, y-h/2, x+w/2, y+h/2
    return ET.tostring(s.root), slots


class Subjects(unittest.TestCase):
    def test_match(self):
        for label, key in [('部门负责人','person'),('开发者构建产品','person'),
                           ('Agent承担流程执行','agent'),('重组产品团队','team'),('一线人员','team'),
                           ('培育新一代智能体','agent'),('AI Agent','agent'),('企业数据平台','platform'),
                           ('财务数据','data'),('审批流程','process'),('访问权限','shield'),('经营目标','target'),
                           ('净利润','finance'),('新产品','product'),('通信网络','network'),('集团总部','building')]:
            self.assertEqual(infer(label), key)
        self.assertEqual(infer('集团和团队协作','unknown'), 'unknown')
        self.assertEqual(infer('员工与智能体'), '')
        self.assertEqual(infer('RETAIL'), '')
        self.assertEqual(infer('不明对象','person'), 'person')

    def test_small_slots_and_gradients(self):
        for profile in ('ict','bnc','stage','strategy'):
            for w,h in ((14,14),(72,42),(100,151),(225,169)):
                raw, slots = figures(w,h,profile)
                _, items, _ = check_svg(raw,profile,False)
                for obj in items:
                    if obj['id'] not in slots:
                        continue
                    l,t,r,b = slots[obj['id']]
                    x,y,u,v = obj['box']
                    self.assertGreaterEqual(min(x-l,y-t,r-u,b-v),-.025,obj['id'])
                    if obj['kind']=='text':
                        self.assertEqual(obj['s'],'AI')
                        self.assertGreaterEqual(obj['z'],22)
                ppt = ET.fromstring(ET.tostring(slide(raw)[0]))
                self.assertFalse(ppt.findall('.//{*}pic'))
                for group in ppt.findall('.//{*}grpSp'):
                    if group[0][0].get('name') in slots:
                        self.assertTrue(group.findall('.//{*}gradFill'))

    def test_native(self):
        try:
            from native import build
            import pptx
        except ImportError:
            self.skipTest('optional enhanced mode')
        raw, slots = figures(200,160)
        _, marks, _ = check_svg(raw,'ict',False)
        out, _ = build([(raw,marks)])
        with ZipFile(BytesIO(out)) as z:
            doc = ET.fromstring(z.read('ppt/slides/slide1.xml'))
        self.assertFalse(doc.findall('.//{*}pic'))
        self.assertEqual([g[0][0].get('name') for g in doc.findall('.//{*}grpSp')
                          if not g[0][0].get('name').startswith('_')], list(slots))
        self.assertGreater(len(doc.findall('.//{*}gradFill')), len(slots))

    def test_repeated_and_bad_slot(self):
        s = Sheet().group('role')
        for args in [('x',200,300,50,50),('team',200,300,-5,50),
                     ('target',-1,130,45,45),('target',1919,240,24,24),
                     ('agent',400,float('nan'),50,50)]:
            with self.assertRaises(ValueError):
                paint(s,*args)
        self.assertEqual(len(s.g),0)
        paint(s,'agent',240,330,150,100)
        n = len(s.defs)
        paint(s,'agent',480,330,150,100)
        self.assertEqual(len(s.defs),n)
        check_svg(ET.tostring(s.root), 'ict', False)


if __name__ == '__main__':
    unittest.main()
