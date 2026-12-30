"""Import a bounded, flat-colour subset of SVG. Never forward source XML."""
import re
import xml.etree.ElementTree as ET

from fontTools.misc.transform import Transform
from fontTools.pens.areaPen import AreaPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.svgLib.path import parse_path

MAX_BYTES = 128 * 1024
_NS = '{http://www.w3.org/2000/svg}'
_NUM = re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?')
_ATTR = {'svg': {'viewBox', 'width', 'height', 'version', 'preserveAspectRatio'},
         'title': set(), 'desc': set(), 'g': set(), 'rect': {'x','y','width','height'}, 'polygon': {'points'},
         'circle': {'cx','cy','r'}, 'ellipse': {'cx','cy','rx','ry'}, 'path': {'d'}}
_COMMON = {'id', 'fill', 'stroke', 'fill-rule', 'transform'}


def _check(ok, reason='Unsupported mark SVG'):
    if not ok:
        raise ValueError(reason)


def _numbers(s, compact=False, arc=False):
    _check(s.isascii() and len(s) <= 32768)
    values = []
    pos = 0
    while pos < len(s):
        start = pos
        while pos < len(s) and s[pos].isspace():
            pos += 1
        if pos == len(s):
            break
        if s[pos] == ',':
            _check(values)
            pos += 1
            while pos < len(s) and s[pos].isspace():
                pos += 1
            _check(pos < len(s))
        index = len(values) % 7 if arc else -1
        _check(not values or pos > start or index in (4,5) or (compact and s[pos] in '+-.'))
        if index in (3,4):  # Arc flags may be adjacent to each other and to x.
            _check(s[pos] in '01')
            values.append(int(s[pos]))
            pos += 1
            continue
        m = _NUM.match(s, pos)
        _check(m and len(m[0]) <= 32)
        n = float(m[0])
        _check(abs(n) <= 1e6 and (not n or abs(n) >= 1e-9), 'Invalid mark coordinate')
        if index in (0,1):
            _check(n > 0, 'Invalid arc radius')
        _check(n or not re.search('[1-9]', m[0].lower().split('e')[0]))
        values.append(n)
        pos = m.end()
    _check(values)
    return values


def _number(s):
    n, = _numbers(s)
    return n


def _color(s):
    s = {'black': '#000000', 'white': '#FFFFFF'}.get(s.lower(), s.upper())
    _check(re.fullmatch(r'#(?:[A-F0-9]{3}){1,2}', s), 'Expected opaque hex mark colour')
    return s if len(s) == 7 else '#' + ''.join(c*2 for c in s[1:])


def _transform(t, s):
    _check(len(s) <= 256)
    end = 0
    for m in re.finditer(r'(translate|scale)\s*\(([^()]*)\)', s):
        _check(s[end:m.start()].strip() in (('', ',') if end else ('',)))
        v = _numbers(m[2])
        _check(len(v) <= 2)
        if m[1] == 'scale':
            _check(min(v) > 0)
            t = t.scale(*v)
        else:
            t = t.translate(*v)
        _check(max(map(abs, t)) <= 1e6 and min(t.xx, t.yy) >= 1e-6)
        end = m.end()
    _check(end and not s[end:].strip(), 'Expected translate or scale')
    return t


def _path(d):
    # fontTools tolerates stray tokens. Validate every argument before parsing.
    _check(0 < len(d) <= 32768 and d.isascii())
    parts = re.split(r'([MmLlHhVvCcSsQqTtAaZz])', d)
    _check(not parts[0].strip())
    out = []
    for op, args in zip(parts[1::2], parts[2::2]):
        cmd = op.upper()
        _check(cmd == 'M' or (out and out[-1] != 'Z'))
        if cmd == 'Z':
            _check(not args.strip())
            out.append('Z')
            continue
        v = _numbers(args, compact=True, arc=cmd == 'A')
        arity = dict(M=2,L=2,H=1,V=1,C=6,S=4,Q=4,T=2,A=7)[cmd]
        _check(len(v) % arity == 0)
        out.append(op + ' '.join(map(str, v)))
    return ' '.join(out)


def _shape(tag, a):
    if tag == 'path':
        return _path(a.get('d', ''))
    if tag == 'polygon':
        v = _numbers(a.get('points', ''))
        _check(6 <= len(v) <= 8192 and len(v) % 2 == 0)
        return 'M' + ' '.join(map(str, v)) + 'Z'
    if tag == 'rect':
        x, y, w, h = (_number(a.get(k, '0')) for k in ('x','y','width','height'))
        _check(min(w,h) > 0)
        return f'M{x} {y}h{w}v{h}h{-w}Z'
    x, y = (_number(a.get(k, '0')) for k in ('cx','cy'))
    rx, ry = (_number(a.get(k, '0')) for k in (('r','r') if tag == 'circle' else ('rx','ry')))
    _check(min(rx,ry) > 0)
    arc = f'A{rx} {ry} 0 0 1 '
    return f'M{x-rx} {y}{arc}{x+rx} {y}{arc}{x-rx} {y}Z'


