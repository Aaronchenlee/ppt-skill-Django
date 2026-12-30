"""Local vector conversion, OOXML inventory and edit checks on a disposable copy."""
from __future__ import annotations

from hashlib import sha256
from io import BytesIO
import photo_evidence
import math
import re

from lxml import etree as ET
from fontTools.svgLib.path import parse_path
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import RecordingPen


def _ok(test, msg):
    if not test:
        raise ValueError(msg)


def _px(v):
    n = float(str(v).removesuffix("px"))
    _ok(math.isfinite(n) and abs(n) < 1e6, "Invalid SVG coordinate")
    return n


def _unit(v):
    t = str(v)
    n = float(t.rstrip("%")) / (100 if t.endswith("%") else 1)
    _ok(0 <= n <= 1, "Invalid gradient stop or opacity")
    return n


def _numbers(s):
    return [_px(t) for t in re.split(r"[ ,\t\r\n]+", s.strip())]


def _color(name):
    if name in ("white", "black"):
        return {"white": "FFFFFF", "black": "000000"}[name]
    _ok(re.fullmatch(r"#(?:[a-fA-F0-9]{3}){1,2}", name), f"Unsupported color {name}")
    return (name[1:] if len(name) == 7 else "".join(x*2 for x in name[1:])).upper()


def _curve(d):
    _ok(not re.search(r"[^-0-9.eE+, \r\n\tMLHVCSQTAZmlhvcsqtaz]", d), "Unsupported path")
    trace, bounds = RecordingPen(), BoundsPen(None)
    parse_path(d, trace)
    trace.replay(bounds)
    _ok(bounds.bounds and any("To" in k and k != "moveTo" for k, _ in trace.value), "Empty path")
    x, y, r, b = map(_px, bounds.bounds)
    return (x, y, max(.001, r-x), max(.001, b-y)), trace.value


def _tag(element):
    return ET.QName(element).localname


def _gradient(node):
    _ok(set(node.attrib) <= {"id", "x1", "x2", "y1", "y2", "gradientUnits"}
        and node.get("gradientUnits", "objectBoundingBox") == "objectBoundingBox", "Gradient units")
    axis = tuple(_unit(node.get(k, d)) for k, d in zip(("x1","y1","x2","y2"), (0,0,1,0)))
    angles = {(0,0,1,0): 0, (1,0,0,0): 180, (0,0,0,1): 90, (0,1,0,0): 270,
              (0,0,1,1): 45, (1,0,0,1): 135, (1,1,0,0): 225, (0,1,1,0): 315}
    _ok(axis in angles, "Unsupported gradient direction")
    stops = []
    for stop in node:
        _ok(_tag(stop) == "stop" and set(stop.attrib) <= {"offset","stop-color","stop-opacity"}, "Gradient stop")
        stops.append((_unit(stop.get("offset")), _color(stop.get("stop-color")), _unit(stop.get("stop-opacity", 1))))
    _ok(len(stops) > 1 and sorted(s[0] for s in stops) == [s[0] for s in stops], "Gradient order")
    return angles[axis], stops


_INHERIT = set(("fill fill-opacity stroke stroke-opacity stroke-width stroke-linecap stroke-linejoin "
                "stroke-dasharray font-family font-size font-weight letter-spacing text-anchor").split())
_ATTRS = _INHERIT | set(("id class opacity x y x1 y1 x2 y2 cx cy r rx ry width height viewBox d points "
                         "version role aria-label shape-rendering text-rendering").split())


def _paint(a, key, gradients):
    name = a.get(key, "black" if key == "fill" else "none")
    if name == "none":
        return None
    opacity = _unit(a.get("opacity", 1)) * _unit(a.get(key+"-opacity", 1))
    url = re.fullmatch(r"url\(#([^\s)]+)\)", name)
    if url:
        _ok(url[1] in gradients, "Undefined gradient")
        return gradients[url[1]], opacity
    return _color(name), opacity


