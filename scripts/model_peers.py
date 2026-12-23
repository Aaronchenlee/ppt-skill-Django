"""Equivalent business choices. Geometry carries no sequence, rank or magnitude.

All labels are native text. Shared row heights and type sizes keep aligned facts
comparable across asymmetric copy. An optional outcome stays with its owner.
"""
from math import isfinite, hypot
from re import fullmatch

from consulting_icons import KINDS as ICONS
from frame import require
from ink import Sheet, num
from layout import width
from model_spatial import _tones, _compact
from model_text import glyph, ink, wrap

KINDS = {'peers': (2, 5)}
LAYOUTS = ('columns', 'orbit', 'fan', 'terrace')


def _point(x, y):
    return num(x)+' '+num(y)


def _measure(items, room, height, *, side=False, magnify=0):
    """Measure every peer at the same scale before drawing any of them."""
    has_icon = any(it.get('icon') for it in items)
    reason = ''
    ceiling = int(min(86, max(44, height*.29)))
    for loss in range(0, 15):
        gap = max(9, round(min(25, height*.069))-loss)
        pic = max(26, (45 if side else ceiling)-loss*4) if has_icon else 0
        extra = pic+11 if side and pic else 0
        rows = []
        if pic and not side:
            rows.append(('icon', None, pic, pic))
        try:
            for key, start, maxlines in (('title', 34, 2), ('detail', 27, 4), ('outcome', 29, 2)):
                if not any(it.get(key) for it in items):
                    continue
                bold = key != 'detail'
                size = max(22, start+magnify-loss)
                available = room-extra if key=='title' else room
                # A small adjustment can keep all titles or outcomes on one line.
                selected = None
                for z in range(size, max(22, size-3)-1, -1):
                    try:
                        parts = [wrap(it.get(key,''), available, z, z, bold, maxlines)[0] for it in items]
                    except ValueError:
                        continue
                    count = max(map(len,parts))
                    if selected is None or count < selected[0]:
                        selected = count, z, parts
                    if count == 1:break
                if not selected:
                    raise ValueError('请增加图位净宽或精炼'+{'title':'标题','detail':'说明','outcome':'结果'}[key])
                n,z,parts = selected
                thickness = z+(n-1)*round(z*1.37)
                rows.append((key, parts, z, max(thickness, pic if key=='title' and side else 0)))
        except ValueError as err:
            reason = str(err)
            continue
        used = sum(r[-1] for r in rows)+gap*(len(rows)-1)
        if used <= height:break
    else:
        raise ValueError(reason or '平级项内容过高，请扩大区域或减少重复说明')

    def paint(s, i, cx, cy, pedestal=None):
        name=items[i].get('icon')
        dark, muted, _, _ = ink(s)
        top=cy-used/2
        for key,parts,z,h in rows:
            mid = top+h/2
            if key=='icon':
                if name:
                    if pedestal:pedestal(cx, mid, pic)
                    glyph(s,name,cx,mid,pic)
            elif parts[i]:
                lines = parts[i]
                shift = 0
                if key=='title' and extra and name:
                    span = max(width(t,z,True) for t in lines)
                    glyph(s, name, cx-(span+extra-pic)/2, mid, pic)
                    shift=extra/2
                for j,t in enumerate(lines):
                    yy=mid+z*.36+(j-(len(lines)-1)/2)*round(z*1.37)
                    s.text(cx+shift, yy, t, z, muted if key=='detail' else dark, key!='detail','middle')
            top += h+gap
    return used, paint


def _common(center, w, h, ideal=34):
    if not center:return 0, None
    _, used, draw = _compact(center, w, h, ideal, 25)
    return used, draw


def _columns(s, m, rect, p):
    """A common canopy with n continuous, equally weighted reveals."""
    x,y,w,h=rect
    items=m['items']
    n=len(items)
    step=w/n
    a,b,c,_,_,_=_tones(s)
    head, title=_common(m.get('center'),w*.79,h*.38)
    cap=max(head+max(20,min(50,h*.09)),min(h*.20,109)) if title else min(42,h*.09)
    sag=min(step*.16, h*.127, 88)
    room=step-min(44,step*.086)
    allowed=h-cap-20
    try:
        used, paint=_measure(items,room,allowed,magnify=2 if h>500 else 0)
    except ValueError:
        used, paint=_measure(items,room,allowed,side=True)
    s.group(p+'Center')
    y0=y+cap
    edge=min(w*.075,cap*1.8)
    s.poly([(x+edge,y),(x+w-edge,y),(x+w,y0),(x,y0)],s.gradient(p+'Beam',c,b,True))
    # Each arch shares its boundary with its neighbour. No vertical rules.
    light=s.gradient(p+'Drift',b,s.p['paper'],True)
    for i in range(n):
        xa=x+step*i
        mid=xa+step*.5
        s.path('M'+_point(xa,y0)+' L'+_point(xa+step,y0)+
               ' Q'+_point(mid+step*.125,y0)+' '+_point(mid,y0+sag)+
               ' Q'+_point(mid-step*.125,y0)+' '+_point(xa,y0)+' Z',None,None,light)
    if title:title(s,x+w/2,y+cap*.50)
    cy=y0+(h-cap)*.5
    for i in range(n):
        s.group(p+'Item'+str(i))
        paint(s,i,x+(i+.5)*step,cy)


