"""Editable hierarchies, diagnoses and paths for a measured model slot.

Layout uses only order, adjacency and the available space. Neither a label's
numeric value nor its position in an ordered list is used as a data magnitude.
"""
from copy import copy
from math import isfinite
from xml.etree import ElementTree as ET

from brief_scene import Block
from consulting_icons import KINDS as ICONS
from frame import require
from ink import num
from model_text import ink, glyph, wrap, stack


KINDS = {'tree': (2, 5), 'fishbone': (3, 6), 'funnel': (3, 5),
         'bridge': (2, 4), 'timeline': (3, 5), 'split_merge': (2, 4)}


def _shape(s, fill, *path):
    """Filled, editable outline. All commands use absolute point pairs."""
    data = ' '.join(op if isinstance(op, str) else ' '.join(map(num, op))
                    for op in path)
    s.path(data + ' Z', None, None, fill)


class _Copy:
    """Measure a node once, keeping the heading and the evidence together."""
    def __init__(self, item, w, z, body, limit=4):
        self.rows = []
        self.w = self.h = 0
        for field, size, bold in [('title', z, True), ('subtitle', body, True),
                                  ('detail', body, False)]:
            if item and item.get(field):
                rows, size = wrap(item[field], w, size, 22, bold, 3 if bold else limit)
                block = Block(rows, size, bold)
                self.h += (max(7, body - 15) if self.rows else 0) + block.h
                self.rows.append((block, self.h - block.h, field))
                self.w = max(self.w, block.w)

    def put(self, s, x, y, focus=False, align='middle'):
        k, d, r, g = ink(s)
        colors = {'title': r if focus else k, 'subtitle': g, 'detail': d}
        for b, offset, key in self.rows:
            s.lines(x, y + offset + .86*b.size, b.text, b.size,
                    colors[key], b.bold, align, b.pitch)


class _Figure:
    def __init__(self, s, model, rect, prefix, size, body):
        self.s, self.prefix = s, prefix
        self.x, self.y, self.w, self.h = rect
        self.cx, self.cy = self.x + self.w/2, self.y + self.h/2
        self.items = model['items']
        self.n = len(self.items)
        self.root = model.get('center') or {}
        self.end = model.get('end') or {}
        self.z, self.body = size, body
        dark = s.profile == 'stage'
        self.edge = '#A6B8CC' if dark else '#A1A8AE'
        self.joint = '#C4D5E6' if dark else '#666F79'
        self.focus = s.p['accent']
        self.paper = s.p['paper']
        light, shade, dark_edge = (('#405C79', '#233B55', '#7790AA') if dark else
                                    ('#F8F9FA', '#D9DEE2', '#909AA3'))
        self.steel = s.gradient(prefix+'Steel', light, dark_edge, True)
        self.face = s.gradient(prefix+'Face', light, shade, True)
        self.forward = s.gradient(prefix+'Forward', shade, self.edge)
        self.joints = s.gradient(prefix+'Socket', self.edge, light, True)

    def group(self, name):
        return self.s.group(self.prefix + name)

    def node(self, x, y, kind, diameter, active=False):
        """An actual junction or milestone, never a numeric scale mark."""
        s, r = self.s, diameter/2
        cover = self.focus if active else self.joint
        s.dot(x, y, r, self.steel)
        s.dot(x, y, .88*r, self.joints)
        s.dot(x, y, .77*r, self.paper)
        if kind:
            glyph(s, kind, x, y, max(24, 1.13*r))
        else:
            s.dot(x, y, .46*r, cover)

    def endpoint(self, item, name, x, y, w, h, focus=False):
        if item:
            s = self.group(name)
            stack(s, (x, y, w, h), item, size=self.z+3, body=self.body,
                  icon_size=min(75, self.z*2), accent=focus, limit=6)

    def axis(self, x, y, u, height):
        """The entire axis, including its head, is one neutral silhouette."""
        a, b = height*.22, height*.5
        j = u - height*.62
        self.s.poly([(x, y-a), (j, y-a), (j, y-b), (u, y),
                     (j, y+b), (j, y+a), (x, y+a)], self.forward)

    def heading(self, item):
        icon = item.get('icon')
        width = self.w*.91
        d = self.z*1.6 if icon else 0
        label = _Copy(item, width - d*1.25, self.z+4, self.body)
        return label, d, max(label.h, d)

    def heading_at(self, item, label, d, y, h, cx=None):
        s = self.group('Center')
        half = (label.w + d*1.25)/2
        cx = self.cx if cx is None else max(self.x+half, min(self.x+self.w-half, cx))
        left = cx - half
        if d:
            glyph(s, item['icon'], left+d/2, y+h/2, d)
        label.put(s, cx+d*.625, y+(h-label.h)/2, True)


