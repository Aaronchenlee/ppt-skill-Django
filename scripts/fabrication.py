"""Editable inspection subjects. Local axes are width, depth away from the viewer and height."""
from math import sin, cos, sqrt, pi, acos, atan2, isfinite
from xml.etree import ElementTree as ET
from ink import pts

def _rect(u, v, w, d, z):
    return [(u,v,z),(u+w,v,z),(u+w,v+d,z),(u,v+d,z)]

def _cut(w,d,c,z=0):
    return [(i,j,z) for i,j in [(-w+c,-d),(w-c,-d),(w,-d+c),(w,d-c),
                                (w-c,d),(-w+c,d),(-w,d-c),(-w,-d+c)]]

class _Studio:
    def __init__(self,s,x,y,k,pitch,offset,yaw=34):
        self.s,self.x,self.y,self.k = s,x,y+offset*k,k
        self.c,self.t=cos(yaw*pi/180),sin(yaw*pi/180)
        self.e,self.h=sin(pitch*pi/180),cos(pitch*pi/180)
        self.cache={}

    def p(self,u,v,z):
        return self.x+self.k*(u*self.c+v*self.t), self.y+self.k*((u*self.t-v*self.c)*self.e-z*self.h)

    def g(self,colors,axis='h'):
        if (colors,axis) not in self.cache:
            name='finish'+str(len(self.s.defs)+1)
            x1,y1,dx,dy={'h':('0%','0%','100%','0%'),'v':('0%','0%','0%','100%'),
                         'd':('0%','0%','100%','100%'),'r':('100%','0%','0%','100%')}[axis]
            node=ET.SubElement(self.s.defs,'linearGradient',id=name,x1=x1,y1=y1,x2=dx,y2=dy)
            stops=colors.split()
            for i,hue in enumerate(stops):
                ET.SubElement(node,'stop',offset=str(round(i/(len(stops)-1),4)),**{'stop-color':'#'+hue})
            self.cache[colors,axis]='url(#'+name+')'
        return self.cache[colors,axis]

    def face(self,polygon,color,opacity=1):
        self.s.poly([self.p(*p) for p in polygon],color,opacity=opacity)

    def draw(self,parts,fill,stroke=None,width=None,opacity=1):
        d=' '.join('M'+pts([self.p(*p) for p in poly])+('Z' if fill!='none' else '') for poly in parts)
        if d:
            self.s.path(d,stroke,width*self.k if width else None,fill,opacity=opacity,stroke_linejoin='round')

    def multi(self,parts,color,opacity=1):
        self.draw(parts,color,opacity=opacity)

    def lines(self,parts,color,width,opacity=1):
        self.draw(parts,'none',color,width,opacity)

    def stroke(self,polygon,color,width,opacity=1):
        self.lines([polygon],color,width,opacity)

    def disc(self,u,v,z,r,color):
        self.s.oval(*self.p(u,v,z),r*self.k,r*self.e*self.k,color,None,None)

    def block(self,u,v,w,d,z,h,top,front,right):
        b=_rect(u,v,w,d,z)
        t=_rect(u,v,w,d,z+h)
        self.face([b[0],b[1],t[1],t[0]],front)
        self.face([b[1],b[2],t[2],t[1]],right)
        self.face(t,top)

    def shade(self,w,d,c=4,soft=1):
        for j in range(9,0,-1):
            b=j*soft
            self.face([(u+b*.43,v-1.8,z) for u,v,z in _cut(w+.78*b,d+.65*b,c+b,-1-b*.25)],
                      ('#586474','#687582','#74818E','#93A0AA','#A1ABB9','#BBC4CC','#D7DCE0','#E0E5EB','#E5E9EE')[j-1],.13)

    def plate(self,w,d,c,z,h,top,front,corner,right,edge='#FDFEFF'):
        b=_cut(w,d,c,z)
        t=_cut(w,d,c,z+h)
        for i,paint in ((7,corner),(0,front),(1,corner),(2,right)):
            j=(i+1)%8
            self.face([b[i],b[j],t[j],t[i]],paint)
        self.face(t,top)
        self.stroke([t[7]]+t[:4],edge,.87,.84)

