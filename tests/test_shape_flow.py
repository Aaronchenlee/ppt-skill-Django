"""Geometry changes, semantics stay fixed. Synthetic inputs only."""
import sys, unittest
from pathlib import Path
from xml.etree import ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from arrow_audit import require_clear
from flow import _build, _check_graph
from ink import Sheet
from native import preflight

def job(names):
    f=Sheet().group('matrix').flow()
    for name in names:f.node(name)
    return f

def mark(name,x,y,w=120,h=46):
    return dict(key=name,kind='text',id='matrix',box=(x-w/2,y-h/2,x+w/2,y+h/2))

def route(plan,*marks):
    return _build(plan.spec,'matrix',marks)

def forms(r):
    return [node.get('data-flow-form') for node in r.s.g if node.get('data-flow-form')]

class ShapeSelection(unittest.TestCase):
    def test_gap_direction_and_purpose(self):
        f=job('ab').send('a','b','转交')
        for x,y,form in [(450,500,'chevron'),(680,500,'block'),(680,375,'curve')]:
            r=route(f,mark('a',250,500),mark('b',x,y))
            self.assertEqual(forms(r),[form])
        for purpose,expected in [('stage','band'),('advance','sweep')]:
            f=job('ab').send('a','b','进入下一阶段',purpose=purpose,when='达标')
            r=route(f,mark('a',250,500),mark('b',780,500))
            self.assertEqual(forms(r),[expected])

    def test_order_independent_labels_and_stagger(self):
        f=job('abc').split('a',{'c':'第二片区','b':'第一片区'},'分派',mode='all')
        for x,expect in [(780,['fan']),(1020,['curve','curve'])]:
            r=route(f,mark('a',200,500),mark('b',780,340),mark('c',x,660))
            self.assertEqual(forms(r),expect)
            self.assertEqual([t.text for t in r.s.g if t.tag=='text'],['第一片区','第二片区'])

    def test_retry_restores_shapes_labels_and_paints(self):
        # Lower branch would collide with a note in the arc's reserved area.
        # Aligned individual rows do not compete with it.
        f=job('abc').split('a',{'b':'人员','c':'物料'},'同步检查',mode='all')
        r=route(f,mark('a',225,540),mark('b',830,320),mark('c',830,760),mark('note',530,600,48,28))
        self.assertEqual(forms(r),['block','block'])
        self.assertEqual(len(r.label_boxes),2)
        self.assertEqual(len(r.paints),1)
        self.assertEqual(len(r.parts),4)
        self.assertEqual([t.text for t in r.s.g if t.tag=='text'],['人员','物料'])

    def test_merge_condition_uses_common_axis(self):
        for axis,a,b,c in [('x',(250,350),(250,650),(586,500)),
                           ('y',(300,270),(1240,270),(880,515))]:
            f=job('abc').merge(['a','b'],'c','受理',when='其中一项获批',mode='any',axis=axis)
            r=route(f,mark('a',*a),mark('b',*b),mark('c',*c))
            self.assertEqual(forms(r),['funnel'])
            x,y,u,v=r.label_boxes[0]
            self.assertAlmostEqual((y+v)/2 if axis=='x' else (x+u)/2,c[axis=='x'])
        with self.assertRaisesRegex(ValueError,'对齐'):
            route(f,mark('a',300,240),mark('b',1240,470),mark('c',880,740))

    def test_return_geometry_chooses_room_and_respects_explicit_side(self):
        for axis,a,b,k in [('x',(210,870),(1220,870),1),('y',(1580,310),(1580,860),0)]:
            f=job('ab').send('a','b','受理',axis=axis).back('b','a','撤回',when='需补正')
            r=route(f,mark('a',*a),mark('b',*b))
            self.assertEqual(forms(r),['block','return'])
            self.assertLess(r.label_boxes[0][k],a[k])
        f=job('ab').send('a','b','受理').back('b','a','补正',when='有误',side='top')
        r=route(f,mark('a',320,540),mark('b',1000,540))
        self.assertLess(r.label_boxes[0][1],540)

    def test_automatic_return_avoids_notes(self):
        f=job('ab').send('a','b','受理').back('b','a','修订',when='有误')
        r=route(f,mark('a',320,525,50),mark('b',1000,525,50),mark('note',600,683,200,56))
        self.assertLess(r.label_boxes[0][1],525)
        self.assertEqual(forms(r),['block','return'])
        self.assertEqual(len(r.paints),2)

    def test_no_silent_lines_or_missing_conditions(self):
        with self.assertRaisesRegex(ValueError,'条件'):
            route(job('ab').send('a','b','受理',when='审核完成方可转移'),mark('a',210,510),mark('b',420,510))
        with self.assertRaisesRegex(ValueError,'临界值'):
            _check_graph(job('abc').split('a',{'b':'＜7％','c':'＞7%'},'分级',mode='one').spec)
        with self.assertRaisesRegex(ValueError,'legacy_flow'):
            require_clear(b'<svg><g><path data-flow-part="line" d="M0 0 L50 0"/></g></svg>')

    def test_illustration_arrows_also_stay_whole(self):
        s=Sheet().group('figure')
        s.arrow(200,600,520,600)
        s.curve(1250,560,800,720,head=True)
        self.assertEqual([e.tag for e in s.g],['polygon','path'])
        self.assertTrue(all(e.get('fill','').startswith('url(#') and not e.get('stroke') for e in s.g))
        self.assertEqual(preflight(ET.tostring(s.root,encoding='utf-8'))['geometry']['path'],2)

if __name__=='__main__':unittest.main()
