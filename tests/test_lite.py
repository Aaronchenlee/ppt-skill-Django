"""Portable PPTX checks that can run with python -S."""
from io import BytesIO
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

SCRIPTS = Path(__file__).resolve().parents[1]/'scripts'
sys.path.insert(0,str(SCRIPTS))
import lite


def svg(body):
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080" '
            'viewBox="0 0 1920 1080">'+body+'</svg>')


PAGE = svg('''<defs><linearGradient id="d">
  <stop offset="0%" stop-color="#F6F6F6" stop-opacity=".12"/>
  <stop offset="100%" stop-color="#999"/></linearGradient></defs>
  <g id="_paper"><rect width="1920" height="1080" fill="white"/></g>
  <g id="flow"><text id="title" x="960" y="120" font-family="Arial, Microsoft YaHei"
    text-anchor="middle" font-weight="bold" font-size="46">审批 &amp; 执行</text>
  <rect id="A" x="150" y="300" width="300" height="80" fill="#009"/>
  <rect id="B" x="850" y="300" width="300" height="80" fill="#009"/>
  <line x1="450" y1="340" x2="850" y2="340" stroke="#111" data-from="A" data-to="B"/>
  <path id="loop" d="M 500 500a60 60 0 1 0 0 120l30 0q35 -10 25 -15z" fill="url(#d)"/>
  <ellipse cx="700" cy="800" rx="50" ry="80" fill="#344"/>
  <polygon points="1200,380 1280,300 1380,460" fill="#369"/>
  </g>''')


