"""Business diagrams. Read quantities from the source, layout on the calling Sheet."""
from decimal import Decimal
from xml.etree import ElementTree as ET
from layout import spans,fit,width

def finishes(s):
    """Neutral surfaces for a shared field, a projecting lintel, or an input."""
    if hasattr(s,'surfaces'):return s.surfaces
    out={}
    for k,vertical,stops in (
       ('roof',True,['#FFFFFF','#F6F6F6','#DEDEDE']),
       ('field',True,['#EEEEEE','#F8F8F8','#FFFFFF']),
       ('silver',False,['#E9E9E9','#FBFBFB','#FFFFFF','#FBFBFB','#E9E9E9']),
       ('paper',True,['#EDEDED','#FAFAFA','#FFFFFF','#FAFAFA','#EDEDED']),
       ('face',True,['#FFFFFF','#F4F4F4','#E6E6E6']),
       ('down',True,['#DDDDDD','#B1B1B1']),
       ('across',False,['#FFFFFF','#B7B7B7']),
       ('hot',False,['#F9EEEE','#DE6767','#C00000'])):
        name='tint'+k
        g=ET.SubElement(s.defs,'linearGradient',dict(id=name,x1='0%',y1='0%',x2='0%' if vertical else '100%',y2='100%' if vertical else '0%'))
        for i,col in enumerate(stops):
            ET.SubElement(g,'stop',{'offset':str(round(i/(len(stops)-1),4)),'stop-color':col})
        out[k]='url(#'+name+')'
    s.surfaces=out
    return out

def heading(s,x,y,w,value,kind='plain',size=32,*,id=None):
    """Plain copy, a centered label or a trapezoidal lintel over its contents."""
    if kind not in ('plain','center','roof'):
        raise ValueError('禁止侧色条和分割线，请选plain、center或roof')
    if kind=='roof':
        if s.profile=='stage':raise ValueError('Use plain headings on a dark background')
        s.poly([(x,y+68),(x+48,y+4),(x+w-48,y+4),(x+w,y+68)],finishes(s)['roof'])
    mid=kind!='plain';z=68 if kind=='roof' else 60
    s.label(x+w/2 if mid else x,y+z-20,w-(88 if kind=='roof' else 10),value,size,26,s.p['text'],True,'middle' if mid else 'start',id=id)
    return y+z

def sequence(s,x,y,w,labels,h=70,focus=None):
    """Equal-width process stages. Only use with a documented succession."""
    if not 2<=len(labels)<=6 or h<54:raise ValueError('Two to six stages, with readable height')
    dx=w/len(labels);out=[]
    if dx<140:raise ValueError('Recompose the sequence')
    for j,t in enumerate(labels):
        a=x+j*dx;b=a+dx-9;r=24 if j<len(labels)-1 else 0
        s.poly([(a,y),(b-r,y),(b,y+h/2),(b-r,y+h),(a,y+h),(a+(24 if j else 0),y+h/2)],
               finishes(s)['face'] if s.profile!='stage' else s.p['tone'])
        u=a+dx/2
        s.label(u,y+h/2+10,dx-64,t,30,24,s.p['highlight'] if j==focus else s.p['text'],True,'middle')
        out.append(u)
    return out

def table(s,x,y,w,weights,heads,rows,heights=77,focus=(),align=None,body=26,*,cell_ids=None):
    """Last resort for dense, indispensable lookup details or a requested table. Use focus={(row,column),...}. No merges."""
    p=s.p;cols=spans(x,x+w,weights,0)
    cell_ids=cell_ids or {}
    if any(not (-1<=i<len(rows) and 0<=j<len(cols)) for i,j in cell_ids):
        raise ValueError('Missing table cell')
    if not rows or not heads or any(len(row)!=len(cols) for row in [heads,*rows]):
        raise ValueError('Table dimensions')
    heights=[heights]*len(rows) if isinstance(heights,(int,float)) else heights
    if len(heights)!=len(rows) or min(heights)<body+20:raise ValueError('Row height')
    align=align or ['start']*len(cols)
    if len(align)!=len(cols):raise ValueError('Alignment')
    for i,(row,h) in enumerate(zip([heads,*rows],[62,*heights])):
        if i%2==0:s.box(x,y,w,h,p['tone'])
        for j,((xx,ww),v,a) in enumerate(zip(cols,row,align)):
            xx+=dict(start=18,middle=ww/2,end=ww-18)[a]
            f=(i-1,j) in focus
            s.label(xx,y+h*.5+body*.34,ww-36,str(v),body,22,p['accent'] if f else p['text'],not i or not j or f,a,id=cell_ids.get((i-1,j)))
        y+=h
    return y

def series(*args,**kwargs):
    raise ValueError("禁用柱形、条形与瀑布图。用changes核算，按行对齐对象、原值与变化。")

def changes(rows,totals):
    """Each line is name, previous, current. Decimal arithmetic. No invented residual."""
    rows=[(k,Decimal(str(a)),Decimal(str(b))) for k,a,b in rows]
    if not rows or len({r[0] for r in rows})!=len(rows):raise ValueError('Missing or duplicated category')
    a,b=map(lambda n:Decimal(str(n)),totals)
    if not all(n.is_finite() for n in [a,b]+[v for _,i,j in rows for v in [i,j]]):raise ValueError('Invalid measure')
    if sum(i for _,i,_ in rows)!=a or sum(j for _,_,j in rows)!=b:raise ValueError('Parts must reconcile to both totals')
    return [(k,i,j,j-i) for k,i,j in rows]+[('合计',a,b,b-a)]

def bridge(*args,**kwargs):
    raise ValueError("禁用柱形、条形与瀑布图。用changes核算，按行对齐对象、原值与变化。")

def fan(s,origin,ends,color=None,reverse=False):
    """Equal-weight orthogonal fan. The head belongs at each receiver."""
    x,y=origin
    if len(ends)<2 or len(set(ends))!=len(ends) or min(a-x for a,b in ends)<50:
        raise ValueError('Distinct targets must be to the right')
    from connectors import fanout
    fanout(s,origin,ends,(x+min(a for a,b in ends))/2,color or s.p['structure'],reverse)

def layer(s,x,y,w,h,label,names,key=195):
    """One shared capability or a row of parallel objects. Reuse x,w,key across rows."""
    p=s.p
    if not names or not (0<key<w) or h<56:raise ValueError('Bad layer dimensions')
    s.box(x,y,key,h,p['tone'])
    s.label(x+key/2,y+h/2+9,key-24,label,27,22,p['text'],True,'middle')
    s.box(x+key+9,y,w-key-9,h,p['tone'])
    for i,(a,b) in enumerate(spans(x+key,x+w,[1]*len(names),0)):
        if len(names)>1:s.box(a+16,y+9,b-26,h-18,p['paper'])
        s.label(a+b/2,y+h/2+9,b-30,names[i],26,22,p['text'],False,'middle')
    return y+h

def metric(s,x,y,w,value,unit,label,highlight=True,size=35):
    """Set one label, value and unit together on a common baseline."""
    if not 26<=size<=39:raise ValueError('关键值只略大于正文，建议32–38px')
    p=s.p;c=p['highlight'] if highlight else p['text']
    a=width(label,27);b=width(value,size,True)
    if a+b+width(unit,26)+20>w:raise ValueError('Room needed for the entire metric')
    s.text(x,y,label,27,p['text'])
    s.text(x+a+14,y,value,size,c,True)
    if unit:s.text(x+a+20+b,y,unit,26,p['text'])
