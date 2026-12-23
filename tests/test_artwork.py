"""Public entry points for standalone assets, slide-scale marks and their gallery."""
from pathlib import Path
from xml.etree import ElementTree as ET
from decimal import Decimal
import sys,tempfile,unittest,re
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from ink import Sheet
from office_art import symbol,share,phases,SYMBOLS
from technical import equipment,subject
from artwork import vector,export,LABELS,SIGNS,INDUSTRY,NETWORK,KINDS,SHAPES
from style_guard import enforce
from gallery import artwork_links
from native import preflight
from catalog import search

class Art(unittest.TestCase):
    def test_unique_transparent_exports(self):
        self.assertEqual(set(SIGNS),set(SYMBOLS))
        self.assertEqual(len(NETWORK)+len(INDUSTRY)+len(SIGNS),27)
        self.assertEqual(len(set(LABELS.values())),45)
        self.assertEqual(len({vector(k) for k in LABELS}),45)
        for k in LABELS:
            raw=vector(k);root=ET.fromstring(raw)
            self.assertEqual(len(root.findall('{*}g')),1)
            self.assertIsNone(root.find('.//*[@id="_paper"]'))
            ids=[e.attrib['id'] for e in root.iter() if 'id' in e.attrib]
            self.assertEqual(len(ids),len(set(ids)))
            self.assertTrue(set(re.findall(r'url\(#([^)]+)\)',raw.decode()))<=set(ids))
            self.assertNotRegex(raw.decode(),r'<(script|text|image|foreignObject|filter)|href=')
            self.assertGreaterEqual(len(root.find('{*}g')),1 if k in SIGNS or k in KINDS or k in SHAPES else 30)

    def test_fixed_signs_at_slide_sizes(self):
        for size in (24,36,48,60):
            for key in SIGNS:
                s=Sheet().group('sign')
                symbol(s,key,508,400,size)
                raw=ET.tostring(s.root)
                enforce(raw);preflight(raw)
        for key,size in [('imaginary',40),('assess',20),('engineer',64)]:
            with self.assertRaises(ValueError):symbol(Sheet(),key,0,0,size)

    def test_technical_parts(self):
        for book,draw in [(NETWORK,equipment),(INDUSTRY,subject)]:
            for k in book:
                for scale in (.68,1,1.18):
                    s=Sheet().group('object')
                    draw(s,k,470,448,scale)
                    raw=ET.tostring(s.root);enforce(raw)
                    self.assertGreater(preflight(raw)['geometry']['path'],20)
                for z in (0,-1,float('inf')):
                    with self.assertRaises(ValueError):draw(Sheet(),k,10,10,z)
            with self.assertRaises(ValueError):draw(Sheet(),'unknown',10,10,1)

    def test_true_fraction_and_direction(self):
        s=Sheet().group('proportion')
        q=share(s,500,400,100,Decimal('237.53'),Decimal('426.22'))
        self.assertEqual(round(100*q,1),Decimal('55.7'))
        d=s.g[-1].get('d')
        self.assertIn('0 1 1',d)
        self.assertIn('M500.00 300.00',d)
        self.assertEqual(share(s,840,400,100,0,1),0)
        self.assertEqual(share(s,1170,400,100,1,1),1)
        self.assertEqual(len(s.g.findall('path')),1)
        preflight(ET.tostring(s.root))
        for n,b in ((1,0),(0,0),(-3,5),(6,5),(float('nan'),6),(2,float('inf'))):
            with self.assertRaises(ValueError):share(s,10,10,50,n,b)

    def test_equal_steps(self):
        s=Sheet().group('handoff')
        labels=['立项','生产','交付'];icons=['order','assembly','accept']
        xs=phases(s,150,300,900,labels,icons,1,prefix='col')
        self.assertEqual(xs,[293.5,593.5,893.5])
        self.assertEqual([i.get('id') for i in s.g.findall('polygon')],['col0','col1','col2'])
        enforce(ET.tostring(s.root))
        for names,keys in [(labels,icons[:2]),(labels,['','','']),(['过长'*7,'复核','交付'],icons)]:
            with self.assertRaises(ValueError):phases(Sheet(),0,0,900,names,keys)

    def test_gallery_sources(self):
        for k,p in [('H01',55),('H06',13),('H08',9),('H09',26),('H09',91)]:
            r=search(k,1,True)[0]
            self.assertIn(p,r['pages'])
            self.assertIn(str(p),r['measurements'])
        self.assertEqual(artwork_links(None),'')
        for invalid in [['order','order'],['<script>'],['../']]:
            with self.assertRaises(ValueError):artwork_links(invalid)
        valid=artwork_links(['board','olt'])
        self.assertEqual(valid.count(' download='),2)
        self.assertNotIn('http:',valid)

    def test_export_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            directory=Path(d)/'art'
            export(directory,['home','board'])
            self.assertEqual((directory/'家庭网关.svg').read_bytes(),vector('home'))
            with self.assertRaises(FileExistsError):export(directory,['home'])

if __name__=='__main__':unittest.main()
