"""Access network hardware. Planes are projected directly into editable Sheet paths."""
from xml.etree import ElementTree as ET
from ink import Sheet, num
from math import isfinite

_WHITE, _INK, _LED = '#FFFFFF', '#101D27', '#49E3BC'
# Satin, bead-blasted and moulded surfaces share one upper-left key light.
_FINISH = {
    'lid': ('D','EDF1F4','FCFDFE','E4E9ED','CFD7DE'),
    'brushed': ('H','BBC5CD','FAFCFD','DBE2E8','C2CDD6','E4EAF0','ABB8C5'),
    'silver': ('V','F7FAFC','D6DEE5','B6C2CB','A3B0BA'),
    'edge': ('V','C1CDD5','8C9DAA','647783'),
    'metal': ('V','F4F7FA','B4C1CC','83929F','465461'),
    'graphite': ('V','596775','303D48','16232E'),
    'porcelain': ('D','EFF2F6','FFFFFF','F9FBFC','DCE3E9'),
    'moulding': ('H',(0,'AFBBC6'),(.06,'FAFCFD'),(.6,'E8EEF3'),(.74,'D8E0E7'),
                 (.77,'C7D3DC'),(.8,'A9B8C4'),(1,'8497A6')),
    'aerial': ('H','A0AFBA','E7EDF1','FFFFFF','EAF0F4','9BA9B5'),
    'plug': ('V','73B3E8','2D80BF','195993','0B3868'),
    'plugV': ('H','73B3E8','2D80BF','195993','0B3868'),
    'cassette': ('D','DAE1E8','F9FAFB','E1E7ED','CAD3DD'),
}

class _Plane:
    """An affine basis for one face. Repeated machined features share a single path."""
    def __init__(self,s,x,y,k,u=(1,0),v=(0,1)):
        self.s,self.x,self.y,self.k,self.u,self.v=s,x,y,k,u,v

    def xy(self,a,b):
        return (self.x+self.k*(a*self.u[0]+b*self.v[0]),
                self.y+self.k*(a*self.u[1]+b*self.v[1]))

    def plane(self,x,y,u=(1,0),v=(0,1)):
        return _Plane(self.s,*self.xy(x,y),self.k,u,v)

    def pt(self,x,y):
        return ' '.join(map(num,self.xy(x,y)))

    def paint(self,c):
        if c not in _FINISH:
            return c
        name='optics_'+c
        if self.s.defs.find(f"linearGradient[@id='{name}']") is None:
            axis,*stops=_FINISH[c]
            g=ET.SubElement(self.s.defs,'linearGradient',id=name,x1='0%',y1='0%',
                            x2='0%' if axis=='V' else '100%',y2='0%' if axis=='H' else '100%')
            for i,color in enumerate(stops):
                pos,value=color if isinstance(color,tuple) else (i/(len(stops)-1),color)
                ET.SubElement(g,'stop',{'offset':str(round(pos,4)),'stop-color':'#'+value})
        return f'url(#{name})'

    def path(self,d,f='none',c=None,w=.5,opacity=None):
        self.s.path(d,self.paint(c),self.k*w if c else None,self.paint(f),
                    stroke_linecap='round',stroke_linejoin='round',opacity=opacity)

    def faces(self,points,f,c=None,w=.5,opacity=None):
        self.path(''.join('M'+' L'.join(self.pt(*xy) for xy in pts)+'Z' for pts in points),f,c,w,opacity)

    def lines(self,points,c,w,opacity=None):
        self.path(''.join('M'+' L'.join(self.pt(*xy) for xy in pts) for pts in points),c=c,w=w,opacity=opacity)

    def cells(self,origins,w,h,f,r=0,c=None,sw=.5,opacity=None):
        p=self.pt
        r=min(r,w/2,h/2)
        def one(x,y):
            a,b=x+w,y+h
            if not r:
                return f'M{p(x,y)}L{p(a,y)}L{p(a,b)}L{p(x,b)}Z'
            return (f'M{p(x+r,y)}L{p(a-r,y)}Q{p(a,y)} {p(a,y+r)}L{p(a,b-r)}Q{p(a,b)} {p(a-r,b)}'
                    f'L{p(x+r,b)}Q{p(x,b)} {p(x,b-r)}L{p(x,y+r)}Q{p(x,y)} {p(x+r,y)}Z')
        self.path(''.join(one(x,y) for x,y in origins),f,c,sw,opacity)

    def panel(self,x,y,w,h,f,r=0,c=None,sw=.5,opacity=None):
        self.cells([(x,y)],w,h,f,r,c,sw,opacity)

    def shadow(self,x,y,w,h):
        for i in range(8,0,-1):
            self.panel(x-i,y-i,w+2*i,h+2*i,'#B8C3CC' if i>4 else '#657480',
                       12+i,opacity=.12 if i>4 else .15)

    def rivets(self,centres,r=1.45):
        self.cells([(x-r,y-r+.35) for x,y in centres],r*2,r*2,'#F6F8FA',r)
        self.cells([(x-r,y-r) for x,y in centres],r*2,r*2,'metal',r)
        self.lines([[(x-r*.4,y+r*.32),(x+r*.4,y-r*.32)] for x,y in centres],_INK,r*.55)