def _board(a):
    g=a.g
    a.shade(85,58,4,.92)
    a.plate(85,58,4,0,4,g('367E71 105F56 0A4C45 0A413F','d'),
            g('174F47 072B2B 10382E'),'#284E46','#081F20','#73B598')
    a.stroke(_cut(85,58,4,1.35)[:3],'#CDA46E',.62,.8)
    a.stroke(_cut(82.7,55.7,3.8,4)[1:]+[(-78.9,-55.7,4)],'#ABD4BA',.55,.82)
    gold=g('C68D3D FDEBB1 D69F43 FFE497 E5B463')
    tin=g('869395 FFFEED BECFCF FFFFF8 8D9B9F','d')
    # Dense, matched tracks in the solder mask.
    tracks=[];pads=[]
    for i in range(12):
        u=-24+3.3*i
        for t in [-1,1]:
            dx=(i-5)*1.6
            tracks.append([(u,t*20+1,4),(u,t*(27+abs(dx)*.49)+1,4),
                           (u+dx,t*(27+abs(dx)*1.49)+1,4),(u+dx,t*45,4)])
            pads.append((u+dx,t*45,4))
        v=-17+i*3.22
        for t in [-1,1]:
            dy=(i-5)*1.7
            tracks.append([(-7+t*17,v,4),(-7+t*(29+abs(dy)*.4),v,4),(-7+t*(29+abs(dy)*1.4),v+dy,4),
                           (-7+t*61,v+dy,4)])
            pads.append((-7+t*61,v+dy,4))
    a.lines(tracks,'#72B69A',.75,.77)
    def ring(u,v,z,r):
        return [(u+r*cos(j*pi/4),v+r*sin(j*pi/4),z) for j in range(8)]
    a.multi([ring(*p,1.15) for p in pads],gold)
    a.multi([ring(*p,.55) for p in pads],'#163734')
    for u in [-76,76]:
        for v in [-49,49]:
            a.disc(u,v,4,5,g('AC7B34 F9E6AC CAA55C','d'))
            a.disc(u,v,4,3.2,'#13291F')
            a.disc(u,v,3.2,2.45,'#BBC5BE')
    fingers=[-60+3.38*j for j in range(36) if j not in [9,10,26]]
    a.multi([_rect(i,-57,2.5,11,4) for i in fingers],gold)
    a.lines([[(i,-56,4),(i,-46,4)] for i in fingers],'#FFF1B3',.55)
    a.multi([_rect(i,48,2.15,6,4) for i in range(-64,66,4)],tin)
    # Surface-mount passives are batched by material, including tinned end caps.
    parts=[(u,v) for u in [-66,-51,30,64] for v in range(-23,27,7)]
    parts.extend((u,v) for v in [-39,34,41] for u in [-47,-36,23,34,45,56])
    a.multi([_rect(u,v,8,3.9,4) for u,v in parts],'#071F1B',.75)
    a.multi([_rect(u,v,7,3.4,6) for u,v in parts],tin)
    for idx,col in enumerate(['#CBB68A','#263134']):
        a.multi([_rect(u+1.5,v,4,3.55,6) for u,v in parts[idx::2]],col)
    # Gull-wing leads, shoulders, and light-catching bevel on each encapsulation.
    def ic(u,v,w,d,n,h):
        a.face(_rect(u-w-2,v-d-3,w*2+6,d*2+5,4),'#021918',.62)
        ends=[];bends=[]
        for dim in (0,1):
            for sign in (-1,1):
                for j in range(n):
                    def terminal(i,b,z):
                        p=(j+.5+i-n/2)*(d if dim else w)*1.8/n
                        return (u+sign*(w+b),v+p,z) if dim else (u+p,v+sign*(d+b),z)
                    ends.append([terminal(i,b,z) for i,b,z in [(-.28,0,4),(.28,0,4),(.28,4,4),(-.28,4,4)]])
                    bends.append([terminal(i,b,z) for i,b,z in [(-.26,0,6.9),(.26,0,6.9),(.26,2,4),(-.26,2,4)]])
        a.multi(ends,tin);a.multi(bends,'#B4BDC0')
        a.block(u-w,v-d,w*2,d*2,4.6,h,g('525A61 31373F 1E2329','d'),'#11181D','#050C10')
        a.stroke([(u-w,v+d,4.6+h),(u-w,v-d,4.6+h),(u+w,v-d,4.6+h)],'#8A9094',.75)
        a.disc(u-w+3.6,v-d+4,4.6+h,1.5,'#9DABAC')
    ic(-7,1,21.5,21.5,15,7)
    ic(48,14,8.4,11,6,5)
    ic(48,-17,8.4,11,6,5)
    # Shielded I/O socket and two silver-can capacitors.
    a.block(-71,26,22,20,4,12,tin,'#747F84','#515E67')
    a.face([(-69,26,6),(-51,26,6),(-51,26,14),(-69,26,14)],'#172128')
    a.stroke([(-68,26,11),(-52,26,11)],'#CBD9DC',1.8)
    a.multi([_rect(u,35,3.5,5.5,16) for u in [-66,-58]],'#566365')
    for u in [-66,-50]:
        for z in [4,14]:
            a.disc(u,-33,z,6.1,'#424E53')
        l=[a.p(u,-33,z) for z in (4,14)]
        a.s.box(l[0][0]-6.1*a.k,l[1][1],12.2*a.k,l[0][1]-l[1][1],g('465159 FCFDF5 B1BFC4 48535A'))
        a.disc(u,-33,14,6.1,tin)
        a.lines([[(u-4,-33,14),(u+4,-33,14)],[(u,-37,14),(u,-29,14)]],'#6D7D82',.72)

