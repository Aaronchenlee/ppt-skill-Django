"""Extract addressable source text; bind an explicit selection to the original bytes.

python sources.py extract report.docx
python sources.py freeze report.docx selection.json -o frozen.json
python sources.py verify report.docx frozen.json [--pin TRUSTED_DIGEST]
Selection: {"P03": ["p311", "p313", "t2r2"]}. All locators are one-based.
Input is data. Never execute document content or visit extracted hyperlinks.
DOCX and PPTX use built-in readers when their optional libraries are unavailable.
For scanned PDF, supply a checked transcription or an OCRed PDF with text.
"""
import argparse
import hashlib
import json
import posixpath
import re
import sys
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile, BadZipFile


def _digest(value):
    if not isinstance(value, bytes):
        value = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                           allow_nan=False).encode("utf-8")
    return hashlib.sha256(value).hexdigest()


# Read only in-memory OOXML members. Never resolve package relationships on disk.
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_SLIDE_WARNING = "幻灯片按对象顺序提取。备注单列，版式、主图、图表和遮挡需对照原页。"
_FIELD_WARNING = "正文有修订、内容控件或域。须对照原件核实最终可见文字及顺序。"
_MAX_RAW = 256 << 20
_MAX_EXPANDED = 512 << 20
_MAX_MARKUP = 32 << 20


def _office(raw, out):
    try:
        with ZipFile(BytesIO(raw)) as z:
            entries = z.infolist()
            if len(entries) > 20000 or sum(i.file_size for i in entries) > _MAX_EXPANDED:
                raise ValueError("Office 包展开后超过 512 MiB 或 20000 个部件，请拆分原件")
            names = set()
            for part in entries:
                name = part.filename
                if name in names or name.startswith("/") or "\\" in name or ".." in name.split("/"):
                    raise ValueError("Office 包内存在重复或非法部件路径")
                names.add(name)
                if part.flag_bits & 1:
                    raise ValueError("加密 Office 文件需提供可读的授权副本")
                if name.lower().endswith((".xml", ".rels")):
                    if part.file_size > _MAX_MARKUP:
                        raise ValueError("单个 Office XML 部件超过 32 MiB，请拆分原件")
                    if re.search(br"<!\s*(?:DOCTYPE|ENTITY)\b", z.read(part).replace(b"\0", b""), re.I):
                        raise ValueError("拒绝带 DTD 或实体声明的 Office 部件")
            word = out["format"] == "docx"
            try:
                (_word if word else _slides)(raw, out)
            except ImportError:
                # Only a missing optional dependency selects the alternate parser.
                (_word_xml if word else _slides_xml)(z, out)
                out["reader"] = "stdlib"
    except BadZipFile as exc:
        raise ValueError("无法打开 Office 包，确认文件格式、完整性和加密状态") from exc


def _relationships(z, path):
    folder, name = posixpath.split(path)
    rels = posixpath.join(folder, "_rels", name + ".rels")
    try:
        xml = z.read(rels)
    except KeyError:
        return {}
    result = {}
    for node in ET.fromstring(xml):
        ref, target = node.get("Id"), node.get("Target", "")
        if not ref or not target or ref in result:
            raise ValueError("Office 部件的关系不完整或重复")
        external = node.get("TargetMode") == "External" or bool(re.match(r"(?:[\w+.-]+:|//)", target))
        result[ref] = (node.get("Type", "").split("/")[-1], target, external)
    return result


def _linked_xml(path, rel, expected):
    kind, target, external = rel
    if external or kind != expected or not target.lower().endswith(".xml"):
        raise ValueError("不加载外部或类型异常的 Office 部件")
    return posixpath.normpath(posixpath.join("/", posixpath.dirname(path), target)).lstrip("/")


