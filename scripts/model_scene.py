"""Pack independently editable model sub-scenes, preserving semantic bounds and text."""
import importlib
from itertools import chain
from xml.etree import ElementTree as ET
import json
from brief_scene import Canvas, shades
from frame import require
from layout import width
from model_input import CATALOG
from model_text import ink, wrap, label, glyph, stack
from spatial import surface


def _fields(node):
    if isinstance(node,str):
        if node:yield node
    if isinstance(node,list):
        for entry in node:yield from _fields(entry)
    if isinstance(node,dict):
        for k,v in node.items():
            if k not in ('icon','art','type','classic','op','intent','evidence','role','choices','layout','pinned'):yield from _fields(v)


def _bindings(s,models,p):
    """Bind each original fact to its own business entity even when two peers swap positions."""
    expected={}
    def bind(group,data):
        words=[t for t in _fields(data) if t]
        if words:expected[group]=words
    for i,model in enumerate(models):
        key=f'logic{i}X'
        kind=model['type']
        classic=CATALOG[kind][0]=='classic'
        bind(key+'Headline',model.get('heading'))
        bind(key+'Axes',model.get('axes'))
        bind(key+'End',model.get('end'))
        center='logicCenter' if classic else 'Center'
        if kind in ('flywheels','gears','dual_flywheel'):
            center='Regulator' if key+'Regulator' in s.ids else 'Shared'
        bind(key+center,model.get('center'))
        stem={'cycle':'Step','gears':'Gear','dual_flywheel':'Wheel','flywheels':'Wheel'}.get(kind,'logicItem' if classic else 'Item')
        for j,it in enumerate(model['items']):
            part=('Send' if j==0 else 'Receive') if kind=='feedback' else stem+str(j)
            bind(key+part,it)
    for i,t in enumerate(p['rail']):bind('railItem'+str(i),t)
    skip=int(bool(p['foundationTitle'] or p['basis']))
    for i,t in enumerate(p['foundation']):bind('floorItem'+str(i+skip),t)
    return expected


def _anchors(s):
    """Freeze middle anchors to compare against measured glyph centres and later edits."""
    result=[]
    for group in s.root.findall('g'):
        if group.get('id').startswith('_'):continue
        for j,text in enumerate(group.findall('text')):
            if text.get('text-anchor')!='middle':continue
            if not text.get('id'):text.set('id','align_'+group.get('id')+'_'+str(j))
            result.append([text.get('id'),float(text.get('x'))])
    return result


def _family(s,m,box,prefix,alt):
    """Allocate a local group namespace. V2 diagrams can be peers of V3 diagrams."""
    family=CATALOG[m['type']][0]
    if family=='peers' and m.get('layout')=='outcomes':
        from model_outcomes import draw
        draw(s,m,box,prefix)
        return
    if family=='peers' and m.get('layout')=='pillars':
        from model_spatial import draw
        draw(s,dict(m,type='house',uniform=True),box,prefix)
        return
    if family!='classic':
        lib=importlib.import_module('model_'+family)
        lib.draw(s,m,box,prefix)
        return
    chart=Canvas(m['classic'],1,s.profile)
    chart.diagram(box,alt)
    groups=[g for g in chart.s.root.findall('g') if not g.get('id').startswith('_') and len(g)]
    nodes=[*chart.s.defs,*groups]
    for node in nodes:
        for e in node.iter():
            if e.get('id'):e.set('id',prefix+e.get('id'))
            for attr in ('fill','stroke'):
                if e.get(attr,'').startswith('url(#'):
                    e.set(attr,'url(#'+prefix+e.get(attr)[5:])
    s.defs.extend(chart.s.defs)
    for g in groups:
        require(g.get('id') not in s.ids,'组件名称重复')
        s.ids.add(g.get('id'))
        s.root.append(g)


def _flow(s,x,y,w,h):
    """One genuine forward transfer between diagrams, fitted to the empty gutter."""
    d=min(h*.07,w*.36,30)
    f=s.gradient('transferPaint','#F4F6F8','#9AA6B2') if s.profile!='stage' else s.gradient('transferPaint','#2D435F','#BCD4ED')
    tip=x+w
    s.poly([(x,y-d*.48),(tip-d,y-d*.48),(tip-d,y-d),
            (tip,y),(tip-d,y+d),(tip-d,y+d*.48),(x,y+d*.48)],f)


