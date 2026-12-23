"""Functional checks for presentation design and the authored reference scenes."""
import json,sys,tempfile,unittest,io
from pathlib import Path
from xml.etree import ElementTree as ET
from decimal import Decimal
from PIL import Image,ImageDraw
S=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(S/'scripts'))
from catalog import search
from layout import width,fit,wrap,spans
from ink import Sheet
from business import metric,sequence,heading,changes,bridge,series,layer,fan,table
from native import preflight
from proof import small,metrics,distinct,load
from design_check import assess
import cases, gallery

class Style(unittest.TestCase):
    def test_sources(self):
        rows=load(S/'assets/design-knowledge/huawei.json')['records']
        self.assertEqual(len(rows),9)
        self.assertEqual(sum(len(x['pages']) for x in rows if 'sha256' in x),63)
        for r in rows:
            self.assertEqual(search(r['id'],1,True),[r])
            self.assertTrue(r['url'].startswith('https://e.huawei.com/'))
        self.assertEqual(search('质检 复用',1,True)[0]['id'],'H07')
        self.assertEqual(search('CT-24',1)[0]['id'],'CT-24')

    def test_layout_limits(self):
        self.assertAlmostEqual(spans(50,150,[3,1],20)[1][1],20)
        with self.assertRaises(ValueError):spans(0,50,[3,0])
        with self.assertRaises(ValueError):fit('禁止为了通过删字'*8,450,40,29)
        words='报告期内，70.2%的工单按期完成。'
        lines=wrap(words,243,26,limit=4)
        self.assertEqual(''.join(lines),words)
        self.assertTrue(all(width(t,26)<=243 for t in lines))
        self.assertTrue(any('70.2%' in t for t in lines))
        self.assertTrue(all(t[0] not in '。，' for t in lines))

    def test_overlong_title_and_footer(self):
        s=Sheet()
        with self.assertRaises(ValueError):s.header('01','节','楼'*55)
        s=Sheet('bnc');s.header('01','节','验收采用统一时间窗口')
        with self.assertRaises(ValueError):s.foot('不可截断'*45)

    def test_profiles_and_matrix(self):
        for name in ('strategy','ict','stage','bnc'):
            s=Sheet(name)
            y=s.header('01','业务进展','验收采用统一时间窗口','研发、测试共用同一核验规则。')
            s.group('domain')
            layer(s,s.left,y,1260,80,'适用团队',['研发','测试'])
            table(s,s.left,y+120,1260,[1,2],['对象','要求'],[['研发','复核'],['测试','采样']])
            s.foot('演示文稿，示意流程。')
            self.assertGreater(preflight(ET.tostring(s.root,encoding='utf-8'))['geometry']['text'],8)
            text=''.join(s.root.itertext())
            self.assertNotIn('Proprietary',text)
            self.assertNotIn('HUAWEI',text)
            if name=='bnc':self.assertFalse(any(e.get('id')=='folio' for e in s.root.iter()))

    def test_preflight_warning(self):
        s=Sheet('bnc');s.header('01','节','验收采用统一时间窗口')
        s.group('domain');s.text(110,350,'正文占用受保护区域',26)
        tmp={'warnings':[],'title':None,'protected_regions':[dict(id='guard',rect_px=dict(x=104,y=305,w=290,h=80))]}
        report=assess(ET.tostring(s.root,encoding='utf-8'),'bnc',tmp)
        self.assertIn('protected_region_guard',[x[1] for x in report['review']])

    def test_reconciliation(self):
        a=changes([['A','2.1','2.5'],['B','5.1','3.8']],['7.2','6.3'])
        self.assertEqual(a[-1][-1],Decimal('-.9'))
        with self.assertRaises(ValueError):changes([['A',1,2]],[1,3])
        with self.assertRaises(ValueError):changes([['A',1,2],['A',1,2]],[2,4])
        with self.assertRaises(ValueError):bridge(Sheet(),(0,200,1300,350),[0,0])
        s=Sheet();s.group('net')
        with self.assertRaises(ValueError):bridge(s,(0,200,1300,350),[-80,30,-40,0])

    def test_retired_defaults(self):
        from figures import paired
        from style_guard import violations
        s=Sheet();s.group('values')
        with self.assertRaises(ValueError):series(s,100,200,900,450,[-1,0,2])
        with self.assertRaises(ValueError):paired(s,100,700,900,450,[("前",2),("后",3)],4,"参照")
        for kind in ("bar","rule"):
            with self.assertRaises(ValueError):heading(s,100,230,580,"不合适",kind)
        with self.assertRaises(ValueError):metric(s,120,300,800,"860","件","样本",size=68)
        metric(s,120,300,800,"860","件","样本")
        self.assertEqual(len(sequence(s,100,410,1720,["核验","交接","签收"])),3)
        self.assertFalse(violations(ET.tostring(s.root)))
        fan(s,(300,700),[(550,670),(550,780)])
        with self.assertRaises(ValueError):fan(s,(300,700),[(200,780),(500,900)])

    def test_independent_guard_on_both_options(self):
        from studio import compare_svg
        a=Sheet().group("phase")
        a.box(80,300,1700,120,'#EEEEEE')
        a.text(100,367,"已核定的需求")
        b=Sheet().group("phase")
        b.line(110,400,1750,400,'#BBBBBB',2)
        raw=lambda q:ET.tostring(q.root,encoding='utf-8')
        for v,w in [(a,b),(b,a)]:
            with self.assertRaisesRegex(ValueError,"thin_divider"):compare_svg(raw(v),raw(w))
        self.assertTrue(assess(raw(b))['style_issues'])

    def test_index_and_legacy(self):
        import hashlib
        base=S/'assets/design-knowledge'
        for fname,rec in load(base/'manifest.json')['files'].items():
            data=(base/fname).read_bytes()
            self.assertEqual(len(data),rec['bytes'])
            self.assertEqual(hashlib.sha256(data).hexdigest(),rec['sha256'])
        self.assertNotIn('CT-09',[r['id'] for r in search('堆叠 组成',100)])
        self.assertEqual(search('CT-09',1)[0]['id'],'CT-09')

    def test_access_topology_and_unseen_content(self):
        from style_guard import enforce
        from business import heading,sequence
        s=Sheet()
        s.header('01','供应链','备件复用前需完成质量验收')
        s.group('validation')
        heading(s,88,250,1744,'各阶段共用一套验收标准','roof')
        sequence(s,88,355,1744,['到货','检验','按结果入库'])
        table(s,88,500,1744,[1,1,1],['状态','证据','处理'],[['合格','签字齐全','入库'],['待定','尚缺报告','暂存']])
        s.foot('教学示例')
        enforce(ET.tostring(s.root,encoding='utf-8'))
        self.assertEqual(s.profile,'ict')

    def test_dark_thumbnails_distinguish_geometry(self):
        def picture(vertical):
            im=Image.new('RGB',(1920,1080),'#13253C');d=ImageDraw.Draw(im)
            d.rectangle((300,200,620,925) if vertical else (350,700,1680,940),fill='#EFF5FF')
            b=io.BytesIO();im.save(b,'PNG');return b.getvalue()
        a,b=picture(True),picture(False)
        distinct(a,b)
        with self.assertRaises(ValueError):distinct(a,a)

    def test_gallery_interface(self):
        self.assertIn('.compare:checked~.view .alternate',gallery.CSS)
        self.assertIn('.compare:checked~.view .current',gallery.CSS)
        self.assertIn('save.href=pic.src',gallery.JS)
        self.assertIn('popup.showModal()',gallery.JS)

    def test_cases_replay(self):
        with tempfile.TemporaryDirectory() as root:
            for case in ['revenue','inspection','network','orders']:
                with self.subTest(case=case):
                    d=Path(root)/case
                    cases.prepare(case,d);result=cases.make(case,d)
                    self.assertTrue(result['replayed_both'])
                    self.assertEqual(result['questions'],dict(revenue=5,inspection=4,network=4,orders=11)[case])
                    self.assertEqual(result['gaps'],[])
                    self.assertFalse((d/'job'/'review.json').exists())
                    with self.assertRaises(FileNotFoundError):
                        gallery.tile({'job':str(d/'job'),'name':'未评案例'},1)
                    with self.assertRaises(FileExistsError):cases.prepare(case,d)
if __name__=='__main__':unittest.main()