_FRONT=(1,.085)
_DEPTH=(.48,-.43)

def _rack(a,olt):
    w,d,h=(174,78,76) if olt else (176,83,33)
    x,y=-(w+d*_DEPTH[0])/2,(-d*_DEPTH[1]-h-w*_FRONT[1])/2-3
    top=a.plane(x,y,_FRONT,_DEPTH)
    side=a.plane(x+w,y+w*_FRONT[1],_DEPTH)
    front=a.plane(x,y,_FRONT)
    a.plane(x+1,y+h+3,_FRONT,_DEPTH).shadow(2,1,w-1,d-5)
    side.panel(-1,0,d+1,h,'edge',1,'#667888')
    side.panel(2,2,d-3,h-4,'#83929F',1)
    side.panel(3,3,d-5,h-6,'edge',1)
    # Stamped vent banks and retaining screws on the exposed cheek.
    slots=[(u,v) for u in range(12,d-7,5) for v in (range(8,h-8,16) if olt else (7,18))]
    sh=12 if olt else 7
    side.cells([(u+.65,v+.7) for u,v in slots],2.6,sh,'#D5DDE2',1.2)
    side.cells(slots,2.6,sh,'#2E414D',1.2)
    side.rivets([(u,v) for u in (6,d-5) for v in (5,h-5)],1.7)
    front.panel(0,0,w,h,'brushed',1,'#738592',.75)
    top.panel(0,0,w,d,'lid',1,'#9BAAB7',.7)
    top.lines([[(1,.7),(w-1,.7),(w-1,d-1)]],_WHITE,1.4)
    slots=[(u,v) for u in range(18,157,4) for v in (d-29,d-16) if abs(u-88)>7]
    top.cells([(u+.25,v-.9) for u,v in slots],1.9,10,_WHITE,.9)
    top.cells(slots,1.9,10,'#91A0AB',.9)
    top.rivets([(u,v) for u in (7,w/2,w-7) for v in (7,d-7)],1.7)
    front.panel(2.5,2,w-5,h-4,'graphite',1.1)
    # Flanged rack ears in front of the folded lid.
    ear=[(2,1),(7,1),(7,h-1),(2,h-1),(0,h-3),(0,h-12),
         (3,h-14),(3,14),(0,12),(0,3)]
    front.faces([[(x-6,y) for x,y in ear],[(w+6-x,y) for x,y in ear]],'silver','#80909D')
    holes=[(u,v) for u in (-4.5,w+.5) for v in (5,h-10)]
    front.cells(holes,4,6,_WHITE,2)
    front.cells([(u,v-.85) for u,v in holes],4,6,'#44535F',2)
    front.cells([(u+.5,v-.55) for u,v in holes],3,5,'#253440',1.5)
    if olt:
        _cards(front)
    else:
        _ethernet(front)

