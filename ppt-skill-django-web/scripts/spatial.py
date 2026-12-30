"""Editable planes and relation surfaces. Use within an existing Sheet group.
All coordinates give the bounding box, not the position of a fixed template.
"""
from math import isfinite
from xml.etree.ElementTree import SubElement
from ink import num

# kind -> export label, nominal aspect for the contact sheet only.
SHAPES = {
    'plinth': ('椭圆台座', 4.6),
    'terrace': ('共用承载面', 5.6),
    'spread': ('曲面扩散', 2.15),
    'wings': ('双侧展开', 3.0),
    'hub': ('中心构成环', 1.0),
    'exchange': ('双向交换', 4.2),
}
# Light, middle, shadow, edge, material tint. Match the host deck.
_COLORS = {
    'ict': ('#FFFFFF','#E8EBEE','#ADB4BC','#858F99','#D5DCE3'),
    'strategy': ('#FFFFFF','#EBEBEB','#B9BBBD','#8A8E92','#D9DCDF'),
    'bnc': ('#FFFFFF','#E4EFFA','#9DB9D4','#6687AD','#BDD4EB'),
    'stage': ('#536F91','#253E5A','#7998B7','#8EB3D9','#6F94BC'),
}


def _ramp(s, stops, vertical=False):
    key = (vertical, tuple(stops))
    cache = s.__dict__.setdefault('_spatial_gradients', {})
    if key not in cache:
        name = 'planeTone'+str(len(s.defs))
        taken = {e.get('id') for e in s.root.iter()}
        while name in taken:
            name += 'a'
        g = SubElement(s.defs,'linearGradient',id=name,x1='0',y1='0',
                       x2=str(int(not vertical)),y2=str(int(vertical)))
        for pos, color, alpha in stops:
            SubElement(g, 'stop', {'offset':num(pos),'stop-color':color,
                                   'stop-opacity':num(alpha)})
        cache[key] = 'url(#'+name+')'
    return cache[key]