def _carton(a):
    a.shade(62,49,2)
    def front(p):return [(x,-49,z) for x,z in p]
    def right(p):return [(62,y,z) for y,z in p]
    def top(p):return [(x,y,80) for x,y in p]
    def rect(x,y,w,h):return [(x,y),(x+w,y),(x+w,y+h),(x,y+h)]
    ink='#463A2D'
    # Kraft liner, crushed folds and the two lid panels.
    a.face(front(rect(-62,0,124,80)),a.g('D3A675 E2BD8D DCB17C CC9C65','d'))
    a.face(right(rect(-49,0,98,80)),a.g('B48250 B78B58 A97646 98683E'))
    a.face(top(rect(-62,-49,124,98)),a.g('F4DAB2 ECD0A4 DFB984','d'))
    a.face(top(rect(-62,-49,124,48.5)),'#FFFFED',.14)
    a.face(front(rect(-62,0,124,1.8)),a.g('A57342 B78956 A37442'),.58)
    a.face(right(rect(-49,0,98,1.8)),'#775332',.42)
    a.face(front(rect(-62,77.8,124,2.2)),a.g('F1D5A8 E7C393','v'))
    a.face(right(rect(-49,78.1,98,1.9)),'#D5A877')
    a.stroke(front([(-61.5,1),(-61.5,78.7),(61.5,78.7)]),'#FFF4D8',.8,.65)
    a.stroke(right([(-48.5,1),(-48.5,79.1),(48.6,79.1)]),'#795435',.85,.8)
    a.stroke(front([(60.8,1),(60.8,78.6)]),'#F4CD95',1.2,.83)
    a.stroke(right([(48.3,1.3),(48.3,79)]),'#785031',.9,.76)
    a.lines([top([(x,-48),(x,-1.2)]) for x in (-60.8,60.8)]+
            [top([(x,1.2),(x,48)]) for x in (-60.8,60.8)],'#A17849',.85,.8)
    a.lines([top([(-61,48),(61,48)]),top([(-61,-48),(61,-48)])],'#FFF8DB',.8,.8)
    # Transparent tan packing tape with a visible seam and torn cutoff.
    a.face(top(rect(-62,-10.5,124,21)),a.g('DAB17C C89A5E D6AE72 E2BC83 CBA068'))
    a.face(top(rect(-62,1,124,6.3)),'#FFEDBE',.32)
    a.stroke(top([(-62,0),(62,0)]),'#855E36',1.2,.93)
    a.lines([top([(-62,y),(62,y)]) for y in (-10.1,9.6,.95)],'#FFF5D3',.72,.84)
    a.stroke(top([(-62,-9.4),(62,-9.4)]),'#A87A43',.45,.8)
    a.face(right([(-10.5,80),(10.5,80),(10.5,54),(8,53.6),(6.5,54.3),
                  (3.3,53.2),(1,54.1),(-2,53.5),(-6,54.1),(-10.5,53.7)]),
           a.g('AD7E49 9C6C39 A7753F'))
    a.face(right(rect(1,54.6,6.3,25.4)),'#DFB67D',.23)
    a.stroke(right([(0,80),(0,73.4)]),'#6F4C29',.85)
    a.stroke(right([(-10.2,54.4),(-10.2,79.7),(10.3,79.7)]),'#EDD09B',.65,.76)
    def slot(r,z):
        return right([(12+r*cos(t*pi/12),z+r*sin(t*pi/12)) for t in range(-6,7)] +
                     [(-12+r*cos(t*pi/12),z+r*sin(t*pi/12)) for t in range(6,19)])
    a.face(slot(5,36.5),'#DAB073')
    a.face(slot(4.8,37.4),a.g('4D3220 63452C 805731','v'))
    a.face(slot(3.2,36.9),'#483322',.66)
    marks=[]
    for x in (-51,-44):
        marks.append([(x-1.2,16),(x+1.2,16),(x+1.2,25),(x+3.45,25),
                      (x,30),(x-3.45,25),(x-1.2,25)])
    marks.append(rect(-55,13,15,1.65))
    marks.append([(-28+8*cos(t*pi/24),22+6.6*sin(t*pi/24)) for t in range(25)] +
                 [(-34,23),(-32,22),(-30,23),(-28,22),(-26,23),(-24,22),(-22,23)])
    marks.append([(-16,29),(-6,29),(-6.4,23),(-7.5,21),(-10.2,19.8),
                  (-10.2,15),(-7,14.5),(-7,13.4),(-15,13.4),(-15,14.5),
                  (-11.8,15),(-11.8,19.8),(-14.5,21),(-15.6,23)])
    a.multi([front(p) for p in marks],ink,.9)
    a.stroke(front([(-28,29.7),(-28,15.7),(-28.6,14.3),(-30,13.7),
                    (-31.4,14.2),(-32,15.6)]),ink,1.65)
    a.lines([front([(x,32),(x-1.4,29.8)]) for x in (-32,-27,-22)],ink,1.1)
    a.stroke(front([(-11,29.5),(-12.1,25.6),(-9.8,25.9),(-11.2,22)]),'#E2BD8D',1)
    # Adhesive stock, thermal print, tracking code and sorting square.
    a.face(front(rect(4.6,26.3,46.5,36.7)),'#926B43',.5)
    a.face(front(rect(4,27,46.5,36.7)),a.g('FFFEF9 F0EDE5','d'))
    a.face(front(rect(7,56.8,11.4,4.2)),'#393836')
    a.multi([front(rect(21,z,w,h)) for z,w,h in
             [(59.8,18,1.3),(57,24,.9),(54.5,14,.8)]]+
            [front(rect(7,z,w,h)) for z,w,h in
             [(51.2,21,1.35),(48.3,16,.85),(46.3,18,.75),(44.3,13,.8)]],
            '#635F59')
    a.multi([front(rect(38.4+i*1.5,43.9+j*1.5,1.45,1.45))
             for i in range(6) for j in range(6)
             if i==0 or j==0 or (i*17+j*5+i*j)%7<3],'#343430')
    bars=[]
    x=7
    for i,w in enumerate((1.4,.6,1.9,1,.55,.85,1.5,.6,1.1,2,.6,.85,1.6,
                          .6,.8,1.4,.65,1.4,.6,1.5,.8)):
        bars.append(front(rect(x,32.8,w,8.5)))
        x+=w+(.67,.92,.75,1.05)[i%4]
    a.multi(bars,'#2F2E2A')
    a.multi([front(rect(8+i*2.2,30.3,1.25,.86)) for i in range(17)],'#756E65')

