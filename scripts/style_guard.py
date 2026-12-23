"""Heuristics for prohibited marks in a 1920×1080 Sheet. Also review the rendered page."""
from dataclasses import dataclass
from itertools import combinations
import re
from xml.etree import ElementTree as ET

try:
    from fontTools.pens.recordingPen import RecordingPen
    from fontTools.svgLib.path import parse_path
except ImportError:
    RecordingPen = None


_MESSAGES = {
    'side_accent': '请移除卡片侧边强调色条及独立侧边装饰条',
    'thin_divider': '请移除内容分割细线，包括页眉横线和表格网格线',
    'bar_chart': '请改用不依靠条长、柱高或瀑布阶梯表达数值的图形',
}
_NAMES = {
    'side_accent': (r'(?:side|left|right|card|accent)(?:accent|stripe|strip|rail|bar)|'
                    r'(?:side)?accentcard|侧边色条'),
    'thin_divider': (r'(?:header|heading|chapter|title|grid|row|column|table|section)rules?|'
                     r'(?:divider|separator|hairline|gridline)s?|chaptermark|分割线|分隔线|网格线'),
    'bar_chart': (r'(?:bar|column|waterfall|stackedbar|stackedcolumn|bridge)chart|'
                  r'bars?|waterfall|histogram|(?:条形|柱状|柱形|瀑布)图'),
}


def _named(name):
    # Match tokens, including firstBar2, without matching e.g. "barcode" or "column1".
    parts = re.sub(r'([a-z])([A-Z])', r'\1 \2', name).lower()
    for kind, pattern in _NAMES.items():
        if any(re.fullmatch(pattern, token) for token in
               [re.sub('[^a-z一-龥]', '', parts), *re.findall('[a-z一-龥]+', parts)]):
            return kind


@dataclass(frozen=True)
class _Box:
    key: str
    x: float
    y: float
    w: float
    h: float
    color: str = ''
    stroke: float = 0

    @property
    def right(self):
        return self.x + self.w

    @property
    def bottom(self):
        return self.y + self.h

    def contains(self, x, y, pad=0):
        return self.x-pad <= x <= self.right+pad and self.y-pad <= y <= self.bottom+pad

    def ports(self):
        x, y = self.x + self.w/2, self.y + self.h/2
        if self.w > self.h:
            return (self.x, y), (self.right, y)
        return (x, self.y), (x, self.bottom)


def _paths(tag, a):
    """One subpath per mark, including repeated moves and relative h/v commands."""
    if tag == 'line':
        yield [tuple(float(a.get(axis+i, '0').removesuffix('px')) for axis in 'xy')
               for i in '12']
        return
    d = a['d'] if tag == 'path' else 'M'+a['points']+('Z' if tag == 'polygon' else '')
    if RecordingPen is None:
        from lite import trace
        pts = []
        for op, coords in trace(d):
            if op in ('moveTo','close') and pts:
                if op == 'close' and pts[-1] != pts[0]:
                    pts.append(pts[0])
                if len(pts) > 1:
                    yield pts
                pts = []
            pts.extend(coords)
        if len(pts) > 1:
            yield pts
        return
    pen = RecordingPen()
    parse_path(d, pen)
    pts = []
    for op, coords in pen.value:
        if op in ('closePath', 'endPath'):
            if len(pts) > 1:
                yield pts
            pts = []
        else:
            pts.extend(coords)


def _walk(root, group='', style=None):
    """Read only geometry in the supported SVG subset, including inherited paint."""
    tag = root.tag.split('}')[-1]
    if tag == 'defs':
        return
    attrs = {**(style or {}), **root.attrib}
    key = root.get('id', '')
    yield tag, attrs, key, group, root.text
    if tag in ('svg', 'g'):
        inherited = {k: attrs[k] for k in ('fill','stroke','stroke-width','font-size') if k in attrs}
        for child in root:
            yield from _walk(child, key or group, inherited)


