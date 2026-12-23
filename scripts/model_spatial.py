"""Editable set, positioning and hierarchy diagrams in a caller-owned rectangle.

Order is semantic: Venn reads left/right or top/left/right, rings from the core
outwards, pyramid from the apex, matrix in row-major order. Odd radial sets start
at the apex with matching pairs beneath it. Even sets read down each wing. House uses the common detail as its foundation.
All geometry is local to the diagram. No raster fallback or text truncation.
"""
from itertools import combinations
from math import atan2, cos, isfinite, sin, sqrt
from re import fullmatch

from consulting_icons import KINDS as ICONS
from frame import require
from ink import Sheet, num
from layout import width
from model_text import glyph, ink, stack, wrap


KINDS = {'venn': (2, 3), 'rings': (2, 4), 'matrix': (4, 4),
         'pyramid': (3, 5), 'house': (2, 5), 'radial': (3, 6)}


def _tones(s):
    """Light, medium, shade, shadow, emphasis highlight and emphasis shade."""
    if s.profile == 'stage':
        return '#233C59', '#304A67', '#3E5978', '#7891AB', '#504533', '#645037'
    if s.profile == 'bnc':
        return '#F8FBFE', '#E9F1F9', '#CCDBEB', '#94A9BE', '#FFF5F4', '#F6D6D4'
    return '#F8F9FA', '#E9ECEF', '#CED4DA', '#929BA4', '#FFF6F5', '#F8D3D1'


def _grad(s, name, a, b, vertical=True):
    return s.gradient(name, a, b, vertical)


def _content(item):
    return bool(item and any(item.get(k) for k in ('title', 'subtitle', 'detail', 'icon')))


def _compact(item, w, h, size, body, picture=42, gap=9):
    """Measure caption with the icon beside the heading for shallow areas.

    Returns the full measured width/height, and a painter with no further
    fitting decisions. Outside a curve callers can use the shared stack().
    """
    for loss in range(max(size, body) - 21):
        pic = max(24, picture - 2*loss) if item.get('icon') else 0
        inset = (pic+9 if item.get('title') else pic) if pic else 0
        rows = []
        try:
            for key, fs, bold, limit in (('title', size, True, 2), ('subtitle', body, True, 2),
                                         ('detail', body, False, 4)):
                v = item.get(key)
                offset = inset if key == 'title' else 0
                if not v and not offset:
                    continue
                lines, z = wrap(v, w-offset-2, max(22, fs-loss), 22, bold, limit)
                length = max((width(t, z, bold) for t in lines), default=0)
                ht = z+(len(lines)-1)*round(1.32*z) if lines else 0
                rows.append((key, lines, z, bold, length+offset, max(ht, pic if offset else 0)))
        except ValueError:
            # wrap searches down to the type floor. Only the icon can release more width.
            if not pic or pic == 24:
                raise
            continue
        air = max(6, gap-loss)
        used = sum(r[-1] for r in rows)+air*(len(rows)-1)
        span = max(r[-2] for r in rows)
        if used <= h and span <= w:
            break
    else:
        raise ValueError('请为图中完整说明增加空间 '+item.get('title', ''))

    def paint(s, cx, cy, focus=False, left=False):
        k, d, r, g = ink(s)
        top = cy-used/2
        for key, lines, z, bold, length, ht in rows:
            x = cx-span/2 if left else cx-length/2
            mid = top+ht/2
            if key == 'title' and pic:
                glyph(s, item['icon'], x+pic/2, mid, pic)
                x += inset
                length -= inset
            for i, t in enumerate(lines):
                yy = mid+.36*z+(i-(len(lines)-1)/2)*round(1.32*z)
                color = (r if focus else k) if key == 'title' else g if bold else d
                s.text(x if left else x+length/2, yy, t, z, color, bold, 'start' if left else 'middle')
            top += ht+air
    return span, used, paint


