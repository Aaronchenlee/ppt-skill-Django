"""Orthogonal connectors on a presentation canvas. Geometry only, no inferred semantics."""
from math import hypot
from ink import num

def _need(ok,why):
    if not ok:raise ValueError(why)

def _toward(a,b,d):
    length=hypot(b[0]-a[0],b[1]-a[1])
    _need(length>0,'Zero-length link')
    return tuple(u+d*(v-u)/length for u,v in zip(a,b))

def _xy(p):
    return ' '.join(num(t) for t in p)

def clean(points):
    out=[]
    for p in points:
        if out and out[-1]==p:continue
        if out:
            _need(out[-1][0]==p[0] or out[-1][1]==p[1],'Non-orthogonal connector')
        if len(out)>1:
            a,b=out[-2:]
            if a[0]==b[0]==p[0] or a[1]==b[1]==p[1]:
                _need(all(min(x,z)<=y<=max(x,z) for x,y,z in zip(a,b,p)),'Backtracking connector')
                out.pop()
        out.append(p)
    _need(len(out)>=2,'Missing connector')
    return out

def stroke(s,points,ink,w=5,head=True,radius=17,**kw):
    """Trim to one filled tip. Cut corners only where the adjacent runs permit it."""
    pts=clean(points)
    if head:
        pre,tip=pts[-2:]
        length=hypot(tip[0]-pre[0],tip[1]-pre[1])
        h=w*3.4
        _need(length>=h+5,'箭头前的直段不够，请增大节点间距')
        base=_toward(tip,pre,h)
        pts[-1]=_toward(tip,pre,h-w*.23)
        nx,ny=(base[1]-tip[1])*.49,(tip[0]-base[0])*.49
    d=['M '+_xy(pts[0])]
    for a,b,c in zip(pts,pts[1:],pts[2:]):
        r=min(radius,.44*hypot(b[0]-a[0],b[1]-a[1]),.44*hypot(c[0]-b[0],c[1]-b[1]))
        d+=['L '+_xy(_toward(b,a,r)),'Q '+_xy(b)+' '+_xy(_toward(b,c,r))]
    d.append('L '+_xy(pts[-1]))
    s.path(' '.join(d),ink,w,stroke_linejoin='round',**kw)
    if head:
        s.poly([tip,(base[0]+nx,base[1]+ny),(base[0]-nx,base[1]-ny)],ink,**kw)

def bus(hub,ports,lane,join=False,axis='x'):
    """A shared spine with actual T junctions. Emit every common run only once.
    Coordinates use the original canvas. For a join, hub is the single receiver.
    """
    def flip(p):return p if axis=='x' else p[::-1]
    x,y=flip(hub)
    ends=[flip(p) for p in ports]
    _need(len(ends)>=2 and len({b for a,b in ends})==len(ends),'分支必须落在不同的行或列')
    _need(all(min(x,u)<lane<max(x,u) for u,v in ends),'汇合处必须位于节点之间')
    ys=sorted(set([y]+[v for u,v in ends]))
    _need(all(v-u>=26 for u,v in zip(ys,ys[1:])),'分支过密，请把相近分支对齐或拉开距离')
    # Form the two outside elbows and straight, shared inner junctions.
    # A port level with the hub is a straight-through T even at the top/bottom.
    # Never draw a pair of rounded elbows over the same vertical segment.
    straight=any(v==y for _,v in ends)
    mid=[(lane,v) for v in ys if ys[0]<v<ys[-1] or (straight and v==y)]
    if not mid:mid=[(lane,(ys[0]+ys[-1])/2)]
    paths=[]
    for i,(u,v) in enumerate([(x,y)]+ends):
        pts=[(u,v),(lane,v)]
        if v<mid[0][1]:pts.append(mid[0])
        if v>mid[-1][1]:pts.append(mid[-1])
        receive=(i==0)==join
        if receive:pts.reverse()
        paths.append(([flip(p) for p in pts],receive))
    if len(mid)>1:paths.append(([flip(p) for p in mid],False))
    return paths,[flip(p) for p in mid if p[1] in ys]

def fanout(s,hub,ends,lane,color,join=False,head=True,w=5):
    paths,joints=bus(hub,ends,lane,join)
    for pts,receiver in paths:stroke(s,pts,color,w,receiver and head)
    for x,y in joints:s.dot(x,y,w*.8,color)
