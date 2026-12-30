"""Embed verified local evidence photos and bind their provenance to speaker notes.

Source identifiers are inert text. No file lookup or network fetch during replay.
"""
import base64
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET


HREF = "{http://www.w3.org/1999/xlink}href"
TAG = "{http://www.w3.org/2000/svg}image"
_CORE = {"id", "x", "y", "width", "height", HREF, "data-subject", "data-photo-sha"}
_WEB = {"data-publisher", "data-title", "data-source"}
_USER = {"data-provided"}
# Base64 must fit in the native parser's 10 MB attribute limit.
_MAX_BYTES = 7 * 1024**2


def _check(ok, msg):
    if not ok:
        raise ValueError(msg)


def _inspect(raw):
    try:
        from PIL import Image
    except ImportError as exc:
        raise ValueError("照片需增强环境。无图片依赖时请使用原生矢量框图，不要省略证据或图源。") from exc
    _check(0 < len(raw) <= _MAX_BYTES, "请提供7 MiB以内的本地实拍原图")
    try:
        with Image.open(BytesIO(raw), formats=["JPEG", "PNG"]) as im:
            _check(im.width * im.height <= 32_000_000 and not getattr(im, "is_animated", False),
                   "请选用清晰的单帧照片")
            exif = im.getexif()
            _check(exif.get(274, 1) == 1 and 34853 not in exif,
                   "请使用方向已校正且不含定位元数据的公开版本")
            im.load()
            return im.format.lower(), im.width, im.height
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError("无法读取JPEG或PNG原图") from exc


def _credit(a):
    public = set(a) == _CORE | _WEB
    _check(public or set(a) == _CORE | _USER, "照片须有唯一出处，不允许外链或附加效果")
    for field in ({"data-subject"} | (_WEB if public else _USER)):
        value = a[field]
        _check(isinstance(value, str) and value.strip() and value == value.strip()
               and value.replace('　', ' ').isprintable() and len(value) <= (2048 if field == "data-source" else 256),
               "请核对照片出处和图位")
    head = f"照片来源（{a['data-subject']}）　"
    if not public:
        return head + "用户提供，" + a["data-provided"]
    url = a["data-source"]
    loc = urlsplit(url)
    _check(loc.scheme in ("http", "https") and loc.hostname and loc.username is None
           and not re.search(r"\s|\\|(?:[?&])(?:token|signature|sig|access_token|x-amz-[^=]*)=", url, re.I),
           "请提供原始发布页的公开稳定网址")
    return head + f"{a['data-publisher']}《{a['data-title']}》　{url}"


def _box(a, iw, ih):
    x, y, w, h = (float(a[k]) for k in ("x", "y", "width", "height"))
    _check(min(w,h) >= 1 and 0 <= x < x+w <= 1920 and 0 <= y < y+h <= 1080 and
           w < 1920 and h < 1080 and w*h < 1920*1080*.9 and abs(h-w*ih/iw) < .01,
           "照片须保持原比例，不能越界或替代整页")
    return x, y, w, h


def place(sheet, file, x, y, width, *, key, subject, publisher=None, title=None,
          url=None, provided=None):
    """Use an approved JPEG/PNG as one picture. Supply either web fields or a user locator."""
    _check(not sheet.g.get("id", "_").startswith("_"), "照片须属于正文图组")
    _check(re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", key)
           and not any(n.get("id") == key for n in sheet.root.iter()), "请指定独立图片ID")
    # The path is a caller-authorized local resource, never read from a deck or SVG.
    file = Path(file)
    _check(file.is_file(), "请使用已核实的本地图像文件")
    with file.open("rb") as f:
        raw = f.read(_MAX_BYTES + 1)
    fmt, iw, ih = _inspect(raw)
    a = {"id": key, "x": str(x), "y": str(y), "width": str(width),
         "height": str(float(width)*ih/iw), "data-photo-sha": sha256(raw).hexdigest(),
         "data-subject": subject, HREF: f"data:image/{fmt};base64," + base64.b64encode(raw).decode()}
    if provided is None:
        a.update({"data-publisher": publisher, "data-title": title, "data-source": url})
    else:
        _check(publisher is title is url is None, "用户原图请只登记原件位置")
        a["data-provided"] = provided
    line = _credit(a)
    _box(a, iw, ih)
    ET.SubElement(sheet.g, "image", a)
    return line