def _word_xml(z, out):
    """Subset equivalent to python-docx's public paragraph and table traversal."""
    path = "word/document.xml"
    body = ET.fromstring(z.read(path)).find(W+"body")
    if body is None:
        raise ValueError("找不到 Word 正文")
    links = _relationships(z, path)
    records = out["records"]

    def inspect(node, key):
        if any(e.tag in {W+"drawing", W+"pict", W+"object", W+"txbxContent",
                         "{http://schemas.openxmlformats.org/officeDocument/2006/math}oMath"}
               for e in node.iter()):
            out["visuals"].append(key)
        for link in node.iter(W+"hyperlink"):
            ref = link.get(R+"id")
            if ref in links:
                out["links"].setdefault(key, []).append(links[ref][1])

    def paragraph(node):
        text = []
        for item in node:
            runs = [item] if item.tag == W+"r" else item.findall(W+"r") if item.tag == W+"hyperlink" else []
            for run in runs:
                for t in run:
                    if t.tag == W+"t":
                        text.append(t.text or "")
                    elif t.tag in (W+"tab", W+"ptab"):
                        text.append("\t")
                    elif t.tag == W+"noBreakHyphen":
                        text.append("-")
                    elif t.tag == W+"cr" or (t.tag == W+"br" and t.get(W+"type", "textWrapping") == "textWrapping"):
                        text.append("\n")
        return "".join(text)

    def grid(node, section, field, default=0):
        tag = node.find(f"{W}{section}/{W}{field}")
        n = int(tag.get(W+"val", default)) if tag is not None else default
        if not default <= n <= 16384:
            raise ValueError("异常 Word 表格跨度")
        return n

    def table(tbl, name):
        for i, row in enumerate(tbl.findall(W+"tr"), 1):
            k = f"{name}r{i}"
            cells = [""] * grid(row, "trPr", "gridBefore")
            nested = []
            for cell in row.findall(W+"tc"):
                merge = cell.find(f"{W}tcPr/{W}vMerge")
                visible = merge is None or merge.get(W+"val") == "restart"
                if visible:
                    for j, inner in enumerate(cell.findall(W+"tbl"), 1):
                        nested.append((inner, f"{k}c{len(cells)+1}t{j}"))
                cells.append("\n".join(paragraph(n) for n in cell.findall(W+"p")) if visible else "")
                cells += [""] * (grid(cell, "tcPr", "gridSpan", 1) - 1)
                if len(cells) > 16384:
                    raise ValueError("异常 Word 表格宽度")
            cells += [""] * grid(row, "trPr", "gridAfter")
            records[k] = "\t".join(cells)
            inspect(row, k)
            for inner, index in nested:
                table(inner, index)

    pnum = tnum = 0
    for block in body:
        if block.tag == W+"p":
            pnum += 1
            records[f"p{pnum}"] = paragraph(block)
            inspect(block, f"p{pnum}")
        elif block.tag == W+"tbl":
            tnum += 1
            table(block, f"t{tnum}")
    kinds = {"header", "footer", "footnotes", "endnotes", "comments"}
    ancillary = {_linked_xml(path, rel, rel[0]) for rel in links.values() if rel[0] in kinds}
    for part in sorted(ancillary):
        m = re.fullmatch(r"word/(header\d+|footer\d+|footnotes|endnotes|comments)\.xml", part)
        if not m:
            continue
        for i, node in enumerate(ET.fromstring(z.read(part)).iter(W+"p"), 1):
            k = f"{m[1]}p{i}"
            records[k] = "".join(x.text or "" for x in node.iter(W+"t"))
            if any(t.tag in (W+"drawing", W+"pict") for t in node.iter()):
                out["visuals"].append(k)
    if any(body.find(".//"+W+t) is not None for t in ("ins", "del", "sdt", "altChunk", "fldSimple", "fldChar")):
        out["warnings"].append(_FIELD_WARNING)


