"""Place a business relation in a caller-assigned box. No model coordinates needed.

Each peer has one editable group. Plans reserve text baselines, picture slots and
negative space *before* painting. A failed plan never leaves a partial diagram.
"""
from math import isfinite
from consulting_icons import icon, KINDS
from layout import width
from spatial import surface, _COLORS, _ramp

MODES = ('converge','spread','branch','compare','layers','support','formula','change')
_OPS = ('+','−','×','÷')


def _need(cond, message='当前区域净空不足，改用更宽或更高的布局'):
    if not cond:
        raise ValueError(message)


def _wrap(t, room, z, bold, limit):
    from brief_scene import lines
    if not t:
        return ()
    wrapped=lines(t,round(room,2),z,bold,limit)
    # For short headings try the next whole-block type size before breaking
    # a compact noun across two lines. Never squeeze long paragraphs.
    if bold and len(wrapped)>1 and z>=30 and width(t,z-3,True)<room-4:
        raise ValueError('短标题宜完整保留')
    return wrapped


def _height(n,z):
    return (n*1.37-.27)*z if n else 0


def _put(s, key, lines, x, cy, z, bold=False, anchor='middle', focus=False):
    c=s.p['accent'] if focus and s.profile!='strategy' else s.p['text']
    for i,line in enumerate(lines):
        s.text(x,cy+z*(.35+1.37*(i-(len(lines)-1)/2)),line,z,c,bold,anchor,id=key+'Line'+str(i))


def _picture(it):
    if it.get('art'):
        return 'art', it['art']
    if it.get('icon'):
        return 'icon', it['icon']
    return ('','')


def _pictures(items):
    # Do not leave a lone, weakly inferred icon floating in a blank column.
    # Keep declared illustrations. Infer optional ones only for a coherent set.
    from role_art import infer
    given=[_picture(it) for it in items]
    chosen=[p if p[0] else ('art',infer(it['title'])) for it,p in zip(items,given)]
    if all(p[1] for p in chosen) and len(set(chosen))>1:
        return chosen
    return given


def _paint_picture(s, pic, cx, cy, w, h):
    style,kind=pic
    if style=='art':
        from role_art import paint as art
        art(s,kind,cx,cy,w,h)
    elif style=='icon':
        size=min(w,h,96)
        icon(s,kind,cx-size/2,cy-size/2,size,focus=True)


def _slot(s,key,includes,box,rows,align='middle'):
    x,cy=box
    s.group(key)
    for field,lines,dy,z,bold in rows:
        _put(s,key+field,lines,x,cy+dy,z,bold,align,field=='Value')
    if includes:
        _paint_picture(s,*includes)


def _caption(s, base, cx, cy, w, h, cap, z, plane=None, accent=False):
    # A local bearing surface covers only these peers. In a compound page,
    # keep its shoulders inside the wider, page-wide operating foundation.
    if plane and 'base' in s.ids:
        w*=.935
    if plane=='terrace':
        _need(w>=2*h)
    lines=_wrap(cap,w*(.76 if plane=='terrace' else .93),z,True,2)
    _need(_height(len(lines),z)+12<=h)
    def draw():
        s.group(base+'Center')
        if plane:
            surface(s,plane,cx-w/2,cy-h/2,w,h)
        _put(s,base+'Center',lines,cx,cy-(5 if plane else 0),z,True,focus=accent)
    return draw


def _hub(s,base,cx,cy,d,center,z):
    if width(center,z,True)>d*.73-4:
        z=next((q for q in range(z-1,26,-1) if width(center,q,True)<=d*.73-4),z)
    lines=_wrap(center,d*.73,z,True,3)
    _need(_height(len(lines),z)<=d*.54)
    def draw():
        s.group(base+'Center')
        surface(s,'hub',cx-d/2,cy-d/2,d,d)
        _put(s,base+'Center',lines,cx,cy,z,True,focus=True)
    return draw


