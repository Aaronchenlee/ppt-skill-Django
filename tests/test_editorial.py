"""Exercise both reading directions and failure handling with synthetic symbols."""
from copy import deepcopy
from io import BytesIO
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pathlib import Path
from xml.etree import ElementTree as ET
import unittest,sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from ink import Sheet
from business import table,heading
from organization_marks import place_logos
from proof import Press
from design_check import assess
from composition import check_evidence,inspect_layout
from native import preflight,geometry,_place,_emu


def svg(s):
    return ET.tostring(s.root,encoding='utf-8')


def sample():
    names={'nA':'甲出版社','nB':'乙出版社','nC':'丙出版社'}
    art=[
        '<circle cx="20" cy="20" r="18" fill="#006d80"/>',
        '<path fill="#934928" d="M2 20L34 1L34 39Z"/><circle cx="57" cy="20" r="16" fill="#335577"/>',
        '<path fill="#34528c" d="M10 5L28 3L38 30L10 36Z"/>']
    assets={}
    for i,(name,path) in enumerate(zip(names.values(),art)):
        w=80 if i==1 else 40
        raw=f'<svg viewBox="0 0 {w} 40">{path}</svg>'.encode()
        assets[name]=(raw,f'模拟图源{i}')
    return names,assets


def page(axis='column',show=True):
    s=Sheet()
    s.header('01','模拟数据','出版机构分别侧重译名、引文和计量单位的校对')
    s.group('publishers')
    heading(s,100,243,1640,'各出版社的校对重点不同',id='caption')
    names,assets=sample()
    items=['核对人名译写','核准文献出处','核查公式单位']
    if axis=='column':
        table(s,297,340,1420,[1,2],['出版社','校对重点'],list(zip(names.values(),items)),
              heights=[112,138,103],cell_ids={(i,j):v for i,k in enumerate(names)
                                               for j,v in enumerate([k,'proof'+str(i)])})
        center=185
    else:
        for i,(key,name) in enumerate(names.items()):
            x=360+600*i
            s.text(x,474,name,30,b=True,a='middle',id=key)
            s.text(x,545,items[i],28,a='middle',id='proof'+str(i))
        center=371
    plan=dict(questions=[],units=[dict(groups=['publishers'],encoding='matrix',crop=[74,220,1840,880])],
              subheads={'caption':['proof0','proof1','proof2']})
    if show:
        plan['logo_sources']=place_logos(s,names,assets,axis=axis,center=center,size=(125,54))
    return s,plan