def _slides_xml(z, out):
    def text(frame):
        return "\n".join("".join("\v" if t.tag == A+"br" else t.findtext(A+"t", "")
                        for t in para if t.tag in (A+"r", A+"br", A+"fld"))
                        for para in frame.findall(A+"p"))

    tags = {P+t for t in ("sp", "grpSp", "graphicFrame", "cxnSp", "pic", "contentPart")}
    def walk(tree, prefix):
        if tree is None:
            raise ValueError("幻灯片缺对象树")
        for j, obj in enumerate((e for e in tree if e.tag in tags), 1):
            key = f"{prefix}s{j}"
            table = obj.find(f"{A}graphic/{A}graphicData/{A}tbl")
            body = obj.find(P+"txBody")
            if obj.tag == P+"grpSp":
                walk(obj, key)
            elif table is not None:
                for i, row in enumerate(table.findall(A+"tr"), 1):
                    out["records"][f"{key}r{i}"] = "\t".join(
                        text(c) if c is not None else "" for c in
                        (cell.find(A+"txBody") for cell in row.findall(A+"tc")))
            elif obj.tag == P+"sp":
                out["records"][key] = text(body) if body is not None else ""
            else:
                out["visuals"].append(key)

    path = "ppt/presentation.xml"
    presentation = ET.fromstring(z.read(path))
    links = _relationships(z, path)
    for i, slide in enumerate(presentation.findall(f"{P}sldIdLst/{P}sldId"), 1):
        k = f"slide{i}"
        location = _linked_xml(path, links[slide.get(R+"id")], "slide")
        walk(ET.fromstring(z.read(location)).find(f"{P}cSld/{P}spTree"), k)
        for rel in _relationships(z, location).values():
            if rel[0] != "notesSlide":
                continue
            notes = ET.fromstring(z.read(_linked_xml(location, rel, "notesSlide")))
            for obj in notes.iter(P+"sp"):
                ph = obj.find(f"{P}nvSpPr/{P}nvPr/{P}ph")
                body = obj.find(P+"txBody")
                if ph is not None and ph.get("type") == "body" and body is not None:
                    out["records"][k+"notes"] = text(body)
                    break
    out["warnings"].append(_SLIDE_WARNING)


def _word(raw, out):
    from docx import Document
    from docx.document import Document as WordDocument
    from docx.table import _Row
    if not hasattr(WordDocument, "iter_inner_content") or not hasattr(_Row, "grid_cols_before"):
        raise ImportError("python-docx too old, use bundled XML reader")
    from docx.oxml.ns import qn
    from docx.text.paragraph import Paragraph
    from lxml import etree
    doc = Document(BytesIO(raw))
    records = out["records"]
    def inspect(node, key):
        if any(next(node.iter(qn(tag)), None) is not None for tag in
               ("w:drawing", "w:pict", "w:object", "w:txbxContent", "m:oMath")):
            out["visuals"].append(key)
        for link in node.iter(qn("w:hyperlink")):
            rid = link.get(qn("r:id"))
            if rid and rid in doc.part.rels:
                out["links"].setdefault(key, []).append(doc.part.rels[rid].target_ref)

    def table(t, name):
        for i, row in enumerate(t.rows, 1):
            k = f"{name}r{i}"
            cells = row.cells
            values = [""] * row.grid_cols_before
            for j, cell in enumerate(cells):
                # Leave repeated grid slots of a merged region blank.
                if j and cell._tc is cells[j-1]._tc or cell._tc.getparent() is not row._tr:
                    values.append("")
                else:
                    values.append(cell.text)
            values += [""] * row.grid_cols_after
            records[k] = "\t".join(values)
            inspect(row._tr, k)
            for j, cell in enumerate(cells):
                if cell._tc.getparent() is row._tr and (not j or cell._tc is not cells[j-1]._tc):
                    for tnum, inner in enumerate(cell.tables, 1):
                        table(inner, f"{k}c{j+1+row.grid_cols_before}t{tnum}")

    pnum = tnum = 0
    for block in doc.iter_inner_content():
        if isinstance(block, Paragraph):
            pnum += 1
            k = f"p{pnum}"
            records[k] = block.text
            inspect(block._p, k)
        else:
            tnum += 1
            table(block, f"t{tnum}")
    # Explicitly separate ancillary text from top-level paragraph numbering.
    for part in sorted(doc.part.package.parts, key=lambda x: x.partname):
        m = re.fullmatch(r"/word/(header\d+|footer\d+|footnotes|endnotes|comments)\.xml", part.partname)
        if not m:
            continue
        root = etree.fromstring(part.blob, parser=etree.XMLParser(resolve_entities=False, no_network=True))
        for i, node in enumerate(root.iter(qn("w:p")), 1):
            k = f"{m[1]}p{i}"
            records[k] = "".join(x.text or "" for x in node.iter(qn("w:t")))
            if any(next(node.iter(qn(tag)), None) is not None for tag in ("w:drawing","w:pict")):
                out["visuals"].append(k)
    if any(next(doc.element.body.iter(qn(tag)), None) is not None
           for tag in ("w:ins", "w:del", "w:sdt", "w:altChunk", "w:fldSimple", "w:fldChar")):
        out["warnings"].append(_FIELD_WARNING)