def _top(s, p, rect, center):
    """Use a shared caption only where the relation has no geometric centre."""
    if not _content(center):
        return rect
    x, y, w, h = rect
    _, used, paint = _compact(center, w*.96, min(175, h*.35), 33, 25)
    gap = min(26, h*.04)
    s.group(p+'Center')
    paint(s, x+w/2, y+used/2+2, True)
    return x, y+used+gap, w, h-used-gap


def _lens(s, points, project, rx, ry, fill):
    """A true intersection. Each segment is a minor arc of its parent ellipse."""
    def point(z):
        x, y = project(z)
        return f'{x:.5f} {y:.5f}'
    path = 'M'+point(points[0])
    for v in points[1:]+points[:1]:
        path += f' A{rx:.5f} {ry:.5f} 0 0 1 '+point(v)
    s.path(path+' Z', None, None, fill)


def _interval(centres, own, top, bottom, prefer):
    """Horizontal extent legal for *every* point of a text rectangle.

    Compute chords in unit-circle coordinates before projecting the ellipses.
    The shared result must be in all three circles. Private copy must fit a
    single circle and stay clear of the other two, even at the nearest edge.
    """
    left, right = -2, 2
    for j, z in enumerate(centres):
        if own is None or own == j:
            d = max(abs(top-z.imag), abs(bottom-z.imag))
            if d >= 1:
                return None
            half = sqrt(1-d*d)
            left, right = max(left, z.real-half), min(right, z.real+half)
        else:
            d = max(top-z.imag, z.imag-bottom, 0)
            if d >= 1:
                continue
            half = sqrt(1-d*d)
            if prefer < z.real:
                right = min(right, z.real-half)
            else:
                left = max(left, z.real+half)
    return (left, right) if left < right else None


def _venn_plan(rect, items, center, radius):
    x, y, w, h = rect
    tri = len(items) == 3
    # A pair in a narrow column should still read as two round sets.
    room = min(h, w*(1.03 if tri else .74))
    y += (h-room)/2
    h = room
    span = radius*sqrt(3)/2 if tri else radius
    centres = ([-radius*1j, -span+.5j*radius, span+.5j*radius] if tri else
               [complex(-span), complex(span)])
    ry = h/(2+1.5*radius if tri else 2)
    rx = min(w/(2+2*span), ry*(2.52 if tri else 2.08))
    ox, oy = x+w/2, y+ry*(1+(radius if tri else 0))
    def project(z):
        return ox+z.real*rx, oy+z.imag*ry

    def place(j, item, at, pref, heights):
        size = 33 if j is None else 30
        # On tall composite pages an arbitrarily tall text slot would have
        # much shorter limiting chords. Try the actual natural height first.
        _, natural, _ = _compact(item, w, h, size, 24, 39, 9)
        heights = ((natural/h, 0),)+heights
        for height, shift in heights:
            cy = y+(at+shift)*h
            dy = height*h/2+5
            extent = _interval(centres, j, (cy-oy-dy)/ry, (cy-oy+dy)/ry, pref)
            if not extent:
                continue
            a, b = extent
            try:
                _, _, paint = _compact(item, (b-a)*rx-21, height*h, size, 24, 39, 9)
            except ValueError:
                continue
            return paint, ox+(a+b)*rx/2, cy
        raise ValueError('集合独占区或交集空间不足 '+item.get('title', ''))

    places = []
    for j, item in enumerate(items):
        if not tri:
            site = (.50, -1 if j == 0 else 1, ((.40, 0), (.57, 0), (.71, 0)))
        elif j == 0:
            site = (.17, 0, ((.20, 0), (.25, 0), (.285, -.01), (.29, 0), (.31, 0)))
        else:
            site = (.75, -1 if j == 1 else 1,
                    ((.245, .018), (.23, -.011), (.27, -.003), (.30, 0),
                     (.32, 0), (.35, .006), (.39, .002)))
        places.append(place(j, item, *site))
    if _content(center):
        choices = ((.165, .024), (.17, 0), (.215, .004), (.245, .002), (.28, -.004), (.314, -.007)) if tri else (
            (.32, 0), (.45, 0), (.55, 0), (.65, 0))
        places.append(place(None, center, .541 if tri else .50, 0, choices))
    return centres, rx, ry, project, places


