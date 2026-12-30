"""Vector drawing vocabulary for evidence-led executive figures. Coordinates in px."""
import json, math, re
import layout
from pathlib import Path
from xml.etree import ElementTree as X
cfg=layout.style
INK,B,N,M,T,A,S,I,P,L,G,R=[cfg[k] for k in 'ink blue navy middle teal mint sky ice pale hair note red'.split()]
W='#FFFFFF'
def num(n): return str(round(n,2)) if type(n)==float else str(n)
def pts(a): return ' '.join(f'{num(x)},{num(y)}' for x,y in a)
def att(**kw): return {k.replace('_','-'):num(v) for k,v in kw.items() if v is not None}
def polar(x,y,r,a): return (x+r*math.cos(math.radians(a)),y+r*math.sin(math.radians(a)))
def arc(x,y,r,start,end):
    x0,y0=polar(x,y,r,start); x1,y1=polar(x,y,r,end)
    return f'M{x0:.2f} {y0:.2f} A {r} {r} 0 {int(abs(end-start)>180)} {int(end>start)} {x1:.2f} {y1:.2f}'
class Sheet:
    def __init__(self,profile='ict'):
        self.profile=profile
        self.p=cfg['profiles'][profile].copy()
        self.left,self.right,self.top,self.bottom=(self.p[k] for k in ('left','right','compact','bottom'))
        self.root=X.Element('svg',{'xmlns':'http://www.w3.org/2000/svg','width':'1920','height':'1080','viewBox':'0 0 1920 1080'})
        self.defs=X.SubElement(self.root,'defs')
        self.ids=set()
        self.group('_paper')
        paper=self.p['paper']
        if profile=='stage': paper=self.gradient('stageTone','#132C49',paper,True)
        self.box(0,0,1920,1080,paper)
    def group(self,id):
        if id in self.ids or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_-]*',id):raise ValueError(id)
        self.ids.add(id); self.g=X.SubElement(self.root,'g',id=id);return self
    def flow(self):
        """Route one group of business handoffs after placing its visible nodes."""
        from flow import Flow
        return Flow(self)
    def add(self,tag,**kw):return X.SubElement(self.g,tag,att(**kw))
    def gradient(self,id,a,b,vertical=False):
        node=X.SubElement(self.defs,'linearGradient',att(id=id,x1='0%',x2='0%' if vertical else '100%',y1='0%',y2='100%' if vertical else '0%'))
        for at,col in [('0%',a),('100%',b)]:X.SubElement(node,'stop',att(offset=at,stop_color=col))
        return f'url(#{id})'
    def text(self,x,y,s,z=26,c=None,b=False,a='start',ls=None,**kw):
        if not str(s).strip() or '\n' in str(s):raise ValueError('Use one line per text object')
        n=self.add('text',x=x,y=y,font_size=z,fill=c or self.p["text"],font_weight=700 if b else 400,
                   text_anchor=a,font_family=cfg['latin']+', '+cfg['cjk'],letter_spacing=ls,**kw)
        n.text=str(s);return n
    def lines(self,x,y,rows,z=26,c=None,b=False,a='start',dy=None):
        for k,t in enumerate(rows):self.text(x,y+k*(dy or round(1.48*z)),t,z,c,b,a)
    def line(self,x,y,u,v,c=L,w=2,dash=None,**kw):
        return self.add('line',x1=x,y1=y,x2=u,y2=v,stroke=c,stroke_width=w,stroke_dasharray=dash,**kw)
    def box(self,x,y,w,h,f=P,c=None,sw=None,rx=None,**kw):
        return self.add('rect',x=x,y=y,width=w,height=h,fill=f,stroke=c,stroke_width=sw,rx=rx,**kw)
    def dot(self,x,y,r,f=B,c=None,w=None,**kw):return self.add('circle',cx=x,cy=y,r=r,fill=f,stroke=c,stroke_width=w,**kw)
    def oval(self,x,y,rx,ry,f='none',c=B,w=2,**kw):return self.add('ellipse',cx=x,cy=y,rx=rx,ry=ry,fill=f,stroke=c,stroke_width=w,**kw)
    def path(self,d,c=B,w=2,f='none',dash=None,**kw):
        return self.add('path',d=d,stroke=c,stroke_width=w,fill=f,stroke_dasharray=dash,**kw)
    def poly(self,points,f=B,c=None,w=None,**kw):
        return self.add('polygon',points=pts(points),fill=f,stroke=c,stroke_width=w,**kw)
    def tip(self,x,y,angle=0,c=B,r=13):
        self.poly([(x,y),polar(x,y,r*1.24,angle-155),polar(x,y,r*1.24,angle+155)],c)
    def _arrow_color(self,dx,dy,c):
        if c is not None:return c
        name='arrowTone'+str(len(self.defs))
        while any(node.get('id')==name for node in self.defs):name+='a'
        angle=round(math.atan2(dy,dx)*4/math.pi)*math.pi/4
        a,b=round(math.cos(angle)),round(math.sin(angle))
        g=X.SubElement(self.defs,'linearGradient',id=name,x1=str(int(a<0)),y1=str(int(b<0)),
                       x2=str(int(a>0)),y2=str(int(b>0)))
        color='#BED1E2' if self.profile=='stage' else '#B4B4B4'
        for at,alpha in [('0','0.12'),('1','1')]:
            X.SubElement(g,'stop',{'offset':at,'stop-color':color,'stop-opacity':alpha})
        return f'url(#{name})'
    def arrow(self,x,y,u,v,c=None,w=3,r=13,dash=None):
        """Single filled symbol for illustrations. For handoffs use flow()."""
        if dash:raise ValueError('形状箭头不使用虚线，设备接线请按实际端口绘制')
        length=math.hypot(u-x,v-y)
        if length<4 or min(w,r)<=0:raise ValueError('箭头尺寸不足')
        dx,dy=(u-x)/length,(v-y)/length
        h=min(length*.45,max(2*w,r*1.28))
        neck=length-1.16*h
        def point(a,b):return x+a*dx-b*dy,y+a*dy+b*dx
        pts=[point(0,-h/2),point(neck,-h/2),point(neck,-h),(u,v),
             point(neck,h),point(neck,h/2),point(0,h/2)]
        return self.poly(pts,self._arrow_color(dx,dy,c))
    def curve(self,x,y,u,v,c=None,w=3,head=False,bend=.5,dash=None):
        """Plain contour or one filled turn. Business paths use flow()."""
        if not head:
            d=(u-x)*bend
            return self.path(f'M{x} {y} C{x+d} {y} {u-d} {v} {u} {v}',c or B,w,dash=dash)
        if dash:raise ValueError('请保留完整的弧形箭头')
        if abs(u-x)<9:return self.arrow(x,y,u,v,c,w)
        sgn=1 if u>x else -1
        h=min(abs(u-x)*.35,max(16,w*4))
        end=u-sgn*h*1.16
        d=(end-x)*bend
        path=(f'M{x} {y-1} C{x+d} {y-1} {end-d} {v-h/2} {end} {v-h/2} '
              f'L{end} {v-h} L{u} {v} L{end} {v+h} L{end} {v+h/2} '
              f'C{end-d} {v+h/2} {x+d} {y+1} {x} {y+1} Z')
        return self.path(path,None,None,self._arrow_color(u-x,v-y,c))
    def braid(self,x,y,u,v,h,k=None,f=I):
        """Join two boundaries. Vary thickness only for quantitative flows."""
        a=(x+u)/2;j=(k if k!=None else h)/2;i=h/2
        self.path(f'M{x} {y-i} C{a} {y-i} {a} {v-j} {u} {v-j} L{u} {v+j} C{a} {v+j} {a} {y+i} {x} {y+i} Z',None,None,f)
    def slab(self,x,y,b,h,d,top=I,front=B,side=N):
        """Isometric plane at (x,y), half-width b, half-depth h, face depth d."""
        if d>0:
            self.poly([(x-b,y),(x,y+h),(x,y+h+d),(x-b,y+d)],front)
            self.poly([(x+b,y),(x,y+h),(x,y+h+d),(x+b,y+d)],side)
        self.poly([(x,y-h),(x+b,y),(x,y+h),(x-b,y)],top)
    def bracket(self,x,y0,y1,w=16,c=B,sw=3):
        m=(y0+y1)/2
        self.path(f'M{x} {y0} Q{x+w} {y0} {x+w} {y0+16} L{x+w} {m-16} Q{x+w} {m} {x+2*w} {m} Q{x+w} {m} {x+w} {m+16} L{x+w} {y1-16} Q{x+w} {y1} {x} {y1}',c,sw)
    def ring(self,x,y,r,s,e,c,w):
        self.path(arc(x,y,r,s,e),c,w)
    def ruler(self,x,y,length,limit,ticks,vertical=False):
        """Always returns zero-anchored coordinates shared by all marks."""
        def pos(v):
            if not 0<=v<=limit:raise ValueError(v)
            return (y-length*v/limit if vertical else x+length*v/limit)
        for v in ticks:
            q=pos(v)
            if vertical:self.line(x-7,q,x+3,q,G,1.5);self.text(x-16,q+7,str(v),20,G,False,'end')
            else:self.line(q,y-4,q,y+6,G,1.5);self.text(q,y+31,str(v),20,G,False,'middle')
        return pos
    def header(self,page,topic,title,subtitle=None):
        return layout.heading(self,page,topic,title,subtitle)
    def foot(self,s):
        return layout.footer(self,s)
    def cols(self,weights,gap=36):
        return layout.spans(self.left,self.right,weights,gap)
    def label(self,x,y,w,value,z=28,floor=24,c=None,b=False,a='start',**kw):
        return self.text(x,y,value,layout.fit(value,w,z,floor,b),c,b,a,**kw)
    def paragraph(self,x,y,w,value,z=26,c=None,b=False,dy=None,limit=3):
        rows=layout.wrap(value,w,z,b,limit)
        self.lines(x,y,rows,z,c,b,dy=dy)
        return y+len(rows)*(dy or round(1.48*z))
    def save(self,f):
        X.ElementTree(self.root).write(str(f),encoding='utf-8')