def _columns(s,base,mode,box,items,z,lhs=False):
    """Align all equivalent fields across peers, including uneven labels."""
    x,y,w,h=box
    n=len(items)
    formula=mode=='formula'
    changing=mode=='change'
    gap=min(w*.18,max(86,w*.115)) if changing else (z*1.55 if formula else min(z,w/(9*n)))
    step=(w+gap)/n
    room=step-gap-9
    _need(room>75)
    pics=_pictures(items)
    title=[_wrap(it['title'],room,z,True,2) for it in items]
    detail=[_wrap(it.get('detail',''),room,z-4,False,3) for it in items]
    value=[_wrap(it['value'],room,z+3,True,1) for it in items] if formula else []
    # The main operands sit on one mathematical baseline, with units intact.
    parts=[]
    if value:
        parts.append(('Value',value,z+3,True))
    parts+= [('Title',title,z,True),('Detail',detail,z-4,False)]
    fields=[]
    block=0
    for name,lines,size,bold in parts:
        dy=_height(max(map(len,lines)),size)
        if not dy:
            continue
        if fields:
            block+=.37*z
        fields.append((name,lines,block+dy/2,size,bold))
        block+=dy
    shelf=any(p[0] for p in pics)
    art=any(p[0]=='art' for p in pics)
    ph=min(h-block-.72*z,room*.72,178 if art else 97)
    if shelf:
        _need(ph>=(55 if art else 32))
    else:
        ph=0
    _need(h>=block)
    offset=ph+(.52*z if shelf else 0)
    start=y+(h-block-offset)/2
    if formula and lhs:
        start=max(y,min(y+h-block-offset,y+h/2-offset-fields[0][2]))
    def draw():
        if formula or changing:
            s.group(base+'Join')
            if formula and lhs:
                _put(s,base+'Sign',['='],x-36,start+offset+fields[0][2],z+3,True)
            for i in range(1,n):
                mid=x+step*i-gap/2
                if formula:
                    _put(s,base+'Op'+str(i),[items[i]['op']],mid,start+offset+fields[0][2],z+3,True)
                else:
                    paired=all(p[0] for p in pics)
                    reach=min(.18*w,gap*.88+(room*.25 if paired else 0))
                    yc=start+ph*.6 if paired else start+offset+fields[0][2]
                    s.arrow(mid-reach/2,yc,mid+reach/2,yc,r=min(31,.15*h,reach*.2))
        for i,pic in enumerate(pics):
            key=base+'Item'+str(i)
            cx=x+step*i+(step-gap)/2
            rows=[(k,entries[i],cy,size,bold) for k,entries,cy,size,bold in fields]
            p=(pic,cx,start+ph/2,room,ph) if pic[0] else None
            _slot(s,key,p,(cx,start+offset),rows)
    return draw


def _rows(s,base,mode,box,items,z):
    """Common axes tie each trigger to its action, or one tier to its scope."""
    x,y,w,h=box
    branch=mode=='branch'
    n=len(items)
    pics=_pictures(items)
    if branch and sum(bool(p[0]) for p in pics)==1 and any(p[0]=='icon' for p in pics):
        pics=[('','')]*n
    pic_h=min(h/n*.79,92 if branch else 135)
    pic_w=min(w*.15,pic_h*1.34)
    offset=pic_w+12 if any(p[0] for p in pics) else 0
    _need(not offset or pic_h>=32)
    gap=max(64,min(w*.12,122)) if branch else z
    content=w-offset-9
    room=content-gap if branch else content
    natural=max(width(it['title'],z,True) for it in items)+12
    tw=min(room*.48,max(room*.20,natural)) if branch else content
    first=[_wrap(it['title'],tw,z,True,2) for it in items]
    dw=room-tw if branch else content
    details=[_wrap(it.get('detail',''),dw,z-4,False,2) for it in items]
    # Wide canvases must not strand a short label at one edge. Keep the
    # visible relation together, accounting for measured detail width.
    natural_detail=max((width(t,z-4) for turns in details for t in turns),default=0)
    if branch:
        used=offset+tw+gap+natural_detail
    else:
        used=offset+max(natural,natural_detail)
    if used<w:
        x+=(w-used)*(.5 if branch else .34 if mode=='spread' else .66)
    heights=[]
    for a,b in zip(first,details):
        ah,bh=_height(len(a),z),_height(len(b),z-4)
        both=max(ah,bh) if branch else ah+bh+(.32*z if bh else 0)
        heights.append(max(pic_h if offset else 0,both))
    spare=(h-sum(heights))/n
    _need(spare>=(6 if branch else 8))
    def draw():
        pos=y
        for i,(head,desc) in enumerate(zip(first,details)):
            cy=pos+(heights[i]+spare)/2
            pos+=heights[i]+spare
            key=base+'Item'+str(i)
            s.group(key)
            start=x+offset
            if pics[i][0]:
                _paint_picture(s,pics[i],x+pic_w/2,cy,pic_w,pic_h)
            if branch:
                _put(s,key+'Title',head,start+tw,cy,z,True,'end')
                _put(s,key+'Detail',desc,start+tw+gap,cy,z-4,False,'start')
                s.arrow(start+tw+10,cy,start+tw+gap-10,cy,r=min(18,gap*.19,h/n*.20))
            else:
                ah,bh=_height(len(head),z),_height(len(desc),z-4)
                top=cy-(ah+bh+(.32*z if bh else 0))/2
                _put(s,key+'Title',head,start,top+ah/2,z,True,'start')
                _put(s,key+'Detail',desc,start,top+ah+.32*z+bh/2,z-4,False,'start')
    return draw


