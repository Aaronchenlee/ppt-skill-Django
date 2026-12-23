"""Peer layout contract. Every shape and label remains native and local."""
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from ink import Sheet
from model_peers import draw, LAYOUTS
from ppt import check_svg
from visual_gate import require_diagram


def sample(layout,n=3,rich=True):
    names=['服务校准','综合评测','跟踪改进','区域协作','持续交付']
    icons=['quality','diagnosis','review','collaboration','value']
    items=[dict(title=t) for t in names[:n]]
    m=dict(type='peers',layout=layout,items=items)
    if rich:
        m['center']=dict(title='履约标准')
        for i,it in enumerate(items):
            it.update(detail='核对各项口径',outcome='减少争议',icon=icons[i])
    return m


class Peers(unittest.TestCase):
    def check(self,m,rect=(88,250,1744,540),theme='ict'):
        sheet=Sheet(theme)
        draw(sheet,m,rect,'map')
        blob=ET.tostring(sheet.root,encoding='utf-8')
        require_diagram(blob,'peers')
        marks=check_svg(blob,theme,False)[1]
        x,y,w,h=rect
        content,heads={},{}
        found=False
        for record in marks:
            name=record['id']
            if not name.startswith('map'):continue
            l,t,r,b=record['box']
            self.assertTrue(x-1<=l<=r<=x+w+1 and y-1<=t<=b<=y+h+1,record)
            self.assertNotIn(record['kind'],['image','line','rect'])
            if record['kind']=='text':
                self.assertGreaterEqual(record['z'],22)
                content[name]=content.get(name,'')+record['s']
                heads.setdefault(name,((l+r)/2,(t+b)/2))
        for el in sheet.root.iter():
            found=found or el.get('fill','').startswith('url(#map')
        self.assertTrue(found)
        for i,it in enumerate(m['items']):
            self.assertEqual(content['mapItem'+str(i)],''.join(it.get(k,'') for k in
                ('title','detail','outcome')).replace('\n',''))
        self.assertEqual(content.get('mapCenter',''),''.join(m.get('center',{}).get(k,'')
                        for k in ('title','subtitle','detail')).replace('\n',''))
        return [heads['mapItem'+str(i)] for i in range(len(m['items']))]

    def test_equal_rows_or_mirrored_triangle(self):
        for layout in LAYOUTS:
            with self.subTest(layout=layout):
                m=sample(layout)
                for row in m['items']:del row['icon']
                pts=self.check(m)
                if layout=='orbit':
                    self.assertAlmostEqual(pts[0][0],960,delta=4)
                    self.assertAlmostEqual(pts[1][1],pts[2][1],delta=3)
                    self.assertAlmostEqual((pts[1][0]+pts[2][0])*.5,960,delta=4)
                    self.assertLess(pts[0][1],pts[1][1])
                else:
                    self.assertLess(max(y for x,y in pts)-min(y for x,y in pts),4)
                    self.assertAlmostEqual((pts[0][0]+pts[2][0])*.5,pts[1][0],delta=4)

    def test_counts_profiles(self):
        for layout in LAYOUTS:
            for n in range(2,6):
                for theme,rect,rich in [('ict',(88,230,1744,638),True),('bnc',(90,225,895,458),False),
                                        ('stage',(90,240,1172,530),True),('strategy',(89,230,910,458),False)]:
                    with self.subTest(layout=layout,n=n,theme=theme):
                        self.check(sample(layout,n,rich),rect,theme)

    def test_longer_phrases_with_common_theme(self):
        for layout in LAYOUTS:
            with self.subTest(layout=layout):
                m=sample(layout)
                m['items'][0]['detail']='统一营业时段与配送范围，安排值班交接'
                m['items'][1]['detail']='复核周转差异\n排查缺货原因'
                m['items'][2]['outcome']='减少跨店调货等待时间'
                m['center']={'title':'三种履约方式共用客户承诺'}
                self.check(m,(88,260,1744,476))

    def test_compressed_high_density_region(self):
        for layout in LAYOUTS:
            with self.subTest(layout=layout):
                m=sample(layout)
                m['center']={'title':'服务战略'}
                for i,it in enumerate(m['items']):
                    it.update(title='校准服务受理标准',detail='对照同类工单的受理情况，识别影响响应时间的关键障碍',
                               outcome='降低首次响应等待时长')
                self.check(m,(88,322,1744,420))

    def test_abort_without_mutation(self):
        for layout in LAYOUTS:
            with self.subTest(layout=layout):
                m=sample(layout)
                s=Sheet()
                m['items'][0]['detail']='unbreakable'*300
                before=ET.tostring(s.root)
                with self.assertRaises(ValueError):draw(s,m,(80,260,830,470),'over')
                self.assertEqual(ET.tostring(s.root),before)


if __name__=='__main__':
    unittest.main()
