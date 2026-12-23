"""Real business routes, graph constraints, text bounds and geometrical replay."""
from pathlib import Path
import sys,unittest
from xml.etree import ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from flow import _build,_check_graph,validate
from ink import Sheet
from connectors import bus
from design_check import assess
from proof import Press
from native import preflight

def scene(nodes):
    f=Sheet().group('flow').flow()
    for n in nodes:f.node(n)
    return f

def box(n,x,y,k='text',w=120,h=42):
    return dict(id='flow',key=n,kind=k,box=[x-w/2,y-h/2,x+w/2,y+h/2])

def draw(f,marks):
    return _build(f.spec,'flow',marks)

def heads(group):
    return [e for e in group if e.get('data-flow-part')=='shape'
            for _ in range(int(e.get('data-flow-tips')))]

class Decisions(unittest.TestCase):
    def test_boundaries(self):
        for cond,ok in [(('数量≤200件','数量>200件'),True),(('<5%','>=5％'),True),
                        (('≤7%','≥7.0%'),False),(('<90天','>90天'),False),
                        (('直销','直销'),False),(('','其他'),False)]:
            f=scene('abc').split('a',dict(zip('bc',cond)),'按范围分派',mode='one')
            if ok:_check_graph(f.spec)
            else:
                with self.assertRaises(ValueError):_check_graph(f.spec)

    def test_no_duplicate_arrivals_or_exits(self):
        for f in (scene('abc').send('a','c','提交').send('b','c','复核'),
                  scene('abc').send('a','b','受理').send('a','c','会签'),
                  scene('ab').send('a','b','归属'),scene('ab').send('a','a','提交')):
            with self.assertRaises(ValueError):_check_graph(f.spec)

    def test_unsatisfiable_join_and_mismatched_conditions(self):
        f=scene('abcde').split('a',{'b':'独立','c':'联合'},'分类',mode='one')
        f.send('c','d','复核').merge(['d','b'],'e','备案',mode='all',when='两项均通过')
        with self.assertRaisesRegex(ValueError,'互斥'):_check_graph(f.spec)
        for mode,when in [('any','两项均通过'),('all','任一获批'),('any','')]:
            bad=scene('abc').merge(['a','b'],'c','结算',mode=mode,when=when)
            with self.assertRaises(ValueError):_check_graph(bad.spec)

    def test_return_only_to_real_upstream(self):
        for a,b,t in [('b','c','退件'),('b','a',''),('a','b','材料不全')]:
            f=scene('abc').split('a',{'b':'一部','c':'二部'},'并发',mode='all')
            f.back(a,b,'重办',when=t)
            with self.assertRaises(ValueError):_check_graph(f.spec)

    def test_keeps_distinct_actions_separate(self):
        f=scene('abcd').send('a','c','归档').send('b','d','复核')
        marks=[box('a',250,400),box('b',250,680),box('c',1280,405),box('d',1280,680)]
        r=draw(f,marks)
        self.assertEqual(len(heads(r.s.g)),2)
        self.assertTrue(all('Q' not in e.get('d','') for e in r.s.g))

    def test_shared_row_forms_one_tee_without_duplicate_curves(self):
        for join in [True,False]:
            a,j=bus((200,400),[(800,400),(800,630)],400,join)
            self.assertEqual(j,[(400,400)])
            self.assertEqual([len(p) for p,h in a],[2,2,3])
            self.assertEqual(sum(int(h) for p,h in a),1 if join else 2)

    def test_avoid_incidental_text_and_art(self):
        f=scene('ab').send('a','b','受理')
        for k in ('text','circle','path'):
            with self.assertRaisesRegex(ValueError,'risk'):
                draw(f,[box('a',250,500),box('b',1440,500),box('risk',810,500,k)])
        with self.assertRaisesRegex(ValueError,'条件比'):
            f=scene('ab').send('a','b','受理',when='条件超过交接直段可用空间')
            draw(f,[box('a',250,500),box('b',500,500)])

    def test_crossing_and_overcrowded_branches(self):
        f=scene('abcd').send('a','b','受理').send('c','d','核验',axis='y')
        with self.assertRaisesRegex(ValueError,'交叉'):
            draw(f,[box('a',250,500),box('b',1350,500),box('c',700,250),box('d',700,800)])
        with self.assertRaises(ValueError):
            bus((100,280),[(500,280),(500,295)],220)

    def test_top_down_three_arms_and_exterior_return(self):
        f=scene('abcde').split('a',{'b':'甲组','c':'乙组','d':'丙组'},'分发',mode='all',axis='y')
        f.merge(['b','c','d'],'e','发布',mode='all',when='全部就绪',axis='y')
        f.back('e','a','退回',when='资料不齐',side='left')
        r=draw(f,[box('a',900,260),box('b',500,560),box('c',900,560),box('d',1300,560),box('e',900,860)])
        self.assertEqual(len(heads(r.s.g)),5)
        self.assertEqual([a.text for a in r.s.g if a.tag=='text'],['甲组','乙组','丙组','全部就绪','资料不齐'])

    def test_two_groups_with_crossed_routes(self):
        s=Sheet()
        for key,a,b,x,y,u,v,axis in [('first','a','b',270,550,1490,550,'x'),
                                    ('other','c','d',850,300,850,865,'y')]:
            s.group(key)
            s.text(x,y,'受理',id=a)
            s.text(u,v,'处理',id=b)
            s.flow().node(a).node(b).send(a,b,'处理',axis=axis).draw()
        with Press() as p,self.assertRaisesRegex(ValueError,'不同流程发生交叉'):
            p.draw(ET.tostring(s.root,encoding='utf-8'))

    def test_review_real_bounds_and_detect_move(self):
        s=Sheet('ict')
        s.header('02','计划管理','两项复核通过后，项目办公室发布任务书','计划与预算分别复核，两项缺一不可。')
        s.group('work')
        f=s.flow()
        for k,x,y,role,action in [
              ('a',265,552,'业务部门','提交草案'),('b',878,375,'计划负责人','复核进度'),
              ('c',878,715,'预算负责人','复核预算'),('d',1540,552,'项目办公室','发布任务书')]:
            s.text(x,y-10,role,30,b=True,a='middle',id=k)
            s.text(x,y+32,action,27,a='middle',id=k+'2')
            f.node(k,k,k+'2')
        f.split('a',{'b':'计划复核','c':'预算复核'},'并行送审',mode='all')
        f.merge(['b','c'],'d','发布',mode='all',when='两项均通过').draw()
        self.assertEqual([e.get('data-flow-edge') for e in heads(s.g)],['0','0','1'])
        self.assertTrue(all(e.tag=='path' and e.get('d').endswith('Z') and
                            e.get('fill').startswith('url(#') and not e.get('stroke') for e in heads(s.g)))
        self.assertEqual(heads(s.g)[-1].get('data-flow-form'),'funnel')
        s.foot('示例流程')
        svg=ET.tostring(s.root,encoding='utf-8')
        with Press() as p:_,_,marks,issues=p.draw(svg)
        self.assertFalse(issues)
        self.assertEqual(preflight(svg)['geometry']['path'],len([e for e in s.root.iter() if e.get('data-flow-part')=='shape']))
        self.assertFalse(assess(svg)['style_issues'])
        with self.assertRaisesRegex(ValueError,'重新计算路径'):
            validate(svg.replace(b'data-flow-part="shape"',b'stroke="#999999" data-flow-part="shape"',1),marks)
        with self.assertRaisesRegex(ValueError,'渐变'):
            validate(svg.replace(b'stop-opacity="0.12"',b'stop-opacity="0.6"',1),marks)
        with self.assertRaisesRegex(ValueError,'重新计算路径'):
            validate(svg,[dict(m,box=[1430,527,1610,584]) if m['key']=='d' else m for m in marks])

if __name__=='__main__':unittest.main()
