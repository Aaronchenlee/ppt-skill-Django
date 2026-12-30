"""Repeating mechanisms, linked gears and a two-way feedback relationship.

Only the ordered cycle has successive steps. Neighbouring flywheels are
independent loops. Gears show coupling without asserting who drives whom.
"""
from math import cos, hypot, pi, sin, sqrt, tau
from typing import NamedTuple

from cycle_bands import _segment
from ink import num
from layout import width
from model_text import glyph, ink, wrap


KINDS = {'dual_flywheel': (2, 2), 'flywheels': (2, 4), 'cycle': (3, 6),
         'gears': (2, 4), 'feedback': (2, 2)}


class _Mark(NamedTuple):
    field: str
    value: str
    size: int
    w: float
    x: float = 0
    y: float = 0


class _Caption(NamedTuple):
    parts: tuple
    w: float
    h: float

    def moved(self, x, y):
        return tuple(p._replace(x=p.x+x, y=p.y+y) for p in self.parts)

    def paint(self, s, x, y, focus=False):
        k, d, red, _ = ink(s)
        for p in self.moved(x, y):
            if p.field == 'icon':
                glyph(s, p.value, p.x, p.y, p.size)
            else:
                color = (red if focus else k) if p.field == 'title' else (d if p.field == 'detail' else k)
                s.text(p.x, p.y+p.size*.35, p.value, p.size, color, p.field != 'detail', 'middle')


_EMPTY = _Caption((), 0, 0)


def _join(a, b, gap, across=False):
    if not a.parts or not b.parts:
        return a if a.parts else b
    if across:
        parts = a.moved(-(b.w+gap)/2, 0) + b.moved((a.w+gap)/2, 0)
        return _Caption(parts, a.w+b.w+gap, max(a.h, b.h))
    parts = a.moved(0, -(b.h+gap)/2) + b.moved(0, (a.h+gap)/2)
    return _Caption(parts, max(a.w, b.w), a.h+b.h+gap)


def _words(a, key, room, z, compact=False, limit=3):
    if not a.get(key):
        return _EMPTY
    bold = key != 'detail'
    size = z + ({'title': 5, 'subtitle': 1} if compact else {'title': 9, 'subtitle': 3}).get(key, 0)
    rows, f = wrap(a[key], room, size, z, bold, 2 if bold else limit)
    step = round(f*(1.27 if bold else 1.32 if compact else 1.45))
    parts = tuple(_Mark(key, row, f, width(row, f, bold), 0, (i-(len(rows)-1)/2)*step)
                  for i, row in enumerate(rows))
    return _Caption(parts, max(p.w for p in parts), f+(len(parts)-1)*step)


def _symbol(a, size):
    return (_Caption((_Mark('icon', a['icon'], size, size),), size, size)
            if a.get('icon') else _EMPTY)


def _fit(a, w, h, z, radius=0, compact=False):
    """Fit entire lines into the actual bore, including the inward arrow shoulders."""
    if not a:
        return _EMPTY
    if min(w, h) < z:
        raise ValueError('标注空间不足')
    # Prefer unbroken nouns and authored lines over any particular icon position.
    expected = sum(len(a.get(k, '').splitlines()) for k in ('title', 'subtitle', 'detail'))
    best = None
    for tight, side in ([(True, True), (True, False)] if compact else
                        [(False, False), (True, True), (True, False)]):
        ic = _symbol(a, round(z*(1.35 if side else 1.65 if tight else 2.35)))
        for ratio in ((1, .88, .75) if radius else (1,)):
            room = w*ratio
            try:
                title = _words(a, 'title', room-(ic.w+9 if side and ic.parts else 0), z, tight)
                caption = _join(ic, title, 9 if tight else 13, side)
                caption = _join(caption, _words(a, 'subtitle', room, z, tight), 6 if tight else 9)
                caption = _join(caption, _words(a, 'detail', room, z, tight), 10 if tight else 17)
            except ValueError:
                continue
            if caption.h > h-3 or caption.w > w:
                continue
            if radius and any(hypot(abs(p.x)+p.w/2, abs(p.y)+.56*p.size) > radius
                              for p in caption.parts):
                continue
            rows = [p.field for p in caption.parts if p.field != 'icon']
            if len(rows) == expected:
                return caption
            score = (rows.count('title'), rows.count('subtitle'), len(rows))
            if best is None or score < best[0]:
                best = (score, caption)
    if best:
        return best[1]
    raise ValueError('图内标注需要更多空间')