def _primitive(tag, a, text):
    at = lambda *keys: tuple(_px(a.get(k, 0)) for k in keys)
    x, y, w, h = at("x","y","width","height")
    if tag == "line":
        return "line", at("x1","y1","x2","y2"), None
    if tag == "text":
        size = _px(a["font-size"])
        weight = {"bold": "700", "normal": "400"}.get(a.get("font-weight"), a.get("font-weight", "400"))
        _ok(text and text.strip() and "\n" not in text and size > 0 and a.get("stroke","none") == "none",
            "Expected a single line of unstroked text")
        anchor = a.get("text-anchor", "start")
        _ok(anchor in ("start", "middle", "end"), "Text alignment")
        return "text", (x, y), dict(value=text, size=size, anchor=anchor, bold=int(weight) >= 600,
            fonts=[s.strip(chr(34)+chr(39)+" ") for s in a["font-family"].split(",")], spacing=_px(a.get("letter-spacing", 0)))
    if tag in {"circle", "ellipse"}:
        x, y, rx, ry, r = at("cx","cy","rx","ry","r")
        if tag == "circle":
            rx = ry = r
        _ok(min(rx, ry) > 0, "Invalid ellipse")
        return "ellipse", (x-rx, y-ry, 2*rx, 2*ry), None
    if tag == "rect":
        _ok(min(w, h) > 0, "Invalid rectangle")
        rx = min(w/2, _px(a.get("rx", a.get("ry", 0))))
        ry = min(h/2, _px(a.get("ry", a.get("rx", 0))))
        if not rx or not ry:
            return "rect", (x, y, w, h), None
        arc = f"a{rx} {ry} 0 0 1 "
        d = (f"M{x+rx} {y}H{x+w-rx}{arc}{rx} {ry}V{y+h-ry}{arc}{-rx} {ry}"
             f"H{x+rx}{arc}{-rx} {-ry}V{y+ry}{arc}{rx} {-ry}Z")
    elif tag in {"polygon", "polyline"}:
        pts = _numbers(a["points"])
        _ok(len(pts) >= 4 and not len(pts) % 2, "Incomplete polygon")
        d = "M" + " ".join(map(str, pts)) + (" Z" if tag == "polygon" else "")
    elif tag == "path":
        d = a["d"]
    else:
        raise ValueError("Unsupported SVG geometry: " + tag)
    return "path", *_curve(d)


def _ports(nodes):
    lookup = {n["id"]: n for n in nodes}
    for node in nodes:
        links = node.get("links")
        if not links:
            continue
        _ok(node["kind"] == "line" and all(links) and links[0] != links[1], "Invalid connector")
        for i, ref in enumerate(links):
            target = lookup.get(ref)
            _ok(target and target["kind"] == "rect", "Unverified port or cross-group connector")
            x,y,w,h = target["box"]
            sides = [(x+w/2,y),(x,y+h/2),(x+w/2,y+h),(x+w,y+h/2)]
            endpoint = node["box"][2*i:2*i+2]
            hits = [j for j,p in enumerate(sides) if math.dist(endpoint, p) < .0001]
            _ok(len(hits) == 1, "Business edge misses the requested port")
            node.setdefault("ports", []).append((ref,hits[0]))


def geometry(svg: bytes):
    """Preflight and normalize geometry only. Reject unsupported visual semantics."""
    root = ET.fromstring(svg, ET.XMLParser(no_network=True, load_dtd=False, resolve_entities=False,
                                         remove_comments=True, remove_pis=True))
    _ok(not root.getroottree().docinfo.doctype and _tag(root) == "svg", "Unexpected SVG document")
    _ok(_numbers(root.get("viewBox", "0 0 1920 1080")) == [0,0,1920,1080]
        and (_px(root.get("width",1920)), _px(root.get("height",1080))) == (1920,1080), "Canvas changed")
    gradients, ids = {}, set()
    for element in root:
        if _tag(element) == "defs":
            for g in element:
                _ok(_tag(g) == "linearGradient" and g.get("id") and g.get("id") not in gradients,
                    "Unsupported paint definition")
                gradients[g.get("id")] = _gradient(g)

    def walk(parent, inherited):
        _ok(_unit(parent.get("opacity",1)) == 1, "Composited group opacity requires review")
        _ok(all(k in _ATTRS or k.startswith("data-") for k in parent.attrib), "Unsupported group attribute")
        style = {**inherited, **{k:v for k,v in parent.attrib.items() if k in _INHERIT}}
        nodes = []
        for el in parent:
            tag = _tag(el)
            if tag in ("title","desc","defs"):
                continue
            key = el.get("id", f"svg-{len(ids)+1}")
            _ok(key and key not in ids, "Duplicate object identity")
            ids.add(key)
            if tag == "image":
                _ok(_tag(parent) == "g" and parent.getparent() is root
                    and not parent.get("id", "_").startswith("_"), "Unbound photo")
                nodes.append(photo_evidence.decode(el))
                continue
            if tag == "g":
                children = walk(el, style)
                if children:
                    nodes.append(dict(id=key,kind="group",children=children))
                continue
            _ok(not len(el) and all(k in _ATTRS or k.startswith("data-") for k in el.attrib),
                f"Unsupported SVG attributes or children in {key}")
            a = {**style, **el.attrib}
            kind, box, value = _primitive(tag, a, el.text)
            dash = a.get("stroke-dasharray", "none")
            dash = [] if dash == "none" else _numbers(dash)
            _ok(all(x > 0 for x in dash), "Unsupported dash")
            links = (a.get("data-from"), a.get("data-to"))
            stroke = _paint(a, "stroke", gradients)
            width = _px(a.get("stroke-width", 1))
            _ok(not stroke or width > 0, "Zero stroke")
            nodes.append(dict(id=key, kind=kind, box=box, value=value, fill=_paint(a, "fill", gradients),
                              stroke=stroke, width=width, dash=dash*2 if len(dash)%2 else dash,
                              cap=a.get("stroke-linecap", "butt"), join=a.get("stroke-linejoin","miter"),
                              links=links if any(links) else None))
        _ports(nodes)
        return nodes

    items = walk(root, {})
    _ok(ids and items, "Empty SVG")
    return items