def _slots(s,box,models,join,ratio):
    x,y,w,h=box
    if len(models)==1:return [box]
    if len(models)==3:
        if join=='overview':
            d=(h-34)/2; left=(w-44)*.49; rx=x+left+44
            return [(x,y,left,h),(rx,y,w-left-44,d),(rx,y+d+34,w-left-44,d)]
        ww=(w-68)/3
        return [(x+j*(ww+34),y,ww,h) for j in range(3)]
    if join in ('stack','support'):
        gap=54 if join=='support' else 26
        a=(h-gap)*ratio
        if join=='support':
            s.group('linkSurface')
            surface(s,'spread',x+w*.14,y+a+3,w*.72,gap-6,direction='up')
        return [(x,y,w,a),(x,y+a+gap,w,h-a-gap)]
    gap={'transition':102,'exchange':125}.get(join,42)
    ww=(w-gap)*ratio
    if join in ('transition','exchange'):
        s.group('linkAction')
        if join=='transition':_flow(s,x+ww+9,y+h*.52,gap-18,h)
        else:surface(s,'exchange',x+ww+7,y+h*.52-19,gap-14,38,direction='right')
    return [(x,y,ww,h),(x+ww+gap,y,w-ww-gap,h)]


def _stats(s,p,box,alt):
    x,y,w,h=box
    k,d,r,g=ink(s)
    s.group('survey')
    s.box(x,y,w,h,shades(s,'surveyGray'))
    a=p['stats']
    note=p['statNote']
    pad=28
    nw=min(w*.36,max(w*.20,max((width(t,23,False) for t in note.splitlines()),default=0)+14)) if note else 0
    start=x+pad
    total=w-pad*2-nw-(24 if nw else 0)
    if nw:
        nx=start if alt else x+w-pad-nw
        if alt:start+=nw+24
        info=note.splitlines()
        if len(info)>1:
            label(s,nx,y+h*.31,info[0],nw,25,22,True,k,1,'start')
            label(s,nx,y+h*.70,info[1],nw,23,22,False,g,1,'start')
        else:label(s,nx,y+h/2,note,nw,24,22,False,d,2,'start')
    gap=24
    weights=[width(v,35,True)+width(t,26)+18 for v,t in a]
    free=total-sum(weights)-gap*(len(a)-1)
    for j,(val,txt) in enumerate(a):
        ww=weights[j]+free/len(a) if free>=0 else (total-gap*(len(a)-1))*weights[j]/sum(weights)
        cx=start+ww/2
        z=35 if len(a)<4 else 32
        q=width(val,z,True)
        if alt and not note:
            label(s,cx,y+h*.29,val,ww,z,25,True,r,1)
            label(s,cx,y+h*.73,txt,ww,25,22,False,k,1)
        else:
            avail=ww-q-21
            rows,f=wrap(txt,avail,27,22,False,2)
            offset=max(0,(ww-q-17-max(width(t,f) for t in rows))/2)
            label(s,start+offset,y+h*.5,val,q+8,z,z,True,r,1,'start')
            label(s,start+offset+q+17,y+h*.5,txt,avail,f,f,False,k,2,'start')
        start+=ww+gap


