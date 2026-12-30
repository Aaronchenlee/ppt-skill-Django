"""Parametric marks. Each function draws geometry as well as its labels.
Coordinate arguments are in the same frame as ink.Sheet. Never infer missing values."""
from ink import *
def paired(*args,**kwargs):
    raise ValueError("禁用成对柱形图。将两期数据和变动对齐至同一对象。")

def parallel(s,left,right,ys,labels,colors=None,split=.48):
    """Two objects linked through alternative, equally weighted choices."""
    if len(ys)!=len(labels) or len(set(ys))!=len(ys) or len(ys)<2:raise ValueError('parallel choices')
    a,b=left;c,d=right
    for i,(v,(t,n)) in enumerate(zip(ys,labels)):
        start=a+(c-a)*.245;end=c-(c-a)*.245
        color=colors[i] if colors else B
        s.curve(a,b,start,v,color,3);s.curve(end,v,c,d,color,3)
        s.dot(start,v,6,color);s.dot(end,v,6,color)
        s.text(start+28,v+10,t,31,color,True)
        s.text(start+(end-start)*split,v+9,n,25,INK)
def converge(s,origins,target,color=None,arrow=True):
    """Equal-status sources share one downstream stem. For conditions use s.flow()."""
    from connectors import fanout
    x,y=target
    if len(set(origins))!=len(origins) or len(origins)<2 or max(o[0] for o in origins)>x-55:
        raise ValueError('Leave room before the common receiver')
    fanout(s,target,origins,(max(o[0] for o in origins)+x)/2,color or s.p['structure'],True,arrow)
def fraction(s,x,y,w,num,den,note1,note2,z=38):
    m=x+w/2
    s.text(m,y+25,'÷',32,N,True,'middle')
    s.text(m,y-81,num,z,N,True,'middle');s.text(m,y-27,note1,25,G,False,'middle')
    s.text(m,y+70,den,z,N,True,'middle');s.text(m,y+119,note2,25,G,False,'middle')
def target(s,x,y,r,c=N):
    for k,col,width in [(1.3,I,2),(1,L,3),(.7,c,4),(.4,c,5)]:s.dot(x,y,k*r,'none',col,width)
    s.dot(x,y,.15*r,c)
    s.arrow(x+r*1.14,y-r*1.14,x+5,y-5,c,5,15)
def frames(s,x,y,r=37,c=B):
    for j in (2,1,0):
        k=j*10;s.poly([(x-r,y+k),(x,y+k-r*.42),(x+r,y+k),(x,y+k+r*.42)],W,c,2.3)
def branch(s,base,entries,start=0,dy=60,color=B):
    x,y=base;end=start+(len(entries)-1)*dy
    s.line(x,start,x,end,color,2.6)
    for i,text in enumerate(entries):
        v=start+i*dy;s.line(x,v,x+27,v,color,2.6);s.dot(x+27,v,4.5,color);s.text(x+44,v+9,text,26,INK,True)

def supports(s,x,y,r,labels,center):
    """Non-additive requirements, never slices of a pie."""
    if len(labels)!=4:raise ValueError('four corners')
    for a,label in zip([225,315,135,45],labels):
        px,py=polar(x,y,1.37*r,a)
        s.line(x,y,px,py,M,3);s.dot(px,py,6,T)
        s.text(px,py+(-18 if py<y else 38),label,26,B,True,'middle')
    s.dot(x,y,.79*r,N)
    s.text(x,y+10,center,29,W,True,'middle')