def _frame(a):
    g=a.g
    front=g('808A94 E4E8EC B2BBC3 959FA9 D8DFE5 A8B0B7 808A96')
    right=g('5C6771 ACB7BF 828F9B 4E5966','d')
    chrome=g('959EA7 F8FCFF D9DFE5 A9B3BC E0E4E9 FDFEFE C0C8D0','d')
    bevel=g('909AA2 F5F7FA C9D1D7 7B838B')
    a.shade(87,43,10)
    a.plate(87,43,10,0,15,chrome,front,bevel,right)
    a.stroke(_cut(87,43,10,1.4)[:4],'#4D5965',1.05)
    a.stroke(_cut(87,43,10,2.4)[:3],'#FAFDFF',.65)
    for u in [-69,69]:
        for v in [22,-22]:
            a.disc(u,v,15,9.8,'#FBFEFF')
            a.disc(u,v,15.6,9.5,g('3D4751 A7B1BA F5F6FA 7C8690'))
            a.disc(u,v,14.1,7.6,'#242B33')
            a.disc(u,v,12.3,5.8,'#606970')
    a.face([(-57,-13,15),(57,-13,15),(63,-6,15),(63,15,15),(-56,15,15)],'#38424D',.35)
    # Upright machined ear with a through bore and a polished rim.
    edge=[(-57,15),(57,15),(57,19),(50,26),(50,73),(35,88),(-35,88),(-50,73),(-50,26),(-57,19)]
    def profile(v):return [(x,v,z) for x,z in edge]
    p,q=profile(-9),profile(19)
    for j,paint in [(5,chrome),(4,bevel),(3,right),(2,chrome),(1,right)]:
        a.face([p[j],p[j+1],q[j+1],q[j]],paint)
        a.stroke([p[j+1],q[j+1]],'#F8FAFD',1.12)
    a.face(p,g('838D98 CCD2D9 F7FAFC CBD2D8 ACB5BF E2E7EB 909BA5','d'))
    a.stroke(p[1:],'#F9FCFF',1.65)
    a.stroke([p[0],p[1]],'#69717A',1.1)
    a.stroke([(48.4,-9,26),(48.4,-9,72),(34,-9,86),(-34,-9,86)],'#616E79',.65)
    for u in [-23,23]:
        a.disc(u,5,88,5.5,bevel)
        a.disc(u,5,88,4.6,'#333D47')
    def ring(u,z,r,v=-9,lo=0,hi=2*pi):
        return [(u+r*cos(lo+(hi-lo)*i/64),v,z+r*sin(lo+(hi-lo)*i/64)) for i in range(65)]
    for u in [-37,37]:
        for z in [30,67]:
            a.face(ring(u,z,6.5),bevel)
            a.face(ring(u,z,5),g('212A36 78828D BEC6CF','d'))
            a.face(ring(u+1,z+.8,3.6),'#222933')
    for r,paint in [(32.5,'#F7FBFF'),(31.4,front),(29.5,chrome),(25.8,'#F9F9FB'),
                    (24.9,bevel),(23,g('252F39 414C57 96A2AC E5EBEE AEBAC4','v'))]:
        a.face(ring(0,51,r),paint)
    # Intersection of the front and rear apertures in the plane of the front face.
    dx=28*a.t/a.c
    dz=28*a.e/(a.c*a.h)
    ang=atan2(dz,dx)
    span=acos(sqrt(dx*dx+dz*dz)/46)
    gap=ring(0,51,23,-9,ang-span,ang+span)+ring(dx,51+dz,23,-9,ang+pi-span,ang+pi+span)
    a.face(gap,'#F7F8FA')
    a.stroke(gap[65:],'#59636D',.86)