def _tree(f):
    """One root fans out to peers. Each peer owns its own nested leaf stems."""
    x, y, w, h, n = f.x, f.y, f.w, f.h, f.n
    step, z, body = w/n, f.z, f.body
    gap = min(34, step*.095)
    title, d, top = f.heading(f.root)
    marker = 2.06*z if any(it.get('icon') for it in f.items) else z*.92
    leaf_gap, elbow = max(9, body*.53), min(30, step*.14)
    columns = []
    for it in f.items:
        mid = _Copy(it, step-gap, z, body)
        leaves = [_Copy({'detail': v}, step-gap-elbow, body, body, 3)
                  for v in it.get('children', ())]
        height = mid.h + sum(leaf_gap + c.h for c in leaves)
        columns.append((mid, leaves, height))
    used = max(c[2] for c in columns)
    room = h - used - top - marker - 22
    require(room >= 32, '请为树的子节点留出更多高度')
    reach = min(room, h*.33, step*.66, 198)
    start = y + (room-reach)/2 + top
    if f.root:
        f.heading_at(f.root, title, d, start-top, top)
    s = f.group('Branches')
    base = start + reach + marker/2 + 4
    fork = start + 12
    # The branches leave a common attachment with vertical tangents, as in a
    # hierarchy. No arrowhead implies a transfer of authority to a child.
    r = min(8, reach*.082)
    for i in range(n):
        cx = x + (i+.5)*step
        mid = fork + (base-fork)*.5
        # Offset in y as well as x where the curve becomes nearly horizontal.
        tilt = r*max(-1, min(1, (cx-f.cx)/reach))
        _shape(s, f.steel, 'M', (f.cx-r, fork),
               'C', (f.cx-r, mid+tilt), (cx-r*.67, mid+tilt), (cx-r*.67, base),
               'L', (cx+r*.67, base),
               'C', (cx+r*.67, mid-tilt), (f.cx+r, mid-tilt), (f.cx+r, fork))
    s.dot(f.cx, fork, min(8, r+3), f.focus)
    for i, (mid, leaves, _) in enumerate(columns):
        s = f.group('Item'+str(i))
        cx = x + step*(i+.5)
        ic = f.items[i].get('icon')
        f.node(cx, base, ic, marker if ic else z*.92)
        ty = base + marker/2 + 11
        mid.put(s, cx, ty)
        if leaves:
            # Nest under the parent, using the measured *visible* leaf span.
            # A rounded elbow terminates at each named child, never beyond it.
            left = cx - (max(c.w for c in leaves)+elbow)/2
            attach = max(left, cx-mid.w/2)
            v = ty + mid.h + 4
            sy = v+7
            s.path(f'M{attach:.2f} {v:.2f} Q{left:.2f} {v:.2f} {left:.2f} {sy:.2f}',
                   f.edge, 2.6)
            for child in leaves:
                v += leaf_gap
                cy = v + child.h/2
                k = min(10, elbow/2)
                path = (f'M{left:.2f} {sy:.2f} '
                        f'L{left:.2f} {cy-k:.2f} Q{left:.2f} {cy:.2f} {left+k:.2f} {cy:.2f} '
                        f'L{left+elbow-8:.2f} {cy:.2f}')
                s.path(path, f.edge, 2.6)
                sy = cy-k
                s.dot(left+elbow-8, cy, 3.5, f.joint)
                child.put(s, left+elbow+1, v, align='start')
                v += child.h