def _levels(s,base,box,items,z,alt):
    """Labels sit on their own bearing surfaces, in source order."""
    x,y,w,h=box
    n=len(items)
    step=h/n
    titles=[width(it['title'],z,True) for it in items]
    pics=_pictures(items)
    pic=min(step*.56,80) if any(k for k,name in pics) else 0
    gap=pic+24 if pic else 0
    body=max(width(it.get('detail',''),z-4) for it in items)
    span=min(w*.49,max(w*.275,(max(titles)+gap+22)/.74)) if body else min(.75*w,max(titles)*1.6+gap+140)
    pad=min(67,w*.04)
    room=w-span-pad-7
    first=[_wrap(it['title'],span*.74-gap,z,True,2) for it in items]
    last=[_wrap(it.get('detail',''),room,z-4,False,2) for it in items]
    height=min(step*.88,span*.47,152)
    _need(not pic or pic>=24)
    _need(height>=max(_height(len(t),z) for t in first)+8)
    _need(step>=max(_height(len(t),z-4) for t in last)+8)
    used=max((width(line,z-4) for lines in last for line in lines),default=0)
    left=x+(w-span-(pad+used if used else 0))/2
    a,b,c,d,t=_COLORS[s.profile]
    def draw():
        s.group(base+'Surface')
        for i in range(n):
            top=y+step*(i+.5)-height/2
            if alt:
                surface(s,'terrace',left,top,span,height)
            else:
                lift=min(11,height*.14)
                ht=top+height-lift
                inset=min(span*.095,height*.45)
                pts=[(left,ht),(left+inset,top),(left+span-inset,top),(left+span,ht)]
                s.poly([(left,ht),(left+span,ht),(left+span-inset*.72,ht+lift),
                        (left+inset*.72,ht+lift)],_ramp(s,[(0,c,1),(.42,b,1),(1,d,1)]))
                s.poly(pts,_ramp(s,[(0,t,1),(.78,b,1),(1,a,1)],True))
        for i,lines in enumerate(first):
            mid=y+step*(i+.5)-min(5,height*.07)
            key=base+'Item'+str(i)
            s.group(key)
            center=left+span/2
            if pics[i][0]:
                _paint_picture(s,pics[i],left+span*.13+pic/2,mid,pic,pic)
                center+=gap/2
            _put(s,key+'Title',lines,center,mid,z,True)
            _put(s,key+'Detail',last[i],left+span+pad,mid,z-4,False,'start')
    return draw


