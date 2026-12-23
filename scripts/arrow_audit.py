"""Advisory geometry checks for unmarked, hand-drawn Sheet arrows."""
from itertools import combinations
from typing import NamedTuple
from xml.etree import ElementTree as ET

from style_guard import _paths, _walk


class _Arrow(NamedTuple):
    start: complex
    tip: complex
    axis: complex
    width: float


def _heads(points, wedge):
    """Try each vertex as apex. Work in local coordinates along the arrow."""
    for i, tip in enumerate(points):
        p = points[i:] + points[:i]
        base = (p[1] + p[-1]) / 2
        depth, width = abs(tip-base), abs(p[1]-p[-1])
        if width < 7 or not .35*width < depth < 1.9*width:
            continue
        axis = (tip-base)/depth
        if abs(((p[1]-base)/axis).real) > .04*width:
            continue
        if not wedge:
            yield _Arrow(base, tip, axis, width)
            continue
        # Seven vertices: centered neck with two shoulders and a rectangular tail.
        a,b,c,d = [(q-base)/axis for q in p[2:6]]
        if (.12*width < abs(a.imag) < .4*width and b.real < -.5*width
                and max(abs(a.real), abs(d.real), abs(a.imag+d.imag),
                        abs(b.real-c.real), abs(a.imag-b.imag), abs(c.imag-d.imag)) < .04*width
                and a.imag*((p[1]-base)/axis).imag > 0):
            yield _Arrow((p[3]+p[4])/2, tip, axis, width)


def _arrows(root):
    shafts, triangles, wedges = {}, [], []
    gradients = {f"url(#{e.get('id')})" for e in root.iter()
                 if e.tag.split('}')[-1] in ('linearGradient','radialGradient')}
    for el in root.iter():
        if 'data-flow-part' in el.attrib or 'transform' in el.attrib or el.get('display') == 'none':
            el.tag = 'skip'  # Skip the whole subtree, including grouped routing geometry.
    for tag, attrs, *_ in _walk(root):
        if tag not in ('line','path','polygon','polyline'):
            continue
        stroke, fill = attrs.get('stroke','none'), attrs.get('fill','black')
        for pts in _paths(tag,attrs):
            p = [complex(*xy) for xy in pts]
            if stroke != 'none' and p[0] != p[-1] and tag != 'polygon' and p[-1] != p[-2]:
                shafts.setdefault(stroke.lower(), []).append((p[0],p[-2],p[-1]))
            if tag == 'path' and any(c in attrs['d'].upper() for c in 'ACQST'):
                continue  # Bézier controls are not polygon corners.
            if p[0] == p[-1]:
                p.pop()
            if len(p) == 3 and fill != 'none' and tag != 'line':
                triangles.extend((fill.lower(),h) for h in _heads(p,False))
            if len(p) == 7 and fill in gradients:
                wedges.extend(_heads(p,True))

    links = []
    for color,h in triangles:
        for start,prev,end in shafts.get(color,()):
            # The shaft must end inside the matching triangle, along its axis.
            offset = (end-h.start)/h.axis
            if (-.08*h.width <= offset.real <= abs(h.tip-h.start)
                    and abs(offset.imag) <= .1*h.width and abs(start-end) >= h.width
                    and ((end-prev)/h.axis).real >= .95*abs(end-prev)):
                links.append(h._replace(start=start))
                break
    return links, wedges


def hand_drawn(svg: bytes) -> list[str]:
    """Flag likely duplicate arrivals and local changes in branch arrow style."""
    root=ET.fromstring(svg)
    if any(e.get('data-flow-part') in ('line','junction') for e in root.iter()):
        return ['legacy_flow 新绘流程须从可见节点重新生成形状箭头。']
    links, wedges = _arrows(root)
    issues = {}
    for a,b in combinations(links,2):
        w = (a.width+b.width)/2
        if abs(a.axis-b.axis) > .25 or min(a.width,b.width) < .7*w:
            continue
        delta = (a.tip-b.tip)/a.axis
        if abs(delta.real) < .65*w and abs(delta.imag) < 1.5*w:
            issues.setdefault('crowded_arrowheads', (a.tip, '同向箭尖过近。若汇入同一对象，先合流再用一个箭头接入。'))
        span = abs(((a.start-b.start)/a.axis).imag)
        if abs(span-abs(delta.imag)) < 2*w or min(abs(a.start-b.start),abs(a.tip-b.tip)) > 6*w:
            continue
        for g in wedges:
            if abs(g.axis-a.axis) > .25 or g.width < 1.35*w:
                continue
            # Only adjacent handoffs in the same lane as a split or merge.
            gaps = [(g.start-h.tip)/a.axis for h in (a,b)] + [(h.start-g.tip)/a.axis for h in (a,b)]
            if any(-.25*w < d.real < 15*w and abs(d.imag) < w for d in gaps):
                issues.setdefault('mixed_arrow_styles', (g.tip, '分支仍靠线条加独立箭尖。业务交接请改为整块形状，同类关系统一画法。'))
    return [f'{code} ({p.real:.0f}, {p.imag:.0f}) {msg}' for code,(p,msg) in issues.items()]

def blocking(issues):
    # One close pair may be two independent ports. Multiple warning signs on
    # the same process page call for a fresh layout, not cosmetic retouching.
    codes={i.split()[0] for i in issues}
    return issues if 'legacy_flow' in codes or len(codes)>1 else []

def require_clear(svg):
    findings=blocking(hand_drawn(svg))
    if findings:raise ValueError(' / '.join(findings))
