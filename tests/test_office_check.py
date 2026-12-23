"""Offline Office rendering is optional. Verify the actual converter when available."""
from importlib.util import find_spec
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import office_check as oc


def example(path):
    from pptx import Presentation
    from pptx.util import Pt
    pres = Presentation()
    pres.slide_width, pres.slide_height = Pt(960), Pt(540)
    for text in ["本地渲染核对", "Test > 37%"]:
        slide = pres.slides.add_slide(pres.slide_layouts[6])
        frame = slide.shapes.add_textbox(Pt(60), Pt(50), Pt(840), Pt(70)).text_frame
        run = frame.paragraphs[0].add_run()
        run.text = text
        run.font.size = Pt(27)
    pres.save(path)


class OptionalOffice(unittest.TestCase):
    def test_missing_office(self):
        with patch.dict(os.environ, {"PPT_SOFFICE": "this-file-does-not-exist-999"}):
            self.assertIn("LibreOffice", oc.probe()["missing"])
            with self.assertRaisesRegex(RuntimeError, "PPT_SOFFICE"):
                oc.run("none.pptx", "none")

    def test_duplicate_and_symbol_diagnostics(self):
        self.assertEqual(oc._text_check(["条件", "通过", "通过"], "条 件通过")["missing_character_count"], 2)
        self.assertEqual(oc._text_check(["仅限≥50%"], "仅限>50%")["missing_run_indices"], [1])

    @unittest.skipUnless(find_spec("pptx"), "requires python-pptx")
    def test_external_relationships_rejected(self):
        f = io.BytesIO()
        example(f)
        g = io.BytesIO()
        with ZipFile(f) as src, ZipFile(g, "w") as dst:
            for name in src.namelist():
                blob = src.read(name)
                if name == "_rels/.rels":
                    blob = blob.replace(b'<Relationship ', b'<Relationship TargetMode="External" ', 1)
                dst.writestr(name, blob)
        with self.assertRaisesRegex(ValueError, "外部关系"):
            oc._pages(g.getvalue())

    @unittest.skipUnless(oc.probe()["ok"] and find_spec("pptx"), "optional Office stack unavailable")
    def test_real_render(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "复核 文件"
            root.mkdir()
            path, out, blank = root / "示例.pptx", root / "对照", root / "空白.png"
            example(path)
            Image.new("RGB", oc.SIZE, "white").save(blank)
            data = path.read_bytes()
            with self.assertRaisesRegex(ValueError, "参照数量"):
                oc.run(path, out, [blank])
            res = subprocess.run([sys.executable, str(SCRIPTS / "office_check.py"), str(path), str(out),
                                  "--reference", str(blank), str(blank)], capture_output=True, timeout=210)
            self.assertEqual(res.returncode, 0, (res.stderr + res.stdout).decode("utf-8", "replace"))
            import json
            doc = json.loads((out / "report.json").read_text("utf-8"))
            self.assertEqual(path.read_bytes(), data)
            self.assertEqual(doc["expected_pages"], 2)
            self.assertEqual(doc["rendered_pages"], 2)
            self.assertGreater(doc["pages"][0]["mean_absolute_rgb"], 0)
            self.assertGreater(doc["pages"][1]["changed_fraction_over_16"], 0)
            self.assertTrue((out / "deck.pdf").is_file())
            with Image.open(out / "compare-002.png") as img:
                self.assertEqual(img.size, (3840, 1080))
            with Image.open(out / "page-001.png") as img:
                self.assertEqual(img.size, oc.SIZE)
            with self.assertRaises(FileExistsError):
                oc.run(path, out)


if __name__ == "__main__":
    unittest.main()