def _geometry(svg, report):
    plates, lines, anchors, markers, labels = [], [], [], [], []
    for i, (tag, a, name, group, text) in enumerate(_walk(ET.fromstring(svg))):
        key = name or f'{group}/{tag}{i}'
        named = name and _named(name)
        if named:
            report(named, key)
        if tag in ('svg','g'):
            continue

        def px(k, default='0'):
            return float(a.get(k, default).removesuffix('px'))

        fill = a.get('fill', 'black')
        color = a.get('stroke', 'none')
        sw = px('stroke-width','1') if color != 'none' else 0
        if tag == 'text':
            labels.append((px('x'), px('y')-.32*px('font-size','24'), ''.join((text or '').split())))
        elif tag in ('circle','ellipse'):
            x, y = px('cx'), px('cy')
            w, h = (px('r'),)*2 if tag == 'circle' else (px('rx'),px('ry'))
            markers.append(_Box(key, x-w, y-h, 2*w, 2*h))
        elif tag == 'rect':
            plates.append(_Box(key, px('x'), px('y'), px('width'), px('height'), fill, sw))
        elif tag in ('line','path','polygon','polyline'):
            for pts in _paths(tag,a):
                xs, ys = zip(*pts)
                x, y = min(xs), min(ys)
                w, h = max(xs)-x, max(ys)-y
                if min(w,h) <= .1 or (len(pts) == 2 and min(w,h) <= min(3,max(w,h)*.01)):
                    if sw and max(w,h) > 0 and not (a.get('data-from') and a.get('data-to')):
                        if w > h:
                            lines.append(_Box(key, x, y-sw/2, w, sw, color))
                        else:
                            lines.append(_Box(key, x-sw/2, y, sw, h, color))
                    continue
                box = _Box(key,x,y,w,h,fill,sw)
                # Require a nearly full bounding box to exclude axonometric faces,
                # arrowheads, sloping links and the Sheet bracket.
                area = abs(sum(u*v2-u2*v for (u,v),(u2,v2) in zip(pts,pts[1:]+pts[:1])))/2
                if (fill != 'none' or pts[0] == pts[-1]) and .96*w*h <= area <= 1.04*w*h:
                    plates.append(box)
                elif fill != 'none':
                    # Sheet.arrow uses a separate triangular tip.
                    if len(set(pts)) == 3 and max(w,h) <= 60:
                        markers.append(box)
                    else:
                        anchors.append(box)
                elif 0 < sw <= 6:
                    # A single serpentine path can draw several grid rules.
                    pairs = list(zip(pts,pts[1:]))
                    if any(sum(abs(p[k]-q[k]) >= max(32,span-.1) and p[1-k] == q[1-k]
                               for p,q in pairs) >= 3 for k,span in enumerate((w,h))):
                        report('thin_divider', key)
    return plates, lines, anchors, markers, labels


def _unconnected(lines, anchors, markers, plates):
    """Preserve node/port links, separate arrowheads, antennae and branched routes."""
    connected, rest = [], []
    for line in lines:
        start, end = line.ports()
        def hit(x, y, first):
            if any(a.contains(x,y,2) for a in anchors):
                return True
            # A connector projects out of a node. A rule inside a table or
            # a stripe running along a card edge does not.
            if line.w > line.h:
                return any(abs(x-(a.right if first else a.x)) <= 3 and a.y+3 < y < a.bottom-3
                           for a in plates)
            return any(abs(y-(a.bottom if first else a.y)) <= 3 and a.x+3 < x < a.right-3
                       for a in plates)
        marker = any(m.contains(*start,2) or m.contains(*end,2) for m in markers)
        nodes = sum(line.contains(m.x+m.w/2,m.y+m.h/2,2) for m in markers)
        # Fibre leads may terminate slightly inside a port instead of its edge.
        compact=[a for a in plates if max(a.w,a.h)<155 and min(a.w,a.h)>min(line.w,line.h)]
        ends_on_ports=any(a.contains(*start,1) and not a.contains(*end,1) for a in compact) and any(
                          a.contains(*end,1) and not a.contains(*start,1) for a in compact)
        if marker or nodes >= 2 or ends_on_ports or (hit(*start,True) and hit(*end,False)):
            connected.append(line)
        else:
            rest.append(line)
    # Follow a fan back from the heads. Do not exempt unrelated lines in the group.
    while connected:
        parent = connected.pop()
        for part in rest.copy():
            if part.color == parent.color and (
                any(part.contains(*p,2) for p in parent.ports()) or
                any(parent.contains(*p,2) for p in part.ports())
            ):
                rest.remove(part)
                connected.append(part)
    return rest