def _fishbone(f):
    """Pair upper and lower ribs on a single spine leading to the effect."""
    x, y, w, h, n = f.x, f.y, f.w, f.h, f.n
    target = w*.206 if f.root else 0
    extent = w - target - (16 if target else 0)
    head = min(82, extent*.098, h*.18)
    rows = (f.items[::2], f.items[1::2])
    span = extent - head*.68
    icon = any(it.get('icon') for it in f.items)
    diameter = f.z*1.72 if icon else 17
    sides = []
    for items in rows:
        step = span/len(items)
        copies = [_Copy(it, step-min(28, step*.10), f.z, f.body) for it in items]
        need = max(c.h for c in copies) + diameter + 8
        sides.append((step, copies, need))
    free = h - sum(row[2] for row in sides)
    require(free >= max(48, head*.96), '鱼骨支路过密，请增高图位或精简原因')
    rise = min(175, free/2, span/(2*max(map(len, rows))))
    cy = y + sides[0][2] + free/2
    s = f.group('Spine')
    ribs = []
    for j, (step, copies, _) in enumerate(sides):
        sign = -1 if j == 0 else 1
        run = min(rise*.8, step*.31)
        for i, block in enumerate(copies):
            cx = x + (i+.5)*step
            foot = cx + run
            end = cy + sign*(rise + diameter/2)
            # Taper toward the cause. The broad end joins the axis, so a
            # reader can follow all causes to one result without extra tips.
            width = min(10.5, rise*.109)
            s.poly([(cx-3.6, end), (cx+3.6, end),
                    (foot+width, cy), (foot-width, cy)], f.steel if not j else f.joints)
            ribs.append((2*i+j, cx, end, block, sign))
    f.axis(x+2, cy, x+extent, head)
    for i, cx, end, block, sign in sorted(ribs):
        s = f.group('Item'+str(i))
        kind = f.items[i].get('icon')
        f.node(cx, end, kind, diameter if kind else 17)
        ty = end + sign*(diameter/2+8) - (block.h if sign < 0 else 0)
        block.put(s, cx, ty)
    f.endpoint(f.root, 'Center', x+w-target, y, target, h, True)


def _funnel(f):
    """A qualitative filter with equal stage pitch and a non-numeric outlet."""
    x, y, w, h, n = f.x, f.y, f.w, f.h, f.n
    final, d, foot = f.heading(f.root)
    usable = h - (foot+21 if foot else 0)
    require(usable > 47*n, '请为各级筛选条件留出高度')
    pitch = usable/(n+.31)
    lip = min(22, pitch*.16)
    has_notes = any(it.get('detail') for it in f.items)
    inset = w*.03
    fw = min(w*(.42 if has_notes else .76), usable*1.92)
    cx = x + (inset+fw/2 if has_notes else w/2)
    # Keep all stage names horizontal. A long label or a low ceiling moves
    # the label and its evidence outside the shell, in one measured row.
    icon = any(it.get('icon') for it in f.items)
    shoulder = min(60, pitch*.71) if icon else 0
    bell = .46
    outer = x+w-inset-(cx+fw/2)-w*.04
    try:
        inner = [_Copy({'title': v['title']}, fw*(1-(1-bell)*(i+1)/n)-22-shoulder*1.15,
                       f.z, f.body) for i,v in enumerate(f.items)]
        require(all(c.h < pitch*.72 for c in inner), '级名外置')
    except ValueError:
        inner = []
        fw = min(.32*w, usable*1.3)
        cx = x + inset + fw/2
        outer = w - inset*2 - fw - w*.04
    notes = [_Copy({'detail': it.get('detail')} if inner else it,
                   outer, f.z, f.body) for it in f.items]
    require(max(c.h for c in notes) <= pitch-9, '请增高筛选图或精简条件')
    # Center the visible pair, not the bounding box of a half-empty notes column.
    text_span = max(c.w for c in notes)
    cx = f.cx - (text_span+w*.04)/2 if text_span else f.cx
    s = f.group('Opening')
    start = y + lip
    s.oval(cx, start, fw/2, lip, f.steel, None, None)
    s.oval(cx, start, fw*.457, lip*.74, f.joints, None, None)
    for i, it in enumerate(f.items):
        s = f.group('Item'+str(i))
        a = fw/2*(1-(1-bell)*i/n)
        b = fw/2*(1-(1-bell)*(i+1)/n)
        top = start + pitch*i
        bot = top + pitch - min(7, pitch*.08)
        sag = lip*.98
        _shape(s, f.face, 'M', (cx-a, top), 'Q', (cx, top+2*sag), (cx+a, top),
               'L', (cx+b, bot), 'Q', (cx, bot+2*sag), (cx-b, bot))
        _shape(s, f.steel, 'M', (cx-b, bot), 'Q', (cx, bot+2*sag), (cx+b, bot),
               'L', (cx+b, bot+3), 'Q', (cx, bot+2*sag+3), (cx-b, bot+3))
        cy = (top+bot)/2+sag*.83
        if inner:
            label = inner[i]
            extra = shoulder*1.15 if it.get('icon') else 0
            if extra:
                glyph(s, it['icon'], cx-label.w/2-extra*.07, cy, shoulder*.93)
            label.put(s, cx+extra/2, cy-label.h/2)
        elif it.get('icon'):
            glyph(s, it['icon'], cx, cy, min(shoulder, b*1.5))
        note = notes[i]
        note.put(s, cx+fw/2+w*.04, cy-note.h/2, align='start')
    if f.root:
        f.heading_at(f.root, final, d, y+h-foot, foot, cx)