def _fan(s, m, rect, p):
    """Spread one theme into peer branches with open, flaring curved planes."""
    x,y,w,h=rect
    items=m['items']
    n=len(items)
    step=w/n
    a,_,c,_,_,_=_tones(s)
    heading, title=_common(m.get('center'),w*.75,h*.34)
    crown=heading+14 if title else 0
    room=step-min(46,step*.08)
    allowable=h-crown-max(55,h*.18)
    try:
        used, paint=_measure(items,room,allowable)
    except ValueError:
        used, paint=_measure(items,room,allowable,side=True)
    s.group(p+'Center')
    air=h-crown-used
    cx=x+w/2
    upper=y+crown+min(13,air*.08)
    deep=air*.70
    origin=min(w*.32, max(w*.13,deep*1.8))
    light=s.gradient(p+'Spread',c,a,True)
    for j in range(n):
        src=cx+origin*((j+.5)/n-.5)
        slim=origin*.46/n
        dest=x+step*(j+.5)
        full=step*.451
        base=upper+deep
        s.path('M'+_point(src-slim,upper)+' L'+_point(src+slim,upper)+
               ' C'+_point(src+slim,upper+deep*.29)+' '+_point(dest+full*.45,upper+deep*.35)+' '+_point(dest+full,base)+
               ' Q'+_point(dest,base-deep*.21)+' '+_point(dest-full,base)+
               ' C'+_point(dest-full*.45,upper+deep*.35)+' '+_point(src-slim,upper+deep*.29)+' '+_point(src-slim,upper)+' Z',
               None,None,light)
    if title:title(s,cx,y+crown/2)
    for i in range(n):
        s.group(p+'Item'+str(i))
        paint(s,i,x+(i+.5)*step,base+used/2)


def _terrace(s,m,rect,p):
    """All peer entities draw on the same unbroken foundation."""
    x,y,w,h=rect
    items=m['items']
    n=len(items)
    a,_,c,_,_,_=_tones(s)
    heading,title=_common(m.get('center'),w*.80,h*.38)
    depth=max(heading+29,min(115,h*.22)) if title else min(68,h*.15)
    inset=min(depth*.94,w*.05)
    floor=y+h-depth
    step=(w-inset*1.3)/n
    s.group(p+'Center')
    s.poly([(x+inset,floor),(x+w-inset,floor),(x+w,y+h),(x,y+h)],
           s.gradient(p+'Foundation',c,a,True))
    if title:title(s,x+w*.5,floor+depth*.51)
    room=step-min(32,step*.09)
    available=h-depth-18
    try:
        _,paint=_measure(items,room,available,magnify=1)
    except ValueError:
        _,paint=_measure(items,room,available,side=True)
    def pedestal(u,v,z):
        # Perspective shadow under the symbol, without enclosing any text.
        yy=v+z*.406
        s.oval(u,yy,min(room*.45,z*.95),z*.106,s.gradient(p+'Disk'+str(i),a,c,True),None,None)
    for i in range(n):
        s.group(p+'Item'+str(i))
        paint(s,i,x+inset*.65+(i+.5)*step,y+(h-depth)/2,pedestal)


def _orbit_plan(items,center,w,h):
    """Project a regular constellation to the slide, preserving both mirror axes.

    Three choices form a triangle, four a rectangle, five a pentagon. The top
    and bottom sets for odd counts are balanced about the vertical centre.
    """
    n=len(items)
    if n==2:
        coords=[(.155,.50),(.845,.50)]
        room,high,cw,ch,cy=.286*w,.88*h,.36*w,.61*h,.50*h
    elif n==3:
        coords=[(.50,.196),(.175,.754),(.825,.754)]
        room,high,cw,ch,cy=.332*w,.373*h,.31*w,.43*h,.644*h
    elif n==4:
        coords=[(.17,.23),(.83,.23),(.17,.77),(.83,.77)]
        room,high,cw,ch,cy=.319*w,.427*h,.32*w,.56*h,.50*h
    else:
        coords=[(.50,.174),(.154,.40),(.846,.40),(.278,.827),(.722,.827)]
        room,high,cw,ch,cy=.291*w,.323*h,.36*w,.298*h,.511*h
    used,paint=_measure(items,room,high,side=True)
    if center:
        span,height,heading=_compact(center,cw*.78,ch*.60,32,25)
        # Use a circular medallion for shorter labels. A longer goal expands
        # along the major axis, with enough chord width at every line.
        minor=min(ch,max(height*1.64,min(.79*cw,h*(.321 if n==3 else .356),258)))
        major=min(cw,max(minor,span*1.28+11))
        minor=min(minor,major)
    else:
        major=minor=min(cw,ch*.65,46)
        heading=None
    return [(u*w,v*h) for u,v in coords],room,used,paint,cy,major,minor,heading


