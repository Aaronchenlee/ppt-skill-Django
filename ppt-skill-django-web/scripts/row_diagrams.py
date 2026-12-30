"""Two evidence-first readings of existing columns/rows, with no host dependencies."""
from dataclasses import dataclass
import re

from consulting_icons import icon, KINDS
from fit_content import Group, Line, fit_groups
from frame import require
from layout import width, wrap


def _balanced(cell, room, size, bold):
    # Prefer a phrase break over isolating one or two characters on a new line.
    rows=wrap(cell,room,size,bold,limit=9)
    if len(rows)>1 and len(rows[-1])<4:
        for ratio in (.90,.82,.75,.68,.60,.53):
            try:
                option=wrap(cell,room*ratio,size,bold,limit=len(rows))
            except ValueError:
                continue
            if len(option[-1])>len(rows[-1]): rows=option
            if len(rows[-1])>=4: break
    return rows


@dataclass
class Fact:
    col: int
    x: float
    w: float
    label: str
    lines: list
    size: int
    metric: bool

    @property
    def h(self):
        return 43 + len(self.lines) * self.size * 1.4


def _metric(value,z,room=270):
    return bool(re.match(r'^(?:[约近超<>≤≥±$¥+−-]\s*)?\d',value)) and width(value,z+7,True)<=min(room,270)


def _fact(data, i, j, x, room, z):
    """Only emphasize a complete compact value; keep qualifiers in the same cell."""
    label, value = data[0][j], data[i][j]
    metric = _metric(value,z,room-10)
    size = z + 7 if metric else z
    return Fact(j, x, room, label, _balanced(value,room-6,size,metric),size,metric)


def _bundles(data, x, w, z):
    """Group adjacent short values locally, leaving each long explanation full measure."""
    groups=[]
    start=1
    while start<len(data[0]):
        end=start+1
        if width(data[0][start],z,True)+8>w:
            raise ValueError('核对项名称过长')
        # All subjects must fit before two fields can share a baseline.
        def need(j):
            return max(width(data[0][j],z,True),*(width(row[j],z+7,True) for row in data[1:]))+15
        widest=need(start)
        while end<len(data[0]):
            widest=max(widest,need(end))
            if (end-start+1)*(widest+22)>w+22: break
            end+=1
        cell=(w+22)/(end-start)-22
        groups.append([[_fact(data,i,j,x+(j-start)*(cell+22),cell,z) for j in range(start,end)]
                       for i in range(1,len(data))])
        start=end
    return groups


def _arrange(s,data,vertical,height,z,has_icons,serial):
    """Measure every text run before drawing or binding any flow endpoints."""
    count=len(data)-1
    head=z+6
    space=s.right-s.left
    pitch=space/count
    if width(data[0][0],z)>space-12: raise ValueError('标题宽度')
    keygap=62 if has_icons else 0
    room=space*.32-keygap if vertical else pitch-keygap-(90 if serial else 34)
    names=[_balanced(row[0],room,head,True) for row in data[1:]]
    lines=max(map(len,names))
    if lines>2: raise ValueError('请留足对象名称空间')
    extra_head=(lines-1)*head*1.4
    if vertical:
        title_w=max(width(t,head,True) for name in names for t in name)
        lead=max(250,title_w+keygap+32,width(data[0][0],z)+28)
        avail=space-lead-45
        if avail<150:raise ValueError('没有核对项空间')
        h=(height-58)/count
        if h<max((118 if serial else 68)+extra_head,43+(z+7)*1.4+16):raise ValueError('纵向空间不足')
        # Align comparable measures, letting the longest explanation set its own width.
        fields=[]
        for j,label in enumerate(data[0][1:],1):
            def value(t):
                return Line(t,z+7 if _metric(t,z) else z,True)
            longest=max((value(row[j]) for row in data[1:]),key=lambda l:width(l.text,l.z,l.bold))
            fields.append(Group(str(j),[Line(label,z,True,True),longest],pad=8))
        layout=fit_groups(fields,(s.left+lead+45,0,avail,h-12),gap=44,axis='x')
        items=[]
        for i in range(1,count+1):
            blocks=[_fact(data,i,int(b.key),b.x,b.w,z) for b in layout.boxes]
            depth=max(f.h for f in blocks)
            if depth>h-12:raise ValueError('折行过多')
            y=s.top+58+(i-.5)*h
            items.append((s.left+lead/2,y,[(f,y-depth/2) for f in blocks]))
        return (s.left+lead/2,s.top+29),names,items
    groups=_bundles(data, 0, pitch-min(66,pitch*.13),z)
    sizes=[max(f.h for facts in group for f in facts) for group in groups]
    extra=height-126-sum(sizes)-extra_head
    if extra<20*len(groups):raise ValueError('横向空间不足')
    gap=extra/(len(groups)+1.7)
    y=s.top+86+gap*.45+extra_head/2
    items=[]
    for i in range(count):
        x=s.left+(i+.5)*pitch
        cursor=y+43+gap+extra_head/2
        facts=[]
        for group,h in zip(groups,sizes):
            for f in group[i]:
                f.x+=x-(pitch-min(66,pitch*.13))/2
                facts.append((f,cursor))
            cursor+=h+gap
        items.append((x,y,facts))
    return (960,s.top+26),names,items