def decode(el):
    """Only this precise, self-contained subset is accepted by both renderers."""
    a = el.attrib
    _check(el.tag == TAG and len(el) == 0 and not el.text and
           re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", el.get("id", "")), "unsupported SVG image，照片对象或标识无效")
    note = _credit(a)
    head, _, body = a[HREF].partition(",")
    _check(head in ("data:image/jpeg;base64", "data:image/png;base64")
           and 0 < len(body) <= 4*((_MAX_BYTES+2)//3), "仅支持内嵌JPEG或PNG照片")
    raw = base64.b64decode(body, validate=True)
    digest = sha256(raw).hexdigest()
    _check(digest == a["data-photo-sha"], "照片与已登记文件不一致")
    fmt, iw, ih = _inspect(raw)
    _check(head == f"data:image/{fmt};base64", "图片类型不符")
    return dict(id=a["id"], kind="image", box=_box(a, iw, ih), value=raw,
                receipt={"sha256": digest, "note": note})


def receipts(nodes):
    """Map each original picture ID to its source line and byte identity."""
    out = {}
    for node in nodes:
        if node["kind"] == "group":
            out.update(receipts(node["children"]))
        elif node["kind"] == "image":
            out[node["id"]] = node["receipt"]
    return out


def append_notes(slide, photos):
    """Append without replacing paragraphs, existing runs, or notes placeholders."""
    if not photos:
        return
    frame = slide.notes_slide.notes_text_frame
    _check(frame is not None, "此页没有可写的演讲者备注")
    existing = {p.text for p in frame.paragraphs}
    for entry in photos.values():
        line = entry["note"]
        if line not in existing:
            paragraph = frame.add_paragraph() if frame.text or frame.paragraphs[0].runs else frame.paragraphs[0]
            paragraph.add_run().text = line
            existing.add(line)


def verify(slide, photos):
    """Only allow actual embedded pictures matched to this page's approved SVG."""
    from pptx.oxml.ns import qn
    pics = slide.element.xpath(".//p:pic")
    _check(len(slide.element.xpath(".//a:blip")) == len(pics) == len(photos),
           "未登记的图片或图片数量不符")
    if not photos:
        return
    _check(slide.has_notes_slide, "缺少本页照片来源")
    frame = slide.notes_slide.notes_text_frame
    _check(frame is not None, "缺少本页演讲者备注")
    lines = {p.text for p in frame.paragraphs}
    seen = set()
    for pic in pics:
        key = pic.xpath("./p:nvPicPr/p:cNvPr")[0].get("name")
        _check(key in photos and key not in seen, "未登记或重复的照片")
        seen.add(key)
        blips = pic.xpath("./p:blipFill/a:blip")
        _check(len(blips) == 1 and not blips[0].get(qn("r:link"))
               and blips[0].get(qn("r:embed")), "照片必须嵌入本页")
        raw = slide.part.related_part(blips[0].get(qn("r:embed"))).blob
        _check(photos[key]["sha256"] == sha256(raw).hexdigest()
               and photos[key]["note"] in lines, "照片或本页来源备注不一致")


def office_photos(book, xml, path, slide, media):
    """Authorize only generated, internal, static pictures with matching slide notes."""
    import posixpath
    ns = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    relpath = "ppt/slides/_rels/" + posixpath.basename(path) + ".rels"
    rels = {}
    for rel in xml(relpath):
        rid = rel.get("Id")
        _check(rid and rid not in rels, "图片关系重复")
        target = posixpath.normpath(posixpath.join("ppt/slides", rel.get("Target", "")))
        rels[rid] = rel.get("Type"), target
    notes = [t for k,t in rels.values() if k == ns + "/notesSlide"]
    _check(len(notes) == 1 and re.fullmatch(r"ppt/notesSlides/notesSlide[0-9]+\.xml",notes[0]),
           "缺少本页照片来源备注")
    lines = set()
    for shape in xml(notes[0]).findall(".//{*}sp"):
        if shape.find("./{*}nvSpPr/{*}nvPr/{*}ph[@type='body']") is not None:
            lines.update("".join(t.text or "" for t in p.findall(".//{*}t"))
                         for p in shape.findall("./{*}txBody/{*}p"))
    pics = slide.findall(".//{*}pic")
    _check(0 < len(pics) == len(slide.findall(".//{*}blip")), "未登记图片")
    used = set()
    for pic in pics:
        props = pic.find("./{*}nvPicPr/{*}cNvPr")
        credit = props.get("descr", "") if props is not None else ""
        _check(credit.startswith("照片来源（") and credit in lines, "没有与照片相符的单页图源备注")
        blips = pic.findall("./{*}blipFill/{*}blip")
        embed = "{" + ns + "}embed"
        _check(len(blips) == 1 and not len(blips[0]) and set(blips[0].attrib) == {embed},
               "仅支持内嵌照片")
        kind, name = rels.get(blips[0].get(embed), (None,None))
        _check(kind == ns + "/image" and name in media, "照片关系无效")
        if name not in used:
            _check(book.getinfo(name).file_size <= _MAX_BYTES, "图片超过校验范围")
            fmt,_,_ = _inspect(book.read(name))
            _check(name.endswith((".jpg",".jpeg") if fmt=="jpeg" else ".png"), "图片格式不符")
            used.add(name)
    return used