def _legend(center, w, h, z):
    """Horizontal shared caption under a train or a compact pair of wheels."""
    if not center:
        return _EMPTY
    ic = _symbol(center, round(z*2.25))
    gap = min(36, w*.035)
    for share in (.42, .50, .33, .60, .24) if center.get('detail') else (1,):
        try:
            room = (w-gap)*share if share < 1 else w
            room -= ic.w+12 if ic.parts else 0
            name = _join(_words(center, 'title', room, z), _words(center, 'subtitle', room, z, True), 7)
            left = _join(ic, name, 12, True)
            right = _words(center, 'detail', w-left.w-gap, z, True)
            row = _join(left, right, gap, True)
            if row.w <= w and row.h < h*.42:
                return row
        except ValueError:
            continue
    return _fit(center, w, h*.45, z, compact=True)


def _wheel(s, key, x, y, outer, direction):
    weight = outer*.124
    for i, angle in enumerate((-pi/2, pi/2)):
        _segment(s, key+'Arc'+str(i), x, y, outer-weight/2, angle, pi, direction, weight, i == 0, i)


def _bore(outer):
    return outer*(1-1.68*.124)-6


def _dual(s, items, center, rect, prefix):
    """Two mirrored upper strokes end at the shared regulator."""
    x, y, w, h = rect
    cx, cy = x+w/2, y+h/2
    # Price the regulator in glyph advances before sizing the rings. Otherwise
    # one extra character can break a short, deliberate line into two halves.
    for z in range(28 if h >= 450 else 26, 21, -1):
        natural = max((width(row, z+boost, key != 'detail')+6
                       for key, boost in [('title', 9), ('subtitle', 3), ('detail', 0)]
                       for row in center.get(key, '').splitlines()), default=0)
        mid = max(w*.24, min(w*.43, natural))
        for padding, gap in ((min(12, w*.01), min(32, w*.021)), (0, max(12, w*.014))):
            diameter = min(h-5, (w-mid-2*(padding+gap))/2)
            if diameter < min(210, h*.65):
                continue
            radius = _bore(diameter/2)
            room = min(w*.45, w-2*(padding+diameter+gap))
            try:
                regulator = _fit(center, room, h-8, z)
                pair = [_fit(a, 2*radius, 2*radius, z, radius) for a in items]
            except ValueError:
                continue
            dx = (w+room+2*(gap-padding))/4
            for i, note in enumerate(pair):
                key = prefix+'Wheel'+str(i)
                u = cx+(-dx if i == 0 else dx)
                s.group(key)
                _wheel(s, key, u, cy, diameter/2, 1 if i == 0 else -1)
                note.paint(s, u, cy)
            s.group(prefix+'Regulator')
            regulator.paint(s, cx, cy, True)
            return True
    return False


def _gear(s, key, x, y, r, index):
    # Sixteen equal-pitch teeth. A half-pitch shift puts each crest into the
    # neighbouring root. An oppositely wound contour cuts a transparent bore.
    pitch = tau/16
    phase = (index % 2)*pitch/2
    def pt(a, radius):
        return f'{num(x+r*radius*cos(a))} {num(y+r*radius*sin(a))}'
    path = ['M'+pt(phase-pitch*.32, .91)]
    for tooth in range(16):
        a = phase+pitch*tooth
        def point(offset, radius):
            return pt(a+offset*pitch, radius)
        path.extend(('Q'+point(-.26, .91)+' '+point(-.24, .94),
                     'L'+point(-.17, 1.045), 'Q'+point(-.16, 1.07)+' '+point(-.11, 1.07),
                     'L'+point(.11, 1.07), 'Q'+point(.16, 1.07)+' '+point(.17, 1.045),
                     'L'+point(.24, .94), 'Q'+point(.26, .91)+' '+point(.32, .91),
                     f'A{num(.91*r)} {num(.91*r)} 0 0 1 '+point(.68, .91)))
    arc = f'A{num(.77*r)} {num(.77*r)} 0 0 0 '
    path.extend(('Z M'+pt(0, .77), arc+pt(pi, .77), arc+pt(0, .77), 'Z'))
    tones = ('#91C8FF', '#4D749C') if s.profile == 'stage' else ('#D5DCE3', '#788592')
    fill = s.gradient(key+'Metal', *tones, True)
    s.path(' '.join(path), None, None, fill, data_gear_index=index)