def _venn(s, m, rect, p):
    items, center = m['items'], m.get('center')
    tri = len(items) == 3
    # Vary actual set separation if either the common or private copy needs
    # more room. The common area is never a floating label over three circles.
    for radius in ((.62, .56, .675, .50, .71) if tri else (.53, .47, .58, .41, .65)):
        try:
            centres, rx, ry, project, places = _venn_plan(rect, items, center, radius)
            break
        except ValueError as exc:
            last = exc
    else:
        raise last
    a, _, c, _, e, f = _tones(s)
    s.group(p+'Sets')
    sets = _grad(s, p+'SetFill', a, c)
    shared = _grad(s, p+'JointFill', e, f)
    pair = _grad(s, p+'PairFill', c, '#3A536F' if s.profile == 'stage' else '#B6BFC8') if tri else shared
    vertices = []
    for z in centres:
        s.oval(*project(z), rx, ry, sets, None, None)
    for u, v in combinations(centres, 2):
        mid = (u+v)/2
        d = abs(u-v)
        perpendicular = (v-u)*1j/d*sqrt(1-(d/2)**2)
        points = [mid-perpendicular, mid+perpendicular]
        _lens(s, points, project, rx, ry, pair)
        vertices.append(min(points, key=abs))
    if tri:
        _lens(s, sorted(vertices, key=lambda z: atan2(z.imag, z.real)), project, rx, ry, shared)
    for j, (paint, cx, cy) in enumerate(places):
        focus = j == len(items)
        s.group(p+('Center' if focus else 'Item'+str(j)))
        paint(s, cx, cy, focus)


def _inside(s, item, cx, cy, d):
    """Try wide and tall inscribed text areas. Never use the full square."""
    for portion in (.82, .72, .62, .52, .90):
        try:
            caption = _compact(item, d*portion-10, d*sqrt(1-portion**2)-10, 31, 23, 36)
            caption[2](s, cx, cy, True)
            return
        except ValueError as exc:
            last = exc
    raise last


def _rings(s, m, rect, p):
    x, y, w, h = rect
    items, center = m['items'], m.get('center')
    n = len(items)
    a, _, c, _, e, f = _tones(s)
    gap = min(w*.084, 111)
    d = min(h*.985, w*.50)
    copies = [_compact(it, w-d-gap-8, h/n-11, 30, 24, 41) for it in items]
    text_w = max(t[0] for t in copies)
    cx, cy = x+(w-gap-text_w)/2, y+h/2
    tx = cx+d/2+gap
    core = (max(.5, 1-n*.17) if _content(center) else 0)*d/2
    step = (d/2-core)/n
    s.group(p+'Bands')
    face = _grad(s, p+'BandFill', a, c)
    inside = _grad(s, p+'InnerFill', c, a)
    for j in range(n-1, -1, -1):
        radius = core+(j+1)*step
        if not j and not core:
            fill = _grad(s, p+'FocusFill', e, f)
        else:
            fill = face if j%2 else inside
        s.dot(cx, cy, radius, fill, s.p['paper'], min(4, step*.085))
    if core:
        s.group(p+'Center')
        s.dot(cx, cy, core, _grad(s, p+'CoreFill', e, f), s.p['paper'], 3)
        _inside(s, center, cx, cy, core*2)
    for j, (span, _, paint) in enumerate(copies):
        # A callout begins at the middle of its annulus. Increasing angular
        # order and identically ordered rows keep all leaders disjoint.
        s.group(p+'Item'+str(j))
        angle = (j/(n-1)-.5)*1.39
        radius = core+(j+.5)*step
        u, v = cx+radius*cos(angle), cy+radius*sin(angle)
        yy = y+(j+.5)*h/n
        tone = '#C1D2E4' if s.profile == 'stage' else '#848F98'
        reach = tx-18
        s.path(f'M{num(u)} {num(v)} L{num(reach-23)} {num(yy)} L{num(reach)} {num(yy)}', tone, 2)
        s.dot(u, v, 6, ink(s)[2] if j == 0 else tone, s.p['paper'], 2)
        paint(s, tx+span/2, yy, j == 0 and not core, True)


