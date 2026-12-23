"""Two editable readings of a concept, a shared condition, coverage or an exchange.
Only standard Python and bundled drawing functions. No account or service.
"""
from math import ceil
from xml.etree import ElementTree as ET
from ink import Sheet
from layout import width, wrap
from frame import require
from row_diagrams import _balanced
from spatial import surface
from consulting_icons import KINDS, icon


def _copy(t):
    require(isinstance(t,str) and t.strip() and not any(ord(c)<32 for c in t),
            '判断、要素名和各自证据须为非空单行文字')
    return t


def _stack(title,detail,w,head=32,body=28):
    """Keep a short label intact where practical. Never elide a condition."""
    first=wrap(title,w-8,head,True,3)
    if len(first)>1:
        # Rebalance a nearly empty last line without changing the number of lines.
        for factor in (.9,.8,.7,.6):
            try:trial=wrap(title,(w-8)*factor,head,True,len(first))
            except ValueError:continue
            if min(map(len,trial))>min(map(len,first)):first=trial
    last=_balanced(detail,w-8,body,False) if detail else []
    h=len(first)*head*1.32+(16+len(last)*body*1.42 if last else 0)
    return first,last,head,body,h


def _label(s,pack,x,y,key,color,anchor='middle'):
    first,last,head,body,h=pack
    cursor=y-h/2
    for row,z,bold,role in ((first,head,True,'Title'),(last,body,False,'Detail')):
        for j,line in enumerate(row):
            s.text(x,cursor+z*1.017,line,z,color if bold else s.p['text'],bold,anchor,
                   id=f'{key}{role}Line{j}')
            cursor+=z*(1.32 if bold else 1.42)
        cursor+=16


