"""Exercise relation fitting without an office installation or plugged-in fonts."""
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from ink import Sheet
from logic_blocks import paint, MODES
from ppt import check_svg
from visual_gate import require_diagram


def _items(mode,n):
    result=[]
    for i in range(n):
        item=dict(title='任务'+str(i+1),detail='由项目团队复核' if i%2 else '由授权代表审核')
        if i%3==0:
            item['art']='team'
        elif i%3==1:
            item['icon']='access'
        if mode=='formula':
            item.update(value=f'{i+1}万元',op='+' if i else '')
        result.append(item)
    return result


class Relations(unittest.TestCase):
    def test_responsive_diagrams(self):
        for mode in MODES:
            for short in (False,True):
                n=2 if mode=='change' else 3 if short else 6
                box=(108,320,1000,335) if short else (88,238,1700,632)
                profile='ict' if short else 'bnc'
                for alt in (False,True):
                    with self.subTest(mode=mode,short=short,alt=alt):
                        items=_items(mode,n)
                        s=Sheet(profile)
                        paint(s,mode,box,'复核责任',items,alt)
                        raw=ET.tostring(s.root,encoding='utf-8')
                        require_diagram(raw,mode)
                        marks=check_svg(raw,profile,False)[1]
                        x,y,w,h=box
                        self.assertTrue(any('url(#' in e.get('fill','') for g in s.root
                                            if g.get('id','').startswith('logic') for e in g))
                        for m in marks:
                            if m['id']=='_paper':
                                continue
                            l,t,r,b=m['box']
                            self.assertTrue(l>=x-2 and t>=y-2 and r<=x+w+2 and b<=y+h+2,m)
                            self.assertTrue(m['id'].startswith('logic'))
                            self.assertNotIn(m['kind'],('line','image'))
                        labels=[m for m in marks if m['kind']=='text']
                        for i,item in enumerate(items):
                            printed=''.join(m['s'] for m in labels if m['id']=='logicItem'+str(i))
                            for k in ('title','detail','value'):
                                self.assertIn(item.get(k,''),printed)
                        if mode=='formula':
                            ops=[m for m in labels if m['s']=='+']
                            self.assertEqual(len(ops),n-1)
                            numbers=[m for m in labels if '万元' in m['s']]
                            self.assertEqual(len({m['box'][1] for m in ops+numbers}),1)

    def test_nested_blocks_unique_ids(self):
        for profile in ('stage','strategy'):
            s=Sheet(profile)
            for j,mode in enumerate(('support','change')):
                paint(s,mode,(100,180+380*j,1680,350),'交付责任',_items(mode,2))
            root=ET.fromstring(ET.tostring(s.root))
            ids=[e.get('id') for e in root.findall('.//*[@id]')]
            self.assertEqual(len(ids),len(set(ids)))
            self.assertIn('logic2Center',ids)
            self.assertIn('logic2Join',ids)
            check_svg(ET.tostring(s.root,encoding='utf-8'),profile,False)

    def test_no_decoration_for_unrelated_terms(self):
        s=Sheet()
        rows=[dict(title='常规请求',detail='按原规则办理'),
              dict(title='超授权额度',detail='交上级核定')]
        paint(s,'branch',(100,240,1140,360),'请求分级',rows)
        for i in range(2):
            group=s.root.find(f"./g[@id='logicItem{i}']")
            self.assertEqual(sum(e.tag=='polygon' for e in group),1)
            self.assertEqual(sum(e.tag=='path' for e in group),0)

    def test_reject_invalid_inputs_without_mutating_sheet(self):
        s=Sheet()
        before=ET.tostring(s.root)
        for mode,it in [('change',_items('change',3)),
                        ('formula',_items('compare',2)),
                        ('branch',[dict(title='常规'),dict(title='例外')]),
                        ('support',[dict(title='甲',art='unknown'),dict(title='乙')]),
                        ('spread',[dict(title='超宽度'*150),dict(title='类目')])]:
            with self.assertRaises(ValueError):
                paint(s,mode,(100,280,1020,340),'运营规则',it)
            self.assertEqual(ET.tostring(s.root),before)


if __name__=='__main__':
    unittest.main()