def _orbit(s,m,rect,p):
    """A single central contract with equal, undirected radial petals."""
    x,y,w,h=rect
    coords,room,used,paint,cy,major,minor,heading=_orbit_plan(m['items'],m.get('center'),w,h)
    a,b,c,d,e,f=_tones(s)
    u=x+w/2
    v=y+cy
    s.group(p+'Center')
    for i,(xx,yy) in enumerate(coords):
        dx=x+xx-u
        dy=y+yy-v
        length=hypot(dx,dy)
        dx/=length
        dy/=length
        edge=min(room*.502/abs(dx) if dx else length,(used*.5+6)/abs(dy) if dy else length)
        # Keep the open edge away from the full caption bounding box.
        r=max(length-edge-10,length*.39)
        inner=min(21,minor*.16)
        outer=min(65,max(22,h*.12),room*.23)
        def point(t,factor):
            return _point(u+t*dx-dy*factor,v+t*dy+dx*factor)
        shades=(d,a) if (dx or dy)>0 else (a,d)
        colour=s.gradient(p+'Petal'+str(i),*shades,vertical=not dx)
        s.path('M'+point(0,inner)+' Q'+point(r*.67,inner)+' '+point(r,outer)+
               ' Q'+point(r*.78,0)+' '+point(r,-outer)+
               ' Q'+point(r*.67,-inner)+' '+point(0,-inner)+' Z',None,None,colour)
    def disk(k,dx,dy,start,end):
        s.oval(u,v,major*dx,minor*dy,s.gradient(p+k,start,end,True),None,None)
    disk('Outer',.5,.5,b,d)
    if heading:
        disk('Rim',.481,.478,c,a)
        disk('Core',.459,.455,e,f)
        heading(s,u,v,True)
    for i,(xx,yy) in enumerate(coords):
        s.group(p+'Item'+str(i))
        paint(s,i,x+xx,y+yy)


_DRAW={'columns':_columns,'orbit':_orbit,'fan':_fan,'terrace':_terrace}


def draw(s,m,rect,prefix):
    """Stage all paths, gradients and glyphs, then commit atomically."""
    variant=m.get('layout',(m.get('choices') or ['columns'])[0])
    require(variant in LAYOUTS,'平级构图可用 '+', '.join(LAYOUTS))
    items=m.get('items')
    require(isinstance(items,list) and 2<=len(items)<=5, '平级关系需要2至5项')
    require(isinstance(prefix,str) and fullmatch('[a-zA-Z][a-zA-Z0-9_-]*',prefix),'请使用有效图形组名')
    require(len(rect)==4 and all(type(v) in (int,float) and isfinite(v) for v in rect),'请核对图位')
    x,y,w,h=rect
    require(min(x,y)>=0 and x+w<=1920.01 and y+h<=1080.01 and w>=350 and h>=166,
            '平级图位超出页面或空间不足')
    if isinstance(m.get('center'),str):
        m=dict(m,center={'title':m['center']} if m['center'] else {})
    for it in items+([m['center']] if m.get('center') else []):
        require(isinstance(it,dict) and all(isinstance(it.get(k,''),str)
                for k in ('title','detail','subtitle','outcome','icon')) and it.get('title','').strip(),'请提供平级项或共同主题')
        require(not it.get('icon') or it['icon'] in ICONS,'图标名称无效')
    stage=Sheet(s.profile)
    stage.p=s.p.copy()
    first=len(stage.defs)
    _DRAW[variant](stage,m,rect,prefix)
    defs=list(stage.defs)[first:]
    groups=[g for g in stage.root if g.tag=='g' and len(g) and g.get('id').startswith(prefix)]
    occupied={e.get('id') for e in s.root.iter() if e.get('id')}
    ids=[e.get('id') for e in defs+groups]
    require(len(set(ids))==len(ids) and not occupied.intersection(ids),'重复图形组名 '+prefix)
    s.defs.extend(defs)
    s.root.extend(groups)
    s.ids.update(g.get('id') for g in groups)
    s.g=groups[-1]