def _matrix(s, m, rect, p):
    x, y, w, h = _top(s, p, rect, m.get('center'))
    xname, yname = m['axes']
    # The Cartesian axes are single filled symbols. Labels at the positive
    # ends give their directions without inventing high/low or priority tags.
    _, b, _, shadow, _, _ = _tones(s)
    s.group(p+'Axes')
    xw, xh, xlabel = _compact({'title': xname}, w*.34, h*.27, 26, 23)
    yw, yh, ylabel = _compact({'title': yname}, w*.45, h*.27, 26, 23)
    cx, cy = x+w/2, y+(h+yh)/2
    tx = x+w-xw-15
    require(tx > cx+45, '横轴名称过长')
    tip = min(25, h*.054)
    s.arrow(x+5, cy, tx, cy, _grad(s, p+'XFill', b, shadow, False), r=tip)
    s.arrow(cx, y+h-4, cx, y+yh+12, _grad(s, p+'YFill', shadow, b), r=tip)
    xlabel(s, x+w-xw/2-2, cy, True)
    ylabel(s, cx, y+yh/2+2, True)
    slot_w = w/2-48
    slot_h = min(cy-y-yh-11, y+h-cy)-max(xh/2+7, tip)-5
    for j, item in enumerate(m['items']):
        s.group(p+'Item'+str(j))
        xx = cx+(-1 if j%2 == 0 else 1)*w*.25
        yy = cy+(-1 if j < 2 else 1)*(slot_h/2+max(xh/2+7, tip))
        if item.get('icon') and slot_h >= 157:
            try:
                stack(s, (xx-slot_w/2, yy-slot_h/2, slot_w, slot_h), item,
                      size=32, body=25, icon_size=min(64, slot_h*.32), limit=4)
                continue
            except ValueError:
                pass
        _, _, paint = _compact(item, slot_w, slot_h, 32, 25, 47, 12)
        paint(s, xx, yy)


def _pyramid(s, m, rect, p):
    x, y, w, h = _top(s, p, rect, m.get('center'))
    items = m['items']
    n = len(items)
    step = h/n
    base = min(w*.49, h*1.40)
    gap = min(w*.052, 74)
    a, _, c, shadow, e, f = _tones(s)
    copies = []
    depth = max(3, min(9, step*.062))
    # Use an icon on the actual tier only when even the apex can fit it.
    # Keep all supplied icons beside their captions in compressed layouts.
    unit = min(76, .32*base/n, .42*(step-depth))
    embed = unit >= 34 and all(i.get('icon') for i in items)
    for item in items:
        node = dict(item, icon='') if embed else item
        copies.append(_compact(node, w-base-gap-6, step-9, 31, 25, 43))
    room = min(h, max(w*.68, (max(z[1] for z in copies)+9)*n))
    y += (h-room)/2
    h = room
    step = h/n
    depth = max(3, min(9, step*.062))
    unit = min(unit, .42*(step-depth))
    widest = max(z[0] for z in copies)
    cx = x+(w-widest-gap)/2
    front = _grad(s, p+'Front', a, c)
    side = _grad(s, p+'Side', c, shadow, False)
    warm = _grad(s, p+'Apex', '#E45255', '#BC0717') if s.profile != 'stage' else _grad(s, p+'Apex', e, f)
    edge = '#950214' if s.profile != 'stage' else '#958254'
    for j, (span, _, paint) in enumerate(copies):
        s.group(p+'Item'+str(j))
        v = y+j*step
        z = v+step-depth
        upper = base*(v-y)/(h-depth)
        lower = base*(z-y)/(h-depth)
        # Two visible faces have one common vanishing point at the apex.
        ridge = cx+lower*.214
        shoulder = cx+upper*.214
        points = [(cx-upper/2, v), (shoulder, v), (ridge, z), (cx-lower/2, z)]
        s.poly(points if j else points[1:], front if j else warm)
        points = [(shoulder, v), (cx+upper/2, v), (cx+lower/2, z), (ridge, z)]
        s.poly(points if j else points[1:], side if j else edge)
        mid = (v+z)/2 if j else v+(z-v)*.65
        cross = base*(mid-y)/(h-depth)
        if embed:
            start = len(s.g)
            glyph(s, items[j]['icon'], cx-cross*.143, mid, unit)
            if not j:
                for obj in list(s.g)[start:]:
                    obj.set('stroke', '#FFFFFF')
        paint(s, cx+cross/2+gap+span/2, mid if j else (v+z)/2, j == 0, True)


