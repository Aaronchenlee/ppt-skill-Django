"""Inspect one PPTX page without exporting its text, names, images or metadata.

Run python3 scripts/template_probe.py input.pptx --page 1. All *_px values
use the normalized drawing plane, not the monitor's DPI. Rectangles are
unrotated frame bounds. Font observations describe the first paragraph/run.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from lxml import etree as ET
from pptx import Presentation
from pptx.enum.shapes import PP_PLACEHOLDER as PH
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn
from pptx.util import Pt


W, H = 1920, 1080
TITLES = {"TITLE", "CENTER_TITLE", "VERTICAL_TITLE"}
FOOTERS = {"DATE", "SLIDE_NUMBER", "FOOTER"}
EDGES = FOOTERS | {"HEADER"}
FALSE = {"false", "0", "off"}


def _chain(shape, layer, layout, master):
    """Match slide to layout by idx and layout to master by placeholder role."""
    yield shape
    if not shape.is_placeholder or layer == "master":
        return
    if layer == "slide":
        shape = layout.placeholders.get(idx=shape.placeholder_format.idx)
        if shape is None:
            return
        yield shape
    role = shape.placeholder_format.type
    if role.name in TITLES:
        role = PH.TITLE
    elif role.name not in EDGES:
        role = PH.BODY
    parent = master.placeholders.get(role)
    if parent is not None:
        yield parent


def _theme_faces(master):
    """Only resolve explicit theme faces. An empty ea may be script-dependent."""
    try:
        theme = master.part.part_related_by(RT.THEME)
    except KeyError:
        return {}
    xml = ET.fromstring(theme.blob, ET.XMLParser(resolve_entities=False, no_network=True))
    faces = {}
    for name, prefix in (("majorFont", "+mj-"), ("minorFont", "+mn-")):
        group = xml.find(".//" + qn("a:fontScheme") + "/" + qn("a:" + name))
        if group is not None:
            for tag, key in (("latin", "lt"), ("ea", "ea")):
                face = group.find(qn("a:" + tag))
                if face is not None and face.get("typeface"):
                    faces[prefix + key] = face.get("typeface")
    return faces


def _attr(nodes, key, default=None):
    return next((n.get(key) for n in nodes if n.get(key) is not None), default)


def _font(chain, kind, master, presentation, faces):
    """Read local formatting before inherited list defaults and master styles."""
    nodes = []
    for shape in chain:
        root = shape.element
        first = root.xpath("p:txBody/a:p[1]")
        if first:
            p = first[0]
            nodes.extend(p.xpath("a:r[1]/a:rPr | a:fld[1]/a:rPr"))
            if not p.xpath("a:r | a:fld"):
                nodes.extend(p.xpath("a:endParaRPr"))
            nodes.extend(p.xpath("a:pPr/a:defRPr"))
        nodes.extend(root.xpath("p:txBody/a:lstStyle/a:lvl1pPr/a:defRPr"))
        nodes.extend(root.xpath("p:txBody/a:lstStyle/a:defPPr/a:defRPr"))
    style = "titleStyle" if kind in TITLES else "bodyStyle" if kind in {
        "SUBTITLE", "BODY", "OBJECT", "VERTICAL_BODY", "VERTICAL_OBJECT"} else "otherStyle"
    for owner, path in ((master, f"p:txStyles/p:{style}"), (presentation, "p:defaultTextStyle")):
        for prop in ("a:lvl1pPr", "a:defPPr"):
            nodes.extend(owner._element.xpath(f"{path}/{prop}/a:defRPr"))

    def family(tag):
        name = _attr([c for n in nodes for c in n.findall(qn(tag)) if c.get("typeface")],
                     "typeface")
        return faces.get(name, name)

    size, bold = _attr(nodes, "sz"), _attr(nodes, "b")
    return {"size_pt": int(size) / 100 if size else None, "latin": family("a:latin"),
            "east_asian": family("a:ea"), "bold": bold not in FALSE if bold else None}


def _inspect(shape, layer, chain, scale, master, presentation, faces):
    ph = shape.placeholder_format if shape.is_placeholder else None
    kind = ph.type.name if ph is not None else getattr(shape.shape_type, "name", "UNKNOWN")
    item = {"id": f"{layer}:{shape.shape_id}", "layer": layer, "kind": kind}
    if ph is not None:
        item["idx"] = ph.idx
    dims = [next((v for s in chain if (v := getattr(s.element, key, None)) is not None), None)
            for key in ("x", "y", "cx", "cy")]
    if None in dims:
        item["rect_px"] = None
        return item
    item["rect_emu"] = dict(zip("xywh", dims))
    x, y, w, h = rect = [val * factor for val, factor in zip(dims, scale * 2)]
    item["rect_px"] = dict(zip("xywh", map(_round, rect)))
    if shape.has_text_frame and (ph is not None or shape.element.xpath("p:txBody/a:p/a:r | p:txBody/a:p/a:fld")):
        props = [node for s in chain for node in s.element.xpath("p:txBody/a:bodyPr")]
        margins = [int(_attr(props, key, default)) * factor
                   for key, default, factor in zip(("lIns", "tIns", "rIns", "bIns"),
                                                    (91440, 45720) * 2, scale * 2)]
        left, top, right, bottom = margins
        item["insets_px"] = dict(zip(("left", "top", "right", "bottom"), map(_round, margins)))
        inner = (x+left, y+top, w-left-right, h-top-bottom)
        item["text_rect_px"] = dict(zip("xywh", map(_round, inner)))
        font = _font(chain, kind, master, presentation, faces)
        if font["size_pt"] is not None:
            font["size_px"] = _round(Pt(font["size_pt"]) * scale[1])
        item["font"] = font
    return item


def _round(value):
    return round(value, 2)


def _overlap(a, b):
    return all(min(a[k]+a[d], b[k]+b[d]) > max(a[k], b[k]) for k, d in (("x","w"), ("y","h")))


def _regions(items, warnings, risks):
    # Master-only placeholders are style definitions, not additional slide objects.
    slots = [s for s in items if "idx" in s and s["layer"] != "master"]
    effective = {}
    for item in slots:  # ordered slide, layout
        effective.setdefault(item["idx"], item)
    candidates = [s for s in effective.values() if s["kind"] in TITLES | {"SUBTITLE"}]
    title = min(candidates, key=lambda s: (s["kind"] == "SUBTITLE", s["layer"] != "slide"),
                default=None)
    if title is None:
        warnings.append("no_title_placeholder")
    elif title["kind"] == "SUBTITLE":
        warnings.append("subtitle_as_title")
    if title and title["layer"] == "layout":
        warnings.append("title_on_layout_only")

    guards, backgrounds = [], []
    for s in items:
        r = s["rect_px"]
        if not r:
            continue
        if "idx" in s and (s["kind"] not in EDGES or effective.get(s["idx"]) is not s):
            continue
        # A full-width backing shape may be a design surface. Verify it visually.
        if (r["w"] >= .9*W and r["h"] >= .08*H and
                s["kind"] in {"AUTO_SHAPE", "PICTURE"} and "font" not in s):
            backgrounds.append(s)
            continue
        if s["kind"] == "HEADER" or (s["kind"] not in FOOTERS and r["y"]+r["h"] <= .2*H):
            edge = "header"
        elif s["kind"] in FOOTERS or r["y"] >= .8*H:
            edge = "footer"
        else:
            continue
        guards.append(dict(s, edge=edge))

    top = max((s["rect_px"]["y"]+s["rect_px"]["h"] for s in guards if s["edge"] == "header"),
              default=0)
    if title and title["rect_px"]:
        top = max(top, title["rect_px"]["y"] + title["rect_px"]["h"])
    bottom = min((s["rect_px"]["y"] for s in guards if s["edge"] == "footer"), default=H)
    if top >= bottom:
        risks.append({"code": "no_body_band"})
    for i, a in enumerate(guards):
        for b in guards[i+1:]:
            if _overlap(a["rect_px"], b["rect_px"]):
                risks.append({"code": "existing_edge_overlap", "id": a["id"], "with": b["id"]})
    for s in effective.values():
        if not s["rect_px"] or s["kind"] in EDGES:
            continue
        for g in guards:
            if _overlap(s["rect_px"], g["rect_px"]):
                risks.append({"code": "protected_overlap", "id": s["id"], "with": g["id"]})
        if title and title is not s and title["rect_px"] and _overlap(s["rect_px"], title["rect_px"]):
            risks.append({"code": "title_overlap", "id": s["id"], "with": title["id"]})
    return {"title": title, "protected_regions": guards, "background_candidates": backgrounds,
            "body_band_px": {"top": _round(top), "bottom": _round(bottom)}}


def probe(path, page=1):
    """Return JSON-safe observations only. Never save or render a presentation."""
    with Path(path).open("rb") as stream:
        prs = Presentation(stream)
    if page < 1 or page > len(prs.slides):
        raise ValueError("page_out_of_range")
    width, height = prs.slide_width, prs.slide_height
    if not width or not height or min(width, height) <= 0:
        raise ValueError("missing_page_size")
    scale = (W / width, H / height)
    slide = prs.slides[page - 1]
    layout, master = slide.slide_layout, slide.slide_layout.slide_master
    faces = _theme_faces(master)
    warnings, risks, items = [], [], []
    # Tolerate the rounding of common metric widescreen page sizes.
    if abs(9*width / (16*height) - 1) > .001:
        warnings.append("non_16_9_separate_xy_scales")
    show_layout = slide._element.get("showMasterSp") not in FALSE
    show_master = show_layout and layout._element.get("showMasterSp") not in FALSE
    for layer, owner, visible in (("slide", slide, True), ("layout", layout, show_layout),
                                  ("master", master, show_master)):
        for shape in owner.shapes:
            if not visible and not shape.is_placeholder:
                continue
            if shape.element.xpath('./*/p:cNvPr[@hidden="1" or @hidden="true"]'):
                continue
            chain = list(_chain(shape, layer, layout, master))
            s = _inspect(shape, layer, chain, scale, master, prs, faces)
            items.append(s)
            if s["kind"] == "GROUP" or shape.rotation:
                warnings.append("group_or_rotation_check_bounds")
            r = s["rect_px"]
            if not r:
                risks.append({"code": "unknown_geometry", "id": s["id"]})
            elif min(r["x"],r["y"]) < 0 or r["x"]+r["w"] > W+.01 or r["y"]+r["h"] > H+.01:
                risks.append({"code": "outside_page", "id": s["id"]})
            if "text_rect_px" in s and min(s["text_rect_px"][d] for d in "wh") <= 0:
                risks.append({"code": "no_text_area", "id": s["id"]})
            if any(str(face).startswith("+") for face in s.get("font", {}).values()):
                warnings.append("unresolved_theme_font")
    regions = _regions(items, warnings, risks)
    # Blank layouts often contain manually positioned title boxes. Report
    # plausible frames for review without changing the confirmed title or guards.
    title_candidates = []
    if regions["title"] is None:
        for shape in slide.shapes:
            if shape.is_placeholder or not shape.has_text_frame or not shape.text.strip():
                continue
            candidate = next((item for item in items if item["id"] == f"slide:{shape.shape_id}"), None)
            rect = candidate.get("rect_px") if candidate else None
            if rect and 0 <= rect["y"] < .18 * H and rect["w"] >= .25 * W:
                title_candidates.append(candidate)
        title_candidates.sort(key=lambda item: (item["rect_px"]["y"], item["rect_px"]["x"]))
    return {"page": page, "page_count": len(prs.slides),
            "layout": {"name": layout.name, "slide_placeholder_count": len(slide.placeholders)},
            "title_candidates": title_candidates,
            "canvas": {"width_emu": width, "height_emu": height, "width_px": W, "height_px": H},
            "placeholders": [s for s in items if "idx" in s], **regions, "risks": risks,
            "warnings": list(dict.fromkeys(warnings)),
            "scope": "First-run style and unrotated frame bounds. Edge bands are estimates. "
                     "Check rendered text, visibility, groups and background manually."}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("--page", type=int, default=1, help="One-based page number")
    args = p.parse_args()
    try:
        result = probe(args.input, args.page)
    except Exception as exc:
        # Do not echo XML, relationship targets or private paths from parser errors.
        code = str(exc) if str(exc) in {"page_out_of_range", "missing_page_size"} else "unreadable_pptx"
        p.error(code)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
