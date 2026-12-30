"""可选的 LibreOffice 实渲染诊断。仅处理本技能刚生成的本地宽屏 PPTX。

python scripts/office_check.py deck.pptx review --reference A.png B.png
报告和对照图供人工复核，不代表 PowerPoint 实机测试或用户签收。
"""
import argparse
from collections import Counter
from hashlib import sha256
from importlib.util import find_spec
import io
import json
import os
from pathlib import Path
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from xml.etree import ElementTree as ET
from zipfile import ZipFile

SIZE = (1920, 1080)
PROFILE = """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry">
 <item oor:path="/org.openoffice.Office.Common/Security/Scripting">
  <prop oor:name="DisableMacrosExecution" oor:op="fuse"><value>true</value></prop>
  <prop oor:name="DisableActiveContent" oor:op="fuse"><value>true</value></prop>
  <prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop>
 </item>
</oor:items>"""


def probe():
    """仅探测本地程序和模块。不要启动 Office 或更改系统配置。"""
    override = os.environ.get("PPT_SOFFICE")
    choices = [override] if override else [
        "soffice", "libreoffice", "/Applications/LibreOffice.app/Contents/MacOS/soffice",
        str(Path.home() / "Applications/LibreOffice.app/Contents/MacOS/soffice"),
        *(str(Path(os.environ[k]) / "LibreOffice/program/soffice.exe")
          for k in ("ProgramFiles", "ProgramFiles(x86)", "PROGRAMW6432") if os.environ.get(k))]
    executable = next((p for c in choices if (p := shutil.which(c))), None)
    missing = [] if executable else ["LibreOffice"]
    if find_spec("pymupdf") is None and find_spec("fitz") is None:
        missing.append("PyMuPDF")
    if find_spec("PIL") is None:
        missing.append("Pillow")
    hint = ("可选的 Office 对照未启用，缺少 " + "、".join(missing)
            + "。可配置 PPT_SOFFICE 指向 soffice 程序并安装所缺 Python 包。仍可生成 PPTX。"
            if missing else "")
    return dict(ok=not missing, executable=executable, missing=missing, hint=hint)


def _pages(raw):
    """只接受本地形状、文字和带有本页备注的内嵌照片。类型检查不证明来源，勿传入第三方文件。"""
    with ZipFile(io.BytesIO(raw)) as book:
        parts = set(book.namelist())
        if len(parts) != len(book.infolist()) or sum(p.file_size for p in book.infolist()) > 256 << 20:
            raise ValueError("包中有重复条目或展开体积过大")
        def xml(part):
            b = book.read(part)
            if b"<!" in b or b"\0" in b:
                raise ValueError("XML 包含不支持的声明或编码")
            return ET.fromstring(b)
        # Absent on vector-only decks, so there are no new requirements in lite mode.
        media = set()
        used = set()
        for part in parts:
            if re.fullmatch(r'ppt/media/image[0-9]+\.(?:png|jpeg|jpg)', part):
                media.add(part)
                continue
            if (not part.endswith((".xml", ".rels")) and part not in
                    {"docProps/thumbnail.jpeg", "ppt/printerSettings/printerSettings1.bin"}):
                raise ValueError("只检查本技能生成的无嵌入对象、无宏 PPTX")
            if part.endswith(".rels"):
                for rel in xml(part):
                    target = rel.get("Target", "")
                    if (rel.get("TargetMode", "Internal") != "Internal" or ":" in target
                            or "\\" in target or target.startswith("//")):
                        raise ValueError("检测到外部关系，已停止调用 Office")
        pres = xml("ppt/presentation.xml")
        size = pres.find("{*}sldSz")
        if size is None or abs(int(size.get("cx")) * 9 - int(size.get("cy")) * 16) > 16:
            raise ValueError("本入口仅接受 16∶9 宽屏文件")
        links = {x.get("Id"): x.get("Target") for x in xml("ppt/_rels/presentation.xml.rels")}
        pages = []
        for slide in pres.findall("{*}sldIdLst/{*}sldId"):
            rid = slide.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
            path = posixpath.normpath(posixpath.join("ppt", links[rid])).lstrip("/")
            if not re.fullmatch(r"ppt/slides/slide[0-9]+\.xml", path):
                raise ValueError("无法核对页序")
            root = xml(path)
            if any(n.tag.split("}")[-1] in {"graphicFrame", "oleObj"} for n in root.iter()):
                raise ValueError("输入包含本入口不支持的非原生图元")
            if any(n.tag.split("}")[-1] in {"pic","blip"} for n in root.iter()):
                from photo_evidence import office_photos
                used.update(office_photos(book, xml, path, root, media))
            pages.append([n.text or "" for n in root.findall(".//{*}t")])
        if used != media:
            raise ValueError("存在未在图源备注中登记的图片")
        if not pages:
            raise ValueError("缺少幻灯片")
        return pages