def _bridge(f):
    """A single span between states. Supports are peers, not increments."""
    x, y, w, h = f.x, f.y, f.w, f.h
    step = w/f.n
    peers = [_Copy(it, step-min(38, step*.11), f.z, f.body) for it in f.items]
    top = max(c.h for c in peers)
    marker = f.z*2.1 if any(it.get('icon') for it in f.items) else f.z
    beam = min(52, h*.084)
    room = h-top-marker-beam-26
    require(room >= 62, '请在桥面下预留起点与终点的高度')
    depth = min(room, max(w*.205, h*.35), 338)
    base = y+(room-depth)/2+top+marker+10
    s = f.group('Span')
    left, right = x+w*.022, x+w*.978
    # A hollow load-bearing arch and continuous deck. Only the overall
    # transition has a direction, the named enablers do not form a sequence.
    a, b, summit = x+w*.285, x+w*.715, base+beam*.79
    k, foot = w*.071, summit+depth*.85
    _shape(s, f.steel, 'M', (a, foot),
           'C', (a+k*.5, summit-depth*.30), (b-k*.5, summit-depth*.30), (b, foot),
           'L', (b-k, foot),
           'C', (b-k*1.2, summit+depth*.09), (a+k*1.2, summit+depth*.09), (a+k, foot))
    _shape(s, f.joints, 'M', (a+k, foot),
           'C', (a+k*1.2, summit+depth*.09), (b-k*1.2, summit+depth*.09), (b-k, foot),
           'L', (b-k*1.15, foot),
           'C', (b-k*1.35, summit+depth*.18), (a+k*1.35, summit+depth*.18), (a+k*1.15, foot))
    s.poly([(left+beam*.56, base), (right-beam, base), (right-beam, base-beam*.27),
            (right, base+beam*.39), (right-beam, base+beam*1.07),
            (right-beam, base+beam*.78), (left, base+beam*.78)], f.forward)
    s.poly([(left, base+beam*.78), (right-beam, base+beam*.78),
            (right-beam, base+beam*1.07), (left+beam*.3, base+beam*1.07)], f.steel)
    for i, block in enumerate(peers):
        s = f.group('Item'+str(i))
        cx = x+step*(i+.5)
        kind = f.items[i].get('icon')
        f.node(cx, base-marker/2+beam*.23, kind, marker if kind else f.z)
        block.put(s, cx, base-marker-block.h-9)
    for it, name, left in [(f.root, 'Center', x), (f.end, 'End', x+w*.73)]:
        f.endpoint(it, name, left, base+beam+14, w*.27, depth, name=='End')


