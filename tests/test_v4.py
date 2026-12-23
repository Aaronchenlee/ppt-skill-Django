"""Exercise the portable command in an empty working directory without site packages."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json, subprocess, sys, unittest
from xml.etree import ElementTree as ET

CLI=Path(__file__).resolve().parents[1]/'scripts'/'ppt.py'
sys.path.insert(0,str(CLI.parent))
from public_design import plan
from arrange import candidates,history_of
from model_rules import check

def sample(**kw):
    rows=[('开放日','延长周末开放时间','覆盖周末客群'),('联票','联合周边博物馆售票','增加跨馆参观'),('讲解','提前开放场次预约','减少现场排队')]
    m=dict(intent='parallel',role='goal',center='改善参观体验',
           items=[dict(title=t,detail=d,outcome=o) for t,d,o in rows])
    m.update(kw)
    return dict(kind='model',title='三类举措可并行推进',model=m)

def rank(p,prior=()):
    return [x['signature'] for x in candidates(plan(p)[0],prior)]

def entry(d,*args,code=0):
    r=subprocess.run([sys.executable,'-IBS','-X','utf8',str(CLI),*args],
                     cwd=d,capture_output=True,encoding='utf-8')
    assert r.returncode==code, (r.stdout+r.stderr)[-850:]
    return json.loads(r.stdout)

def write(d,*pages):
    (d/'input.json').write_text(json.dumps(dict(pages=pages)),encoding='utf-8')

class Choose(unittest.TestCase):
    def test_no_invented_outcomes_or_goals(self):
        self.assertEqual(set(rank(sample(items=['甲','乙','丙'],role='topic'))),
                         {'single/columns','single/orbit','single/fan'})
        with self.assertRaises(ValueError):plan(sample(items=['甲','乙','丙'],layout='outcomes'))
        p=sample(role='topic')
        del p['model']['center']
        self.assertEqual(set(rank(p)),{'single/columns','single/orbit','single/outcomes'})
        for m in ('fan','terrace','pillars'):
            with self.assertRaises(ValueError):plan(sample(role='comparison',layout=m))

    def test_form_matches_role(self):
        self.assertEqual(rank(sample(role='basis'))[0],'single/terrace')
        self.assertEqual(rank(sample(role='scope'))[0],'single/fan')
        self.assertIn('single/pillars',rank(sample(intent='pillars',type='peers')))
        with self.assertRaises(ValueError):plan(sample(intent='dependency',type='peers',role='goal'))
        self.assertEqual(rank(sample(layout='columns'),['single/columns']),['single/columns'])

    def test_previous_legacy_does_not_steal_brief(self):
        draft=dict(kind='brief',title='三方面',mode='并列',center='试点',centerDetail='评分依据',items=['市场','产品','设计'])
        self.assertEqual(plan(draft)[0]['mode'],'compare')
        self.assertEqual(rank(sample())[0],'single/columns')
        self.assertEqual(rank(sample(),['single/columns'])[0],'single/outcomes')
        with self.assertRaises(ValueError):history_of({'wrong':'file'})

    def test_negative_cases(self):
        m=dict(type='cycle',items=[dict(title=t) for t in ['提交申请','复核材料','下周采购']])
        for bad in ('','下月调整预算','本次结果不影响下一轮计划'):
            with self.assertRaises(ValueError):check(dict(m,evidence=bad))
        m=dict(type='funnel',items=[dict(title=t) for t in ['总用户','使用甲应用','使用乙应用']])
        with self.assertRaises(ValueError):check(m,'同一批用户')
        m=dict(type='funnel',items=[dict(title=t,detail=d) for t,d in
               [('报名','报名100人'),('笔试通过','通过180人'),('实操合格','合格230人')]])
        with self.assertRaisesRegex(ValueError,'超过'):check(m,'同一批应试者')

    def test_cli_rejects_before_writing_and_preserves_pages(self):
        with TemporaryDirectory() as work:
            d=Path(work)
            write(d,sample(),sample(type='funnel'),dict(kind='model',title='调查',
                  model=dict(intent='filter',items=[['供给','88%'],['销售','44%'],['客服','22%']])))
            res=entry(d,'plan','input.json',code=2)
            self.assertEqual([r['page'] for r in res['pages'] if 'error' in r],[2,3])
            self.assertIn('冲突',res['pages'][1]['error'])
            self.assertIn('同批',res['pages'][2]['error'])
            run=subprocess.run([sys.executable,'-IBS',str(CLI),'make','input.json','rejected','--lite'],cwd=d,capture_output=True)
            self.assertNotEqual(run.returncode,0)
            self.assertFalse((d/'rejected').exists())

    def test_all_variants_in_isolation(self):
        with TemporaryDirectory() as work:
            d=Path(work)
            page=sample()
            write(d,page)
            entry(d,'make','input.json','run','--alternatives','5','--lite','--pptx')
            def meta(directory):
                return json.loads((d/directory/'preview.json').read_text(encoding='utf-8'))
            info=meta('run')
            choices=info['source']['public_design'][0]['candidates']
            self.assertEqual({v['layouts'][0] for v in choices},{'outcomes','columns','orbit','fan','pillars'})
            self.assertEqual(len({v['svg'] for v in info['pages'][0]}),5)
            for option in choices:
                svg=ET.parse(d/'run'/('P01'+option['candidate']+'.svg'))
                labels=[]
                for j,row in enumerate(page['model']['items']):
                    node=svg.find(".//{*}g[@id='logic0XItem%d']"%j)
                    self.assertIsNotNone(node)
                    content=''.join(''.join(node.itertext()).split())
                    for t in row.values():self.assertIn(t,content)
                    labels.append(node.find('{*}text'))
                    if option['layouts']==['outcomes']:
                        self.assertEqual(len(node.findall("{*}polygon[@fill='url(#logic0XResult)']")),1)
                if option['layouts']==['columns']:
                    self.assertEqual(len({v.get('y') for v in labels}),1)
                    self.assertEqual(len({v.get('x') for v in labels}),3)
            entry(d,'make','input.json','next','--previous','run/preview.json','--lite')
            self.assertEqual(history_of(meta('next')),['single/outcomes'])
            write(d,page,page)
            entry(d,'make','input.json','both','--lite')
            self.assertEqual(history_of(meta('both')),['single/columns','single/outcomes'])

if __name__=='__main__':unittest.main()