def _series(s, kind, items, center, rect, prefix):
    x, y, w, h = rect
    n = len(items)
    gears = kind == 'gears'
    # Prefer complete labels in the wheels. With four narrow columns, keep
    # their titles in the bores and align all explanations immediately below.
    pitch = w/n
    narrow = pitch < 280 and any(a.get('detail') for a in items)
    for outside in ((True, False) if narrow else (False, True)):
        for z in range(28 if pitch > 430 else 26, 21, -1):
            try:
                shared = _legend(center, w-12, h, z)
                notes = [_words(a, 'detail', pitch-16, z, True, 6) for a in items] if outside else []
                extra = max((p.h for p in notes), default=0)
                available = h-(shared.h+22 if shared.parts else 0)-(extra+14 if extra else 0)
                if gears:
                    r = min((w-6)/(2*n+.14), (available-4)/2.14)
                    spacing, outer, bore = 2*r, 1.07*r, .77*r-6
                else:
                    r = min((pitch-18)/2, (available-4)/2)
                    spacing, outer, bore = pitch, r, _bore(r)
                captions = [_fit(dict(a, detail='') if outside else a,
                                 bore*2, bore*2, z, bore) for a in items]
                if extra and spacing < max(t.w for t in notes)+10:
                    continue
                if z > 22 and any(sum(p.field == 'title' for p in c.parts) > 1 for c in captions):
                    continue
            except ValueError:
                continue
            cy = y+available/2
            for i, note in enumerate(captions):
                key = prefix+('Gear' if gears else 'Wheel')+str(i)
                cx = x+w/2+(i-(n-1)/2)*spacing
                s.group(key)
                if gears:
                    _gear(s, key, cx, cy, r, i)
                else:
                    _wheel(s, key, cx, cy, r, -1 if kind == 'dual_flywheel' and i == 1 else 1)
                note.paint(s, cx, cy)
                if notes:
                    notes[i].paint(s, cx, cy+outer+14+notes[i].h/2)
            if shared.parts:
                s.group(prefix+'Shared')
                shared.paint(s, x+w/2, y+h-shared.h/2-2, True)
            return
    raise ValueError('请扩大轮组区域或将较长的说明移到同页证据区')


def _cycle(s, items, center, rect, prefix):
    """Read clockwise from the upper left. One outside caption per arc."""
    x, y, w, h = rect
    cx, cy, n = x+w/2, y+h/2, len(items)
    left, right = n//2, (n+1)//2
    step = tau/n
    first = pi+(left-1)*step/2
    for z in range(27 if w >= 1150 else 24, 21, -1):
        for ratio in (.187, .17, .20, .15, .22, .135, .245):
            r = min(w*ratio, (h-6)/2.28)
            weight = r*.116
            edge = r+1.18*weight
            bore = r-1.18*weight-7
            gap = max(15, min(36, w*.021))
            room = w/2-edge-gap-4
            try:
                hub = _fit(center, 2*bore, 2*bore, z, bore)
                notes, nodes = [], []
                for i, item in enumerate(items):
                    slot = h/(right if 1 <= i <= right else left)
                    notes.append(_fit(item, room, slot-10, z, compact=slot < 195))
                for i, caption in enumerate(notes):
                    # First label at upper left, then the right bank downwards,
                    # returning up the left bank to the starting point.
                    side = 1 if 1 <= i <= right else -1
                    count = right if side == 1 else left
                    row = i-1 if side == 1 else (n-i) % n
                    bank = notes[1:right+1] if side == 1 else notes[:1]+notes[right+1:]
                    pitch = max(max(note.h for note in bank)+10, (1.25 if count == 2 else .96)*r)
                    dy = (row-(count-1)/2)*min(h/count, pitch)
                    # Shift all lines together. Even a long bottom line stays
                    # outside the outermost shoulder on either side of the ring.
                    near = max(0, abs(dy)-caption.h/2-3)
                    dx = sqrt(max(0, edge**2-near**2))+gap+caption.w/2
                    nodes.append((caption, cx+side*dx, cy+dy))
            except ValueError:
                continue
            for i, (note, u, v) in enumerate(nodes):
                key = prefix+'Step'+str(i)
                s.group(key)
                _segment(s, key+'Arc', cx, cy, r, first+i*step, step, 1, weight, i == 0, i)
                note.paint(s, u, v)
            if hub.parts:
                s.group(prefix+'Center')
                hub.paint(s, cx, cy, True)
            return
    raise ValueError('闭环各阶段或中心说明需要更多空间，请扩大主图区域')