def _timeline(f):
    """An ordinal time axis. Alternation gives milestones two slots of width."""
    x, y, w, h, n = f.x, f.y, f.w, f.h, f.n
    if f.root:
        tw = w*.185
        f.endpoint(f.root, 'Center', x, y, tw, h, True)
        delta = tw+12
        x += delta
        w -= delta
    diameter = min(82, h*.16) if any(it.get('icon') for it in f.items) else 34
    arrow = min(82, h*.155, w*.10)
    step = w/(n+.83)
    limit = step*1.76
    notes = [_Copy(it, limit, f.z, f.body) for it in f.items]
    top = max(c.h for c in notes[::2])
    bottom = max(c.h for c in notes[1::2])
    free = h-top-bottom-diameter
    require(free >= 44, '时间线文字超出，请增加图位高度')
    cy = y + top + (h-top-bottom)/2
    arm = min(free/2, h*.20, max(step*.43, h*.11))
    require(arm >= 22, '时间线节点间距不足')
    s = f.group('Axis')
    f.axis(x+2, cy, x+w-2, arrow)
    for i, note in enumerate(notes):
        s = f.group('Item'+str(i))
        cx = x + step*(.91+i)
        sign = 1 if i%2 else -1
        kind = f.items[i].get('icon')
        point = cy+sign*(arm + diameter/2-11)
        s.poly([(cx-4.8, cy), (cx+4.8, cy), (cx+2, point), (cx-2, point)], f.joints)
        s.dot(cx, point, 4, f.joint)
        f.node(cx, cy, kind, diameter if kind else 34)
        note.put(s, cx, point+11 if sign > 0 else point-11-note.h)


def _fork(f, root, ports, split):
    """Curved ribbons, one tip per dispatch and only one after collection.

    Trace the outer boundary of the whole fork. The returning branches turn
    into a common neck before the destination, never overprinting arrow tips.
    """
    x, cy = root
    s = f.group('Split' if split else 'Merge')
    dx = 1 if split else -1
    pitch = min(b[1]-a[1] for a,b in zip(ports, ports[1:]))
    run = min(abs(u-x) for u,_ in ports)
    size = min(30, run*.23, pitch*.235)
    require(size >= 11, '分汇路径净空不足')
    neck = x if split else x-size*1.26
    core = min(.54*size, 12)
    span = run-size*1.26
    inner = neck + dx*span*.14
    start = (neck, cy-core)
    path = ['M', start]
    inner_y = cy-core
    for i, (u, v) in enumerate(ports):
        shoulder = u - size*1.1 if split else u
        ctrl = (shoulder+neck)/2
        # Shift the control points horizontally on steep turns to maintain
        # visible ribbon thickness even on a narrow, tall half-page.
        tilt = dx*min(1, max(-1, (v-cy)/span))*core*.94
        path.extend(['C', (ctrl+tilt, inner_y), (ctrl+tilt, v-core), (shoulder, v-core)])
        if split:
            path.extend(['L', (shoulder, v-size), 'L', (u, v), 'L', (shoulder, v+size)])
        path.extend(['L', (shoulder, v+core)])
        if i+1 < len(ports):
            inner_y = cy + core*.85*(2*(i+1)/len(ports)-1)
            path.extend(['C', (ctrl-tilt, v+core), (ctrl-tilt, inner_y), (inner, inner_y)])
        else:
            path.extend(['C', (ctrl-tilt, v+core), (ctrl-tilt, cy+core), (neck, cy+core)])
    if not split:
        path.extend(['L', (neck, cy+1.16*size), 'L', (x, cy), 'L', (neck, cy-1.16*size)])
    _shape(s, f.forward, *path)


