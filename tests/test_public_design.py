"""Read-only catalog selection and evidence preservation without optional packages."""
import json, sys, tempfile, unittest, re, hashlib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from public_design import ROUTES, guidance, plan, confirm_body, base
from frame import load
from ppt import make


class PublicDesign(unittest.TestCase):
    def test_assets(self):
        for name,info in load(base/'manifest.json')['files'].items():
            raw=(base/name).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),info['sha256'],name)
            self.assertNotIn(b'libfile_',raw)
        for rel in ROUTES:
            self.assertTrue(all(guidance(rel).values()))

    def test_browser_rules(self):
        html=(ROOT/'assets/offline.html').read_text(encoding='utf-8')
        embedded=json.loads(re.search('const publicGuide=(.*);',html).group(1))
        self.assertEqual(embedded,{r:[k,n,guidance(r)['boundary']] for r,(k,n,h) in ROUTES.items() if k not in ('diagram','framework')})

    def test_routes(self):
        for rel,kind in [('并列','compare'),('状态','compare'),('权责','compare'),('诊断','compare'),('矩阵','matrix'),('阶段','sequence'),('共享','diagram')]:
            self.assertEqual(plan(dict(relation=rel,kind='auto'))[0]['kind'],kind)
        for p in [dict(relation='并列',kind='sequence'),dict(relation='分流',kind='matrix'),dict(kind='auto')]:
            with self.assertRaises(ValueError):plan(p)
        f=load(ROOT/'assets/flow.json')['pages'][0]
        page,g=plan(f)
        self.assertEqual(g['pattern'],'AR-04')
        self.assertIn('AR-06',[c['pattern'] for c in g['additional']])
        self.assertIn('return_check',g)

    def test_body_only(self):
        svg='''<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080" viewBox="0 0 1920 1080">
          <g id="_heading"><text x="40" y="65" font-size="36" fill="#111">审批通过</text></g>
          <g id="strip1"><text id="r1c1l0" x="30" y="240" font-size="28" fill="#111">人工</text>
          <text id="r1c1l1" x="30" y="290" font-size="28" fill="#111">复核</text>
          <text id="r1c2l0" x="500" y="240" font-size="28" fill="#111">15小时</text></g></svg>'''.encode()
        confirm_body(svg,['人工复核','15小时'])
        for wrong in ('审批通过','5小时','复核15小时'):
            with self.assertRaises(ValueError):confirm_body(svg,[wrong])

    def test_both_variants(self):
        deck=load(ROOT/'assets/flow.json')
        p=deck['pages'][0]
        p['keep']=['提交项目建议']
        p['other']=json.loads(json.dumps(p['draw']))
        p['other'][1][-1]='提交申请'
        with tempfile.TemporaryDirectory() as d:
            spec=Path(d)/'deck.json'
            spec.write_text(json.dumps(deck),encoding='utf8')
            with self.assertRaisesRegex(ValueError,'正文缺少'):
                make(spec,Path(d)/'trial',dict(png=False,renderer=None,writer='lite'),False)
            self.assertFalse((Path(d)/'trial').exists())
