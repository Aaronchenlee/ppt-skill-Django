"""Presentation flows in a measured lane. One closed shape per visual arrow.

Work in local (progress, transverse) coordinates, then transpose for down-flow.
Keep the semantic plan independent of layout, geometry and document content.
"""
from xml.etree import ElementTree as ET

from connectors import _need
from flow import _Route, _box, _mid, _orient, _hit
from ink import num
from layout import width

PAD=14
SIZE=25

def _w(text):
    return width(text,SIZE,True) if text else 0

def _limited(value,lo,hi):
    return max(lo,min(value,hi))

def _path(cmd,axis):
    """Absolute coordinates only. Native export retains editable cubic paths."""
    return ' '.join(p if isinstance(p,str) else ' '.join(num(v) for v in _orient(p,axis))
                    for p in cmd)+' Z'

def _bounds(points):
    xs,ys=zip(*points)
    return min(xs),min(ys),max(xs),max(ys)

class ShapeRoute(_Route):
    def __init__(self,plan,group,meta):
        super().__init__(plan,group,meta)
        self.edges=plan['edges']
        self.paints=[]
        self.label_boxes=[]
        self.frame=self.s.left,self.s.top,self.s.right,self.s.bottom
        self.brushes={}

    def _paint(self,style):
        # Alpha at the tail allows an underlying shared plane to remain visible.
        key=(self.axis,style)
        if key in self.brushes:return self.brushes[key]
        reverse=style=='return'
        vertical=self.axis=='y'
        dark=self.s.profile=='stage'
        name='flowPaint_'+self.group+'_'+self.axis+'_'+style
        stops=[(0,'#FCFCFC',.12),(.86,'#C9C9C4',.96),(1,'#C2C2C2',.65)]
        if style=='band':stops=[(0,'#F1F1F1',1),(.84,'#D2D2D2',1),(1,'#BDBDBD',1)]
        if style=='return':stops=[(0,'#DFDFDF',.28),(.30,'#E4E4E4',1),(.78,'#CECECE',1),(1,'#A5A5A5',1)]
        if style=='deep':stops=[(0,'#FAFAFA',.12),(.66,'#D5D5D5',.96),(1,'#A4A4A4',1)]
        if style=='accent':stops=[(0,'#FBEFEF',.15),(1,self.s.p['accent'],1)]
        if dark:
            ink=self.s.p['accent'] if style=='accent' else '#BACBDB'
            stops=[(0,'#304961',.9 if style in ('band','return') else .26),
                   (.76,'#47607C',1),(1,ink,1)]
        a,b=('100%','0%') if reverse else ('0%','100%')
        x1,x2,y1,y2=('0%','0%',a,b) if vertical else (a,b,'0%','0%')
        g=ET.Element('linearGradient',id=name,x1=x1,y1=y1,x2=x2,y2=y2)
        for pos,c,alpha in stops:
            ET.SubElement(g,'stop',{'offset':num(pos),'stop-color':c,'stop-opacity':num(alpha)})
        self.paints.append(g)
        self.brushes[key]='url(#'+name+')'
        return self.brushes[key]

    def _shape(self,form,cmd,style='deep',tips=1,regions=None):
        if regions is None:regions=[_bounds(p for p in cmd if not isinstance(p,str))]
        for rect in regions:self._reserve(_box(rect,self.axis),'body')
        self.s.path(_path(cmd,self.axis),None,None,self._paint(style),
                    data_flow_form=form,data_flow_tips=str(tips),**self._mark('shape'))

    def _label(self,t,slots):
        """Each candidate is (local center, can occupy its own broad arrow body)."""
        if not t:return
        half=_w(t)/2+3
        last='条件没有可读位置'
        for local,inside in slots:
            x,y=_orient(local,self.axis)
            box=(x-half,y-16,x+half,y+16)
            if any(_hit(box,b,8) for b in self.label_boxes):
                last='多个条件过近'
                continue
            try:
                self._reserve(box,'inset' if inside else 'label')
            except ValueError as err:
                last=str(err)
                continue
            self.label_boxes.append(box)
            self.s.text(x,y+9,t,SIZE,self.s.p['text'],True,'middle',
                        data_flow_placement='inside' if inside else 'beside',**self._mark('label'))
            return
        raise ValueError(last+'，请为条件留白 '+t)

    def _beside(self,t,x,y,h,sign=-1):
        offset=h/2+(29 if self.axis=='x' else _w(t)/2+16)
        return [((x,y+d*offset),False) for d in (sign,-sign)]

    def _straight(self,x,u,y,t,form='auto',cap=92,focus=False):
        length=u-x
        horizontal=self.axis=='x'
        w=_w(t)
        _need(length>=25,'节点净距不足，请拉开节点或直接对齐')
        if t:
            _need(length>=(w+12 if horizontal else 42),'条件比可用空间长，请加宽间距或简化条件 '+t)
        if form=='auto':
            form='chevron' if length<73 else 'block'
        if form=='band' and (not horizontal or not t or length<w+66):
            form='chevron' if length<73 else 'block'
        if form=='chevron':
            h=min(cap,56,length*1.04)
            span=min(h*.98,length)
            x=_mid(x,u)-span/2
            u=x+span
        elif form=='band':
            h=min(cap,73)
        else:
            h=min(cap,92,length*.515)
        _need(h>=23,'并排箭头过密，需调整行列间距')
        if form in ('chevron','band'):
            d=min(h*.46,length*.46, (length-w-16)/2 if form=='band' else h*.49)
            points=[(x,y-h/2),(u-d,y-h/2),(u,y),(u-d,y+h/2),(x,y+h/2),(x+d,y)]
            style='band' if form=='band' else 'deep'
            inside=form=='band' and h>=49
            cx=_mid(x,u)
        else:
            d=h*.61
            points=[(x,y-h/4),(u-d,y-h/4),(u-d,y-h/2),(u,y),
                    (u-d,y+h/2),(u-d,y+h/4),(x,y+h/4)]
            inside=horizontal and h>=78 and length-d>=w+26
            cx=_mid(x,u-d)
            style='block'
        self._shape(form,['M',points[0]]+[v for p in points[1:] for v in ('L',p)],
                    'accent' if focus else style)
        slots=[((cx,y),True)] if inside and not focus else []
        self._label(t,slots+self._beside(t,_mid(x,u),y,h,-1 if horizontal else 1))

    def _arc(self,x,y,u,v,t,*,sweep=0,focus=False):
        """A tapered turn with a horizontal tangent at the receiving end."""
        length=u-x
        _need(length>=81,'弧形箭头需要更大净距，或将动作放在同一行')
        _need(not t or self.axis=='y' or length>=_w(t)+14,'条件比可用空间长，请简化或加宽通道')
        h=min(80,length*.35,max(38,abs(v-y)*.56) if not sweep else 65)
        neck=u-h*.56
        rise=_limited(length*.16,23,68)*sweep
        m=x+(neck-x)*.43
        cmd=['M',(x,y-2),'C',(m,y-rise-3),(m,v-h*.25-rise),(neck,v-h*.25),
             'L',(neck,v-h*.5),'L',(u,v),'L',(neck,v+h*.5),'L',(neck,v+h*.25),
             'C',(m,v+h*.25-rise),(m,y-rise+3),(x,y+2)]
        self._shape('sweep' if sweep else 'curve',cmd,'accent' if focus else 'deep')
        sign=1 if v>y or sweep else -1
        self._label(t,self._beside(t,x+length*.62,v,h,sign))

    def _merge(self,starts,receiver,t):
        x=max(a for a,b in starts)
        u,y=receiver
        span=u-x
        ys=sorted(b for a,b in starts)
        _need(min(b-a for a,b in zip(ys,ys[1:]))>=36,'汇合来源过密，先分开来源')
        _need(ys[0]-18<=y<=ys[-1]+18,'接收动作应与来源范围对齐，避免假汇合')
        horizontal=self.axis=='x'
        _need(span>=70,'多路汇合需要留出收口空间')
        _need(x-min(a for a,b in starts)<=_limited(span*.32,46,105),
              '各路末端相距太远，请对齐最后一个动作，或按实际先后分级汇合')
        w=_w(t)
        _need(not horizontal or span>=w+14,'条件比可用空间长，请加宽汇合处或缩写条件')
        top,bottom=ys[0]-10,ys[-1]+10
        level=bottom-top
        h=min(108,span*.59,level*.8)
        # A condition governs ALL incoming paths. Keep it on the common axis,
        # in the broad tail before the taper, never beside an individual input.
        if not horizontal:
            h=min(level*.8,max(h,min(w+42,span*1.04)))
        d=min(h*.56,span*.33)
        if horizontal:
            d=min(d,max(22,span-w-16))
            h=min(h,d*2.42)
        separate=(not horizontal and level<w+36) or (horizontal and span-d<w+14)
        if separate:
            # A short straight landing zone after the point can hold the label.
            space=(w+18 if horizontal else 49)
            _need(span-space>=62,'汇合条件放不下，请将放行条件写短或加宽汇合处')
            u-=space
            span=u-x
            h=min(h,span*.8)
            d=min(d,span*.34)
        a=u-d
        k=min(max(h*.255,19),27,h*.42) if horizontal else min(h*.36,max(22,w/2+10))
        # Bend both sides inward. Do not reproduce independent shafts/tips.
        top=min(top,y-k-7)
        bottom=max(bottom,y+k+7)
        p=x+(a-x)*.22
        q=x+(a-x)*.57
        self._shape('funnel',['M',(x,top),'C',(p,top+(y-k-top)*.52),(q,y-k-6),(a,y-k),
                    'L',(a,y-h*.5),'L',(u,y),'L',(a,y+h*.5),'L',(a,y+k),
                    'C',(q,y+k+6),(p,bottom-(bottom-y-k)*.52),(x,bottom)])
        if separate:
            self._label(t,[((_mid(u,receiver[0]),y),False)])
        elif horizontal:
            self._label(t,[((_mid(x,a),y),True)])
        else:
            # For a narrow throat move the horizontal words up the shared slope.
            along=_mid(x,a) if k>=w/2+7 else x+min(32,(a-x)*.46)
            self._label(t,[((along,y),True)])


    def _fan(self,x,u,branches):
        """One coherent shape with a separate point at each receiver."""
        ys=[y for _,y,_ in branches]
        pitch=min(b-a for a,b in zip(ys,ys[1:]))
        h=min(88,(u-x)*.45,pitch*.56)
        d=.54*h
        k=.24*h
        vertical=self.axis=='y'
        if vertical:
            label=max(_w(t) for _,_,t in branches)
            h=min(pitch*.78,(u-x)*1.22,max(98,label*1.26+34))
            d=min(h*.42,(u-x)*.34)
            k=min(h*.4,max(h*.24,label*.5+9))
        a=u-d
        inner=x+(a-x)*.2
        ctrl=x+(a-x)*.48
        lift=min(pitch*.4,h*.85)
        _need(h>=38,'扇形分支过密，请改用逐行对应或增大间距')
        cmd=['M',(x,ys[0]-lift),'C',(x+14,ys[0]-k-4),(ctrl,ys[0]-k),(a,ys[0]-k)]
        for i,y in enumerate(ys):
            cmd+=['L',(a,y-h/2),'L',(u,y),'L',(a,y+h/2),'L',(a,y+k)]
            if i+1<len(ys):
                v=ys[i+1]
                z=_mid(y,v)
                cmd+=['C',(ctrl,y+k),(inner,y+(v-y)*.24),(inner,z),
                      'C',(inner,v-(v-y)*.24),(ctrl,v-k),(a,v-k)]
        cmd+=['C',(ctrl,ys[-1]+k),(x+14,ys[-1]+k+4),(x,ys[-1]+lift)]
        self._shape('fan',cmd,tips=len(ys))
        for _,y,t in branches:
            fits=(k>=18 and a-x>=_w(t)+20) if not vertical else (k>=_w(t)/2+5 and a-x>=51)
            _need(not t or fits,'分支条件放不下，请改为逐行分派')
            self._label(t,[((_mid(x,a),y),True)])

    def _split(self,start,ends,e):
        x,y=start
        branches=sorted([(a,b,t) for (a,b),t in zip(ends,e['labels'])],key=lambda q:q[1])
        lo=branches[0][1]
        hi=branches[-1][1]
        pitch=min(b[1]-a[1] for a,b in zip(branches,branches[1:]))
        _need(pitch>=38,'分支过密，请调整接收节点间距')
        _need(lo-20<=y<=hi+20,'发起动作偏离分支范围，请将发起方对齐分支')
        h=self.axis=='x'
        common=min(a for a,b,t in branches)
        length=common-x
        stagger=max(a for a,b,t in branches)-common
        labels=max(_w(t) for a,b,t in branches)
        form=e.get('form','auto')
        fit_arc=h and len(branches)==2 and min(y-lo,hi-y)>45 and length>=112 and length>=labels+30
        fit_fan=(h and stagger<34 and pitch>=70 and length>=100 and
                 (not labels or (pitch>=139 and length>=max(178,labels+72))))
        if not h:
            fit_fan=(stagger<34 and pitch>=max(124,labels*1.65+30)
                     and length>=max(92,labels*1.02+14))
        src=_box(self.boxes[e['starts'][0]],self.axis)
        broad=src[3]-src[1]>=(hi-lo)*.72
        fit_band=h and bool(labels) and length>=labels+66 and pitch>=78
        def attempt(option):
            if option=='wings':
                _need(fit_arc,'双弧需要上下两路、居中的来源和文字空间')
                for a,b,t in branches:
                    self._arc(x,y+(-9 if b<y else 9),a,b,t)
            elif option=='fan':
                _need(fit_fan,'分叉形需要对齐的接收方、可读的文字和更宽的通道')
                self._fan(x,common,branches)
            else:
                if option=='band':_need(fit_band,'燕尾带需要横向净空和可读的文字')
                _need(stagger<=max(66,length*.5),'分支远近差距过大，请对齐目标或改成双弧分流')
                for a,b,t in branches:
                    self._straight(x,a,b,t,'band' if option=='band' else 'auto',min(92,pitch-16))
        if form!='auto':
            attempt(form)
            return
        # Rank geometrically plausible forms for this relationship. Roll back a
        # partially placed candidate (including gradients) before trying another.
        options=[]
        if fit_arc and (stagger>40 or e['mode']=='all' and labels<=min(78,length*.39)):
            options.append('wings')
        if e['mode']=='one' and fit_band:options.append('band')
        if fit_fan and not broad and (h or len(branches)>=3):options.append('fan')
        options.append('rows')
        if fit_fan:options.append('fan')
        if fit_arc:options.append('wings')
        if fit_band:options.append('band')
        self._try(options,attempt)

    def _try(self,options,attempt):
        saved=[(part,len(part)) for part in (self.parts,self.label_boxes,self.paints,self.s.g)]
        brushes=self.brushes.copy()
        failures=[]
        for option in dict.fromkeys(options):
            try:
                attempt(option)
                return
            except ValueError as err:
                for part,start_at in saved:del part[start_at:]
                self.brushes=brushes.copy()
                failures.append(str(err))
        raise ValueError('；'.join(dict.fromkeys(failures)))

    def _auto_return(self,e):
        src,dest=e['starts'][0],e['ends'][0]
        # Follow the primary direction out of the rework point, even for
        # distant off-axis branches. Never change which step must be redone.
        self.axis=next(link['axis'] for link in self.edges
                       if link['kind']!='back' and dest in link['starts'])
        origin,finish=[_box(self.boxes[k],self.axis) for k in (dest,src)]
        left,_,right,_=origin
        end=_mid(finish[0],finish[2])
        start=_mid(left,right)
        bounds=[_box(b,self.axis) for b in list(self.boxes.values())+[b for _,b,_ in self.parts]]
        span=[b for b in bounds if b[2]>=start-34 and b[0]<=end+34]
        _need(span and end>start,'请按退回方向重新排版或明确指定退回侧')
        frame=_box(self.frame,self.axis)
        neg=min(b[1] for b in span)-frame[1]
        pos=frame[3]-max(b[3] for b in span)
        sides=['bottom','top'] if self.axis=='x' else ['right','left']
        if neg>pos+35:sides.reverse()
        self._try(sides,lambda side:self._return(dict(e,mode=side)))

    def _return(self,e):
        sign=1 if e['mode'] in ('bottom','right') else -1
        horizontal=self.axis=='x'
        def edge(box):
            x,y,u,v=_box(box,self.axis)
            return _mid(x,u),v if sign==1 else -y
        a,t=edge(self.boxes[e['starts'][0]])
        b,p=edge(self.boxes[e['ends'][0]])
        length=a-b
        _need(length>111,'退回须从下游指向上游，请检查动作次序或按条件标注例外')
        # Clear only the objects spanned by this return. Do not penalize a distant diagram.
        outside=max(edge(box)[1] for box in self.boxes.values()
                    if _box(box,self.axis)[2]>=b-34 and _box(box,self.axis)[0]<=a+34)
        outside=max([outside]+[edge(box)[1] for _,box,_ in self.parts
                               if _box(box,self.axis)[2]>=b-34 and _box(box,self.axis)[0]<=a+34])
        limit=edge(self.frame)[1]
        room=limit-outside
        label=e['labels'][0]
        tw=_w(label)
        _need(room>=86,'退回带没有足够的外围空间，请上移主体或改换退回侧')
        depth=min(54,room*.39,length*.15)
        # Fit the return point into the receiving node's clear flank.
        left,_,right,_=_box(self.boxes[e['ends'][0]],self.axis)
        head=min(depth*.94,(right-left)*.5+PAD-10)
        depth=min(depth,head*1.35)
        thick=min(52,room*.34,length*.14)
        half=thick/2
        bend=min(111,length*.2,room*.53)
        lane=outside+min(112,room-half-5)
        if horizontal and tw+22>length-2*bend:bend=min(bend,(length-tw-22)/2)
        _need(bend>=half+8,'退回条件过长，请缩写或给回退动作更多空间')
        t+=PAD
        p+=PAD
        _need(lane-p-depth>=half*.56,'退回箭头没有转弯空间，请加宽外围通道')
        base=p+depth
        shoulder=min(half,head*.48)
        # Use compact bends, even if one of the stems must reach far down.
        # Reserve the actual head, stems, two corners and middle separately.
        b0=max(base,lane-min(76,bend*.76))
        a0=max(t,lane-min(76,bend*.76))
        path=['M',(a+half*.5,t),'L',(a+half*.78,a0),
              'C',(a+half*.78,lane),(a-bend*.4,lane+half),(a-bend,lane+half),
              'L',(b+bend,lane+half),'C',(b+bend*.34,lane+half),(b-shoulder,lane+half*.42),(b-shoulder,b0),
              'L',(b-shoulder,base),'L',(b-head,base+3),'L',(b,p),'L',(b+head,base+3),
              'L',(b+shoulder,base),'L',(b+shoulder,b0),
              'C',(b+shoulder,b0+(lane-half-b0)*.63),(b+bend*.58,lane-half),(b+bend,lane-half),
              'L',(a-bend,lane-half),'C',(a-bend*.5,lane-half),(a-half*.78,a0+(lane-half-a0)*.78),(a-half*.78,a0),
              'L',(a-half*.5,t)]
        def reflect(point):return point[0],point[1]*sign
        regions=[(b-head,p,b+head,base+3),(b-shoulder,base,b+shoulder,b0),
                 (b-shoulder,b0,b+bend,lane+half),(b+bend,lane-half,a-bend,lane+half),
                 (a-bend,a0,a+half*.78,lane+half),(a-half*.78,t,a+half*.78,a0)]
        projected=[_bounds([reflect(q[:2]),reflect(q[2:])]) for q in regions]
        self._shape('return',[reflect(i) if isinstance(i,tuple) else i for i in path],
                    'return',regions=projected)
        center=_mid(a,b)
        slots=[((center,lane*sign),True)] if horizontal and thick>=39 else []
        self._label(label,slots+self._beside(label,center,lane*sign,thick,sign))

    def draw(self,idx,e):
        self.index=idx
        self.axis=e['axis']
        if e['kind']=='back':
            if e['mode']=='auto':self._auto_return(e)
            else:self._return(e)
            return
        def port(name,right):
            x,y,u,v=_box(self.boxes[name],self.axis)
            return (u+PAD if right else x-PAD),_mid(y,v)
        starts=[port(n,True) for n in e['starts']]
        ends=[port(n,False) for n in e['ends']]
        _need(min(a for a,b in ends)-max(a for a,b in starts)>=25,
              '节点净距不足或流向倒置，请按阅读方向调整节点')
        x,y=starts[0]
        u,v=ends[0]
        label=e['labels'][0]
        if e['kind']=='merge':
            self._merge(starts,ends[0],label)
        elif e['kind']=='split':
            self._split(starts[0],ends,e)
        elif abs(y-v)>12 or e.get('purpose')=='advance':
            self._arc(x,y,u,v,label,sweep=1 if e.get('purpose')=='advance' else 0,
                      focus=e.get('focus',False))
        else:
            stage=e.get('purpose')=='stage'
            form=('band' if label else 'chevron') if stage else 'auto'
            self._straight(x,u,_mid(y,v),label,form,focus=e.get('focus',False))
