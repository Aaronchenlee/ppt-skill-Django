"""In-process preview is a separate rasterizer, not an Office acceptance test."""
from pathlib import Path
import os, sys, unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from ink import Sheet
from proof import Press, readpic


class LocalRenderer(unittest.TestCase):
    def render(self,s):
        with patch.dict(os.environ,PPT_RENDERER='python'),Press() as p:
            self.assertIn('estimated',p.version)
            return p.draw(ET.tostring(s.root,encoding='utf-8'))

    def test_no_desktop_tools(self):
        with patch.dict(os.environ,PPT_RENDERER='auto'),patch('proof.shutil.which',return_value=None),Press() as p:
            self.assertEqual(p.backend,'python')
        with patch.dict(os.environ,PPT_RENDERER='inkscape'),patch('proof.subprocess.check_output',side_effect=FileNotFoundError):
            with self.assertRaisesRegex(ValueError,'PPT_RENDERER=python'):
                with Press():
                    pass
        with patch.dict(os.environ,PPT_RENDERER='auto'),patch('proof.shutil.which',return_value='inkscape'),patch('proof.subprocess.check_output',return_value='Inkscape 0.92'),Press() as p:
            self.assertEqual(p.backend,'python')
        with patch.dict(os.environ,PPT_RENDERER='typo'):
            with self.assertRaisesRegex(ValueError,'PPT_RENDERER'):
                with Press():
                    pass

    def test_form_and_ink(self):
        s=Sheet()
        s.header('01','示意','两种模式都能交付')
        s.group('choice')
        s.box(160,300,700,150,s.gradient('wash','#FF0000','#0000FF'))
        s.text(520,540,'成本120万元',36,a='middle',id='metric')
        s.arrow(900,360,1200,360)
        s.path('M1300 360 A90 90 0 1 1 1480 360 Z',None,None,'#008C80')
        data,form,rows,issues=self.render(s)
        self.assertFalse(issues)
        self.assertEqual((data,form,rows,issues),self.render(s))
        full,structure=readpic(data),readpic(form)
        self.assertEqual(full.size,(1920,1080))
        self.assertEqual(structure.crop((0,0,1800,200)).getextrema(),((255,255),)*3)
        self.assertLess(full.crop((0,0,1800,200)).getextrema()[0][0],255)
        self.assertGreater(full.getpixel((170,330))[0],240)
        self.assertGreater(full.getpixel((850,330))[2],240)
        self.assertEqual(full.getpixel((1390,310)),(0,140,128))
        self.assertGreater(full.getpixel((940,360))[0],full.getpixel((1140,360))[0])
        a,b,c,d=next(m['box'] for m in rows if m['key']=='metric')
        self.assertAlmostEqual((a+c)/2,520,delta=6)
        self.assertGreater(c-a,150)
        self.assertGreater(d-b,22)
        self.assertEqual(structure.getpixel((520,532)),(114,148,166))

    def test_nested_path_and_dashes(self):
        s=Sheet().group('geometry')
        s.path('M100,100 H300 V300 H100 Z M150,150 V250 H250 V150 Z',None,None,'#EE0000')
        s.oval(450,200,70,80,c='#005590',w=5,stroke_dasharray='15 18')
        full,_,_,issues=self.render(s)
        self.assertFalse(issues)
        img=readpic(full)
        self.assertEqual(img.getpixel((125,170)),(238,0,0))
        self.assertEqual(img.getpixel((210,170)),(255,255,255))
        self.assertLess(img.getpixel((520,204))[0],50)
        self.assertEqual(img.getpixel((517,222)),(255,255,255))

    def test_mutations_still_fail(self):
        s=Sheet().group('errors')
        s.text(150,330,'不可遮挡')
        s.text(170,330,'第二行')
        s.text(1910,640,'超出画布')
        _,_,_,errors=self.render(s)
        self.assertEqual({q[0] for q in errors},{'overlap','overflow'})
        s.add('image',href='external')
        with self.assertRaisesRegex(ValueError,'unsupported SVG'):
            self.render(s)


if __name__ == '__main__':
    unittest.main()
