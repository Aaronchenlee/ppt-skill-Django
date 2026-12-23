"""Offline regressions. The live business acceptance suite is bundled separately."""
import io,json,tempfile,unittest,sys,subprocess
from pathlib import Path
from xml.etree import ElementTree as X
from copy import deepcopy
here=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(here/'scripts'))
from ink import Sheet,B,N,T,INK
from figures import supports
from proof import digest,inventory,novelty,guard,local_delta,load,dump,readpic,sig
from studio import compare_svg,locked,prevent_relabel,relations,review,check
from sources import freeze
from catalog import search
class Regression(unittest.TestCase):
    @classmethod
    def setUpClass(self):
        self.t=tempfile.TemporaryDirectory();self.d=Path(self.t.name)
        src=self.d/'a.txt';src.write_text('合格结果进入复核。不得自动批准。')
        fr=freeze(src,{'A':['l1']});dump(self.d/'fr',fr)
        q={'id':'q','question':'什么进入复核？','expected':'合格结果进入复核。','refs':['l1'],'groups':['biz'],'tokens':['合格结果','复核']}
        u={'encoding':'path','groups':['biz'],'refs':['l1'],'crop':[64,188,1850,900],'relation':'合格结果进入复核。','geometry':[['x',['合格结果','复核'],400]]}
        p={'mode':'first','page':'A','version':'1','claim':'合格结果仍需复核','author':'technical-test','intent':'核验合格结果的去向','decision':'横向路径与纵向汇聚对照，选横向以分离两端职责。','freeze':fr['sha256'],'units':[u],'questions':[q],'gaps':[]}
        dump(self.d/'p',p);dump(self.d/'h',{})
        for alt in (False,True):
            s=Sheet();s.header('A','技术样例',p['claim']);s.group('biz')
            if not alt:
                s.dot(385,525,160,B);s.arrow(560,525,1290,525,B,6,18);s.dot(1480,525,160,T)
                s.text(385,540,'合格结果',38,'#FFFFFF',True,'middle');s.text(1480,540,'复核',38,'#FFFFFF',True,'middle')
            else:
                s.box(700,240,520,130,N);s.arrow(960,400,960,602,T,5);s.box(700,630,520,140,T)
                s.text(960,310,'合格结果',38,'#FFFFFF',True,'middle');s.text(960,714,'复核',38,'#FFFFFF',True,'middle')
            s.save(self.d/('B.svg' if alt else 'A.svg'))
        self.cmd=[sys.executable,str(here/'scripts/studio.py'),'render-preview','a.txt','fr','p','A.svg','B.svg','h','out']
        self.proc=subprocess.run(self.cmd,cwd=self.d,capture_output=True,text=True,timeout=90)
        if self.proc.returncode:raise RuntimeError(self.proc.stderr)
        self.out=self.d/'out'
        self.base=locked(self.out)
    @classmethod
    def tearDownClass(self):self.t.cleanup()
    def test_cli_import_and_render_full_receipt(self):
        self.assertEqual(sig(self.base[0]),self.proc.stdout.strip())
        self.assertEqual(readpic(self.out/'page.png').size,(1920,1080))
    def test_disallow_overwrite(self):
        self.assertEqual(subprocess.run(self.cmd,cwd=self.d,capture_output=True).returncode,2)
    def test_no_review_no_approval(self):
        with self.assertRaises(FileNotFoundError):check(self.out)
    def test_punctuation_and_palette_are_not_designs(self):
        svg=(self.d/'A.svg').read_bytes()
        for b in [svg.replace('复核'.encode(),'复核。'.encode()),svg.replace(B.encode(),T.encode())]:
            with self.assertRaises(ValueError):compare_svg(svg,b)
    def test_unknown_outside_assets(self):
        with self.assertRaises(ValueError):guard((self.d/'A.svg').read_bytes().replace(b'</svg>',b'<image href="old.png"/></svg>'))
    def test_same_pixels_new_revision(self):
        with self.assertRaisesRegex(ValueError,'same pixels'):prevent_relabel(self.d/'other',self.out/'page.png',dict(self.base[1],version='2'))
    def test_noop_and_out_of_bounds(self):
        a=self.out/'page.png';b=self.out/'other.png'
        with self.assertRaises(ValueError):local_delta(a,a,[(0,0,1920,1080)])
        with self.assertRaises(ValueError):local_delta(a,b,[(0,0,100,100)])
    def test_history_reencoded(self):
        pic=self.out/'page.png';ar=inventory([pic])
        alt=self.d/'new.png';readpic(pic).save(alt,compress_level=0)
        self.assertNotEqual(digest(pic),digest(alt))
        with self.assertRaises(ValueError):novelty(alt,ar)
    def test_truncated_png(self):
        with self.assertRaises(OSError):readpic((self.out/'page.png').read_bytes()[:24])
    def test_old_answer_omission_does_not_pass(self):
        r,p,fr,m=self.base
        b={'manifest':sig(r),'reviewer':'reader','figures':['合格结果需要接受后续的人工复核。'],'reading':'仅作程序负例，不构成独立审阅或业务证据的记录。','answers':{}}
        with self.assertRaisesRegex(ValueError,'incomplete answers'):
            review(r,p,fr,m,b,{'blind':sig(b),'references':{'q':'l1'},'reviewer':'reader','verdict':'pass'})
    def test_knowledge(self):
        self.assertEqual(search('CT-24',1)[0]['id'],'CT-24')
    def test_synchronous_support_not_pie(self):
        s=Sheet();s.group('core');supports(s,600,500,110,['一','二','三','四'],'同步')
        self.assertEqual(len([e for e in s.g if e.tag=='line']),4)
        self.assertFalse(any(e.tag=='path' for e in s.g))
    def test_spatial_reversal(self):
        r,p,fr,m=self.base
        u=deepcopy(p['units'][0]);u['geometry'][0][1].reverse()
        with self.assertRaisesRegex(ValueError,'spatial invariant'):relations(u,m['objects'])
if __name__=='__main__':unittest.main()
