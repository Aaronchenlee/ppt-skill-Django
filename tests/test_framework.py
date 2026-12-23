"""The offline writer must preserve meaning, labels and editable objects in both readings."""
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile
import sys, unittest, subprocess

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from frame import guard, load
from framework import variants
from public_design import plan, confirm_body
from ppt import check_svg
from consulting_icons import KINDS


class Frameworks(unittest.TestCase):
    def setUp(self):
        self.pages=load(ROOT/'assets/framework.json')['pages']

    def test_both_views_every_theme(self):
        for page in self.pages:
            for theme in ('bnc','ict','strategy','stage'):
                with self.subTest(page=page['relation'],theme=theme):
                    normalized,guide=plan(dict(page,kind='auto'))
                    self.assertEqual(normalized['kind'],'framework')
                    self.assertEqual(guide['relation'],page['relation'])
                    terms=[page['center'],page['centerDetail']]
                    terms.extend(i[k] for i in page['items'] for k in ('title','detail'))
                    a,b=variants(normalized,1,theme)
                    self.assertNotEqual(a,b)
                    for svg in (a,b):
                        confirm_body(svg,terms)
                        root=guard(svg)
                        self.assertFalse(root.findall('.//{*}line'))
                        self.assertFalse(root.findall('.//{*}image'))
                        self.assertFalse(root.findall('.//*[@data-flow-spec]'))
                        self.assertIn('presentation',check_svg(svg,theme,False)[2])

    def test_changing_count_and_mixed_icons(self):
        names=list(KINDS)
        items=[dict(title=f'维度{i}', detail=f'试点{i}已完成交付' if i%2 else f'第{i}期尚未结算，单独核实交付前后的实际支出') for i in range(6)]
        for i,it in enumerate(items):
            if i%2:it['icon']=names[i]
        for n in (2,3,4,5,6):
            for rel in ('中心构成','范围展开','共同支撑'):
                with self.subTest(count=n,relation=rel):
                    page,guide=plan(dict(title='试点成本须核对实际支出',center='试点成本',relation=rel,items=items[:n]))
                    for svg in variants(page,1,'ict'):
                        confirm_body(svg,[x['detail'] for x in items[:n]])
                        check_svg(svg,'ict',False)
                        with self.assertRaises(ValueError):confirm_body(svg,['试点成本须核对实际支出'])

    def test_no_mixed_schema_or_invented_exchange(self):
        p=self.pages[0]
        for q in (dict(p,rows=[]),dict(p,kind='matrix'),dict(p,draw=[]),
                  dict(p,relation='阶段'),dict(p,kind='auto',relation='权责')):
            with self.assertRaises(ValueError):plan(q)
        for q in (dict(p,relation='双向交换'),dict(p,items=[p['items'][0]]),
                  dict(p,items=[dict(i,icon='unknown') for i in p['items']]),
                  dict(p,items=[dict(i,unprinted='evidence') for i in p['items']])):
            with self.assertRaises(ValueError):variants(q,1,'ict')

    def test_editable_lite_and_custom_combinations(self):
        for src in ('combined.json','framework.json'):
            path=ROOT/'assets'/src
            pages=load(path)['pages']
            with TemporaryDirectory() as folder:
                out=Path(folder)/'preview'
                # Run the actual CLI so optional font packages in the test host cannot
                # alter the measured endpoints of a standard-library-only projection.
                result=subprocess.run([sys.executable,'-I','-S','-B','-X','utf8',
                           str(ROOT/'scripts/ppt.py'),'make',str(path),str(out),'--pptx','--variant','B'],
                           cwd=folder,capture_output=True,encoding='utf8',timeout=60)
                self.assertEqual(result.returncode,0,result.stderr)
                with ZipFile(out/'deck.pptx') as z:
                    self.assertIsNone(z.testzip())
                    for n,page in enumerate(pages,1):
                        svgs=[(out/f'P{n:02d}{v}.svg').read_bytes() for v in 'AB']
                        for svg in svgs:
                            confirm_body(svg,page.get('keep'))
                            self.assertEqual(b'data-flow-spec' in svg, page['relation']=='交接')
                        slide=ET.fromstring(z.read(f'ppt/slides/slide{n}.xml'))
                        self.assertFalse(slide.findall('.//{*}pic'))
                        self.assertTrue(slide.findall('.//{*}grpSp'))
                        self.assertTrue(slide.findall('.//{*}custGeom'))
                        self.assertCountEqual([t.text for t in guard(svgs[1]).findall('.//{*}text')],
                                              [t.text for t in slide.findall('.//{*}t')])
            if src=='combined.json':
                page,guide=plan(pages[1])
                self.assertEqual({'共同支撑','范围展开'},{c['relation'] for c in guide['additional']})


if __name__=='__main__':
    unittest.main()