# SVG pixels map to half a point on a 13⅓ × 7½ inch slide.
def _emu(n):
    return round(n * 6350)


def _xml(parent, tag, **attrs):
    from pptx.oxml.ns import qn
    return ET.SubElement(parent, qn("a:"+tag), **{k:str(v) for k,v in attrs.items()})


def _fill(parent, paint):
    if not paint:
        _xml(parent, "noFill")
        return
    ink, opacity = paint

    def color(target, value, ratio):
        node = _xml(target, "srgbClr", val=value)
        if ratio < 1:
            _xml(node,"alpha",val=round(ratio*100000))

    if isinstance(ink, str):
        color(_xml(parent,"solidFill"), ink, opacity)
    else:
        angle, stops = ink
        grad = _xml(parent, "gradFill", rotWithShape=1)
        seq = _xml(grad,"gsLst")
        for pos, value, ratio in stops:
            color(_xml(seq,"gs",pos=round(pos*100000)), value, opacity*ratio)
        _xml(grad,"lin",ang=angle*60000,scaled=1)


def _style(shape, n):
    from pptx.oxml.ns import qn
    el = shape._element
    theme = el.find(qn("p:style"))
    if theme is not None:
        el.remove(theme)
    if n["kind"] != "line":
        _fill(el.spPr, n["fill"])
    cap = {"butt":"flat", "round":"rnd", "square":"sq"}[n["cap"]]
    ln = _xml(el.spPr, "ln", w=_emu(n["width"]), cap=cap)
    _fill(ln, n["stroke"])
    if n["stroke"] and n["dash"]:
        dash = _xml(ln,"custDash")
        ds = [round(x*100000/n["width"]) for x in n["dash"]]
        for a,b in zip(ds[::2],ds[1::2]):
            _xml(dash,"ds",d=a,sp=b)
    _ok(n["join"] in ("round","bevel","miter"), "Unsupported join")
    _xml(ln,n["join"],**({"lim":400000} if n["join"] == "miter" else {}))


def _freeform(shape,n):
    from pptx.oxml.ns import qn
    x,y,w,h = n["box"]
    props = shape._element.spPr
    props.remove(props.find(qn("a:prstGeom")))
    geom = _xml(props,"custGeom")
    for name in ("avLst","gdLst","ahLst","cxnLst"):
        _xml(geom,name)
    _xml(geom,"rect",l="l",t="t",r="r",b="b")
    path = _xml(_xml(geom,"pathLst"),"path",w=_emu(w),h=_emu(h),
                fill="norm" if n["fill"] else "none",stroke=int(bool(n["stroke"])))
    for cmd, coords in n["value"]:
        if cmd == "endPath":
            continue
        tag = {"closePath":"close","curveTo":"cubicBezTo","qCurveTo":"quadBezTo",
               "moveTo":"moveTo","lineTo":"lnTo"}[cmd]
        segment = _xml(path,tag)
        for u,v in coords:
            _xml(segment,"pt",x=_emu(u-x),y=_emu(v-y))