class Editorial(unittest.TestCase):
    def test_column_and_header(self):
        for axis in ('column','row'):
            s,plan=page(axis)
            data=svg(s)
            report=assess(data,plan=plan)
            self.assertFalse(report['style_issues']+report['ink_issues']+report['review'])
            self.assertEqual(len(report['composition']['subheads'][0]['support']),3)
            self.assertEqual(preflight(data)['geometry']['path'],4)
            self.assertNotIn(b'<image',data)
            self.assertNotIn('模拟图源'.encode(),data)

    def test_representatives_in_middle_column(self):
        s=Sheet()
        s.header('01','案例对照','新刊选题与重版修订采用不同的组稿方式')
        s.group('methods')
        table(s,100,288,1720,[1,2,2],['出版任务','代表机构','分工'],
              [('新刊选题','甲出版社与地方学会','地方学会征集选题'),
               ('重版修订','乙出版社与院校','院校提供校勘意见')],
              heights=[124,96],align=['start','middle','start'],cell_ids={(0,1):'nA',(1,1):'nB'})
        names,assets=sample()
        del names['nC']
        sources=place_logos(s,names,assets,axis='column',center=535,size=(106,48))
        report=assess(svg(s),plan=dict(questions=[],units=[],logo_sources=sources))
        self.assertFalse(report['ink_issues']+report['style_issues']+report['review'])
        self.assertEqual(report['native_geometry']['path'],3)
        self.assertIn('地方学会征集选题'.encode(),svg(s))

    def test_omit_whole_set(self):
        names,assets=sample()
        for mode in ('absent','foreign','incomplete','corrupt','duplicate','no_space'):
            s,_=page(show=False)
            original=svg(s)
            labels,sources=deepcopy(names),deepcopy(assets)
            if mode=='absent':del sources[names['nC']]
            if mode=='foreign':labels.update(nA=names['nC'],nC=names['nA'])
            if mode=='incomplete':sources[names['nB']]=(sources[names['nB']][0],'')
            if mode=='corrupt':sources[names['nC']]=(b'invalid','模拟图')
            if mode=='duplicate':sources[names['nB']]=sources[names['nC']]
            with self.assertRaises(ValueError):
                place_logos(s,labels,sources,axis='column',center=185,size=(118,155 if mode=='no_space' else 56))
            self.assertEqual(svg(s),original)

    def test_provenance_and_conflict(self):
        s,plan=page()
        plan['logo_sources']['nC']['sha256']='wrong'
        with self.assertRaisesRegex(ValueError,'机构与标识来源'):
            assess(svg(s),plan=plan)
        s.text(167,462,'重叠',27)
        with self.assertRaisesRegex(ValueError,'与文字重叠'):
            assess(svg(s))

    def test_names_and_paths_reopen_independently(self):
        data=svg(page()[0])
        with Press() as press:marks=press.draw(data)[2]
        deck=Presentation()
        deck.slide_width,deck.slide_height=_emu(1920),_emu(1080)
        slide=deck.slides.add_slide(deck.slide_layouts[6])
        _place(slide.shapes,geometry(data),iter(m for m in marks if m['kind']=='text'),{})
        def reopen(deck):
            buf=BytesIO()
            deck.save(buf)
            buf.seek(0)
            return Presentation(buf)
        def objects(doc):
            group=next(g for g in doc.slides[0].shapes if g.name=='publishers')
            return {n.name:n for n in group.shapes}
        doc=reopen(deck)
        original=objects(doc)
        self.assertEqual(original['nA'].shape_type,MSO_SHAPE_TYPE.TEXT_BOX)
        self.assertEqual(original['nB_logo_1'].shape_type,MSO_SHAPE_TYPE.FREEFORM)
        original['nA'].text='新名称'
        before=original['nB_logo_1'].left
        original['nB_logo_1'].left+=_emu(1)
        changed=objects(reopen(doc))
        self.assertEqual(changed['nA'].text,'新名称')
        self.assertEqual(changed['nB_logo_1'].left,before+_emu(1))
        self.assertEqual(changed['nB'].text,'乙出版社')

    def test_partial_set_or_wrong_row(self):
        s,plan=page()
        group=s.g
        part=next(n for n in group if n.get('data-logo-for')=='nA')
        group.remove(part)
        with self.assertRaisesRegex(ValueError,'整组'):
            assess(svg(s),plan=plan)
        # Shift the label after attaching the SVG. The original slot no longer identifies it.
        lab=next(n for n in s.g if n.get('id')=='nB')
        lab.set('y',str(float(lab.get('y'))+35))
        with self.assertRaisesRegex(ValueError,'错位'):
            assess(svg(s),plan=plan)

    def test_reading(self):
        s,plan=page(show=False)
        with Press() as press:marks=press.draw(svg(s))[2]
        check_evidence(plan,marks)
        self.assertNotIn('logo_sources',plan)
        for witness in ['caption','mainTitle','unknown']:
            other=dict(plan,subheads={'caption':[witness]})
            with self.assertRaisesRegex(ValueError,'小标题'):
                check_evidence(other,marks)
        moved=[dict(m,id='unrelated') if m['key']=='proof1' else m for m in marks]
        with self.assertRaisesRegex(ValueError,'同一主图'):
            check_evidence(plan,moved)
        same=[dict(m,s='各出版社的校对重点不同') if m['key']=='proof1' else m for m in marks]
        self.assertTrue(inspect_layout(same,plan)['subheads'][0]['same_as_body'])


if __name__=='__main__':unittest.main()
