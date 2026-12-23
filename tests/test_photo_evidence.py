"""In-memory, synthetic fixtures only. No services or user content needed."""
from io import BytesIO
from pathlib import Path
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

try:
    from PIL import Image
    from pptx import Presentation
    import fontTools, numpy, lxml
except ImportError as exc:
    raise unittest.SkipTest("Enhanced image dependencies unavailable") from exc

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from ink import Sheet
from native import geometry, _place, _inventory, _emu
from photo_evidence import place, receipts, append_notes, HREF
from proof import guard, Press, readpic

WEB = dict(publisher="测试发布方", title="测试页", url="https://example.org/case?x=1&y=2")
USER = dict(provided="试验材料第6页图2")


def svg(s):
    return ET.tostring(s.root, encoding="utf-8")


def reopen(deck):
    stream = BytesIO()
    deck.save(stream)
    stream.seek(0)
    return Presentation(stream)


class PhotoTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)
        self.png = self.path / "sample.png"
        self.jpg = self.path / "sample.jpg"
        Image.new("RGB", (96, 48), "#1b3956").save(self.png)
        Image.new("RGB", (120, 40), "#883426").save(self.jpg)

    def test_pages_reopen_with_sources_and_original_notes(self):
        deck = Presentation()
        deck.slide_width, deck.slide_height = _emu(1920), _emu(1080)
        pages = []
        for i in range(3):
            slide = deck.slides.add_slide(deck.slide_layouts[6])
            if i == 0:
                run = slide.notes_slide.notes_text_frame.paragraphs[0].add_run()
                run.text = "原有讲稿"
                run.font.bold = True
            s = Sheet().group("work")
            s.text(100, 240, "现场条件")
            if i == 0:
                place(s, self.jpg, 100, 300, 600, key="left", subject="左图", **WEB)
                place(s, self.png, 920, 320, 600, key="right", subject="右图", **USER)
            elif i == 1:
                place(s, self.jpg, 100, 300, 600, key="again", subject="现场", **WEB)
            with Press() as press:
                page, layout, metrics, issues = press.draw(svg(s))
            self.assertFalse(issues)
            if i == 0:
                self.assertEqual(readpic(page).getpixel((1050, 400)), (27, 57, 86))
                self.assertEqual(readpic(layout).getpixel((1050, 400)), (114, 148, 166))
            nodes = geometry(svg(s))
            _place(slide.shapes, nodes, iter(m for m in metrics if m["kind"] == "text"), {})
            photos = receipts(nodes)
            append_notes(slide, photos)
            append_notes(slide, photos)
            pages.append(photos)
        before = _inventory(deck.slides, pages)
        opened = reopen(reopen(deck))
        self.assertEqual(before, _inventory(opened.slides, pages))
        a, b, c = opened.slides
        frame = a.notes_slide.notes_text_frame
        self.assertTrue(frame.paragraphs[0].runs[0].font.bold)
        self.assertTrue(frame.text.startswith("原有讲稿\n"))
        self.assertEqual(frame.text.count(WEB["url"]), 1)
        self.assertIn("测试发布方《测试页》", frame.text)
        self.assertIn(USER["provided"], frame.text)
        self.assertNotIn("左图", b.notes_slide.notes_text_frame.text)
        self.assertIn(WEB["url"], b.notes_slide.notes_text_frame.text)
        self.assertNotIn(USER["provided"], b.notes_slide.notes_text_frame.text)
        self.assertFalse(c.has_notes_slide)
        self.assertNotIn(WEB["url"], str(before[0]["texts"]))
        with self.assertRaises(ValueError):
            _inventory(opened.slides)
        frame.paragraphs[1].text = "不相符的来源"
        with self.assertRaises(ValueError):
            _inventory(opened.slides, pages)

    def test_portable_build_and_office_review(self):
        from unittest.mock import patch
        from native import build
        from office_check import _pages
        from lite import slide
        from frame import estimate
        from zipfile import ZipFile
        import os
        pages = []
        for i in range(3):
            s = Sheet().group("content")
            s.text(120, 300, "结果说明")
            if i != 1:
                place(s, self.jpg, 100, 380, 600, key="testA", subject="左图", **WEB)
                if i == 0:
                    place(s, self.png, 950, 380, 600, key="testB", subject="右图", **USER)
                with self.assertRaisesRegex(ValueError,"增强模式"):
                    slide(svg(s))
            marks,bad = estimate(svg(s))
            self.assertFalse(bad)
            with patch.dict(os.environ, {"PPT_RENDERER": "python"}), Press() as press:
                _, _, measured, issues = press.draw(svg(s))
            self.assertFalse(issues)
            self.assertEqual(len(measured), len(marks))
            pages.append((svg(s),measured))
        raw, report = build(pages)
        self.assertTrue(report["saved_reopened"])
        self.assertEqual(len(report["mapping"][0]["photos"]),2)
        self.assertNotIn("photos",report["mapping"][1])
        self.assertEqual(len(report["mapping"][2]["photos"]),1)
        self.assertEqual(_pages(raw), [["结果说明"]] * 3)
        buff = BytesIO()
        with ZipFile(BytesIO(raw)) as old, ZipFile(buff, "w") as new:
            for name in old.namelist():
                blob = old.read(name)
                if name.startswith("ppt/notesSlides/notesSlide"):
                    blob = blob.replace(b"example.org", b"invalid.org")
                new.writestr(name,blob)
        with self.assertRaisesRegex(ValueError, "图源备注"):
            _pages(buff.getvalue())

    def test_invalid_credits_and_objects_fail_closed(self):
        s = Sheet().group("work")
        for fields in ({}, {"provided":""}, {**WEB, **USER}, {**WEB, "url":"file:///a"},
                       {**WEB, "url":"https://example.org/img?token=private"}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                place(s, self.png, 200, 300, 360, key="site", subject="接头", **fields)
        with self.assertRaises(ValueError):
            place(s, self.png, 0, 0, 1920, key="back", subject="整页", **WEB)
        place(s, self.png, 200, 300, 360, key="site", subject="接头", **WEB)
        guard(svg(s))
        for key, value in ((HREF,"https://example.org/photo"), (HREF,"data:image/svg+xml;base64,WA=="),
                           ("onclick","external()"),("data-photo-sha","0"*64),("height","20"),
                           ("data-publisher",""),("href","file:///photo"),("style","display:none")):
            el = s.g[-1]
            old = dict(el.attrib)
            el.set(key,value)
            for checker in (geometry,guard):
                with self.subTest(key=key, checker=checker), self.assertRaises(ValueError):
                    checker(svg(s))
            el.attrib.clear()
            el.attrib.update(old)


if __name__ == "__main__":
    unittest.main()
