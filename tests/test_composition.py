"""Exercise independent relationships, without a predetermined layout or amount of copy."""
from copy import deepcopy
from pathlib import Path
import sys,unittest
from xml.etree import ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from composition import check_evidence, inspect_layout
from studio import inspect, relations, tie_brief
from design_check import assess
from ink import Sheet


def label(key,text,x,y,group='ops'):
    return dict(id=group,key=key,s=text,box=[x,y,x+90,y+30],kind='text',z=28)


class Reading(unittest.TestCase):
    def setUp(self):
        self.q=dict(id='q',question='什么条件下可以跨区排班？',expected='空缺满两周才能征询异地意愿。',
                    groups=['ops'],refs=['l1'],tokens=['两周','跨区'],
                    evidence={'term':'空缺≥两周','act':'可征询跨区意愿'})
        self.u=dict(groups=['ops'],refs=['l1'],encoding='boundary',crop=[80,210,1820,960],
                    relation='空缺的时间条件只适用于征询跨区意愿',
                    geometry=[['nearer',['term','act','other'],0]],
                    geometry_alt=[['within',['field','term','act'],0]])
        self.plan=dict(page='p',version='v',mode='first',author='example',freeze='f',
                       decision='比较按条件查找和按责任查找两种读法的清晰度',
                       intent='排班需求如何处理',claim='空缺时间影响排班选择',gaps=[],
                       units=[self.u],questions=[self.q])
        self.fr=dict(sha256='f',pages={'p':{'l1':'岗位空缺满两周时可征询跨区意愿。'}})
        self.marks=[label('term','空缺≥两周',140,320),label('act','可征询跨区意愿',142,380),
                    label('other','仅限本地',720,340),
                    dict(kind='rect',s='',id='ops',key='field',box=[100,260,850,500]),
                    label('mainTitle',self.plan['claim'],90,100,'_heading')]

    def test_semantics_in_both_views(self):
        for primary in [True,False]:
            inspect(self.plan,self.fr,self.marks,primary)
            for key,value in [('term','空缺＞两周'),('term','空缺两周'),('act','直接跨区排班')]:
                changed=[dict(m,s=value) if m['key']==key else m for m in self.marks]
                with self.assertRaisesRegex(ValueError,'关键表述'):
                    inspect(self.plan,self.fr,changed,primary)
        copied=deepcopy(self.marks)
        copied[0]['id']='_source'
        with self.assertRaisesRegex(ValueError,'正文依据'):
            check_evidence(self.plan,copied)
        report=inspect_layout(copied,self.plan)
        self.assertEqual(report['questions']['q']['header_or_footer_only'],['两周'])

    def test_shift_the_area_or_swap_the_attachment(self):
        shifted=deepcopy(self.marks)
        shifted[0]['box']=label('','',720,260)['box']
        with self.assertRaisesRegex(ValueError,'nearer'):
            inspect(self.plan,self.fr,shifted,True)
        inspect(self.plan,self.fr,shifted,False)
        shifted=deepcopy(self.marks)
        shifted[3]['box'][3]=365
        inspect(self.plan,self.fr,shifted,True)
        with self.assertRaisesRegex(ValueError,'within'):
            inspect(self.plan,self.fr,shifted,False)
        with self.assertRaisesRegex(ValueError,'nearer'):
            relations({'geometry':[['nearer',['term','act','act'],0]]},self.marks)

    def test_no_anchor_substitution_after_pin(self):
        before=deepcopy(self.q)
        self.q['evidence'].pop('term')
        with self.assertRaisesRegex(ValueError,'protected'):
            tie_brief(self.plan,{'p':[before]})
        before.pop('evidence')
        self.assertEqual(tie_brief(self.plan,{'p':[before]}),1)

    def test_measurement_only_for_disambiguation(self):
        a,b,c=label('a','待评估',150,320),label('b','待评估',650,320),label('c','待补依据',650,368)
        empty=inspect_layout([a])
        self.assertEqual(empty,{'closest_lines':None,'repeated_labels':[]})
        self.assertEqual(inspect_layout([a,b,c])['closest_lines'],{'pair':['b','c'],'gap_px':18})
        self.assertEqual(inspect_layout([a,b,c])['repeated_labels'],[['a','b']])
        q=dict(id='check',groups=['ops'],tokens=['5%','待评估'])
        info=inspect_layout([a,b,c,label('x','15%',500,470)],dict(units=[],questions=[q]))['questions']['check']
        self.assertEqual(info['verify_split_or_reworded'],['5%'])
        self.assertEqual(info['multiple_locations'],{'待评估':['a','b']})

    def test_single_supported_statement_requires_no_fake_geometry(self):
        self.u.update(encoding='statement')
        for key in ('geometry','geometry_alt'):del self.u[key]
        self.plan.update(claim='跨区排班')
        self.q.update(tokens=['跨区'],evidence={'only':'空缺满两周才可征询跨区意愿'})
        one=[label('only','空缺满两周才可征询跨区意愿',200,415),label('headline','跨区排班',90,96,'_heading')]
        for mode in [True,False]:
            inspect(self.plan,self.fr,one,mode)
            with self.assertRaisesRegex(ValueError,'纯文字'):
                inspect(self.plan,self.fr,one+[self.marks[3]],mode)
            with self.assertRaisesRegex(ValueError,'纯文字'):
                inspect(self.plan,self.fr,one+[label('extra','重复内容',200,530)],mode)
            with self.assertRaisesRegex(ValueError,'正文依据'):
                inspect(self.plan,self.fr,one[1:],mode)
        self.u.update(encoding='other')
        with self.assertRaisesRegex(ValueError,'text-only'):
            inspect(self.plan,self.fr,one)

    def test_qualitative_without_arrows_or_digits(self):
        s=Sheet()
        s.header('A','协作范围','外部顾问可参与讨论，决议由委员会作出')
        s.group('membership')
        s.text(100,305,'可参加讨论',31,b=True,id='eligible')
        s.text(100,365,'不得参与表决',28,id='restriction')
        s.foot('模拟协作章程')
        q=dict(id='scope',groups=['membership'],tokens=['表决'],evidence={'restriction':'不得参与表决'})
        report=assess(ET.tostring(s.root,encoding='utf-8'),plan=dict(questions=[q],units=[]))
        self.assertFalse(report['review']+report['ink_issues']+report['style_issues'])
        self.assertEqual(report['composition']['questions']['scope']['bound'],['restriction'])
        self.assertNotIn('path',report['native_geometry'])


if __name__=='__main__':unittest.main()