class Lite(unittest.TestCase):
    def test_paths_and_bounds(self):
        for cmd,expected in [('M0 0H5v4l-2 3 2 1z', (5,8)),
                             ('m5 5c0 7 5 8 6 10s5 0 4 3z',(15,18)),
                             ('M100 0a100 100 0 0 1 -100 100Z',(0,100)),
                             ('M4 5q5 15 12 20T40 90z',(40,90))]:
            ops=lite.trace(cmd)
            self.assertEqual(ops[-1],('close',[]))
            self.assertEqual(ops[-2][1][-1],expected)
        self.assertEqual(lite.curve_bounds(lite.trace('M0 0Q10 10 20 0')),(0,0,20,5))
        self.assertEqual(lite.curve_bounds(lite.trace('M0 0C10 20 20 20 30 0')),(0,0,30,15))
        for cmd in ('M 0 0L','M5 8B0 8','L1 2','M0 0Z8','M0 0a1 1 0 4 0 1 2'):
            with self.assertRaises(ValueError):
                lite.trace(cmd)

    def test_export_and_reopen(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            source,output=p/'稿件 1.svg',p/'稿件 1.pptx'
            source.write_text(PAGE,encoding='utf8')
            info=lite.export([source,source],output)
            self.assertEqual(info['sha256'],hashlib.sha256(output.read_bytes()).hexdigest())
            self.assertEqual(len(info['pages']),2)
            with self.assertRaises(FileExistsError):
                lite.export([source],output)
            with ZipFile(output) as z:
                self.assertFalse(any(name.startswith('ppt/media/') for name in z.namelist()))
                for n in (1,2):
                    page=ET.fromstring(z.read(f'ppt/slides/slide{n}.xml'))
                    self.assertEqual(page.find('.//a:t',lite.NS).text,'审批 & 执行')
                    self.assertEqual(len(page.findall('.//p:grpSp',lite.NS)),2)
                    for k in ('a:cubicBezTo','a:quadBezTo','a:gradFill','a:stCxn','a:endCxn','a:close'):
                        self.assertIsNotNone(page.find('.//'+k,lite.NS))
            subprocess.run([sys.executable,'-S',str(SCRIPTS/'lite.py'),'-o',str(p/'copy.pptx'),
                            str(source)],capture_output=True,check=True)
            try:
                from pptx import Presentation
            except ImportError:
                return
            deck=Presentation(output)
            self.assertEqual(len(deck.slides),2)
            flow=deck.slides[0].shapes[1]
            self.assertEqual(flow.name,'flow')
            self.assertEqual(len(flow.shapes),7)
            flow.shapes[0].text='重新提交'
            saved=BytesIO()
            deck.save(saved)
            saved.seek(0)
            self.assertEqual(Presentation(saved).slides[0].shapes[1].shapes[0].text,'重新提交')

    def test_reject_unsupported_inputs_before_creation(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            one,two,out=p/'1.svg',p/'2.svg',p/'output.pptx'
            one.write_text(PAGE,encoding='utf8')
            for raw in (svg('<image href="x"/>'),svg('<g transform="translate(1,2)"/>'),
                        svg('<path d="M1 2K3 4"/>'),svg('<script/>'),svg('<text>missing size</text>'),
                        '<!DOCTYPE svg>'+PAGE,PAGE.replace('data-to="B"','data-to="C"'),
                        PAGE.replace('id="A"','id="B"'),PAGE.replace('url(#d)','url(http://x)')):
                two.write_text(raw,encoding='utf8')
                with self.assertRaises(ValueError):
                    lite.export([one,two],out)
                self.assertFalse(out.exists())


class PortableWorkflow(unittest.TestCase):
    def command(self, d, *args, bare=True, ok=True):
        import os
        env={k:v for k,v in os.environ.items() if not k.startswith(('PPT_','PYTHONPATH'))}
        env.update(PATH='',PYTHONDONTWRITEBYTECODE='1')
        exe=[sys.executable,'-I','-X','utf8']
        if bare:exe.append('-S')
        r=subprocess.run([*exe,str(SCRIPTS/'ppt.py'),*map(str,args)],cwd=d,env=env,
                         capture_output=True,encoding='utf-8',timeout=100)
        self.assertEqual(r.returncode,0 if ok else 2,r.stderr+r.stdout)
        return json.loads(r.stdout) if ok else r.stderr

    def test_two_paths_and_no_clobber(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            report=self.command(d,'doctor')
            self.assertEqual((report['writer'],report['png'],report['artwork']),('lite',False,45))
            self.assertEqual(report['missing_files'],[])
            self.command(d,'demo','中文 文件')
            f=root/'中文 文件'
            self.assertTrue((f/'preview.html').is_file())
            self.assertFalse((f/'P01A.png').exists())
            deck=f/'deck.pptx'
            old=deck.read_bytes()
            self.command(d,'demo',f,ok=False)
            self.assertEqual(deck.read_bytes(),old)
            self.command(d,'export',f/'P02B.svg',f/'P01A.svg','-o','选稿.pptx')
            with ZipFile(root/'选稿.pptx') as book:
                t=book.read('ppt/slides/slide1.xml').decode()
                self.assertIn('调拨提速措施',t)
                self.assertNotIn('<p:pic',t)
            (f/'P02B.svg').write_bytes((f/'P02A.svg').read_bytes())
            self.command(d,'export',f/'P02B.svg','-o','other.pptx',ok=False)
            self.assertFalse((root/'other.pptx').exists())

    def test_flow_and_invalid_drawing(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            flow=SCRIPTS.parent/'assets/flow.json'
            self.command(d,'make',flow,'r1','--pptx')
            self.command(d,'make',flow,'r2','--lite','--pptx',bare=False)
            self.assertEqual((root/'r1/P01A.svg').read_bytes(),(root/'r2/P01A.svg').read_bytes())
            content=json.loads(flow.read_bytes())
            content['pages'][0]['draw'][1][0]='execute'
            (root/'bad.json').write_text(json.dumps(content),encoding='utf-8')
            self.command(d,'make','bad.json','bad','--pptx',ok=False)
            self.assertFalse((root/'bad').exists())

    def test_example_corpus(self):
        with tempfile.TemporaryDirectory() as d:
            self.command(d,'examples','r1','--pptx')
            self.assertEqual(len(list((Path(d)/'r1').glob('*.svg'))),8)
            with ZipFile(Path(d)/'r1/deck.pptx') as z:
                self.assertEqual(len([k for k in z.namelist() if k.startswith('ppt/slides/slide')]),4)
                self.assertIn(b'custGeom',z.read('ppt/slides/slide3.xml'))

    def test_source_gaps(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            content=json.loads((SCRIPTS.parent/'assets/flow.json').read_bytes())
            (root/'source.txt').write_text('部门内项目由部门负责人评审。',encoding='utf-8')
            page=content['pages'][0]
            page['refs']=['l5']
            (root/'test.json').write_text(json.dumps(content),encoding='utf-8')
            self.command(d,'make','test.json','missing','--source','source.txt',ok=False)
            self.assertFalse((root/'missing').exists())
            page['refs']=['l1']
            (root/'test.json').write_text(json.dumps(content),encoding='utf-8')
            self.command(d,'make','test.json','ok','--source','source.txt')
            result=json.loads((root/'ok/preview.json').read_bytes())
            self.assertEqual(result['source']['selection'],{'P01':['l1']})
            self.assertEqual(result['independent_review'],'pending')
            self.assertFalse((root/'ok/deck.pptx').exists())

    def test_python_ink_without_executables(self):
        try:
            import pptx, PIL, numpy, fontTools, pymupdf
        except ImportError:
            self.skipTest('Optional libraries not installed')
        with tempfile.TemporaryDirectory() as d:
            self.command(d,'make',SCRIPTS.parent/'assets/flow.json','r1',bare=False)
            self.command(d,'export','r1','-o','review.pptx',bare=False)
            report=json.loads((Path(d)/'review.checks.json').read_bytes())
            self.assertTrue(report['saved_reopened'] and report['selection'][0]['replayed'])
            self.assertTrue(report['edit_copy'][0]['text_edited'] and report['edit_copy'][0]['shape_moved'])
            self.assertEqual(report['acceptance'],'unrecorded')
            (Path(d)/'r1/P01A.png').write_bytes(b'changed')
            self.command(d,'export','r1','-o','changed.pptx',bare=False,ok=False)
            self.assertFalse((Path(d)/'changed.pptx').exists())


if __name__=='__main__':
    unittest.main()