def _house(s, m, rect, p):
    x, y, w, h = rect
    items, common = m['items'], m.get('center') or {}
    n = len(items)
    a, _, c, _, e, f = _tones(s)
    roof = dict(common, detail='')
    if m.get('uniform'):roof=common
    pitch = min(76, h*.113)
    top = min(h*.18, 108) if _content(roof) else 13
    if _content(roof):
        _, used, title = _compact(roof, w*.85, h*.315, 35, 25, 45, 10)
        top = max(used+18, top)
    base_height = min(45, h*.085)
    if common.get('detail') and not m.get('uniform'):
        _, used, base = _compact({'detail': common['detail']}, w*.85, h*.26, 28, 26)
        base_height = max(used+31, min(h*.16, 101))
    floor = y+h-base_height
    ceiling = y+pitch+top
    cx = x+w/2
    s.group(p+'Center')
    # A continuous gable and a single common load-bearing plane. Keep the
    # foundation distinct from a separate page-wide operating foundation.
    roof_fill = _grad(s, p+'RoofFill', f, e)
    s.poly([(x, ceiling), (x, y+pitch), (cx, y), (x+w, y+pitch), (x+w, ceiling)], roof_fill)
    if _content(roof):
        title(s, cx, ceiling-top/2-pitch*.075, True)
    slope = min(.026*w, base_height*.50)
    s.poly([(x+slope, floor), (x+w-slope, floor), (x+w, y+h), (x, y+h)],
           _grad(s, p+'FoundationFill', a, c))
    if common.get('detail') and not m.get('uniform'):
        base(s, cx, floor+base_height/2)
    posts = _grad(s, p+'PostFill', c, a)
    step = (w-2*slope)/n
    inset = min(step*.045, 13)
    ph = floor-ceiling
    require(ph >= 59, '战略屋支柱高度不足')
    if m.get('uniform'):
        from model_peers import _measure
        room=step-2*inset-2*min(14,step*.05)-22
        try:_,uniform=_measure(items,room,ph-18,side=ph<286)
        except ValueError:_,uniform=_measure(items,room,ph-16,side=True)

    for j, it in enumerate(items):
        s.group(p+'Item'+str(j))
        l = x+slope+j*step+inset
        r = l+step-2*inset
        notch = min(14, step*.05)
        s.poly([(l, ceiling), (r, ceiling), (r-notch, ceiling+ph*.14),
                (r-notch, floor-ph*.14), (r, floor), (l, floor),
                (l+notch, floor-ph*.14), (l+notch, ceiling+ph*.14)], posts)
        if m.get('uniform'):
            uniform(s,j,(l+r)/2,ceiling+ph/2)
            continue
        sw = r-l-2*notch-8
        box = ((l+r-sw)/2, ceiling+8, sw, ph-16)
        try:
            stack(s, box, it, size=31, body=25, icon_size=max(24, min(81, ph*.26)),
                  gap=min(19, ph*.06), limit=5)
        except ValueError:
            _, _, paint = _compact(it, sw, ph-12, 29, 23, 35)
            paint(s, (l+r)/2, (floor+ceiling)/2)