def _cards(f):
    """Access shelf with four removable PON boards and two controller modules."""
    for y in (3.5,17.5,31.5,45.5):
        f.panel(4,y,166,13,'silver',.7)
        f.cells([(u,y+.9) for u in (6,155)],13,10.8,'metal',.8)
        f.cells([(u,y+3) for u in (7.5,156.5)],10,6.6,'graphite',1.4)
        f.cells([(u,y+3.2) for u in (9,158)],7,3.8,'silver',.5)
        f.cells([(u,y+4.4) for u in (10,159)],5,.9,'#9FADB9',.4)
        f.cells([(u,y+7.7) for u in (9,158)],7,1,'#708598',.5)
        f.cells([(u,y+2) for u in (23,88)],61.4,9.9,'#F6F8FA',.6)
        f.cells([(u,y+1.4) for u in (23,88)],61.4,9.9,'#536472',.6)
        ports=[u+7.5*i for u in (24,89) for i in range(8)]
        f.cells([(u,y+2.5) for u in ports],6.8,7.9,'metal',.25)
        f.cells([(u+.35,y+3.4) for u in ports],5.95,5.8,_INK,.2)
        f.cells([(u+1,y+6.6) for u in ports],4.7,1.9,'#354B5E')
        f.cells([(u+1.7,y+6.8) for u in ports],3.3,.6,'#637682')
        f.cells([(u+1.2,y+2) for j,u in enumerate(ports) if (j+int(y))%4 in (0,1)],3.6,1.5,_LED,.4)
        f.cells([(20,y+4),(151,y+4)],2,4,'#227F71',1)
    for x in (4,87.5):
        f.panel(x,59.7,82.5,13.1,'metal',.6)
        f.panel(x+1,60.7,80.5,10,'graphite',.5)
        f.cells([(x+4+i*3,62.5) for i in range(8)],1.45,6.5,_INK,.5)
        f.cells([(x+31+i*9,62) for i in range(4)],8,7.1,'silver',.4)
        f.cells([(x+32+i*9,62.8) for i in range(4)],6,5.1,_INK)
        f.cells([(x+69,63),(x+69,66.5)],3.1,1.65,_LED,.6)
        f.rivets([(x+77,66)],1.9)

def _ethernet(f):
    """Low-profile aggregation switch with two Ethernet banks and SFP uplinks."""
    f.panel(4,3,168,26.8,'graphite',.8)
    f.cells([(x,6) for x in (17,72)],52,20,'metal',.6)
    ports=[u+8.45*i for u in (18,73) for i in range(6)]
    for y in (7,16.5):
        f.cells([(x,y) for x in ports],7.95,8.8,'#D6DFE6',.4)
        f.faces([[(x+.5,y+.7),(x+7.4,y+.7),(x+7.4,y+6.5),(x+5.5,y+6.5),
                  (x+5.5,y+7.8),(x+2.4,y+7.8),(x+2.4,y+6.5),(x+.5,y+6.5)] for x in ports],_INK)
        f.cells([(x+i,y+1.2) for x in ports for i in (1.6,2.8,4,5.2,6.4)],.52,1.55,'#D3BA88')
        f.cells([(x+.4,y+6.8) for i,x in enumerate(ports) if (i+int(y))%4],1.9,1.25,_LED,.3)
    f.cells([(7,8),(7,13),(7,18)],5.6,2.4,'#122330',1)
    f.cells([(7.6,8.4),(7.6,13.4)],4.4,1.5,_LED,.7)
    f.rivets([(10,24.5),(166.5,7),(166.5,25)],1.6)
    uplinks=[(x,y) for x in (130,141,152) for y in (6.6,16.9)]
    f.cells(uplinks,10.3,9.4,'silver',.5)
    f.cells([(x+.75,y+1.1) for x,y in uplinks],8.9,7,_INK,.4)
    f.cells([(x+1.5,y+5.1) for x,y in uplinks],7.4,2,'#435767')
    f.cells([(x+1.5,y+1.1) for x,y in uplinks[:4]],5,1.1,_LED)


def _shell(f,w,d):
    """Extrude the visible contour of the rounded lid between its tangent points."""
    r=12
    tx=_DEPTH[0]/(1+_DEPTH[0])
    def p(x,y,z):
        return f.pt(x+_DEPTH[0]*y,z+(_DEPTH[1]-_DEPTH[0]*_FRONT[1])*y)
    def profile(z):
        return [p(r*tx**2,r*(1-tx)**2,z),p(r*tx,0,z),p(r,0,z),
                p(w-r,0,z),p(w,0,z),p(w,r,z),p(w,d-r,z),
                p(w,d-r*(1-tx),z),
                p(w-r*tx**2,d-r*(1-tx)**2,z)]
    def edge(coords):
        return 'M{}Q{} {}L{}Q{} {}L{}Q{} {}'.format(*coords)
    for z0,z1,mat in [(0,18,'moulding'),(17.85,19,'#738591'),(18.9,25,'moulding'),(24.8,26,'#8595A2')]:
        f.path(edge(profile(z0))+'L'+edge(profile(z1)[::-1])[1:]+'Z',mat)

