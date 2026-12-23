"""Offline contract tests for choosing, joining and exporting semantic diagrams."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
import zipfile
from xml.etree import ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
CLI=ROOT/'scripts'/'ppt.py'
sys.path.insert(0,str(CLI.parent))
from model_input import CATALOG, JOINS, name, normalize, route
from public_design import plan


def cli(*args,cwd=None):
    reply=subprocess.run([sys.executable,'-I','-S','-B','-X','utf8',str(CLI),*map(str,args)],
                         capture_output=True,encoding='utf-8',cwd=cwd,check=False)
    if reply.returncode:raise AssertionError((reply.stdout+reply.stderr)[-800:])
    return json.loads(reply.stdout)


class Models(unittest.TestCase):
    def test_catalog_matches_factories(self):
        from model_cycles import KINDS as cycles
        from model_spatial import KINDS as spatial
        from model_paths import KINDS as paths
        from brief_input import _MODES
        from model_peers import KINDS as peers
        kinds={**cycles,**spatial,**paths,**peers}
        self.assertEqual(set(CATALOG),set(kinds)|set(_MODES))
        for code,span in kinds.items():
            self.assertEqual(span,CATALOG[code][1:3])
        self.assertTrue(all(name(k)==k for k in CATALOG))

    def test_older_diagram_is_kept(self):
        self.assertFalse(route(dict(kind='diagram',relation='闭环',draw=[])))
        self.assertEqual(plan(dict(kind='auto',relation='矩阵'))[0]['kind'],'matrix')
        self.assertFalse(route(dict(kind='brief',mode='hub')))
        self.assertEqual(name('四象限'),'matrix')

    def test_reject_ambiguous_or_lost_evidence(self):
        m={'type':'feedback','items':['发出','返回']}
        for case in [dict(model=m,models=[m,m]),dict(models=[m,m,m],join='transition'),
                     dict(model=m,join='parallel'),dict(model=m,railTitle='缺证据'),
                     dict(models=[m,m],join='overview'),dict(model=m,case={}),
                     dict(model=dict(m,axes=['收益','成本'])),dict(model=dict(m,draw=[1,2])),
                     dict(model=dict(type='matrix',items=['甲','乙','丙','丁'])),
                     dict(model=dict(m,items=['接收'])),dict(model=m,unknown='不能被忽略')]:
            with self.assertRaises(ValueError):normalize(dict(title='关系',**case))

    def test_business_aliases(self):
        p=normalize({'标题':'处理授权取决于两项条件','主图':{'类型':'双飞轮',
                     '左环':['服务改进','缩短响应时间'],'右环':'能力沉淀','调节器':'成本控制'},
                     '侧栏':[['对照','交付周期']],'底座':['订单台账']})
        self.assertEqual(p['models'][0]['type'],'dual_flywheel')
        self.assertEqual(p['models'][0]['center']['title'],'成本控制')
        self.assertEqual(p['rail'][0]['detail'],'交付周期')
        p=normalize({'kind':'model','title':'口径','type':'compare','center':'期间',
                     'items':[['甲','本期'],['乙','上期']]})
        self.assertEqual(p['models'][0]['items'][0]['detail'],'本期')

    def test_legacy_mechanism(self):
        p=normalize({'kind':'diagram','title':'门票调价必须兼顾复购和收益',
                     'survey':{'stats':[['7%','使用年票']],'scope':'仅成年会员','source':'模拟'},
                     'mechanism':{'value':'复购','risk':'收入','governor':['调价','定价组','按月复审']},
                     'platform':{'heading':'依据','items':['会员购买记录','入园数据']},
                     'issues':[['年票','核算边际收入']],'case':{'fact':'试点','return':'试行新票价'}})
        self.assertEqual(p['models'][0]['center']['subtitle'],'定价组')
        self.assertEqual(p['case']['benefit'],'试行新票价')
        self.assertEqual(p['foot'],'模拟')

    def test_every_guide_is_a_valid_semantic_input(self):
        rows=cli('guide',*CATALOG)
        proposals=[plan(row['example']['pages'][0])[0] for row in rows]
        self.assertEqual([p['models'][0]['type'] for p in proposals],list(CATALOG))

    def test_seed_is_data_only_and_never_overwrites(self):
        with TemporaryDirectory() as work:
            f=Path(work)/'input.json'
            result=cli('guide','交集','逻辑树','--join','transition','--out',f,cwd=work)
            self.assertEqual(result['pages'],1)
            initial=f.read_bytes()
            page=json.loads(initial)['pages'][0]
            self.assertEqual(page['join'],'transition')
            self.assertEqual([m['type'] for m in page['models']],['venn','tree'])
            self.assertNotIn('draw',page)
            with self.assertRaises(AssertionError):
                cli('guide','反馈','--out',f,cwd=work)
            self.assertEqual(f.read_bytes(),initial)
            cli('make',f,'preview','--pptx','--lite',cwd=work)

    def test_bundled_combinations_in_isolation(self):
        with TemporaryDirectory() as work:
            d=Path(work)
            src=ROOT/'assets'/'models.json'
            pages=[normalize(p) for p in json.loads(src.read_text('utf-8'))['pages']]
            kinds={m['type'] for p in pages for m in p['models']}
            self.assertFalse({k for k,v in CATALOG.items() if v[0]!='classic'}-kinds)
            self.assertEqual({p['join'] for p in pages if len(p['models'])>1},set(JOINS))
            out=cli('make',src,'out','--pptx','--lite',cwd=d)
            self.assertEqual(out['pages'],len(pages))
            self.assertEqual(out['writer'],'lite')
            with zipfile.ZipFile(d/'out'/'deck.pptx') as deck:
                for n,page in enumerate(pages,1):
                    audit=json.loads((d/'out'/f'P{n:02d}A.json').read_text('utf-8'))['brief']
                    for j in range(len(page['models'])):
                        zone=audit['regions'][f'logic{j}X']
                        self.assertGreater(min(zone['gradients'],zone['texts'],zone['structure']),0)
                    xml=ET.fromstring(deck.read(f'ppt/slides/slide{n}.xml'))
                    self.assertTrue(xml.findall('.//{*}gradFill'))
                    self.assertFalse(xml.findall('.//{*}pic'))
                self.assertTrue(any(json.loads(pg.read_text('utf-8'))['brief']['centers']
                                    for pg in (d/'out').glob('P*A.json')))

if __name__=='__main__':
    unittest.main()