def _rail(s,p,box,alt):
    x,y,w,h=box
    k,d,r,g=ink(s)
    if alt:
        s.group('railGround')
        s.box(x,y,w,h,shades(s,'evidenceGround',True))
    pad=25 if alt else 9
    x+=pad; w-=pad*2
    if p['railTitle']:
        s.group('railHead')
        label(s,x+w/2,y+32,p['railTitle'],w,30,24,True,k,1)
        y+=72;h-=72
    data=p['rail']
    plans=[]
    for size in (26,25,24,23,22):
        plans=[]
        try:
            for t in data:
                a,z=wrap(t['title'],w-55,29,24,True,1)
                lines,f=wrap(t['detail'],w,size,size,False,3)
                plans.append((t,z,lines,f,38+(10+f+(len(lines)-1)*round(f*1.36) if lines else 0)))
        except ValueError:continue
        free=h-sum(q[-1] for q in plans)
        if free>=18*(len(data)-1)+8:break
    else:raise ValueError('侧栏内容超限，请精炼说明或减少侧栏条目')
    gap=free/(len(data)-.25)
    top=y+gap*.36
    for j,(t,z,lines,f,height) in enumerate(plans):
        s.group('railItem'+str(j))
        if t['icon']:glyph(s,t['icon'],x+19,top+19,39)
        left=51 if t['icon'] else 0
        s.text(x+left,top+19+z*.36,t['title'],z,k,True)
        for n,line in enumerate(lines):
            s.text(x,top+48+f*.86+n*round(f*1.36),line,f,d)
        top+=gap+height


def _foundation(s,p,box,alt):
    x,y,w,h=box
    k,d,r,g=ink(s)
    s.group('floor')
    surface(s,'terrace',x,y,w,h)
    contents=p['foundation']
    heading=p['foundationTitle']
    boundary=p['basis']
    if heading or boundary:
        contents=[dict(title=heading or boundary,detail=('（'+boundary+'）') if heading and boundary else '',icon='')]+contents
    inner=w-2*min(h*.49,w*.068);col=inner/len(contents)
    for j,t in enumerate(contents):
        cx=x+(w-inner)/2+(j+.5)*col
        s.group('floorItem'+str(j))
        iw=45 if t['icon'] and width(t['title'],25,True)+67<=col and not alt else 0
        names,z=wrap(t['title'],col-iw-14,27,22,True,1)
        rows,b=wrap(t['detail'],col-16,24,22,False,2)
        bh=b+(len(rows)-1)*round(b*1.36) if rows else 0
        space=14 if rows else 0
        require(bh+z+space<=h-28,'底座文字过高，请提炼对应条件')
        cy=y+(h-12)/2-(space+bh)/2
        if iw:glyph(s,t['icon'],cx-(width(t['title'],z,True)+iw)/2+17,cy,36)
        s.text(cx+iw*.5,cy+z*.36,names[0],z,k,True,'middle')
        for i,line in enumerate(rows):
            s.text(cx,cy+z*.5+space+b*.86+i*round(b*1.36),line,b,d,False,'middle')


def _case(s,t,box):
    x,y,w,h=box
    k,d,r,g=ink(s)
    s.group('witness')
    if t['metrics']:
        a=t['metrics']
        left=w*.43 if len(a)<=2 else w*.36
        stack(s,(x+4,y,left-12,h-4),{a:t[a] for a in ('title','detail')},size=26,body=24,align='start',limit=2)
        col=(w-left)/len(a)
        for j,(value,txt) in enumerate(a):
            stack(s,(x+left+j*col+5,y,col-10,h-(35 if t['note'] else 0)),{'title':value,'detail':txt},size=33,body=23,accent=True,limit=2,gap=7)
        if t['note']:label(s,x+left+(w-left)/2,y+h-15,t['note'],w-left,22,22,False,g,1)
    else:
        labelw=width(t['title'],26,True)+30
        caption=x+labelw
        parts=[(t[a],26,True,k) for a in ('benefit','time') if t[a]]
        if t['note']:parts.append((t['note'],23,False,g))
        pos=x+4
        label(s,pos,y+27,t['title'],labelw,26,24,True,k,1,'start')
        if t['detail']:label(s,caption,y+27,t['detail'],w-labelw,25,22,False,d,1,'start')
        pos=caption
        for line,z,b,c in parts:
            room=width(line,z,b)+6
            require(pos+room<=x+w+3,'案例成效及限定需要更多空间')
            label(s,pos,y+h-24,line,room,z,z,b,c,1,'start')
            pos+=room+19