def _text_check(runs, actual):
    def normalize(v):
        return "".join(unicodedata.normalize("NFKC", v).split()).replace("\u00ad", "")
    text = normalize(actual)
    keys = [normalize(s) for s in runs]
    missing = [i+1 for i, s in enumerate(keys) if s and s not in text]
    # PDF 提取顺序与绘图顺序可能不同。另查重字，避免单次命中掩盖整行丢失。
    diff = Counter("".join(keys)) - Counter(text)
    return dict(runs=len(keys), missing_run_indices=missing, missing_character_count=sum(diff.values()))


def _convert(exe, raw, folder):
    with tempfile.TemporaryDirectory() as td:
        temp = Path(td).resolve()
        source = temp / "deck.pptx"
        source.write_bytes(raw)
        profile = temp / "profile"
        (profile / "user").mkdir(parents=True)
        (profile / "user/registrymodifications.xcu").write_text(PROFILE, encoding="utf-8")
        command = [exe, "-env:UserInstallation=" + profile.as_uri(), "--headless",
                   "--norestore", "--nologo", "--nodefault", "--convert-to",
                   "pdf:impress_pdf_Export", "--outdir", str(folder), str(source)]
        result = subprocess.run(command, capture_output=True, timeout=180, errors="replace", text=True)
        if result.returncode or not (folder / "deck.pdf").is_file():
            raise RuntimeError("LibreOffice 转换失败，" + (result.stderr or result.stdout)[-800:])


def run(deck, outdir, reference=()):
    info = probe()
    if not info["ok"]:
        raise RuntimeError(info["hint"])
    from PIL import Image, ImageChops, ImageStat
    try:
        import pymupdf as pdf
    except ImportError:
        import fitz as pdf

    src, out = Path(deck), Path(outdir).absolute()
    if src.suffix.lower() != ".pptx" or not src.is_file() or src.stat().st_size > 128 << 20:
        raise ValueError("需要本技能生成的本地 PPTX 文件，最大 128 MiB")
    raw = src.read_bytes()
    expected = _pages(raw)
    if reference and len(reference) != len(expected):
        raise ValueError("PNG 参照数量与幻灯片页数不同，请按页序提供每一页的参照")
    if out.exists():
        raise FileExistsError("请选用新的输出目录")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as td:
        folder = Path(td).resolve() / "review"
        folder.mkdir()
        _convert(info["executable"], raw, folder)
        pages = []
        with pdf.open(str(folder / "deck.pdf")) as doc:
            count = len(doc)
            for i, page in enumerate(doc):
                n = i+1
                rect = page.rect
                pix = page.get_pixmap(matrix=pdf.Matrix(SIZE[0]/rect.width, SIZE[1]/rect.height),
                                      colorspace=pdf.csRGB, alpha=False)
                image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                if image.size != SIZE:
                    if any(abs(a-b) > 1 for a,b in zip(image.size, SIZE)):
                        raise ValueError("渲染尺寸异常")
                    image = image.resize(SIZE, Image.Resampling.LANCZOS)
                image.save(folder / f"page-{n:03d}.png")
                row = dict(page=n, **_text_check(expected[i] if i < len(expected) else [], page.get_text()))
                if reference and i < len(reference):
                    ref = Path(reference[i]).read_bytes()
                    with Image.open(io.BytesIO(ref)) as img:
                        if img.format != "PNG" or img.size != SIZE:
                            raise ValueError(f"第 {n} 页需要 1920×1080 的 PNG 参照")
                        base = Image.new("RGB", SIZE, "white")
                        rgba = img.convert("RGBA")
                        base.paste(rgba, (0,0), rgba)
                    delta = ImageChops.difference(base, image)
                    channels = delta.split()
                    peak = ImageChops.lighter(channels[0], ImageChops.lighter(*channels[1:]))
                    row.update(reference_sha256=sha256(ref).hexdigest(),
                               mean_absolute_rgb=round(sum(ImageStat.Stat(delta).mean)/3, 4),
                               changed_fraction_over_16=round(sum(peak.histogram()[17:])/peak.width/peak.height, 6))
                    both = Image.new("RGB", (2*SIZE[0], SIZE[1]))
                    both.paste(base)
                    both.paste(image, (SIZE[0],0))
                    both.save(folder / f"compare-{n:03d}.png")
                    delta.point(lambda v: min(255,v*3)).save(folder / f"diff-{n:03d}.png")
                pages.append(row)
        report = dict(engine="LibreOffice Impress PDF", deck_sha256=sha256(raw).hexdigest(),
                      expected_pages=len(expected), rendered_pages=count,
                      needs_text_or_count_review=count != len(expected) or any(
                          p["missing_run_indices"] or p["missing_character_count"] for p in pages),
                      note="对照图左侧为原预览，右侧为实渲染。差异图放大三倍色差。文字按去空白后的文本检查，序号从 1 起。请人工核对分页、遮挡和字体。此结果不代表 PowerPoint 实机验证或用户签收。",
                      pages=pages)
        (folder / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        out.mkdir(mode=0o700)
        for part in folder.iterdir():
            part.replace(out / part.name)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("deck")
    parser.add_argument("outdir")
    parser.add_argument("--reference", nargs="+", default=[])
    args = parser.parse_args()
    try:
        report = run(args.deck, args.outdir, args.reference)
    except Exception as exc:
        print(f"office_check: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False))
    return 2 if report["needs_text_or_count_review"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