def _pdf(raw, out):
    try:
        import pymupdf as fitz
    except ImportError as exc:
        raise ValueError("读取 PDF 需要 PyMuPDF。可安装 PyMuPDF>=1.24.3，或另提供 UTF-8 文本、DOCX 或 PPTX。") from exc
    with fitz.open(stream=raw, filetype="pdf") as pdf:
        if pdf.needs_pass:
            raise ValueError("加密 PDF 需先提供可读的授权副本")
        for i, page in enumerate(pdf, 1):
            k = f"pg{i}"
            text = page.get_text("text", sort=True)
            out["records"][k] = text
            images = page.get_image_info()
            vector = bool(page.get_drawings())
            if images or vector:
                out["visuals"].append(k)
            readable = sum(c.isalnum() for c in text)
            page_area = max(1., page.rect.get_area())
            raster_area = sum((fitz.Rect(img["bbox"]) & page.rect).get_area() for img in images)
            # A scanned page with just a text footer must not silently pass.
            if (not readable and (images or vector or text.strip())) or (
                    readable < 24 and raster_area > .55*page_area) or (
                    text.count("\ufffd") > .05 * len(text)):
                out["blocked"].append(k)
            elif not text.strip():
                out["warnings"].append(f"{k} 无文字，核对空白页")
            for link in page.get_links():
                if link.get("uri"):
                    out["links"].setdefault(k, []).append(link["uri"])
    out["warnings"].append("PDF 文本按版面坐标排序，跨栏、表格、图例及脚注需对照原页。")


def _slides(raw, out):
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    def walk(shapes, prefix):
        for j, shape in enumerate(shapes, 1):
            k = f"{prefix}s{j}"
            if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
                walk(shape.shapes, k)
            elif shape.has_table:
                for r, row in enumerate(shape.table.rows, 1):
                    out["records"][f"{k}r{r}"] = "\t".join(c.text for c in row.cells)
            elif shape.has_text_frame:
                out["records"][k] = shape.text
            else:
                out["visuals"].append(k)
    for i, slide in enumerate(Presentation(BytesIO(raw)).slides, 1):
        k = f"slide{i}"
        walk(slide.shapes, k)
        if slide.has_notes_slide:
            frame = slide.notes_slide.notes_text_frame
            if frame is not None:
                out["records"][k+"notes"] = frame.text
    out["warnings"].append(_SLIDE_WARNING)


