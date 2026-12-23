"""Probe synthetic presentations. No actual templates or screenshots are stored."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import template_probe


class TemplateProbeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "private-name.pptx"
        self.prs = Presentation()
        self.prs.slide_width = Inches(16)
        self.prs.slide_height = Inches(9)

    def inspect(self, page=1):
        self.prs.save(self.path)
        with patch("socket.socket.connect", side_effect=AssertionError("unexpected network")):
            return template_probe.probe(self.path, page)

    def test_inherited_subtitle_and_insets(self):
        layout = self.prs.slide_layouts[0]
        for shape in list(layout.shapes):
            if shape.placeholder_format.idx != 1:
                layout.shapes._spTree.remove(shape.element)
        slot = layout.placeholders.get(idx=1)
        slot.left, slot.top = Inches(1), Inches(.5)
        slot.width, slot.height = Inches(12), Inches(1)
        slot.text_frame.margin_left, slot.text_frame.margin_top = Inches(.2), 0
        slot.text_frame.margin_right, slot.text_frame.margin_bottom = Inches(.1), 0
        props = slot.element.xpath("p:txBody/a:lstStyle/a:lvl1pPr")[0]
        defaults = OxmlElement("a:defRPr")
        defaults.set("sz", "2650")
        defaults.set("b", "1")
        face = OxmlElement("a:ea")
        face.set("typeface", "Test Family")
        defaults.append(face)
        for node in props.findall(qn("a:defRPr")):
            props.remove(node)
        props.append(defaults)
        self.prs.slides.add_slide(layout)
        data = self.inspect()
        self.assertIn("subtitle_as_title", data["warnings"])
        title = data["title"]
        self.assertEqual(title["kind"], "SUBTITLE")
        self.assertEqual(title["layer"], "slide")
        self.assertEqual(title["rect_px"], dict(x=120, y=60, w=1440, h=120))
        self.assertEqual(title["text_rect_px"], dict(x=144, y=60, w=1404, h=120))
        self.assertEqual(title["font"]["size_pt"], 26.5)
        self.assertEqual(title["font"]["size_px"], 44.17)
        self.assertTrue(title["font"]["bold"])
        self.assertEqual(title["font"]["east_asian"], "Test Family")
        self.assertNotIn("non_16_9_separate_xy_scales", data["warnings"])

    def test_real_title_priority_and_slide_overrides(self):
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[0])
        title = slide.shapes.title
        title.text = "Private content"
        run = title.text_frame.paragraphs[0].runs[0]
        run.font.size, run.font.name, run.font.bold = Pt(34), "Test Font", False
        title.text_frame.margin_left = 0
        data = self.inspect()
        self.assertEqual(data["title"]["kind"], "CENTER_TITLE")
        self.assertEqual(data["title"]["insets_px"]["left"], 0)
        self.assertEqual(data["title"]["font"]["size_pt"], 34)
        self.assertEqual(data["title"]["font"]["latin"], "Test Font")
        self.assertIs(data["title"]["font"]["bold"], False)

    def test_page_selection_and_master_geometry(self):
        self.prs.slide_width = Inches(12)
        self.prs.slides.add_slide(self.prs.slide_layouts[0])
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[1])
        master = slide.slide_layout.slide_master
        master.shapes[0].left = Inches(1.5)
        data = self.inspect(2)
        self.assertEqual(data["page"], 2)
        self.assertIn("non_16_9_separate_xy_scales", data["warnings"])
        self.assertEqual(data["title"]["rect_emu"]["x"], Inches(1.5))
        self.assertEqual(data["title"]["rect_px"]["x"], 240)
        self.assertEqual({p["layer"] for p in data["placeholders"]}, {"slide","layout","master"})
        for page in (0, -1, 3):
            with self.assertRaisesRegex(ValueError, "page_out_of_range"):
                template_probe.probe(self.path, page)

    def test_layout_header_master_background_footer_collision(self):
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[1])
        layout = slide.slide_layout
        master = layout.slide_master
        header = slide.shapes.add_textbox(Inches(.5), Inches(.5), Inches(2), Inches(.5))
        header.element.xpath("p:nvSpPr/p:cNvPr")[0].set("id", "100")
        layout.shapes._spTree.append(header.element)
        footer = slide.shapes.add_textbox(Inches(1), Inches(8), Inches(4), Inches(.5))
        footer.element.xpath("p:nvSpPr/p:cNvPr")[0].set("id", "101")
        layout.shapes._spTree.append(footer.element)
        bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, Inches(7), Inches(16), Inches(2))
        bg.element.xpath("p:nvSpPr/p:cNvPr")[0].set("id", "102")
        master.shapes._spTree.append(bg.element)
        # Force the body placeholder to intersect the layout footer.
        body = slide.placeholders[1]
        body.left, body.top = Inches(.5), Inches(2)
        body.width, body.height = Inches(10), Inches(6.5)
        data = self.inspect()
        guards = {r["id"]:r["edge"] for r in data["protected_regions"]}
        self.assertEqual(guards["layout:100"], "header")
        self.assertEqual(guards["layout:101"], "footer")
        self.assertEqual(data["background_candidates"][0]["id"], "master:102")
        hits = {r.get("with") for r in data["risks"] if r["code"] == "protected_overlap"}
        self.assertTrue({"layout:100", "layout:101"}.issubset(hits))
        self.assertNotIn("master:102", hits)
        layout._element.set("showMasterSp", "0")
        self.assertEqual(self.inspect()["background_candidates"], [])

    def test_existing_footer_overlap_and_hidden_shapes(self):
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        for x in (1, 1.5, 2):
            frame = slide.shapes.add_textbox(Inches(x), Inches(8.2), Inches(2), Inches(.5))
            frame.text = "Private footer text"
        frame.element.xpath("p:nvSpPr/p:cNvPr")[0].set("hidden", "true")
        report = self.inspect()
        self.assertEqual(sum(r["code"] == "existing_edge_overlap" for r in report["risks"]), 1)
        self.assertNotIn("Private footer text", json.dumps(report))

    def test_cli_no_source_content_no_file_changes(self):
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        item = slide.shapes.add_textbox(0, 0, Inches(4), Inches(.5))
        item.name, item.text = "private-object", "private-words"
        item.text_frame.paragraphs[0].runs[0].hyperlink.address = "https://private.example"
        slide.notes_slide.notes_text_frame.text = "private-notes"
        self.prs.save(self.path)
        before = self.path.read_bytes()
        args = [sys.executable, template_probe.__file__, str(self.path), "--page"]
        ok = subprocess.run(args + ["1"], capture_output=True, text=True, check=True)
        self.assertIsNone(json.loads(ok.stdout)["title"])
        self.assertNotIn("private", ok.stdout + ok.stderr)
        bad = subprocess.run(args + ["2"], capture_output=True, text=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("page_out_of_range", bad.stderr)
        self.assertNotIn("private", bad.stdout + bad.stderr)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])


if __name__ == "__main__":
    unittest.main()
