"""Local typography only. No content-specific arrangements."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from fit_content import Group, Line, fit_groups
from layout import width


class MeasuredGroups(unittest.TestCase):
    def test_same_source_changes_axis_and_keeps_all_rows(self):
        groups = [Group(k,[Line(t,28,True,keep=True),Line('下月复审')],pad=8)
                  for k,t in [('a','验证报告'),('b','后续验收责任人')]]
        wide = fit_groups(groups,(80,110,780,110),gap=64)
        tall = fit_groups(groups,(80,110,240,320),gap=64)
        self.assertEqual((wide.axis,tall.axis),('x','y'))
        a,b = wide.boxes
        self.assertLess(a.w,b.w)
        self.assertAlmostEqual(b.x-a.x-a.w,64)
        a,b = tall.boxes
        self.assertEqual(b.y-a.y-a.h,64)
        for plan in (wide,tall):
            for g,box in zip(groups,plan.boxes):
                self.assertEqual(g.key,box.key)
                self.assertEqual([r[2:] for r in box.rows],[(l.text,l.z,l.bold) for l in g.lines])
        with self.assertRaisesRegex(ValueError,'重组'):
            fit_groups(groups,(80,110,240,320),gap=64,axis='x')

    def test_pressure_priority_and_reserved_gaps(self):
        text = '保留检查条件和证据来源'
        groups = [Group(k,[Line(text,24)],priority=p,pad=6)
                  for k,p in [('a',1),('b',3),('c',1)]]
        plan = fit_groups(groups,(10,20,640,165),gap=[72,34],axis='x')
        a,b,c = plan.boxes
        self.assertGreater(b.w,a.w)
        self.assertAlmostEqual(a.w,c.w)
        self.assertAlmostEqual(b.x-a.x-a.w,72)
        self.assertAlmostEqual(c.x-b.x-b.w,34)
        self.assertLessEqual(c.x+c.w,650.000001)
        for box in plan.boxes:
            self.assertEqual(''.join(r[2] for r in box.rows),text)
            self.assertLessEqual(box.h,165)
            for x,y,t,z,bold in box.rows:
                self.assertEqual(x,box.x+6)
                self.assertLessEqual(width(t,z,bold),box.w-12)
                self.assertLess(y,box.y+box.h)

    def test_physical_width_not_character_or_row_limit(self):
        groups = [Group(k,[Line(t,25,True,True)]) for k,t in [('i','iiii'),('w','WWWW')]]
        i,w = fit_groups(groups,(0,0,400,50)).boxes
        self.assertAlmostEqual(w.w-i.w,width('WWWW',25,True)-width('iiii',25,True))
        text = '根据现场核对结果决定后续处理方式并记录完成时间'
        rows = fit_groups([Group('g',[Line(text)])],(0,0,110,330)).boxes[0].rows
        self.assertGreater(len(rows),3)
        self.assertEqual(''.join(r[2] for r in rows),text)
        for line in (Line(text,keep=True),Line('SKU-20261120-A')):
            with self.assertRaisesRegex(ValueError,'重组'):
                fit_groups([Group('g',[line])],(0,0,110,330))

    def test_exact_wrapped_fit(self):
        groups = [Group(k,[Line('测试语句',20)]) for k in 'ab']
        w = 2*(width('测试',20)+4)
        plan = fit_groups(groups,(0,0,w,56),axis='x')
        self.assertEqual([len(b.rows) for b in plan.boxes],[2,2])
        self.assertAlmostEqual(sum(b.w for b in plan.boxes),w)

    def test_invalid_inputs_and_insufficient_height(self):
        g = Group('a',[Line('复核')])
        b = Group('b',[Line('交接')])
        for groups,gap in [([g,g],0),([g,b],-1),([g,b],[]),([g,b],float('nan')),
                           ([Group('g',[Line('')])],0),([Group('g',g.lines,priority=0)],0)]:
            with self.assertRaises(ValueError):
                fit_groups(groups,(0,0,300,100),gap=gap)
        with self.assertRaisesRegex(ValueError,'重组'):
            fit_groups([g,b],(0,0,300,30))


if __name__=='__main__':
    unittest.main()