def _flatten(d, t, limits, budget):
    trace = RecordingPen()
    try:
        parse_path(d, trace)
    except (ArithmeticError, IndexError) as e:
        raise ValueError('Invalid mark geometry') from e
    _check(len(trace.value) <= budget, 'Too many mark segments')
    pen, area, out = BoundsPen(None), AreaPen(), []
    for op, points in trace.value:
        args = [tuple(round(n, 6) for n in t.transformPoint(p)) for p in points]
        _check(all(abs(n) < 1e6 for p in args for n in p))
        # A pure fill always closes open subpaths.
        op = 'closePath' if op == 'endPath' else op
        getattr(pen, op)(*args)
        getattr(area, op)(*args)
        cmd = dict(moveTo='M',lineTo='L',curveTo='C',qCurveTo='Q',closePath='Z')[op]
        out.append(cmd + ' '.join(str(n) for p in args for n in p))
    _check(pen.bounds and abs(area.value) > 1e-9, 'Empty mark path')
    x, y, r, b = pen.bounds
    l, top, right, bottom = limits
    _check(l-1e-6 <= x < r <= right+1e-6 and top-1e-6 <= y < b <= bottom+1e-6,
           'Degenerate mark or clipping required')
    return ' '.join(out), len(out)


def fit_mark(raw: bytes, box: tuple[float,float,float,float]) -> list[tuple[str,str]]:
    """Fit the full viewBox to a slide slot, keeping source padding and paint order."""
    _check(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES, 'Invalid mark size')
    _check(isinstance(box, (list, tuple)) and len(box) == 4 and
           all(type(n) in (int, float) and abs(n) < 1e6 for n in box))
    x, y, w, h = box
    _check(0 <= x < x+w <= 1920 and 0 <= y < y+h <= 1080, 'Invalid mark slot')
    xml = raw.decode('utf-8-sig')
    body = re.sub(r'''^<\?xml\s+version=["']1\.0["'](?:\s+encoding=["'](?:utf-8|UTF-8)["'])?\s*\?>''', '', xml)
    _check(not any(s in body for s in ('<!', '<?', '&', '\0')) and xml.count('<') <= 512,
           'Unsafe or oversized mark XML')
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as e:
        raise ValueError('Invalid mark XML') from e
    _check(root.tag in ('svg', _NS+'svg') and 'transform' not in root.attrib)
    ns = root.tag[:-3]
    _check(root.get('preserveAspectRatio', 'xMidYMid') in ('xMidYMid','xMidYMid meet'))
    for k in ('width','height'):
        if k in root.attrib:
            _check(_number(root.get(k).removesuffix('px')) > 0)
    vx, vy, vw, vh = _numbers(root.get('viewBox', ''))
    _check(min(vw, vh) >= .001, 'Invalid mark viewBox')
    scale = min(w/vw, h/vh)
    left, top = x+(w-vw*scale)/2, y+(h-vh*scale)/2
    frame = Transform().translate(left,top).scale(scale).translate(-vx,-vy)
    limits = left, top, left+vw*scale, top+vh*scale
    result = []
    nodes, budget = 0, 4096

    def visit(node, t, fill, depth):
        nonlocal nodes, budget
        nodes += 1
        _check(nodes <= 256 and depth <= 12 and node.tag.startswith(ns))
        tag, a = node.tag[len(ns):], node.attrib
        _check(tag in _ATTR and (tag == 'svg') == (depth == 0) and set(a) <= _ATTR[tag] | _COMMON)
        _check(not (node.tail or '').strip())
        if tag in ('title','desc'):
            _check(not len(node) and set(a) <= {'id'} and len(node.text or '') <= 512)
            return
        _check(not (node.text or '').strip())
        _check(a.get('stroke','none') == 'none' and a.get('fill-rule','nonzero') == 'nonzero')
        fill = a.get('fill',fill)
        if fill != 'none':
            fill = _color(fill)
        if 'transform' in a:
            t = _transform(t, a['transform'])
        if tag in ('svg','g'):
            for child in node:
                visit(child, t, fill, depth+1)
        else:
            _check(fill != 'none' and len(result) < 128)
            for child in node:
                _check(child.tag in (ns+'title', ns+'desc'))
                visit(child, t, fill, depth+1)
            path, count = _flatten(_shape(tag,a), frame.transform(t), limits, budget)
            result.append((path,fill))
            budget -= count

    visit(root, Transform(), '#000000', 0)
    _check(result, 'Empty mark')
    return result
