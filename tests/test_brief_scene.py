"""End-to-end checks using the actual, dependency-free entry point."""
import json, os, sys, subprocess, tempfile, unittest
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from public_design import plan
from ppt import check_svg
from compose import diagram
from frame import load, guard
from brief_scene import lines


class Joint(unittest.TestCase):
    def run_cli(self, folder, spec, dest, *flags):
        env = dict(os.environ, PATH='', PYTHONUTF8='1')
        res = subprocess.run([sys.executable, '-I', '-S', '-B', '-X', 'utf8',
                              str(ROOT/'scripts/ppt.py'), 'make', str(spec), dest, '--pptx', *flags],
                             cwd=folder, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             encoding='utf-8', timeout=75)
        self.assertEqual(res.returncode,0,res.stderr)
        return Path(folder)/dest

    def test_all_relations_editable(self):
        with tempfile.TemporaryDirectory() as folder:
            for sample in ['brief','brief_modes']:
                spec=ROOT/'assets'/(sample+'.json')
                out=self.run_cli(folder,spec,sample,'--variant','B')
                facts=load(spec)['pages']
                status=load(out/'deck.checks.json')
                self.assertEqual(status['mode'],'lite')
                self.assertEqual(len(status['brief']),len(facts))
                with ZipFile(out/'deck.pptx') as z:
                    self.assertIsNone(z.testzip())
                    for i,p in enumerate(facts,1):
                        doc=ET.fromstring(z.read('ppt/slides/slide%d.xml'%i))
                        self.assertFalse(doc.findall('.//{*}pic'))
                        self.assertGreater(len(doc.findall('.//{*}gradFill')),0)
                        a,b=[(out/f'P{i:02d}{v}.svg').read_bytes() for v in 'AB']
                        self.assertNotEqual(a,b)
                        self.assertEqual(load(out/f'P{i:02d}A.json')['brief']['mode'],p['mode'])
                        self.assertCountEqual([e.text for e in guard(b).findall('.//{*}text')],
                                              [e.text for e in doc.findall('.//{*}t')])

    def test_reflow_long_change_and_missing_evidence(self):
        p=load(ROOT/'assets/brief.json')['pages'][0]
        p['case'].update(before='区域中心和门店分别下达服务指令',
                         after='同一工单经总部复核后再分派给属地团队')
        p['case'].pop('rows')
        p['keep']+=['区域中心和门店','经总部复核后']
        p['sources']=[['复核','M4','2–4']]
        with tempfile.TemporaryDirectory() as folder:
            spec=Path(folder)/'facts.json'
            spec.write_text(json.dumps(dict(pages=[p])),encoding='utf-8')
            out=self.run_cli(folder,spec,'reflow')
            svg=(out/'P01A.svg').read_bytes()
            root=guard(svg)
            labels=root.findall("./{*}g[@id='caseTransition']/{*}text")
            self.assertGreaterEqual(len(labels),3)
            self.assertIn('M4(2–4)',root.find("./{*}g[@id='_source']/{*}text").text)
            # Presence anywhere is insufficient. Swap two same-size measured labels.
            a,b=[root.find("./{*}g[@id='surveyItem%s']/{*}text"%i) for i in (1,2)]
            a.text,b.text=b.text,a.text
            # Recheck with the original engine. A different font profile would regenerate the arrow.
            target=Path(folder)/'changed.svg'
            target.write_bytes(ET.tostring(root,encoding='utf-8'))
            check=subprocess.run([sys.executable,'-I','-S','-B','-X','utf8',str(ROOT/'scripts/ppt.py'),
                                  'preview',str(target),'-o',str(Path(folder)/'edited')],
                                 capture_output=True,encoding='utf-8',timeout=30)
            self.assertNotEqual(check.returncode,0)
            self.assertIn('所属对象',check.stderr)

    def test_three_peers_keep_one_shared_axis(self):
        # Exercise the old brief interface, including a crowded right-hand case.
        page=load(ROOT/'assets/brief.json')['pages'][0]
        page['centerDetail']='按相同口径确认'
        page['items'].append(dict(title='运营团队核对成本',detail='核实每次交付的总成本',art='finance'))
        with tempfile.TemporaryDirectory() as folder:
            spec=Path(folder)/'three.json'
            spec.write_text(json.dumps(dict(pages=[page])),encoding='utf-8')
            out=self.run_cli(folder,spec,'preview')
            for name in ['P01A','P01B']:
                root=guard((out/(name+'.svg')).read_bytes())
                groups={g.get('id'):g for g in root.findall('{*}g')}
                labels=[groups[f'logicItem{i}'].find('{*}text') for i in range(3)]
                cx=float(groups['logicCenter'].find('{*}text').get('x'))
                if name=='P01A':
                    self.assertEqual(len({t.get('y') for t in labels}),1)
                    x=[float(t.get('x')) for t in labels]
                    self.assertLess(x[0],x[1])
                    self.assertAlmostEqual(x[1],cx,delta=1)
                    self.assertAlmostEqual(x[0]+x[2],2*cx,delta=1)
                else:
                    self.assertTrue(all(float(t.get('x'))>cx for t in labels))
                for i in range(3):
                    self.assertTrue(any(not e.tag.endswith('text') for e in groups[f'logicItem{i}']))

    def test_no_silent_fields(self):
        p={'title':'审计须追溯责任主体','center':'审计责任','items':[{'title':'经办'},{'title':'复核'}]}
        self.assertEqual(plan(p)[0]['kind'],'brief')
        for q in (dict(p,kind='framework',stats=[['7次','退回']]),dict(p,kind='brief',casex={}),
                  dict(p,relation='中心构成',statss=[])):
            with self.assertRaises(ValueError):plan(q)

    def test_text_with_icons_does_not_substitute_for_diagram(self):
        p=dict(kind='diagram',title='渠道与门店共同确认交付',relation='主图与佐证',
               draw=[['group','owners'],['box',90,300,1600,504,'#EEF0F4'],
                     ['icon','strategy',130,355,50],['text',240,400,'区域规划',30],
                     ['icon','review',130,500,50],['text',240,545,'属地审批',30]])
        with self.assertRaisesRegex(ValueError,'主图'):
            check_svg(diagram(p,1,'ict'),'ict',False)

    def test_broken_terms_and_units(self):
        for s in ('共享知识与企业语境','按角色配置审批权限','人员负责跨环节协同'):
            rows=lines(s,184,26,False,2)
            self.assertEqual(''.join(rows),s)
            self.assertTrue(all(len(row)>1 for row in rows))
        rows=lines('交付周期缩短30%–45%',208,26)
        self.assertTrue(any('30%–45%' in s for s in rows))

if __name__=='__main__':
    unittest.main()