def _item_layout(items,box,cols,vertical):
    x,y,w,h=box
    n=len(items)
    rowcount=ceil(n/cols)
    # If there is a short final row, distribute the surplus among earlier rows.
    counts=[n//rowcount+(j<n%rowcount) for j in range(rowcount)]
    rows=[]
    start=0
    for nrow in counts:
        dx=w/nrow
        labels=[]
        block=items[start:start+nrow]
        start+=nrow
        # One alignment axis for a row even if only some items benefit from an icon.
        icon_slot=0 if not any(item.get('icon') for key,item in block) else (92 if vertical else 74)
        for key,item in block:
            size=(70 if vertical else 54) if item.get('icon') else 0
            room=dx-38-(0 if vertical else icon_slot)
            if room<156:raise ValueError('证据净宽不足')
            pack=_stack(item['title'],item.get('detail'),room)
            labels.append((key,item,pack,size))
        row_h=max(l[2][-1] for l in labels)+(icon_slot if vertical else 0)
        rows.append((labels,row_h,dx,icon_slot))
    used=sum(r[1] for r in rows)
    spare=h-used
    require(spare>=30*(rowcount-1)+10,'证据过密，请按业务关系拆分或定制diagram')
    # Equal baselines on each row. For groups with uneven pressure use the
    # same title line, independent of the number of evidence lines.
    gap=spare/rowcount
    top=y+gap/2
    places=[]
    for row,height,dx,icon_slot in rows:
        for col,(k,it,pack,size) in enumerate(row):
            cx=x+(col+.5)*dx
            if vertical:
                py=top+icon_slot+pack[-1]/2
                places.append((k,it,pack,cx,py,'middle',cx,top+size/2,size))
            else:
                ix=x+col*dx+21
                px=ix+icon_slot
                places.append((k,it,pack,px,top+pack[-1]/2,'start',ix+size/2,top+pack[-1]/2,size))
        top+=height+gap
    penalty=sum(3*(len(v[2][0])-1)+max(0,len(v[2][1])-1) for v in places)
    return places,penalty


def _arrange(items,box,prefer_vertical=True):
    viable=[]
    for ncol in range(1,min(len(items),max(1,int(box[2]/194)))+1):
        for vertical in (prefer_vertical,not prefer_vertical):
            try:places,wraps=_item_layout(items,box,ncol,vertical)
            except ValueError:continue
            rows=ceil(len(items)/ncol)
            score=wraps+rows*1.7+(vertical!=prefer_vertical)*1.5
            viable.append((score,places))
    require(viable,'当前区域排不下完整要素与证据，请拆分独立问题或用diagram重排')
    return min(viable,key=lambda pair:pair[0])[1]


def _paint(s,places):
    for k,item,pack,x,y,a,ix,iy,size in places:
        s.group('element'+str(k))
        if size:
            icon(s,item['icon'],ix-size/2,iy-size/2,size,focus=True)
        _label(s,pack,x,y,'item'+str(k),s.p['text'],a)


def _diagram(s,page,items,box,mode):
    x,y,w,h=box
    cx,cy=x+w/2,y+h/2
    main,detail=page['center'],page.get('centerDetail')
    ink=s.p['accent'] if s.profile!='strategy' else s.p['text']
    s.group('focusArea')
    if mode=='hub':
        core=min(464,max(348,h*.66))
        wing=min(w*.40,core*1.6)
        wh=min(h*.79,wing*.68)
        side=(w-wing)/2-12
        n=ceil(len(items)/2)
        left=_arrange(items[:n],(x,y,side,h))
        right=_arrange(items[n:],(x+w-side,y,side,h))
        pack=_stack(main,detail,core*.68,35,26)
        require(pack[-1]<core*.54,'中心文字过长')
        surface(s,'wings',cx-wing/2,cy-wh/2,wing,wh)
        surface(s,'hub',cx-core/2,cy-core/2,core,core)
        _label(s,pack,cx,cy,'core',ink)
        _paint(s,left+right)
    elif mode in ('base','fan','headline'):
        core=_stack(main,detail,w-220,36,28)
        band=core[-1]+54
        if mode=='base':
            band=max(118,band)
            surface(s,'terrace',x,y+h-band,w,band)
            _label(s,core,cx,y+h-band/2-6,'core',ink)
            area=(x,y,w,h-band-14)
        else:
            curve=min(118,.19*h) if mode=='fan' else 0
            if curve:surface(s,'spread',x+24,y+band-5,w-48,curve,direction='down')
            else:s.box(x,y,w,band,s.p['tone'])
            _label(s,core,cx,y+band/2,'core',ink)
            area=(x,y+band+curve+8,w,h-band-curve-8)
        _paint(s,_arrange(items,area))
    elif mode in ('spine','scope','shared'):
        band=w*(.315 if mode!='scope' else .265)
        bridge=164 if mode=='scope' else 0
        core=_stack(main,detail,band-58,36,27)
        require(core[-1]+42<h,'中心判断超出范围')
        if bridge:
            surface(s,'spread',x+band, y+26,bridge,h-52,direction='right')
        elif mode=='spine' and core[-1]<min(band,h)*.5:
            diam=min(band,h)-20
            compact=_stack(main,detail,diam*.68,35,26)
            require(compact[-1]<diam*.54,'请将长说明放入对应的证据')
            core=compact
            surface(s,'hub',x+(band-diam)/2,cy-diam/2,diam,diam)
        else:
            s.box(x,y,band,h,s.p['tone'])
        _label(s,core,x+band/2,cy,'core',ink)
        area=(x+band+bridge+47,y,w-band-bridge-47,h)
        try:places=_item_layout(items,area,1,False)[0]
        except ValueError:places=_arrange(items,area,False)
        _paint(s,places)
    elif mode=='across':
        bw=min(w*.43,max(w*.30,width(main,33,True)+70))
        side=(w-bw)/2-10
        core=_stack(main,detail,bw-20,33,27)
        first,last,z,small,total=core
        space=107
        label_h=len(first)*z*1.32
        require(total+space<h-12,'交换对象和条件过长')
        ay=cy+(label_h-(total-label_h))/2
        surface(s,'exchange',cx-bw/2+16,ay-43,bw-32,86,direction='right')
        _label(s,(first,[],z,small,label_h),cx,ay-64-label_h/2,'core',ink)
        for j,line in enumerate(last):
            s.text(cx,ay+82+j*small*1.42,line,small,s.p['text'],False,'middle',id=f'coreDetailLine{j}')
        a=_item_layout(items[:1],(x,y,side,h),1,True)[0]
        b=_item_layout(items[1:],(x+w-side,y,side,h),1,True)[0]
        _paint(s,a+b)
    elif mode=='between':
        # A shared payload stays beside the arrow, without inserting a third node.
        axis=x+w*.42
        rh=h*.32
        def party(item,top):
            area=(x,top,w*.84,rh)
            try:return _item_layout(item,area,1,True)[0]
            except ValueError:
                compact=min(w*.8,max(w*.32,width(item[0][1].get('detail','') or '',28)+160))
                return _item_layout(item,(axis-compact/2,top,compact,rh),1,False)[0]
        a=party(items[:1],y)
        b=party(items[1:],y+h-rh)
        depth=min(73,(h-2*rh-14)/2.8)
        surface(s,'exchange',axis-depth/2,y+rh+7,depth,h-2*rh-14,direction='up')
        core=_stack(main,detail,w*.47,34,27)
        require(core[-1]<h-2*rh-8,'交换条件放不下')
        _label(s,core,axis+depth/2+48,cy,'core',ink,'start')
        _paint(s,a+b)
    else:raise ValueError('未知构图')


def variants(page,number,profile):
    _copy(page.get('center'))
    for key in ('lead','centerDetail','note','topic','foot'):
        if page.get(key):_copy(page[key])
    data=page.get('items')
    require(isinstance(data,list) and len(data)>=2,'框图要有多个关联对象，单一对象可用图文说明')
    for d in data:
        require(isinstance(d,dict) and set(d)<={'title','detail','icon'},'要素仅可填写 title、detail 和可选的 icon')
        _copy(d.get('title'))
        if d.get('detail') is not None:_copy(d['detail'])
        if 'icon' in d:require(isinstance(d['icon'],str) and d['icon'] in KINDS,'请选择合适的咨询图标或省略 icon')
    relation=page['relation']
    if relation=='双向交换':
        require(len(data)==2,'双向交换仅适用于两方互传同一内容，复杂关系请按实际路径绘制')
    modes={'中心构成':('hub','headline','spine'),'共同支撑':('base','shared'),
           '范围展开':('fan','scope'),'双向交换':('across','between')}[relation]
    results=[]
    errors=[]
    for mode in modes:
        s=Sheet(profile)
        s.header(f'{number:02d}',page.get('topic',''),_copy(page['title']),page.get('lead'))
        x,y=s.left,s.top
        w,h=s.right-x,s.bottom-y
        if page.get('note'):
            rows=wrap(_copy(page['note']),w-108,28,True,3)
            nh=len(rows)*42+46
            s.group('boundary')
            s.box(x,s.bottom-nh,w,nh,s.p['tone'])
            for j,v in enumerate(rows):
                s.text(x+w/2,s.bottom-nh+54+j*42,v,28,s.p['text'],True,'middle',id=f'note{j}')
            h-=nh+23
        try:
            _diagram(s,page,list(enumerate(data)),(x,y,w,h),mode)
        except ValueError as err:
            errors.append(str(err))
            continue
        if page.get('foot'):s.foot(page['foot'])
        results.append(ET.tostring(s.root,encoding='utf-8'))
        if len(results)==2:break
    require(len(results)==2,'需要两种可读构图。请用 diagram 自定两案或按管理问题拆页。'+' / '.join(errors))
    return results