def _gateway(a):
    x,y,w,d=-97,23,150,88
    t=a.plane(x,y,_FRONT,_DEPTH)
    a.plane(x+2,y+30,_FRONT,_DEPTH).shadow(4,3,w-4,d-2)
    # Lacquered antennae, collars and pivot bearings.
    for u,tilt in ((10,-.09),(136,.06)):
        b=a.plane(x+u+.48*d,y+u*.085-.43*d)
        stem=b.plane(0,1,(1,.085),(tilt,-1))
        stem.panel(-5.1,-6,10.2,64,'aerial',3.7,'#A2B1BD',.7)
        stem.panel(-6,-4,12,14,'silver',2,'#95A5AF',.5)
        stem.panel(-5.9,9,11.8,1.35,'#8A9AA6',.6)
        stem.panel(-5,10.4,10,.8,'#C8D6DF',.4)
        b.panel(-7,-3,14,13,'aerial',5)
        b.rivets([(0,1)],2.7)
    # Rounded injection-moulded shell with a dark elastomer foot.
    a.plane(x,y+29,_FRONT,_DEPTH).panel(5,5,w-10,d-10,'#445462',12)
    _shell(a.plane(x,y,_FRONT),w,d)
    side=a.plane(x+w,y+w*.085,_DEPTH)
    vents=[(u,5) for u in range(15,75,4)]
    side.cells([(u+.55,v+.6) for u,v in vents],2.4,10,'#C9D5DF',1)
    side.cells(vents,2.4,10,'#506576',1)
    side.cells([(u,19.6) for u,_ in vents],2.4,3.5,'#607886',1)
    f=a.plane(x,y,_FRONT)
    f.panel(10,5.6,w-20,10.6,_WHITE,4)
    f.panel(10,5,w-20,10,'graphite',4)
    f.lines([[(15,5.7),(135,5.7)]],'#B6C4CE',.65)
    f.cells([(u,9.8) for u in range(18,88,10)],4.3,2,'#8D9DA7',1)
    f.cells([(u,9.8) for u in (18,28,38,58,68)],4.3,2,_LED,1)
    f.panel(120,8.2,13,5.2,'#7A8A97',2.6)
    f.panel(120.8,8.6,11.4,3.9,'metal',1.9)
    t.panel(0,0,w,d,'porcelain',12,'#A3B2BE',.75)
    t.panel(1.4,1.8,w-2.8,d-3.6,'porcelain',11,_WHITE,.85)
    # Vent ribs parallel to the short edge.
    slots=[(i,25) for i in list(range(13,41,4))+list(range(111,139,4))]
    t.cells([(u+.6,v-1.5) for u,v in slots],2.25,41,_WHITE,1.1)
    t.cells(slots,2.25,41,'#B0BFC9',1.1)
    # Recessed radio indicator in the upper moulding.
    p=t.pt
    for r in (9,16,23):
        t.path(f'M{p(75-r,28+r*.85)}Q{p(75,28+r*2)} {p(75+r,28+r*.85)}',c='#8597A6',w=2.25)
    t.panel(72.3,24.5,5.4,6.5,'#8597A6',2.7)