def _odd_radial(s, m, rect, p):
    """Place an apex on the common axis, then one or two mirrored pairs."""
    x, y, w, h = rect
    items, center = m['items'], m.get('center')
    a, _, c, _, _, _ = _tones(s)
    cx, n = x+w/2, len(items)
    pairs = (n-1)//2
    side_h = h*.42 if pairs == 2 else h*.55
    top_w = w*(.44 if pairs == 2 else .70)
    head = _compact(items[0], top_w, h*.33, 31, 25, 47, 12)
    top = y+head[1]+min(24, h*.044)
    has_center = _content(center)
    diameter = (min(w*.33, h*.625, 396, y+h-top-22) if has_center
                else min(w*.13, h*.20, 110))
    room = min(w*.327, (w-diameter)/2-w*.042)
    copies = [_compact(it, room-6, side_h-6, 31, 25, 47, 12) for it in items[1:]]
    spread = min(room, max(w*.205, max(q[0] for q in copies)+10))
    reach = w/2-spread-min(26, w*.018)
    cy = (top+y+h)/2 + (h-head[1])*.012
    upper = max(y+h*.34, top+max(q[1] for q in copies[:2])/2) if pairs==2 else None
    lower = min(y+h*.80, y+h-max(q[1] for q in copies[-2:])/2-4)
    if pairs==2:
        require(lower-upper > max(q[1] for q in copies)+10,
                '请为五项放射图增加纵向空间或精简说明')
    s.group(p+'Spokes')
    apex = _grad(s, p+'North', a, c)
    cap = min(88, w*.086, max(40, head[0]*.49))
    stem = min(cap*.4, diameter*.24)
    s.path(f'M{num(cx-stem)} {num(cy)} Q{num(cx-stem)} {num(top)} {num(cx-cap)} {num(top)} '
           f'Q{num(cx)} {num(top+9)} {num(cx+cap)} {num(top)} '
           f'Q{num(cx+stem)} {num(top)} {num(cx+stem)} {num(cy)} Z', None, None, apex)
    ends = [(cx, y+head[1]/2+2)]
    grades = [_grad(s, p+'West', a, c, False), _grad(s, p+'East', c, a, False)]
    for i in range(n-1):
        sign = 1 if i%2 else -1
        yy = lower if i//2 == pairs-1 else upper
        flare = min(h*(.12 if pairs==2 else .147), 71, y+h-yy-4, yy-y-4)
        reach_x = cx+sign*reach
        root = cx+sign*diameter*.17
        bend = cx+sign*(.72*reach)
        neck = min(18, diameter*.10)
        s.path(f'M{num(root)} {num(cy-neck)} Q{num(bend)} {num(cy-neck)} {num(reach_x)} {num(yy-flare)} '
               f'Q{num(reach_x-sign*15)} {num(yy)} {num(reach_x)} {num(yy+flare)} '
               f'Q{num(bend)} {num(cy+neck)} {num(root)} {num(cy+neck)} Z', None, None, grades[i%2])
        ends.append((cx+sign*(w-spread)/2, yy))
    return cx, cy, diameter, ends, [head, *copies]