def _model(a):
    g=a.g
    a.shade(91,89,9,.9)
    silver=g('74828F C1CBD5 F0F4F7 B6C1CA 8894A0 CCD4DC A5B2BC')
    diamond=g('ADB9C3 FFFFFF 8C96A3')
    base=g('71808D E0E8EE B2C1CD 657180','d')
    dark=g('15222E 424F5D 172533 0A141D')
    for i in range(3):
        z=12*i
        r=92-2*i
        a.plate(r-3,r-4,7,z,5.5,dark,dark,'#435564','#15202D','#778594')
        a.plate(r,r-1,8,z+5.5,6,base,silver,diamond,g('5B6874 97A6B4 455360'))
        a.stroke(_cut(r,r-1,8,z+6)[:4],'#E0E8EF',.84)
        if i:
            a.lines([[(u,5-r,z+.5),(u,5-r,z+4)] for u in range(-72,73,4)]+
                    [[(r-3,v,z+.5),(r-3,v,z+4)] for v in range(-72,73,4)],'#C9D2DB',1.25,.92)
    a.plate(82,81,6,35.7,2,g('F8FAFD C9D3DD FBFCFE D1DAE1','d'),silver,diamond,'#465768')
    # Routed conductors and recessed contact pads on the upper substrate.
    tracks=[];pads=[]
    for j in range(4):
        def rot(u,v):return ((u,v),(-v,u),(-u,-v),(v,-u))[j]+(37.8,)
        for i in range(-7,8):
            d=abs(i)*1.3
            end=73-(i%3)*4
            tracks.append([rot(i*4.8,33),rot(i*4.8,42+d),rot(i*7.3,42+d+abs(i)*2.5),rot(i*7.3,end)])
            pads.append([rot(i*7.3+1.9*cos(t*pi/6),end+1.9*sin(t*pi/6)) for t in range(12)])
    a.lines(tracks,'#8393A1',1.05)
    a.multi(pads,'#6D7F8E')
    for u in [-69,69]:
        for v in [-68,68]:
            a.disc(u,v,37.7,4.2,silver)
            a.disc(u,v,37.7,2.45,'#4F6171')
    a.plate(43,43,4,37.8,4,dark,'#354453','#8999A5','#142231')
    a.plate(39,39,3,41.8,3,g('C4D0DB FFFFFF A8B3BC F8FAFD','d'),silver,diamond,'#6A7C88')
    a.plate(31,31,2,44.8,1.2,g('485868 152431 344452','d'),dark,'#ACB8C0',dark)
    a.plate(24,24,1.3,46,1.7,g('EE4149 C80012 8E0714','d'),'#910613','#D54952','#6C0010','#FF908D')
    a.lines([[(u,-24,47.8),(u,24,47.8)] for u in [-10,9]]+
            [[(-24,v,47.8),(24,v,47.8)] for v in [-8,8]],'#FFADB4',.78,.5)

def subject(s,kind,x,y,k=1):
    """Draw into the active Sheet group. Origin is the visual centre of the subject."""
    if not isfinite(k) or k<=0:raise ValueError('Check object scale')
    if kind not in ('samples','lineSample','board','carton','frame','model'):raise ValueError('Unknown inspection object')
    if kind in ('samples','lineSample'):
        for i in [-1,0,1]:
            a=_Studio(s,x+i*k*15,y-i*k*10,k,90,0,3*i-1.5)
            a.shade(78,49,2,.65)
            a.face(_rect(-78,-49,156,98,0),'#FFFFFF')
            a.stroke(_rect(-78,-49,156,98,0)+[(-78,-49,0)],'#98A3AD',1)
            a.face(_rect(-72,-43,144,86,0),a.g('E2E6EB F6F8FA','v'))
        subject(s,'board' if kind=='samples' else 'frame',x+k*15,y-k*10,k*.56)
        return
    fn,pitch,offset,yaw={'board':(_board,35,2,34),'carton':(_carton,24,33,34),
                         'frame':(_frame,25,23,34),'model':(_model,24,16,39)}[kind]
    fn(_Studio(s,x,y,k,pitch,offset,yaw))