def draw_evidence(s,data,kind,focus,icons,alternate,height):
    """Return False only when a full set of dense details cannot fit a diagram."""
    serial=kind=='sequence'
    if icons is not None:
        require(isinstance(icons,list) and len(icons)==len(data)-1 and
                all(isinstance(k,str) and k in KINDS for k in icons),
                'icons 应为与 rows 等长的咨询图标名称列表')
    for z in (29,27,25,24):
        try:
            caption,names,items=_arrange(s,data,alternate,height,z,bool(icons),serial)
            break
        except ValueError:
            continue
    else:
        require(not icons,'请重新安排图标和核对项，为长标签保留空间')
        return False
    p=s.p
    s.group('axis')
    s.text(*caption,data[0][0],z,p['muted'],False,'middle',id='r0c0l0')
    flow=s.flow() if serial else None
    for i,(x,y,_) in enumerate(items,1):
        name=names[i-1]
        tx=x+(31 if icons else 0)
        key=f'r{i}c0l0'
        parts=[]
        if icons:
            before=len(s.g)
            icon(s,icons[i-1],x-max(width(t,z+6,True) for t in name)/2-55,y-24,48,focus=focus==i-1)
            for k,component in enumerate(list(s.g)[before:]):
                parts.append(f'subject{i}icon{k}')
                component.set('id',parts[-1])
        for k,t in enumerate(name):
            parts.append(f'r{i}c0l{k}')
            baseline=y+(z+6)*(.345+1.4*(k-(len(name)-1)/2))
            s.text(tx,baseline,t,z+6,p['highlight'] if focus==i-1 else p['text'],True,'middle',id=parts[-1])
        if serial:
            # Reserve both the icon and the visible name as one stage endpoint.
            flow.node(key,*parts)
            if i>1:flow.send(f'r{i-1}c0l0',key,'进入下一环节',axis='y' if alternate else 'x',purpose='stage')
    if flow:
        flow.draw()
    for i,(_,_,facts) in enumerate(items,1):
        s.group('strip'+str(i))
        for f,y in facts:
            first=i==1
            label_id=f'r0c{f.col}l0' if first else f'field{i}c{f.col}'
            # Use the field caption beside each subject, not a remote table header.
            x=f.x+f.w/2
            s.text(x,y+z,f.label,z,p['muted'],not f.metric,'middle',id=label_id)
            for k,line in enumerate(f.lines):
                color=p['highlight'] if f.metric and focus==i-1 else p['text']
                s.text(x,y+43+f.size*(1+1.4*k),line,f.size,color,f.metric,'middle',
                       id=f'r{i}c{f.col}l{k}')
    return True