def surface(s, kind, x, y, w, h, *, direction='up'):
    """Underlay first, then add separate live labels/icons. No inferred connectors.

    For spread, direction is where the broader end faces. For exchange, use
    right/up for the horizontal/vertical axis and label the shared payload.
    Returns the placed bounds. Values are not set from business magnitudes.
    """
    if kind not in SHAPES or not all(type(v) in (int,float) and isfinite(v) for v in (x,y,w,h)):
        raise ValueError('请给出有效的用途与边界')
    if min(x,y)<0 or min(w,h)<14 or x+w>1920 or y+h>1080:
        raise ValueError('图形尺寸过小或超出版面')
    if direction not in ('up','down','left','right'):
        raise ValueError('无效朝向')
    if kind not in ('spread','exchange') and direction!='up':
        raise ValueError('无向图形不旋转方向')
    a,b,c,d,t = _COLORS[s.profile]
    bounds=x,y,x+w,y+h
    def ramp(*stops, vertical=False):
        return _ramp(s, stops, vertical)
    def at(u,v):
        return num(x+w*u)+' '+num(y+h*v)
    def curve(cmd,fill):
        s.path(' '.join(k if isinstance(k,str) else at(*k) for k in cmd),None,None,fill)
    def disc(u,v,r,q,f):
        s.oval(x+w*u,y+h*v,w*r,h*q,f,None,None)
    if kind in ('plinth','terrace') and w<2*h:
        raise ValueError('承载面需宽于高度的两倍')
    if kind=='plinth':
        metal = ramp((0,c,1),(.2,b,1),(.42,a,1),(.77,c,1),(.92,d,.78),(1,c,1))
        face = ramp((0,c,.92),(.38,b,1),(.82,a,1),(1,b,1),vertical=True)
        disc(.5,.59,.5,.41,metal)
        disc(.5,.502,.5,.414,metal)
        disc(.5,.427,.5,.427,face)
        disc(.5,.431,.48,.374,a)
        disc(.5,.434,.473,.352,ramp((0,b,1),(.76,a,1),(1,b,1),vertical=True))
    elif kind=='terrace':
        # A single low, tapered front face; its width follows the supported set.
        depth=min(.18,13/h)
        inset=min(.15,h*.7/w)
        s.poly([(x,y+h*(1-depth)),(x+w,y+h*(1-depth)),(x+w*.987,y+h),(x+w*.013,y+h)],
               ramp((0,c,1),(.29,b,1),(.66,t,1),(1,c,1)))
        s.poly([(x+w*inset,y),(x+w*(1-inset),y),(x+w,y+h*(1-depth)),(x,y+h*(1-depth))],
               ramp((0,t,.73),(.7,b,1),(1,a,1),vertical=True))
    elif kind=='spread':
        # A continuous, tapering field of coverage. The edges have no arrow tips.
        vertical=direction in ('up','down')
        def pt(u,v):
            return {'up':(u,v),'down':(u,1-v),'left':(v,u),'right':(1-v,u)}[direction]
        def spread(span, intensity, color):
            ends=[(0,color,.12),(.46,color,max(.12,intensity*.45)),(1,color,intensity)]
            if direction in ('right','down'):
                ends=[(1-f,k,alpha) for f,k,alpha in reversed(ends)]
            l=.5-span
            curve(['M',pt(l,0),'C',pt(l+.62*span,.25),pt(.39,.55),pt(.405,1),
                   'L',pt(.595,1),'C',pt(.61,.55),pt(1-l-.62*span,.25),pt(1-l,0),
                   'Q',pt(.5,.09),pt(l,0),'Z'],ramp(*ends,vertical=vertical))
        spread(.5,.85,c)
        spread(.37,.38,a)
    elif kind=='wings':
        if w<1.4*h:
            raise ValueError('双侧展开需为中心和两端留出足够宽度')
        # Mirrored, concave shoulders leave the focus readable without a border.
        for sign in (-1,1):
            def p(u,v):return .5+sign*u,v
            fill=ramp((0,c,.34),(.5,c,.86),(1,c,.35))
            curve(['M',p(.06,.34),'C',p(.26,.34),p(.41,.18),p(.50,0),
                   'Q',p(.45,.5),p(.5,1),'C',p(.41,.82),p(.26,.66),p(.06,.66),'Z'],fill)
            curve(['M',p(.07,.42),'C',p(.25,.42),p(.36,.32),p(.47,.20),
                   'Q',p(.42,.5),p(.47,.80),'C',p(.36,.68),p(.25,.58),p(.07,.58),'Z'],
                  ramp((0,a,.20),(.5,a,.48),(1,a,.12)))
    elif kind=='hub':
        if not .98<w/h<1.02:
            raise ValueError('中心环使用等宽高，避免造成透视量值错觉')
        # One continuous ring. No sector count or filled proportion.
        disc(.5,.5,.5,.5,ramp((0,b,1),(.52,a,1),(1,c,.76),vertical=True))
        disc(.5,.5,.458,.458,ramp((0,c,.85),(.48,t,1),(1,a,1),vertical=True))
        disc(.5,.5,.429,.429,ramp((0,a,1),(1,b,1),vertical=True))
    elif kind=='exchange':
        horizontal=direction in ('right','left')
        length,depth=(w,h) if horizontal else (h,w)
        if length<2.5*depth or depth<24:
            raise ValueError('交换符号净距不足，请让两端靠近说明或改用文字')
        u=.72*depth/length
        pts=[(0,.5),(u,0),(u,.27),(1-u,.27),(1-u,0),(1,.5),
             (1-u,1),(1-u,.73),(u,.73),(u,1)]
        s.poly([(x+i*w,y+j*h) if horizontal else (x+j*w,y+i*h) for i,j in pts],
               ramp((0,d,1),(.36,c,.74),(.5,t,.9),(.64,c,.74),(1,d,1),vertical=not horizontal))
    return bounds