def _display_text(value):
    # SVG's default white-space policy collapses horizontal ASCII whitespace.
    return re.sub(r"[ \t\r\n]+", " ", value).strip(" ")


def _textbox(shapes, n, metric):
    from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
    txt, (x,y) = n["value"], n["box"]
    _ok(metric["s"] == txt["value"], "Text run or order changed")
    left, _, right, _ = metric["box"]
    f = txt["size"]
    width = right-left + 2
    align, offset = {"start":(PP_ALIGN.LEFT,0),"middle":(PP_ALIGN.CENTER,.5),
                     "end":(PP_ALIGN.RIGHT,1)}[txt["anchor"]]
    frame = shapes.add_textbox(*map(_emu,(x-width*offset, y-1.06*f, width, 1.4*f)))
    t = frame.text_frame
    t.auto_size, t.word_wrap, t.vertical_anchor = MSO_AUTO_SIZE.NONE, False, MSO_ANCHOR.MIDDLE
    t.margin_top = t.margin_left = t.margin_right = t.margin_bottom = 0
    p = t.paragraphs[0]
    p.alignment = align
    p.space_before = p.space_after = 0
    run = p.add_run()
    run.text = _display_text(txt["value"])
    props = run._r.get_or_add_rPr()
    props.set("sz",str(round(50*f)))
    props.set("b",str(int(txt["bold"])))
    props.set("spc",str(round(50*txt["spacing"])))
    _fill(props, n["fill"])
    for key, family in (("latin",txt["fonts"][0]),("ea",txt["fonts"][-1])):
        _xml(props,key,typeface=family)
    _fill(_xml(frame._element.spPr,"ln"), None)
    return frame


def _place(shapes, nodes, texts, index):
    from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
    for n in nodes:
        kind = n["kind"]
        if kind == "group":
            obj = shapes.add_group_shape()
            children = obj.shapes
            # Compute group bounds once for complex illustrations. ID caching is safe
            # only during a batch with one shape collection and no nested additions.
            batch = getattr(children, "_recalculate_extents", None)
            if batch is not None and all(c["kind"] != "group" for c in n["children"]):
                children.turbo_add_enabled = True
                children._recalculate_extents = lambda: None
                try:
                    _place(children, n["children"], texts, index)
                finally:
                    del children._recalculate_extents
                    children.turbo_add_enabled = False
                batch()
            else:
                _place(children, n["children"], texts, index)
        elif kind == "image":
            obj = shapes.add_picture(BytesIO(n["value"]), *map(_emu,n["box"]))
            # The editable picture carries the same citation as its slide note.
            obj._element.xpath("./p:nvPicPr/p:cNvPr")[0].set("descr",n["receipt"]["note"])
        elif kind == "text":
            obj = _textbox(shapes,n,next(texts))
        elif kind == "line":
            obj = shapes.add_connector(MSO_CONNECTOR.STRAIGHT, *map(_emu,n["box"]))
            _style(obj,n)
        else:
            form = MSO_SHAPE.OVAL if kind == "ellipse" else MSO_SHAPE.RECTANGLE
            obj = shapes.add_shape(form, *map(_emu,n["box"]))
            if kind == "path":
                _freeform(obj,n)
            _style(obj,n)
        obj.name = n["id"]
        index[n["id"]] = obj
    for n in nodes:
        if n.get("ports"):
            obj = index[n["id"]]
            for (key,site), method in zip(n["ports"], (obj.begin_connect, obj.end_connect)):
                method(index[key],site)


def _designed_ports(nodes):
    for n in nodes:
        if n.get("ports"):
            yield [n["id"], [list(port) for port in n["ports"]]]
        if n["kind"] == "group":
            yield from _designed_ports(n["children"])


def preflight(svg):
    """Summarize SVG-only compatibility. This is not an editability or consent decision."""
    nodes = geometry(svg)
    def flatten(items):
        for node in items:
            yield node
            yield from flatten(node.get("children", []))
    counts = {}
    for node in flatten(nodes):
        key = node["kind"]
        counts[key] = counts.get(key,0) + 1
    return dict(svg_sha256=sha256(svg).hexdigest(), geometry=counts,
                declared_port_links=len(list(_designed_ports(nodes))))


