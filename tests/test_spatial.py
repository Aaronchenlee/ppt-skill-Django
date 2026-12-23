"""Illustrations must work at different sizes without raster or template dependencies."""
from io import BytesIO
from pathlib import Path
import sys
import unittest
from urllib.parse import urlparse
from xml.etree import ElementTree as ET
from pptx import Presentation

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from catalog import references,search,search_arrows
from ink import Sheet
from native import geometry,_place,_emu
from proof import guard
from spatial import surface,SHAPES
from style_guard import enforce


class Spatial(unittest.TestCase):
    def test_relations(self):
        pages=[r for r in references() if r.get('mode')]
        self.assertEqual(len(pages),23)
        self.assertEqual(len({r['sha256'] for r in pages}),19)
        for r in pages:
            self.assertEqual(search(r['id'],1,True),[r])
            self.assertNotIn(r['id'],('HX10A','HX10B','HX12B'))
            self.assertIn(urlparse(r['url']).hostname,('consumer.huawei.com','e.huawei.com'))
            self.assertTrue(r['url'].startswith('https://'))
            self.assertRegex(r['sha256'],r'^[a-f0-9]{64}$')
            self.assertTrue(1<=r['pages'][0]<=r['page_count'])
        for query,winner in [('并列要素','HX12A'),('架构 整体价值','HX01B'),('架构 逐层','HX01A'),
                             ('机构 logo','HX06A'),('图标 底座','HX13A'),('实拍 现场证据','HX09A')]:
            self.assertEqual(search(query,1,True)[0]['id'],winner)
        for text in ['权限 矩阵','产品说明','比较 规格核对','表格','多行']:
            self.assertNotIn('HX04B',[r['id'] for r in search(text,100)])
        self.assertEqual(search('逐项查阅 规格核对',1,True,lookup=True)[0]['id'],'HX04B')
        self.assertEqual(search_arrows('双向 互传')[0]['id'],'AR-13')
        self.assertEqual(search_arrows('分路 跳层')[0]['id'],'AR-14')
        self.assertFalse(search_arrows('双向 对比'))

    def test_in_bounds_and_reopen(self):
        for profile in ('ict','strategy','bnc','stage'):
            sheet=Sheet(profile)
            boxes={}
            for i,k in enumerate(SHAPES):
                w=175 if k=='hub' else 375
                h=175 if k=='hub' else 78 if k in ('exchange','plinth','terrace') else 165
                x=110+520*(i%3)
                y=260+220*(i//3)
                boxes[k]=surface(sheet.group(k),k,x,y,w,h,direction='right' if k=='exchange' else 'up')
            for i,d in enumerate(['up','down','left','right']):
                key='coverage'+d
                boxes[key]=surface(sheet.group(key),'spread',110+360*i,695,230,175,direction=d)
            boxes['vertical']=surface(sheet.group('vertical'),'exchange',1680,450,58,270)
            raw=ET.tostring(sheet.root)
            guard(raw)
            enforce(raw)
            nodes=[g for g in geometry(raw) if g['id']!='_paper']
            for g in nodes:
                l,t,r,b=boxes[g['id']]
                for child in g['children']:
                    self.assertIn(child['kind'],('path','ellipse'))
                    x,y,w,h=child['box']
                    self.assertGreaterEqual(min(x-l,y-t,r-x-w,b-y-h),-.025)
            deck=Presentation()
            deck.slide_width,deck.slide_height=_emu(1920),_emu(1080)
            slide=deck.slides.add_slide(deck.slide_layouts[6])
            _place(slide.shapes,nodes,iter(()),{})
            buf=BytesIO()
            deck.save(buf)
            buf.seek(0)
            reopened=Presentation(buf).slides[0]
            self.assertEqual([g.name for g in reopened.shapes],list(boxes))
            self.assertFalse(reopened.element.xpath('.//p:pic'))
            self.assertTrue(reopened.element.xpath('.//a:gradFill'))
            self.assertEqual([len(g.shapes) for g in reopened.shapes],[len(g['children']) for g in nodes])

    def test_bad_shape_bounds_rejected(self):
        sheet=Sheet().group('test')
        for args in [('terrace',0,0,20,90), ('hub',0,20,200,40), ('wings',10,0,19,46),
                     ('plinth',-15,1,201,56), ('spread',10,0,2000,400),('exchange',0,0,80,80),
                     ('unknown',10,10,200,200),('hub',float('nan'),0,120,120)]:
            with self.assertRaises(ValueError):
                surface(sheet,*args)
        self.assertEqual(len(sheet.g),0)
