"""Exercise the bundled Office readers in a real interpreter without site packages."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZIP_DEFLATED

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import sources


class PortableInput(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)

    def cli(self, *args, code=0):
        result = subprocess.run([sys.executable, '-S', str(SCRIPTS/'sources.py'), *map(str, args)],
                                cwd=self.work, timeout=20, capture_output=True, encoding='utf-8')
        self.assertEqual(result.returncode, code, result.stderr)
        return result.stderr if code else json.loads(result.stdout)

    def compare(self, doc, keys):
        info = self.cli('extract', doc)
        self.assertEqual(info.pop('reader'), 'stdlib')
        self.assertEqual(info, sources.extract(doc))
        sel = {'P1':keys}
        f = self.work/'sel.json'
        f.write_text(json.dumps(sel), encoding='utf-8-sig')
        data = self.cli('freeze', doc, f)
        self.assertEqual(data, sources.freeze(doc, sel))
        self.assertTrue(sources.verify(doc, data))
        f.write_text(json.dumps(data), encoding='utf-8')
        self.assertTrue(self.cli('verify', doc, f, '--pin', data['sha256'])['verified'])
        return info

    def test_text_and_pdf(self):
        f = self.work/'供核验 文本.md'
        f.write_text('材料\n\n数据\n', encoding='utf-8-sig')
        self.assertEqual(self.cli('extract',f)['records'], {'l1':'材料','l2':'','l3':'数据'})
        f = f.with_suffix('.pdf')
        f.write_bytes(b'%PDF-1.3')
        self.assertIn('PyMuPDF',self.cli('extract',f,code=2))

    def test_merged_nested_docs(self):
        from docx import Document
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        from docx.opc.constants import RELATIONSHIP_TYPE as RT
        f = self.work/'表格.docx'
        doc = Document()
        p = doc.add_paragraph('包含\t制表符\n与超链接')
        link = OxmlElement('w:hyperlink')
        link.set(qn('r:id'), doc.part.relate_to('https://example.invalid/other',RT.HYPERLINK,is_external=True))
        run = OxmlElement('w:r')
        t = OxmlElement('w:t')
        t.text = '资料'
        run.append(t)
        link.append(run)
        p._p.append(link)
        table = doc.add_table(2,3)
        table.cell(0,0).merge(table.cell(0,1)).text = '季度'
        table.cell(0,2).merge(table.cell(1,2)).text = '仅供参考'
        table.cell(1,1).add_table(1,1).cell(0,0).text = '子表记录'
        doc.add_paragraph('')
        doc.add_paragraph('表后文字')
        doc.sections[0].footer.paragraphs[0].text = '页脚'
        doc.save(f)
        info = self.compare(f,['p1','p3','t1r1','t1r2c2t1r1','footer1p1'])
        self.assertEqual(info['links']['p1'], ['https://example.invalid/other'])

    def test_group_table_notes_order(self):
        from pptx import Presentation
        f = self.work/'现稿.pptx'
        deck = Presentation()
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        group = slide.shapes.add_group_shape()
        group.shapes.add_textbox(2,3,100,100).text = '组合内\v第二行\n第二段'
        table = slide.shapes.add_table(1,2,10,10,10000,10000).table
        table.cell(0,0).text = '原因'
        table.cell(0,1).text = '封装'
        slide.notes_slide.notes_text_frame.text = '备注与主文分开'
        first = deck.slides.add_slide(deck.slide_layouts[6])
        first.shapes.add_textbox(20,20,100,100).text = '先显示'
        ids = deck.slides._sldIdLst
        ids.insert(0,ids[-1])
        deck.save(f)
        info = self.compare(f,['slide1s1','slide2s1s1','slide2s2r1','slide2notes'])
        self.assertEqual(info['records']['slide1s1'], '先显示')

    def test_limits_and_untrusted_input(self):
        f = self.work/'raw.docx'
        with ZipFile(f,'w',ZIP_DEFLATED) as archive:
            archive.writestr('word/document.xml', '<!DOCTYPE r><r/>'.encode('utf-16'))
        self.assertIn('DTD', self.cli('extract',f,code=2))
        with patch.object(sources,'_MAX_EXPANDED',16), self.assertRaisesRegex(ValueError, '展开'):
            sources.extract(f)
        with ZipFile(f,'w') as archive:
            archive.writestr('../outside.xml', 'ignored')
        self.assertIn('非法',self.cli('extract',f,code=2))
        with self.assertRaises(ValueError):
            sources._linked_xml('ppt/presentation.xml', ('slide','https://example.invalid/s.xml',True),'slide')


if __name__ == '__main__':
    unittest.main()