def _radial(s, m, rect, p):
    x, y, w, h = rect
    items, center = m['items'], m.get('center')
    a, _, c, _, e, f = _tones(s)
    if len(items)%2:
        cx, cy, d, ends, copies = _odd_radial(s, m, rect, p)
    else:
        cx, cy = x+w/2, y+h/2
        d = min(w*.31, h*.65, 398) if _content(center) else min(w*.13, h*.20, 110)
        split = len(items)//2
        outer = min(w*.336, (w-d)/2-w*.05)
        copies = [_compact(it, outer-8, h/split-11, 31, 25, 47, 12) for it in items]
        span = min(h, max(w*.79, (max(t[1] for t in copies)+11)*split))
        y += (h-span)/2
        h = span
        room = min(outer, max(w*.215, max(t[0] for t in copies)+16))
        reach = w/2-room-min(27, w*.022)
        s.group(p+'Spokes')
        ends = []
        for side, group in [(-1, items[:split]), (1, items[split:])]:
            step = h/len(group)
            colors = (a, c) if side < 0 else (c, a)
            fill = _grad(s, p+('West' if side < 0 else 'East'), *colors, False)
            for j in range(len(group)):
                yy = y+(j+.5)*step
                flare = min(step*.215, 62)
                x1, x2 = cx+side*d*.165, cx+side*reach
                taper = side*min(24, reach*.14)*(cy-yy)/step
                def pt(u, v):
                    return f'{num(u)} {num(v)}'
                # Smoothly open toward the local explanation. No arrow point
                # implies transfer, clockwise movement or an unobserved sequence.
                s.path(f'M{pt(x1,cy-14)} Q{pt(x1-taper, yy)} {pt(x2,yy-flare)} '
                       f'Q{pt(x2-side*16, yy)} {pt(x2,yy+flare)} '
                       f'Q{pt(x1+taper, yy)} {pt(x1,cy+14)} Z', None, None, fill)
                ends.append((cx+side*(w-room)/2, yy))
    s.group(p+'Center')
    s.dot(cx, cy, d/2, _grad(s, p+'Rim', a, c))
    s.dot(cx, cy, d*.463, _grad(s, p+'Bevel', c, a))
    s.dot(cx, cy, d*.432, _grad(s, p+'Core', e, f))
    if _content(center):
        _inside(s, center, cx, cy, d*.86)
    for j, (xx, yy) in enumerate(ends):
        s.group(p+'Item'+str(j))
        copies[j][2](s, xx, yy)


_DRAW = {'venn': _venn, 'rings': _rings, 'matrix': _matrix, 'house': _house,
         'radial': _radial, 'pyramid': _pyramid}


def draw(s, model, rect, prefix):
    """Validate and stage the complete editable group before committing."""
    require(isinstance(model, dict) and model.get('type') in KINDS, '未知空间关系')
    kind, items = model['type'], model.get('items')
    lo, hi = KINDS[kind]
    require(isinstance(items, list) and lo <= len(items) <= hi, '请核对图中对象数 '+kind)
    require(isinstance(prefix, str) and fullmatch('[a-zA-Z][a-zA-Z0-9_-]*', prefix),
            '请提供有效的图形组名')
    require(isinstance(rect, (list, tuple)) and len(rect) == 4 and
            all(type(v) in (int, float) and isfinite(v) for v in rect), '无效图形区域')
    x, y, w, h = rect
    require(min(x, y) >= 0 and x+w <= 1920.01 and y+h <= 1080.01 and w >= 350 and h >= 145,
            '图形区域过小或超出画布')
    axis = model.get('axes')
    require((kind == 'matrix' and isinstance(axis, (list, tuple)) and len(axis) == 2 and
             all(isinstance(t, str) and t.strip() for t in axis)) or
            (kind != 'matrix' and not axis), '四象限须按横、纵顺序提供两条坐标轴')
    for it in items+([model['center']] if model.get('center') else []):
        require(isinstance(it, dict) and all(isinstance(it.get(k, ''), str)
                for k in ('title', 'icon', 'detail', 'subtitle')), '请检查图中标题与说明')
        require(not it.get('icon') or it['icon'] in ICONS, '请使用有效的咨询图标')
    require(all(it.get('title', '').strip() for it in items), '图中对象缺少标题')

    # Do not leave a partial figure or ghost gradient definitions on failure.
    stage = Sheet(s.profile)
    stage.p = s.p.copy()
    first = len(stage.defs)
    _DRAW[kind](stage, model, rect, prefix)
    defs = list(stage.defs)[first:]
    groups = [g for g in stage.root if g.tag == 'g' and len(g) and g.get('id').startswith(prefix)]
    occupied = {e.get('id') for e in s.root.iter() if e.get('id')}
    ids = [e.get('id') for e in defs+groups]
    require(len(set(ids)) == len(ids) and not occupied.intersection(ids), '重复图形组名 '+prefix)
    s.defs.extend(defs)
    s.root.extend(groups)
    s.ids.update(g.get('id') for g in groups)
    s.g = groups[-1]