def _plug(p,vertical):
    """SC boot, ribbed strain relief, moulded latch and ceramic ferrule."""
    blue='plugV' if vertical else 'plug'
    p.panel(5,-5.3,18,13,'#738EA7',2,opacity=.19)
    p.panel(-2,-3,9,6,'edge',1)
    p.panel(-.4,-1.85,6,3.7,'porcelain',.7,'#899DA9')
    p.panel(4,-5,6,10,'graphite',.5)
    p.panel(6,-6.4,16,12.8,blue,1,'#204A73',.5)
    p.panel(10,-7,5,14,blue,.7)
    p.panel(6.8,-5.8,14,1,'#93C8EF',.4)
    p.panel(7.8,-4,12,3.2,'#87C1EC',.6)
    p.panel(8,-2.8,9,1.6,'#286DA3',.35)
    p.cells([(u,1) for u in (10,12,14)],1.1,3,'#164A77',.4)
    p.faces([[(21,-4.8),(25,-4.8),(31,-2.5),(31,2.5),(25,4.8),(21,4.8)]],blue)
    p.cells([(u,-4.2) for u in (22,24.5)],1.2,8.4,'#153D65',.4)
    p.panel(27,-3.3,1.2,6.6,'#153D65',.4)

def _splitter(a,vertical):
    # The pigtails are shown in the plane of the page. Both orientations
    # terminate at the same fixed equipment coordinates at any scale.
    b=a.plane(0,0,(0,1),(1,0)) if vertical else a
    end,pitch=(68,44) if vertical else (114,30)
    half,span=(23,47) if vertical else (42,35)
    u,v=((-.14,.98),(1,.085)) if vertical else ((1,.085),(-.14,.98))
    a.plane(2,5,u,v).shadow(-half+3,-span+3,2*half-6,2*span-6)
    p=b.pt
    paths=[]
    glands=[]
    for j in (-1.5,-.5,.5,1.5):
        offset=j*pitch
        q=j*(20 if vertical else 13)
        neck=-half-7+(q*.085 if vertical else -.14*q)
        first,bend=(-end+21,7) if vertical else (-end+28,20)
        paths.append(f'M{p(first,offset)}C{p(first+bend,offset)} {p(neck-bend,q)} {p(neck+1,q)}')
        glands.append((neck,q))
    paths.append(f'M{p(half-9,0)}L{p(end-26,0)}')
    for color,sw in [('#174B7B',4.1),('#4892C8',3),('#8AC3E8',1.25)]:
        b.path(''.join(paths),c=color,w=sw)
    # Strain relief at the aluminium housing. Set back the shorter boots
    # on the vertical route so all four fibres remain visible.
    collar='aerial' if vertical else 'metal'
    for x,q in glands:
        b.panel(x,q-3.5,9,7,collar,1,'#627487',.5)
    b.cells([(x+1,q-3.5) for x,q in glands],1.3,7,'#526678',.4)
    b.panel(half-4,-4,11,8,collar,1,'#627487',.5)
    b.panel(half+4,-4,1.35,8,'#526678',.5)
    for j in (-1.5,-.5,.5,1.5):
        _plug(b.plane(-end,j*pitch,(0,.76) if vertical else b.u,b.v),vertical)
    _plug(b.plane(end,0,tuple(-v for v in b.u),b.v),vertical)
    # Folded aluminium cassette. No power, status lamps or active circuitry.
    for z,finish in [(7,'#647480'),(5,'edge'),(2,'#8696A4'),(0,'cassette')]:
        cover=a.plane(0,z-4,u,v)
        cover.panel(-half,-span,2*half,2*span,finish,4,'#788996',.65)
    cover.panel(-half+1,-span+1,2*half-2,2*span-2,'cassette',3,_WHITE,.9)
    cover.rivets([(i*(half-6),j*(span-6)) for i in (-1,1) for j in (-1,1)],2.1)
    routes=[[(half*.62,0),(half*.08,0)]]
    for j in (-1.5,-.5,.5,1.5):
        offset=j*(20 if vertical else 13)
        routes.append([(half*.08,0),(-half*.4,offset),(-half*.67,offset)])
    a.plane(.5,-3.2,u,v).lines(routes,_WHITE,2.6)
    cover.lines(routes,'#536A7D',2.25)

def equipment(s: Sheet,kind,x,y,k=1):
    """Draw in the current group, centred at (x, y), within 240 x 150 units."""
    if not isfinite(k) or k<=0:raise ValueError('Check object scale')
    a=_Plane(s,x,y,k)
    if kind=='home':
        _gateway(a)
    elif kind in ('split','splitV'):
        _splitter(a,kind=='splitV')
    elif kind in ('olt','switch'):
        _rack(a,kind=='olt')
    else:
        raise ValueError('Unknown network object')