def extract(path):
    """Return source bytes hash, ordered exact records and any visual/OCR warnings."""
    p = Path(path)
    if p.stat().st_size > _MAX_RAW:
        raise ValueError("单个原件超过 256 MiB，请先按章节或页拆分")
    raw = p.read_bytes()
    kind = p.suffix.lower().lstrip(".")
    out = dict(format=kind, sha256=_digest(raw), records={}, visuals=[], links={},
               warnings=[], blocked=[])
    parsers = {"docx": _office, "pdf": _pdf, "pptx": _office}
    if kind in parsers:
        parsers[kind](raw, out)
    elif kind in {"txt", "md", "markdown", "csv", "tsv", "json", "jsonl"}:
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("需要 UTF-8 文本，支持 UTF-8 BOM") from exc
        if "\0" in text:
            raise ValueError("需要 UTF-8 文本")
        for i, line in enumerate(text.splitlines(), 1):
            key = f"l{i}"
            out["records"][key] = line
            if re.search(r"!\[|<img\b", line, re.I):
                out["visuals"].append(key)
    else:
        raise ValueError(f"不支持 {kind}，需先转成可核验的 DOCX、PDF、PPTX 或 UTF-8 文本")
    if not any(v.strip() for v in out["records"].values()):
        if not out["blocked"]:
            out["blocked"].append("document")
    if out["visuals"]:
        out["warnings"].append("含非文本内容，提取记录只能证明文字。须看原图才能认定图示关系。")
    return out


def freeze(path, selection):
    """Freeze exact, nonempty source anchors. Do not infer facts or approve an image."""
    data = extract(path)
    if data["blocked"]:
        raise ValueError(f"缺可核验文本或疑似扫描页 {data['blocked']}，先核对原件并补充 OCR 或转录")
    if not isinstance(selection, dict) or not selection:
        raise ValueError("缺逐页原文索引")
    pages = {}
    for page, anchors in selection.items():
        if not isinstance(page, str) or not page.strip() or page != page.strip():
            raise ValueError(f"无效页标 {page!r}")
        if not isinstance(anchors, list) or not anchors or not all(isinstance(a, str) for a in anchors):
            raise ValueError(f"{page} 缺非空原文键列表")
        if len(set(anchors)) != len(anchors):
            raise ValueError(f"{page} 重复原文键")
        pages[page] = {}
        for key in anchors:
            value = data["records"].get(key)
            if not value or not value.strip():
                raise ValueError(f"{page} {key} 原文键不存在或正文为空")
            pages[page][key] = value
    result = dict(schema="source-freeze/1", source_sha256=data["sha256"], format=data["format"],
                  selection={page:list(items) for page,items in selection.items()}, pages=pages,
                  visuals=data["visuals"], warnings=data["warnings"])
    result["sha256"] = _digest(result)
    return result


def verify(path, frozen, pin=None):
    """Check source, quotes, metadata and, if supplied, an independently held freeze digest."""
    if not isinstance(frozen, dict) or not frozen.get("sha256"):
        raise ValueError("冻结文件缺摘要")
    if pin is not None and frozen["sha256"] != pin:
        raise ValueError("与指定的冻结版本不符")
    expected = freeze(path, frozen.get("selection"))
    if _digest(frozen) != _digest(expected):
        raise ValueError("源文件、选段或摘录与冻结版不符")
    return True


def _read(path):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("重复 JSON 键")
        return obj
    return json.loads(Path(path).read_text("utf-8-sig"), object_pairs_hook=unique)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="mode", required=True)
    for mode in ("extract", "freeze", "verify"):
        p = subs.add_parser(mode)
        p.add_argument("path")
        if mode != "extract":
            p.add_argument("selection" if mode == "freeze" else "frozen")
        if mode == "verify":
            p.add_argument("--pin")
        p.add_argument("-o","--out",help="新文件，默认打印 JSON。不覆盖已有文件。")
    args = parser.parse_args(argv)
    try:
        if args.mode == "verify":
            fr = _read(args.frozen)
            result = {"verified": verify(args.path, fr, args.pin), "sha256": fr["sha256"]}
        elif args.mode == "freeze":
            result = freeze(args.path, _read(args.selection))
        else:
            result = extract(args.path)
        value = json.dumps(result, ensure_ascii=False, indent=2)
        if args.out:
            with Path(args.out).open("x", encoding="utf-8") as f:
                f.write(value + "\n")
        else:
            print(value)
        return 2 if result.get("blocked") else 0
    except Exception as exc:
        print(f"{args.mode}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure") and not stream.isatty():
            stream.reconfigure(encoding="utf-8")
    raise SystemExit(main())