def _block(s,base,mode,box,cap,items,z,alt):
    x,y,w,h=box
    cx=x+w/2
    cy=y+h/2
    n=len(items)
    def plane(kind,*coords,**opts):
        def draw():
            s.group(base+'Surface')
            surface(s,kind,*coords,**opts)
        return draw
    label=z+3
    if mode in ('spread','branch','converge') and not alt:
        # The broad edge always adjoins the many. Only the action pairing
        # carries an arrow; shared scope does not imply authorization.
        many_left=mode=='converge'
        d=min(.79*h,(.24 if mode=='branch' else .266)*w,370)
        taper=min(.125*w,.48*d)
        pad=24
        rw=w-d-taper-pad
        hx=x+w-d/2 if many_left else x+d/2
        rx=x if many_left else x+w-rw
        dx=x+rw+pad if many_left else x+d
        return [plane('spread',dx,y+.04*h,taper,.92*h,direction='left' if many_left else 'right'),
                _hub(s,base,hx,cy,d,cap,label),
                _rows(s,base,mode,(rx,y,rw,h),items,z)]
    ch=min(h*.30,max(_height(1,label)+29,min(116,h*.215)))
    if mode in ('spread','converge','branch'):
        down=mode!='converge'
        drop=max(42,min(h*.20,116))
        py=y+ch if down else y+h-ch-drop
        my=y+ch+drop if down else y
        capcy=y+ch/2 if down else y+h-ch/2
        inner=(x,my,w,h-ch-drop)
        arrange=_rows if mode=='branch' else _columns
        return [plane('spread',x+w*.028,py,w*.944,drop,direction='down' if down else 'up'),
                _caption(s,base,cx,capcy,w,ch,cap,label,accent=True),
                arrange(s,base,mode,inner,items,z)]
    if mode=='layers':
        return [_caption(s,base,cx,y+ch/2,w,ch,cap,label),
                _levels(s,base,(x,y+ch,w,h-ch),items,z,alt)]
    if mode=='formula' and not alt:
        d=min(.244*w,h*.82,352)
        start=x+d+73
        return [_hub(s,base,x+d/2,cy,d,cap,label),
                _columns(s,base,mode,(start,y,x+w-start,h),items,z,lhs=True)]
    if mode=='formula':
        # Operands stay on one line. The result reads below, with equality
        # explicit and no connector implying a sequence.
        return [_caption(s,base,cx,y+h-ch/2,w,ch,'＝ '+cap,label,'terrace',True),
                _columns(s,base,mode,(x,y,w,h-ch-12),items,z)]
    if mode=='support':
        if alt:
            # A shared capability is underneath *all* beneficiaries.
            drop=min(h*.16,90)
            return [plane('spread',x+w*.04,y+h-ch-drop,w*.92,drop,direction='up'),
                    _caption(s,base,cx,y+h-ch/2,w,ch,cap,label,'terrace',True),
                    _columns(s,base,mode,(x,y,w,h-ch-drop-6),items,z)]
        return [_caption(s,base,cx,y+h-ch/2,w,ch,cap,label,'terrace',True),
                _columns(s,base,mode,(x,y,w,h-ch-18),items,z)]
    # One canopy covers the peers, with a solid reading area for the common basis.
    if alt:
        return [_caption(s,base,cx,y+h-ch/2,w,ch,cap,label,'terrace'),
                _columns(s,base,mode,(x,y,w,h-ch-14),items,z)]
    def canopy():
        s.group(base+'Surface')
        _,b,_,_,t=_COLORS[s.profile]
        edge=min(w*.09,ch*1.05)
        s.poly([(x,y),(x+w,y),(x+w-edge,y+ch),(x+edge,y+ch)],
               _ramp(s,[(0,b,1),(.68,t,.70),(1,b,.78)],True))
    return [canopy,_caption(s,base,cx,y+ch/2,w*.76,ch,cap,label),
            _columns(s,base,mode,(x,y+ch+10,w,h-ch-10),items,z)]



def paint(s,mode,box,center,items,alt=False):
    """Draw a relationship within (x, y, width, height); never crop a condition.

    Supply titles with optional detail and one icon or artwork name. A formula
    has value plus op on each operand, the first op empty. Standard arithmetic
    precedence applies. State any required grouping in the operand values.
    """
    _need(mode in MODES,'无法识别的业务关系')
    _need(isinstance(box,(list,tuple)) and len(box)==4 and all(type(v) in (int,float) and isfinite(v) for v in box),'请给出有效的可用区域')
    x,y,w,h=box
    _need(x>=0 and y>=0 and w>=400 and h>=140 and x+w<=1920.01 and y+h<=1080.01,'主图区域过小或超出画布')
    _need(isinstance(center,str) and center.strip(),'缺少共同对象')
    _need(isinstance(items,list) and 2<=len(items)<=6,'主图须有2至6个对象')
    _need(mode!='change' or len(items)==2,'前后变化需有两个状态')
    from role_art import KINDS as ART
    for i,it in enumerate(items):
        _need(isinstance(it,dict) and isinstance(it.get('title'),str) and it['title'].strip(),'缺少要素名称')
        _need(isinstance(it.get('detail',''),str),'请将要素说明填写为字符串')
        _need(not it.get('icon') or (isinstance(it['icon'],str) and it['icon'] in KINDS),'图标名称不正确')
        _need(not it.get('art') or it['art'] in ART,'插图名称不正确')
        _need(not (it.get('art') and it.get('icon')),'单个对象请选择插图或图标之一')
        _need(mode!='branch' or it.get('detail','').strip(),'每个分支都需说明触发后的处置')
        if mode=='formula':
            _need(isinstance(it.get('value'),str) and it['value'].strip(),'公式缺少运算项')
            _need(it.get('op','') in (_OPS if i else ('',)),'检查首项及后续运算符')
    base='logic'
    serial=1
    while base+'Center' in s.ids:
        serial+=1
        base='logic'+str(serial)
    for variant in (bool(alt),not alt):
        for z in (32,30,28,26):
            try:
                operations=_block(s,base,mode,box,center,items,z,variant)
            except ValueError as err:
                last=err
                continue
            for operation in operations:
                operation()
            return
    raise ValueError(f'主图{mode}装不下完整条件，请增加主图空间或精简重复说明。{last}')