def _aligned(a, b, vertical):
    """Parallel bars, signed bars, overlays, waterfalls and adjacent stack segments."""
    def axes(r):
        if vertical:
            return r.y, r.bottom, r.x, r.w
        return r.x, r.right, r.y, r.h
    x, end, row, width = axes(a)
    u, last, other, size = axes(b)
    if abs(width-size) > 1.5 or abs((end-x)-(last-u)) <= 1.5 or max(end-x,last-u) < 36:
        return False
    if abs(row-other) <= 1.5:
        # Same track. Differently painted segments either touch or share an end.
        return a.color != b.color and min(abs(x-u),abs(end-last),abs(end-u),abs(last-x)) <= 2
    # Different tracks. The start or end of a step meets the previous level.
    return (abs(row-other) >= min(width,size)-2 and
            min(abs(x-u),abs(end-last),abs(end-u),abs(last-x)) <= 2)


def _grid(a, b):
    if not (0 < a.stroke <= 6 and 0 < b.stroke <= 6):
        return False
    return ((min(abs(a.right-b.x), abs(b.right-a.x)) <= 2 and
             min(a.bottom,b.bottom)-max(a.y,b.y) >= 30) or
            (min(abs(a.bottom-b.y), abs(b.bottom-a.y)) <= 2 and
             min(a.right,b.right)-max(a.x,b.x) >= 30))


def _side(r, plates):
    if not (3 < r.w <= 48 and r.h >= 1.5*r.w):
        return False
    if r.w <= 24 and r.h >= 2.5*r.w:
        return True
    # Wider strips also count when they hug the side of a large background.
    return any(p.w >= 4*r.w and p.color != r.color and
               min(r.bottom,p.bottom)-max(r.y,p.y) >= .65*max(r.h,p.h) and
               min(abs(x-u) for x in (r.x,r.right) for u in (p.x,p.right)) <= 8
               for p in plates)


def violations(svg: bytes) -> list[str]:
    """Return one actionable finding per family with representative object IDs."""
    issues = {}
    def report(kind, *keys):
        issues.setdefault(kind, {}).update(dict.fromkeys(keys))

    plates, lines, anchors, markers, labels = _geometry(svg, report)
    for a,b in combinations([p for p in plates if p.stroke],2):
        if _grid(a,b):
            report('thin_divider',a.key,b.key)
    candidates = []
    for r in plates + _unconnected(lines,anchors,markers,plates):
        if max(r.w,r.h) < 24 or (r.w >= 1919 and r.h >= 1079):
            continue
        # A named process stage or header has its own copy. Pure amounts may
        # sit inside bars, including signed numbers, percentages and Chinese units.
        captions = [s for x,y,s in labels if min(r.w,r.h) >= 24 and r.contains(x,y,-1)]
        if len(captions) > 1 or any(not re.fullmatch(r'[+−<>≈≤≥-]?[\d,.]+[^\d\s]{0,3}', s)
                                    for s in captions):
            continue
        if _side(r, plates):
            report('side_accent', r.key)
        elif min(r.w,r.h) <= 6 and max(r.w,r.h) >= 32:
            report('thin_divider', r.key)
        if min(r.w,r.h) > 6:
            # Overlapping picture frames have a visible stroke and an inset
            # paper area. Do not infer bar lengths from two such frames.
            is_frame=any(q.stroke and 0<r.x-q.x<18 and 0<r.y-q.y<18 and
                         0<q.right-r.right<18 and 0<q.bottom-r.bottom<18 and
                         abs((r.x-q.x)-(q.right-r.right))<1 and abs((r.y-q.y)-(q.bottom-r.bottom))<1
                         for q in plates) if not r.stroke else False
            if not is_frame:candidates.append(r)
    for a,b in combinations(candidates,2):
        if _aligned(a,b,False) or _aligned(a,b,True):
            report('bar_chart',a.key,b.key)
    return [f'{kind} [{", ".join(list(keys)[:4])}] {_MESSAGES[kind]}'
            for kind, keys in issues.items()]


def enforce(svg: bytes) -> None:
    problems = violations(svg)
    if problems:
        raise ValueError(' / '.join(problems))