def _constraint(s,t,box):
    x,y,w,h=box
    k,d,r,g=ink(s)
    s.group('guardrail')
    if t['icon']:glyph(s,t['icon'],x+24,y+h/2,44)
    offset=58 if t['icon'] else 5
    tw=width(t['title'],27,True)
    require(tw+offset+8<=w,'约束标题过长，请提炼条件')
    label(s,x+offset,y+h/2,t['title'],tw+8,27,27,True,k,1,'start')
    if t['detail']:
        label(s,x+offset+tw+26,y+h/2,t['detail'],w-tw-offset-28,25,22,False,d,2,'start')

def scene(p,index,profile,alt,fraction,ratio,dense):
    models=p['models']
    page=Canvas(p,index,profile)
    s=page.s
    k,d,r,g=ink(s)
    x,w,top,bottom=page.x,page.w,page.y,page.bottom
    page.footer()
    zones=[]
    owners={}
    def zone(key,box,values,visual=False,gradient=False):
        zones.append(dict(prefix=key,box=list(box),visual=visual,gradient=gradient))
        owners[key]=list(_fields(values))
    if p['stats']:
        bh=91 if dense else 104
        box=(x,top,w,bh)
        _stats(s,p,box,alt)
        zone('survey',box,[p['stats'],p['statNote']])
        top+=bh+(15 if dense else 21)
    mainw=w
    if p['rail']:
        rw=round(fraction*w)
        mainw=w-rw-(27 if dense else 37)
        box=(x+w-rw,top,rw,bottom-top)
        _rail(s,p,box,alt)
        zone('rail',box,[p['railTitle'],p['rail']])
    if p.get('case'):
        ch=(111 if p['case']['metrics'] else 95)+(0 if dense else 7)
        box=(x,bottom-ch,mainw,ch)
        _case(s,p['case'],box)
        zone('witness',box,p['case'])
        bottom-=ch+(7 if dense else 12)
    if p['foundation']:
        fh=(110 if dense else 124)
        n=len(p['foundation'])+bool(p['foundationTitle'] or p['basis'])
        if any('\n' in i['detail'] or width(i['detail'],22)>mainw*.89/n-18 for i in p['foundation']):fh+=27
        box=(x,bottom-fh,mainw,fh)
        _foundation(s,p,box,alt)
        zone('floor',box,[p['foundationTitle'],p['basis'],p['foundation']],True,True)
        bottom-=fh+(13 if dense else 21)
    if p.get('constraint'):
        box=(x,bottom-74,mainw,74)
        _constraint(s,p['constraint'],box)
        zone('guardrail',box,p['constraint'])
        bottom-=80
    h=bottom-top
    require(h>=202,'缺少主图空间，请合并重复条件或分成两页')
    region=(x,top,mainw,h)
    zone('logic',region,[],True,True)
    for j,(m,slot) in enumerate(zip(models,_slots(s,region,models,p['join'],ratio))):
        bx,by,bw,bh=slot
        key='logic'+str(j)+'X'
        if m['heading']:
            s.group(key+'Headline')
            label(s,bx+bw/2,by+22,m['heading'],bw-10,30,24,True,k,1)
            by+=55;bh-=55
        require(bh>=170 and bw>=394,'请扩大主图空间，或减少同页的图组')
        _family(s,m,(bx,by,bw,bh),key,alt)
        zone(key,slot,m,True,True)
    # The evidence manifest comes from the input, not a transcript of the finished picture.
    keep=list(dict.fromkeys(chain.from_iterable(owners.values())))
    keep=[t for t in keep if t]
    spec=dict(mode='+'.join(m['type'] for m in models),items=sum(len(m['items']) for m in models),
              regions=zones,texts=keep,heading=p['title'],source=p['foot'],bindings=owners,lead=p['lead'],
              owners=_bindings(s,models,p),align=_anchors(s),
              join=p['join'],models=[m['type'] for m in models],layouts=[m.get('layout',m['type']) for m in models])
    s.root.set('data-brief',json.dumps(spec,ensure_ascii=False,separators=(',',':')))
    return ET.tostring(s.root,encoding='utf-8')


def variants(p,index,profile,check,report,history=(),limit=2):
    from arrange import choose
    return choose(p,index,profile,check,report,scene,history,limit)