def _inventory(deck, photo_pages=None):
    from pptx.oxml.ns import qn
    result = []
    for i, slide in enumerate(deck):
        r = slide.element
        _ok(not r.xpath(".//p:graphicFrame|.//p:oleObj"), "Non-native object")
        photos = photo_pages[i] if photo_pages is not None else {}
        photo_evidence.verify(slide, photos)
        props = r.xpath(".//p:cNvPr")
        lookup = {p.get("id"):p.get("name") for p in props}
        _ok(len(lookup)==len(props), "Duplicate shape ID")
        groups = {}
        for grp in r.xpath(".//p:grpSp"):
            label = grp.xpath("./p:nvGrpSpPr/p:cNvPr")[0].get("name")
            groups[label] = [x.get("name") for x in grp.xpath("./*/*/p:cNvPr")]
        links = []
        for line in r.xpath(".//p:cxnSp"):
            anchors = line.xpath(".//a:stCxn|.//a:endCxn")
            if anchors:
                _ok(len(anchors)==2 and all(a.get("id") in lookup for a in anchors), "Detached edge")
                links.append([line.xpath(".//p:cNvPr")[0].get("name"),
                              [[lookup[a.get("id")],int(a.get("idx"))] for a in anchors]])
        result.append(dict(binding=r.find(qn("p:cSld")).get("name"), shapes=lookup,
            texts=[t.text for t in r.xpath(".//a:t")], ports=links, groups=groups,
            straight_lines=len(r.xpath(".//p:cxnSp")),
            slide_hash=sha256(ET.tostring(r,method="c14n")).hexdigest()))
        if photos:
            result[-1]["photos"] = photos
            result[-1]["notes_hash"] = sha256(ET.tostring(slide.notes_slide.element, method="c14n")).hexdigest()
    _ok(photo_pages is None or len(photo_pages) == len(result), "Photo scope changed")
    return result


def _edit_check(raw, photo_pages=None):
    """Mutate a copy, save it and verify both the text and object movement survived."""
    from pptx import Presentation
    deck = Presentation(BytesIO(raw))
    checks = []
    for slide in deck.slides:
        frames = slide.element.xpath(".//p:sp[p:nvSpPr/p:cNvSpPr[@txBox='1']]//a:t")
        offsets = slide.element.xpath(".//p:sp[not(p:nvSpPr/p:cNvSpPr[@txBox='1'])]/p:spPr/a:xfrm/a:off")
        if frames:
            frames[0].text += " QA"
        if offsets:
            offsets[0].set("x", str(int(offsets[0].get("x"))+6350))
        checks.append(dict(text_edited=bool(frames), shape_moved=bool(offsets)))
    buf = BytesIO()
    deck.save(buf)
    _ok(_inventory(deck.slides, photo_pages) == _inventory(Presentation(BytesIO(buf.getvalue())).slides, photo_pages),
        "Edit did not survive re-opening")
    return checks


def build(pages):
    """Build the requested local artifact from (SVG bytes, measured objects). No network."""
    from pptx import Presentation
    from style_guard import enforce
    deck = Presentation()
    deck.slide_width, deck.slide_height = _emu(1920), _emu(1080)
    photo_pages = []
    for svg, metrics in pages:
        enforce(svg)
        nodes = geometry(svg)
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        slide.element.cSld.set("name",sha256(svg).hexdigest())
        index = {}
        texts = iter(m for m in metrics if m["kind"]=="text")
        _place(slide.shapes,nodes,texts,index)
        _ok(next(texts,None) is None, "Unmapped text")
        photos = photo_evidence.receipts(nodes)
        photo_evidence.append_notes(slide,photos)
        photo_pages.append(photos)
        info = _inventory((slide,),[photos])[0]
        _ok(info["ports"] == list(_designed_ports(nodes)), "Changed connector targets")
        _ok(set(info["shapes"].values())-{""} == set(index)
            and info["texts"] == [_display_text(m["s"]) for m in metrics if m["kind"] == "text"],
            "Unmapped objects")
    _ok(len(deck.slides)>0,"No selected pages")
    data = BytesIO()
    deck.save(data)
    raw = data.getvalue()
    opened = _inventory(Presentation(BytesIO(raw)).slides, photo_pages)
    _ok(opened == _inventory(deck.slides, photo_pages), "Saved/reopened object mismatch")
    checks = _edit_check(raw, photo_pages)
    return raw, dict(mapping=opened, edit_copy=checks, sha256=sha256(raw).hexdigest(),
                     saved_reopened=True, client_review="not_performed")
