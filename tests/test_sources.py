"""Offline fixtures for extraction and source-level tamper checks. No slide generation."""
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import sources


class SourceTests(unittest.TestCase):
    def setUp(self):
        wd = tempfile.TemporaryDirectory()
        self.addCleanup(wd.cleanup)
        self.path = Path(wd.name)
        self.md = self.path / "source.md"
        self.md.write_text("本期 12 件\n\n约三成\n", "utf-8")

    def test_body_order_empty_paragraph_merged_cell_nested_table_and_footer(self):
        import docx
        doc = docx.Document()
        doc.add_paragraph("说明")
        t = doc.add_table(2, 3)
        t.cell(0,0).merge(t.cell(0,1)).text = "数"
        t.cell(0,2).merge(t.cell(1,2)).text = "分类"
        t.cell(1,1).add_table(1,1).cell(0,0).text = "子表"
        doc.add_paragraph()
        doc.add_paragraph("归属")
        doc.sections[0].footer.paragraphs[0].text = "附注"
        f = self.path / "paper.docx"
        doc.save(f)
        records = sources.extract(f)["records"]
        self.assertEqual(list(records), ["p1", "t1r1", "t1r2", "t1r2c2t1r1","p2","p3","footer1p1"])
        self.assertEqual(records["t1r1"], "数\t\t分类")
        self.assertNotIn("分类", records["t1r2"])
        self.assertEqual(records["p2"], "")
        self.assertEqual(records["p3"], "归属")
        self.assertEqual(records["footer1p1"], "附注")
        self.assertEqual(records["t1r2c2t1r1"], "子表")
        with self.assertRaises(ValueError):
            sources.freeze(f, {"A":["p2"]})

    def test_pptx_shape_order_and_notes(self):
        from pptx import Presentation
        # Exercise parser against a transient outline. No native output or persisted file.
        model = Presentation()
        slide = model.slides.add_slide(model.slide_layouts[6])
        textbox = slide.shapes.add_textbox(10, 10, 1000, 500)
        textbox.text = "观点"
        table = slide.shapes.add_table(1, 2, 10, 10, 1000, 500).table
        table.cell(0,0).text, table.cell(0,1).text = "时期", "当期"
        slide.notes_slide.notes_text_frame.text = "仅供演讲"
        out = dict(records={}, visuals=[], warnings=[])
        with patch("pptx.Presentation",return_value=model):
            sources._slides(b"",out)
        self.assertEqual(out["records"], {"slide1s1":"观点", "slide1s2r1":"时期\t当期",
                                           "slide1notes":"仅供演讲"})

    def test_pdf_page_and_mixed_scan_with_page_number(self):
        import fitz
        with fitz.open() as doc:
            doc.new_page().insert_text((40,55), "Text and figures")
            pg = doc.new_page(width=200, height=200)
            img = fitz.Pixmap(fitz.csRGB, fitz.IRect(0,0,4,4), False)
            img.clear_with(255)
            pg.insert_image(pg.rect, pixmap=img)
            pg.insert_text((20,185), "2")
            f = self.path / "scan.pdf"
            doc.save(f)
        d = sources.extract(f)
        self.assertIn("Text and figures",d["records"]["pg1"])
        self.assertEqual(d["blocked"], ["pg2"])
        self.assertIn("pg2", d["visuals"])
        with self.assertRaisesRegex(ValueError, "pg2"):
            sources.freeze(f, {"A":["pg1"]})

    def test_malformed_selection(self):
        for bad in ({}, {"A":[]}, {"A":["l1","l1"]}, {"":["l1"]}, {"A":["l2"]},
                    {"A":"l1"}, {"A":["l4"]}, {"A":[1]}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                sources.freeze(self.md,bad)

    def test_source_and_quote_binding(self):
        fr = sources.freeze(self.md, {"A":["l1", "l3"]})
        candidate = json.loads(json.dumps(fr))
        candidate["pages"]["A"]["l1"] = "本期 21 件"
        candidate["sha256"] = sources._digest({k:v for k,v in candidate.items() if k!="sha256"})
        with self.assertRaises(ValueError):
            sources.verify(self.md, candidate)
        # A valid different selection cannot impersonate a previously pinned version.
        shorter = sources.freeze(self.md, {"A":["l1"]})
        with self.assertRaises(ValueError):
            sources.verify(self.md, shorter, pin=fr["sha256"])
        self.md.write_text(self.md.read_text("utf-8")+"修订", "utf-8")
        with self.assertRaises(ValueError):
            sources.verify(self.md,fr)

    def test_cli_and_duplicate_json_keys(self):
        file, out = self.path/"selection.json", self.path/"frozen.json"
        file.write_text('{"A":["l1"],"A":["l3"]}', "utf-8")
        cmd = ["freeze", str(self.md), str(file), "-o",str(out)]
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            self.assertNotEqual(sources.main(cmd),0)
            self.assertFalse(out.exists())
            file.write_text('{"A":["l1","l3"]}', "utf-8")
            self.assertEqual(sources.main(cmd),0)
            pin = json.loads(out.read_text("utf-8"))["sha256"]
            self.assertEqual(sources.main(["verify",str(self.md),str(out),"--pin",pin]),0)
            self.assertNotEqual(sources.main(cmd),0)
            self.assertNotEqual(sources.main(["verify",str(self.md),str(out),"--pin","stale"]),0)


if __name__ == "__main__":
    unittest.main()