def _return_arc(s, key, x, y, span, rise, direction):
    """Filled outbound arch and mirrored return, each with an integral arrowhead."""
    t = min(17, rise*.135, span*.024)
    top = rise-t
    depth = 3.3*t
    bend = min(.43*span, top*1.65)
    def p(u, v):
        return f'{num(x+direction*u)} {num(y-direction*v)}'
    path = ' '.join([
        'M'+p(-t, 0),
        'C'+p(-t, top*.88)+' '+p(bend*.44, top+t)+' '+p(bend, top+t),
        'L'+p(span-bend, top+t),
        'C'+p(span-bend*.44, top+t)+' '+p(span+t, top*.9)+' '+p(span+t, depth),
        'L'+p(span+2.2*t, depth), 'L'+p(span, 0), 'L'+p(span-2.2*t, depth),
        'L'+p(span-t, depth),
        'C'+p(span-t, top*.8-2*t)+' '+p(span-bend*.44, top-t)+' '+p(span-bend, top-t),
        'L'+p(bend, top-t),
        'C'+p(bend*.44, top-t)+' '+p(t, top*.8-2*t)+' '+p(t, 0),
        'Q'+p(0, -2*t)+' '+p(-t, 0)+' Z'])
    color = s.p['highlight'] if direction < 0 else ('#BCD1E6' if s.profile == 'stage' else '#8B939C')
    fill = s.gradient(key+'Fade', color, color)
    grad = s.defs[-1]
    if direction < 0:
        grad.set('x1', '100%')
        grad.set('x2', '0%')
    grad[0].set('stop-opacity', '.20')
    s.path(path, None, None, fill, data_cycle_part='return' if direction < 0 else 'outbound')


def _feedback(s, items, center, rect, prefix):
    x, y, w, h = rect
    cx, cy = x+w/2, y+h/2
    for z in range(28 if w > 1150 else 25, 21, -1):
        for share in ((.35, .30, .40, .25) if center else (0,)):
            middle = w*share
            side = (w-middle)/2
            try:
                pair = [_fit(a, side-24, h*.67, z) for a in items]
                hub = _fit(center, middle-12, h*.72, z)
            except ValueError:
                continue
            offset = max(t.h for t in pair)/2+max(28, .05*h)
            rise = h/2-offset-4
            if rise < 45:
                continue
            a, b = x+side/2, x+w-side/2
            for i, note in enumerate(pair):
                key = prefix+('Receive' if i else 'Send')
                u, direction = (b, -1) if i else (a, 1)
                s.group(key)
                _return_arc(s, key, u, cy-direction*offset, b-a, rise, direction)
                note.paint(s, u, cy)
            if hub.parts:
                s.group(prefix+'Center')
                hub.paint(s, cx, cy, True)
            return
    raise ValueError('请为反馈两端及返回路径留出更多空间')


def draw(s, model, rect, prefix):
    """Draw a validated model, keeping every glyph and shape in a named business group."""
    kind, items, center = model['type'], model['items'], model.get('center')
    low, high = KINDS[kind]
    if not low <= len(items) <= high:
        raise ValueError(f'{kind} 需要 {low} 至 {high} 个对象')
    if kind == 'feedback':
        return _feedback(s, items, center, rect, prefix)
    if kind == 'cycle':
        return _cycle(s, items, center, rect, prefix)
    if kind == 'dual_flywheel' and center:
        center = dict(center, icon=center.get('icon') or 'tradeoff')
        if _dual(s, items, center, rect, prefix):
            return
    return _series(s, kind, items, center, rect, prefix)