def _split_merge(f):
    """One source, parallel evidence paths and one receiving action."""
    x, y, w, h, n = f.x, f.y, f.w, f.h, f.n
    endpoint = w*.19
    start = x + (endpoint+9 if f.root else 16)
    end = x+w - (endpoint+9 if f.end else 10)
    run = min(242, w*.116)
    width = min(end-start-run*2-24, w*.48)
    center = (start+end)/2
    diameter = min(68, h/n*.59, f.z*1.95)
    details = []
    for item in f.items:
        icon = diameter+12 if item.get('icon') else 0
        block = _Copy(item, width-icon, f.z, f.body)
        details.append((block, icon, max(block.h, diameter if icon else 0)))
    spare = h-sum(c[2] for c in details)
    require(spare >= (n-1)*12, '分汇路径文字过密，请增加图位高度')
    gap = min(122, spare/(n-.6))
    pos = y + (spare-gap*(n-1))/2
    left, right = [], []
    for i, (b, icon, high) in enumerate(details):
        cy = pos + high/2
        pos += high+gap
        start_at = center-(b.w+icon)/2
        left.append((start_at-12, cy))
        right.append((center+(b.w+icon)/2+12, cy))
        s = f.group('Item'+str(i))
        if icon:
            glyph(s, f.items[i]['icon'], start_at+diameter/2, cy, diameter)
        b.put(s, center+icon/2, cy-b.h/2)
    # Reserve a clear central corridor for uneven copy. Short branch names
    # must not pull a curved path across a longer neighbouring condition.
    slack = min(25, run*.16)
    a, b = min(l for l,_ in left)+slack, max(r for r,_ in right)-slack
    _fork(f, (start, f.cy), [(min(l, a), v) for l,v in left], True)
    _fork(f, (end, f.cy), [(max(r, b), v) for r,v in right], False)
    f.node(start, f.cy, None, 25)
    f.endpoint(f.root, 'Center', x, y, endpoint-6, h)
    f.endpoint(f.end, 'End', x+w-endpoint, y, endpoint, h, True)


_DRAW = {'tree': _tree, 'fishbone': _fishbone, 'funnel': _funnel,
         'bridge': _bridge, 'timeline': _timeline, 'split_merge': _split_merge}


def draw(s, model, rect, prefix):
    """Commit a complete, named diagram only after a valid local fit."""
    kind = model['type']
    require(kind in KINDS and prefix and prefix[0].isalpha(), '路径类型或图组名称无效')
    lo, hi = KINDS[kind]
    items = model['items']
    require(lo <= len(items) <= hi, f'{kind} 需要 {lo} 至 {hi} 项')
    require(not model.get('end') or kind in ('bridge', 'split_merge'), '此图没有独立终点')
    for it in [*items, model.get('center'), model.get('end')]:
        if it:
            require(not it.get('icon') or it['icon'] in ICONS, '请使用咨询图标库中的名称')
            children = it.get('children')
            require(not children or (kind=='tree' and 1 <= len(children) <= 3),
                    '只有逻辑树分支支持 1 至 3 个子项')
    x, y, w, h = rect
    require(all(isfinite(v) for v in rect) and min(x, y) >= 0 and w >= 200 and h >= 120
            and x+w <= 1920.01 and y+h <= 1080.01, '请提供画布内的有效图位')
    # A shallow Sheet clone gives each candidate its own XML parents and IDs.
    # On failure the shared drawing, including definitions, is untouched.
    for z, body in [(32, 27), (30, 25), (27, 24), (25, 23), (23, 22), (22, 22)]:
        trial = copy(s)
        trial.root, trial.defs, trial.ids = ET.Element('svg'), ET.Element('defs'), s.ids.copy()
        try:
            f = _Figure(trial, model, (x+3, y+3, w-6, h-6), prefix, z, body)
            _DRAW[kind](f)
        except ValueError as exc:
            error = exc
            continue
        s.defs.extend(trial.defs)
        s.root.extend(trial.root)
        s.ids.update(trial.ids)
        s.g = trial.g
        return
    raise ValueError(f'{kind} 无法保留全部文字，请扩大区域或分开独立问题。{error}')
