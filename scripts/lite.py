"""Build editable PPTX slides from the Sheet SVG dialect with Python alone.

Use export([Path("page.svg")], Path("out.pptx")). No rasterizing, network,
native libraries, installed fonts, Office or other skill modules required.
This writer checks package structure, not text metrics or visual fidelity.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import unicodedata
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

BASE = 'http://schemas.openxmlformats.org/'
NS = {'p': BASE+'presentationml/2006/main', 'a': BASE+'drawingml/2006/main',
      'r': BASE+'officeDocument/2006/relationships'}
DECL = {'xmlns:'+k:v for k,v in NS.items()}
SIZE = (1920, 1080)


def require(value, message):
    if not value:
        raise ValueError(message)


def add(parent, tag, **attrs):
    return ET.SubElement(parent, tag, {k:str(v) for k,v in attrs.items()})


def px(value):
    n = float(str(value).removesuffix('px'))
    require(math.isfinite(n) and abs(n) < 1e6, 'Invalid SVG coordinate')
    return n


def unit(s):
    s = str(s)
    n = px(s.removesuffix('%')) / (100 if s.endswith('%') else 1)
    require(0 <= n <= 1, 'Invalid gradient or opacity')
    return n


def emu(v):
    return round(6350 * v)  # 1920 x 1080 logical pixels, 13 1/3 x 7 1/2 in.


def envelope(points):
    x,y = zip(*points)
    return min(x), min(y), max(.001,max(x)-min(x)), max(.001,max(y)-min(y))


def arc(start, end, rx, ry, rotation, large, sweep):
    """SVG endpoint arc to cubic segments of at most 90 degrees."""
    require(large in (0,1) and sweep in (0,1) and min(rx,ry) >= 0, 'Bad arc')
    if start == end:
        return []
    if not rx or not ry:
        return [('lnTo', [end])]
    phi = math.radians(rotation)
    c,s = math.cos(phi), math.sin(phi)
    x,y = ((a-b)/2 for a,b in zip(start,end))
    u,v = (c*x+s*y)/rx, (c*y-s*x)/ry
    scale = max(1,math.hypot(u,v))
    rx,ry,u,v = rx*scale,ry*scale,u/scale,v/scale
    t = math.sqrt(max(0,1/(u*u+v*v)-1)) * (-1 if large == sweep else 1)
    cx,cy = t*v,-t*u
    begin = math.atan2(v-cy,u-cx)
    span = (math.atan2(-v-cy,-u-cx) - begin) % math.tau
    if not sweep:
        span -= math.tau
    count = max(1,math.ceil(abs(span)/(math.pi/2)))
    step = span/count
    k = 4/3*math.tan(step/4)

    def point(a, offset=0):
        X = rx*(cx+math.cos(a)-offset*math.sin(a))
        Y = ry*(cy+math.sin(a)+offset*math.cos(a))
        return start[0]-x+c*X-s*Y, start[1]-y+s*X+c*Y

    result = []
    for i in range(count):
        a = begin+i*step
        b = a+step
        result.append(('cubicBezTo',[point(a,k),point(b,-k),end if i+1==count else point(b)]))
    return result


TOKEN = re.compile(r'[a-zA-Z]|[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?')


def trace(d):
    """Turn relative and implicit SVG commands into absolute DrawingML points."""
    tokens = TOKEN.findall(d)
    require(not TOKEN.sub('',d).strip(' \r\n\t,') and tokens and tokens[0] in ('M','m'),
            'Invalid SVG path')
    arity = {'M':2,'L':2,'H':1,'V':1,'C':6,'S':4,'Q':4,'T':2,'A':7,'Z':0}
    result, i, cmd = [], 0, ''
    first = here = (0.,0.)
    previous, control = '', here
    while i < len(tokens):
        if tokens[i].isalpha():
            cmd = tokens[i]
            i += 1
        kind = cmd.upper()
        require(kind in arity and i+arity[kind] <= len(tokens), 'Unsupported or truncated path: '+cmd)
        args = list(map(px, tokens[i:i+arity[kind]]))
        i += len(args)
        dx,dy = here if cmd.islower() else (0,0)
        end = here
        if kind == 'Z':
            result.append(('close',[]))
            end,cmd = first,''
        elif kind == 'A':
            end = (args[-2]+dx,args[-1]+dy)
            result.extend(arc(here,end,*args[:5]))
        elif kind in ('H','V'):
            end = (args[0]+dx,here[1]) if kind=='H' else (here[0],args[0]+dy)
            result.append(('lnTo',[end]))
        else:
            pts = [(x+dx,y+dy) for x,y in zip(args[::2],args[1::2])]
            end = pts[-1]
            if kind in ('S','T'):
                match = previous in (('C','S') if kind=='S' else ('Q','T'))
                pts.insert(0,tuple(2*a-b for a,b in zip(here,control)) if match else here)
            if kind == 'M':
                first,cmd = end,('l' if cmd=='m' else 'L')
                result.append(('moveTo',pts))
            else:
                result.append(({1:'lnTo',2:'quadBezTo',3:'cubicBezTo'}[len(pts)],pts))
                if len(pts)>1:
                    control = pts[-2]
        here,previous = end,kind
    require(any(op not in ('moveTo','close') for op,_ in result), 'Empty path')
    return result


def curve_bounds(segments):
    """Evaluate internal extrema, not off-curve handles, for gradient bounds."""
    points = []
    for op,pts in segments:
        if op=='close':
            here = first
            continue
        if op=='moveTo':
            first = pts[0]
        elif len(pts)>1:
            # Solve the derivative of the Bézier curve along each axis.
            controls = [here]+pts
            for values in zip(*controls):
                delta = [b-a for a,b in zip(values,values[1:])]
                a = delta[0]-2*delta[1]+delta[2] if len(delta)==3 else 0
                b = (delta[1]-delta[0])*(len(delta)-1)
                c = delta[0]
                discriminant = b*b-4*a*c
                if abs(a)<1e-12:
                    roots = [] if not b else [-c/b]
                elif discriminant>=0:
                    roots = [(-b+sign*math.sqrt(discriminant))/(2*a) for sign in (-1,1)]
                else:
                    roots = []
                for t in roots:
                    if 0<t<1:
                        q = controls
                        while len(q)>1:
                            q = [tuple((1-t)*x+t*y for x,y in zip(p,r)) for p,r in zip(q,q[1:])]
                        points.append(q[0])
        here = pts[-1]
        points.append(here)
    return envelope(points)


def color(parent, value, opacity=1):
    value = {'white':'#FFFFFF','black':'#000000'}.get(value,value)
    require(re.fullmatch(r'#(?:[0-9a-fA-F]{3}){1,2}',value), 'Unsupported color '+value)
    v = value[1:] if len(value)==7 else ''.join(ch*2 for ch in value[1:])
    node = add(parent,'a:srgbClr',val=v.upper())
    if opacity < 1:
        add(node,'a:alpha',val=round(opacity*100000))


def fill(parent, attrs, gradients, key='fill'):
    name = attrs.get(key, 'black' if key=='fill' else 'none')
    if name=='none':
        add(parent,'a:noFill')
        return
    opacity = unit(attrs.get('opacity',1))*unit(attrs.get(key+'-opacity',1))
    ref = re.fullmatch(r'url\(#([\w-]+)\)',name)
    if not ref:
        color(add(parent,'a:solidFill'),name,opacity)
        return
    require(ref[1] in gradients, 'Undefined gradient '+name)
    source = gradients[ref[1]]
    axis = tuple(unit(source.get(k,d)) for k,d in zip(('x1','y1','x2','y2'),(0,0,1,0)))
    angles = {(0,0,1,0):0,(1,0,0,0):180,(0,0,0,1):90,(0,1,0,0):270,
              (0,0,1,1):45,(1,0,0,1):135,(1,1,0,0):225,(0,1,1,0):315}
    require(axis in angles and len(source)>=2,'Unsupported gradient direction or stops')
    g = add(parent,'a:gradFill',rotWithShape=1)
    stops,prev = add(g,'a:gsLst'),0
    for stop in source:
        pos = unit(stop.attrib['offset'])
        require(pos>=prev,'Gradient stops out of order')
        color(add(stops,'a:gs',pos=round(pos*100000)),stop.attrib['stop-color'],
              opacity*unit(stop.get('stop-opacity',1)))
        prev = pos
    add(g,'a:lin',ang=angles[axis]*60000,scaled=1)


def outline(parent, attrs, gradients):
    width = px(attrs.get('stroke-width',1))
    cap = {'butt':'flat','round':'rnd','square':'sq'}.get(attrs.get('stroke-linecap','butt'))
    join = attrs.get('stroke-linejoin','miter')
    require(width>0 and cap and join in ('round','bevel','miter'),'Invalid line style')
    line = add(parent,'a:ln',w=emu(width),cap=cap)
    fill(line,attrs,gradients,'stroke')
    dash = attrs.get('stroke-dasharray','none')
    if dash!='none':
        vals = [round(px(t)*100000/width) for t in re.split(r'[\s,]+',dash.strip())]
        require(min(vals)>0,'Invalid dash length')
        if len(vals)%2:
            vals *= 2
        seq = add(line,'a:custDash')
        for d,s in zip(vals[::2],vals[1::2]):
            add(seq,'a:ds',d=d,sp=s)
    add(line,'a:'+join,**({'lim':400000} if join=='miter' else {}))


def transform(parent, box, group=False, **flips):
    tr = add(parent,'a:xfrm',**flips)
    x,y,w,h = map(emu,box)
    add(tr,'a:off',x=x,y=y)
    add(tr,'a:ext',cx=w,cy=h)
    if group:
        add(tr,'a:chOff',x=x,y=y)
        add(tr,'a:chExt',cx=w,cy=h)


def textbox(shape, props, attrs, value, gradients):
    require(value and value.strip() and '\n' not in value and attrs.get('stroke','none')=='none'
            and attrs.get('fill')!='none','Expected one line of visible unstroked text')
    value = re.sub(r'[ \t\r]+',' ',value).strip(' ')
    z,space = px(attrs['font-size']),px(attrs.get('letter-spacing',0))
    require(2<=z<=800,'Invalid type size')
    a = attrs.get('text-anchor','start')
    require(a in ('start','middle','end'),'Invalid text anchor')
    align,factor = {'start':('l',0),'middle':('ctr',.5),'end':('r',1)}[a]
    # Only the frame is estimated. No wrapping, shrinking or text rasterization.
    width = sum(1 if unicodedata.east_asian_width(t) in 'WF' else .58 for t in value)*z
    width = max(z/3,width+space*(len(value)-1)+3)
    box = px(attrs.get('x',0))-factor*width,px(attrs.get('y',0))-1.06*z,width,1.4*z
    transform(props,box)
    add(props,'a:noFill')
    add(add(props,'a:ln'),'a:noFill')
    body = add(shape,'p:txBody')
    add(add(body,'a:bodyPr',anchor='ctr',wrap='none',lIns=0,rIns=0,tIns=0,bIns=0),'a:noAutofit')
    add(body,'a:lstStyle')
    p = add(body,'a:p')
    pp = add(p,'a:pPr',algn=align)
    for tag in ('a:spcBef','a:spcAft'):
        add(add(pp,tag),'a:spcPts',val=0)
    add(pp,'a:buNone')
    run = add(p,'a:r')
    weight = attrs.get('font-weight','400')
    bold = int({'bold':'700','normal':'400'}.get(weight,weight)) >= 600
    rp = add(run,'a:rPr',sz=round(50*z),b=int(bold),spc=round(50*space),lang='zh-CN')
    fill(rp,attrs,gradients)
    fonts = [s.strip(' "\'') for s in attrs.get('font-family','Arial, Microsoft YaHei').split(',')]
    for tag,font in [('latin',fonts[0]),('ea',fonts[-1])]:
        add(rp,'a:'+tag,typeface=font)
    add(run,'a:t').text = value
    return box


def geometry(tag, a):
    def at(*keys):
        return tuple(px(a.get(k,0)) for k in keys)
    if tag=='line':
        x,y,u,v = at('x1','y1','x2','y2')
        return 'line',(min(x,u),min(y,v),abs(x-u),abs(y-v)),None
    if tag in ('ellipse','circle'):
        x,y,rx,ry = at('cx','cy','rx','ry')
        if tag=='circle':
            rx=ry=px(a['r'])
        require(min(rx,ry)>0,'Invalid radius')
        return 'ellipse',(x-rx,y-ry,2*rx,2*ry),None
    if tag=='rect':
        x,y,w,h = at('x','y','width','height')
        rx = min(w/2,px(a.get('rx',a.get('ry',0))))
        ry = min(h/2,px(a.get('ry',a.get('rx',0))))
        require(min(w,h)>0 and min(rx,ry)>=0,'Invalid rectangle')
        if not rx or not ry:
            return 'rect',(x,y,w,h),None
        ar = f'a{rx} {ry} 0 0 1 '
        d = (f'M{x+rx} {y}H{x+w-rx}{ar}{rx} {ry}V{y+h-ry}{ar}{-rx} {ry}'
             f'H{x+rx}{ar}{-rx} {-ry}V{y+ry}{ar}{rx} {-ry}Z')
    elif tag in ('polygon','polyline'):
        require(not re.search('[a-df-zA-DF-Z]',a['points']),'Invalid polygon')
        d = 'M'+a['points']+('Z' if tag=='polygon' else '')
    else:
        require(tag=='path','Unsupported SVG object '+tag)
        d = a['d']
    segments = trace(d)
    return 'freeform',curve_bounds(segments),segments


def vector(props, attrs, tag, gradients):
    kind,box,segments = geometry(tag,attrs)
    flips = {}
    if kind=='line':
        for axis,flip in [('x','flipH'),('y','flipV')]:
            if px(attrs.get(axis+'1',0))>px(attrs.get(axis+'2',0)):
                flips[flip]=1
    transform(props,box,**flips)
    if not segments:
        add(add(props,'a:prstGeom',prst=kind),'a:avLst')
    else:
        geom = add(props,'a:custGeom')
        for t in ('avLst','gdLst','ahLst','cxnLst'):
            add(geom,'a:'+t)
        add(geom,'a:rect',l='l',t='t',r='r',b='b')
        x,y,w,h = box
        path = add(add(geom,'a:pathLst'),'a:path',w=emu(w),h=emu(h),
                   fill='none' if attrs.get('fill')=='none' else 'norm',
                   stroke=int(attrs.get('stroke','none')!='none'))
        for op,points in segments:
            segment = add(path,'a:'+op)
            for u,v in points:
                add(segment,'a:pt',x=emu(u-x),y=emu(v-y))
    if kind!='line':
        fill(props,attrs,gradients)
    outline(props,attrs,gradients)
    return box


STYLE = set(('fill fill-opacity stroke stroke-opacity stroke-width stroke-linecap stroke-linejoin '
             'stroke-dasharray font-family font-size font-weight letter-spacing text-anchor').split())
GEOM = set('opacity x y x1 y1 x2 y2 cx cy r rx ry width height d points'.split())


def check_attrs(el,allowed):
    unknown = {k for k in el.attrib if not k.startswith('data-') and k not in allowed}
    require(not unknown,'Unsupported attributes on '+el.tag+': '+', '.join(sorted(unknown)))


def parse(raw):
    require(len(raw)<16_000_000 and b'<!' not in raw and b'\0' not in raw,'Unsafe or oversized SVG')
    root = ET.fromstring(raw.decode('utf-8-sig'))
    ids = set()
    for el in root.iter():
        el.tag = el.tag.removeprefix('{http://www.w3.org/2000/svg}')
        key = el.get('id')
        if key is not None:
            require(key and key not in ids,'Duplicate SVG id '+key)
            ids.add(key)
    check_attrs(root,STYLE|{'width','height','viewBox','version','id'})
    require(root.tag=='svg' and tuple(px(root.get(k,v)) for k,v in zip(('width','height'),SIZE))==SIZE
            and root.get('viewBox','').split()==['0','0','1920','1080'],'Expected 1920x1080 Sheet SVG')
    gradients = {}
    for defs in root.findall('defs'):
        check_attrs(defs,{'id'})
        for g in defs:
            check_attrs(g,{'id','x1','x2','y1','y2','gradientUnits'})
            require(g.tag=='linearGradient' and g.get('id') and
                    g.get('gradientUnits','objectBoundingBox')=='objectBoundingBox','Bad gradient')
            for stop in g:
                check_attrs(stop,{'offset','stop-color','stop-opacity'})
                require(stop.tag=='stop' and not len(stop),'Unexpected gradient child')
            gradients[g.get('id')] = g
    return root,gradients


def tree(doc):
    shapes = add(add(doc,'p:cSld'),'p:spTree')
    nv = add(shapes,'p:nvGrpSpPr')
    add(nv,'p:cNvPr',id=1,name='')
    add(nv,'p:cNvGrpSpPr')
    add(nv,'p:nvPr')
    add(shapes,'p:grpSpPr')
    return shapes


def slide(raw):
    root,gradients = parse(raw)
    doc = ET.Element('p:sld',DECL)
    index = [1]
    primitives = 0
    text_count = groups = 0

    def place(parent, elements, inherited, depth):
        nonlocal text_count,groups,primitives
        require(depth<32,'Group nesting too deep')
        boxes,ports,links = [],{},[]
        for el in elements:
            tag = el.tag
            if tag=='defs' and depth==0:
                continue
            require(tag!='image','照片及图源备注需要增强模式，请安装增强依赖并通过 ppt.py export 导出。')
            group = tag=='g'
            check_attrs(el,STYLE|{'id'}|(set() if group else GEOM))
            attrs = {**inherited,**el.attrib}
            index[0]+=1
            require(index[0]<=10000,'Too many drawing objects')
            name = el.get('id',f'{tag} {index[0]}')
            form = 'GrpSp' if group else 'CxnSp' if tag=='line' else 'Sp'
            obj = add(parent,'p:'+form[0].lower()+form[1:])
            nv = add(obj,'p:nv'+form+'Pr')
            add(nv,'p:cNvPr',id=index[0],name=name)
            meta = add(nv,'p:cNv'+form+'Pr')
            add(nv,'p:nvPr')
            props = add(obj,'p:grpSpPr' if group else 'p:spPr')
            if group:
                nested = place(obj,el,{k:v for k,v in attrs.items() if k in STYLE},depth+1)
                if not nested:
                    parent.remove(obj)
                    continue
                box = envelope(p for x,y,w,h in nested for p in ((x,y),(x+w,y+h)))
                transform(props,box,group=True)
                groups += 1
            else:
                primitives += 1
                require(not len(el),'Nested SVG primitive '+name)
                if tag=='text':
                    meta.set('txBox','1')
                    box = textbox(obj,props,attrs,el.text,gradients)
                    text_count += 1
                else:
                    box = vector(props,attrs,tag,gradients)
                if tag=='rect' and not attrs.get('rx') and not attrs.get('ry'):
                    ports[name] = (index[0],box)
                if 'data-from' in attrs or 'data-to' in attrs:
                    require(tag=='line','Port declaration on non-line')
                    links.append((meta,attrs))
            boxes.append(box)
        for meta,a in links:
            require(a.get('data-from')!=a.get('data-to'),'Invalid connection')
            for i,ref,tag in [('1',a.get('data-from'),'stCxn'),('2',a.get('data-to'),'endCxn')]:
                require(ref in ports,'Connection must use rectangles from the same group')
                target,(x,y,w,h) = ports[ref]
                sides = [(x+w/2,y),(x,y+h/2),(x+w/2,y+h),(x+w,y+h/2)]
                point = px(a.get('x'+i,0)),px(a.get('y'+i,0))
                hits = [j for j,p in enumerate(sides) if math.dist(p,point)<.0001]
                require(len(hits)==1,'Connector misses port')
                add(meta,'a:'+tag,id=target,idx=hits[0])
        return boxes

    require(place(tree(doc),root,{k:v for k,v in root.attrib.items() if k in STYLE},0),'Empty SVG')
    add(add(doc,'p:clrMapOvr'),'a:masterClrMapping')
    return doc,dict(groups=groups,texts=text_count,objects=primitives,
                    source_sha256=hashlib.sha256(raw).hexdigest())


def theme():
    doc = ET.Element('a:theme',DECL|{'name':'Universal'})
    el = add(doc,'a:themeElements')
    colors = add(el,'a:clrScheme',name='Universal')
    for name,value in zip('dk1 lt1 dk2 lt2 accent1 accent2 accent3 accent4 accent5 accent6 hlink folHlink'.split(),
                          '000000 FFFFFF 153D69 F2F2F2 185797 C7000B 076D77 3C79BB 73BDBE 9EBFDF 0563C1 954F72'.split()):
        color(add(colors,'a:'+name),'#'+value)
    fonts = add(el,'a:fontScheme',name='Universal')
    for name in ('majorFont','minorFont'):
        f = add(fonts,'a:'+name)
        for key,font in [('latin','Arial'),('ea','Microsoft YaHei'),('cs','Arial')]:
            add(f,'a:'+key,typeface=font)
    styles = add(el,'a:fmtScheme',name='Universal')
    for kind in ('fillStyleLst','lnStyleLst','effectStyleLst','bgFillStyleLst'):
        seq = add(styles,'a:'+kind)
        for i in range(3):
            if kind=='effectStyleLst':
                add(add(seq,'a:effectStyle'),'a:effectLst')
            else:
                node = add(seq,'a:ln',w=6350*(i+1)) if kind=='lnStyleLst' else seq
                add(add(node,'a:solidFill'),'a:schemeClr',val='phClr')
    return doc


def package(slides):
    parts = {}
    types = ET.Element('Types',xmlns=BASE+'package/2006/content-types')
    add(types,'Default',Extension='rels',ContentType='application/vnd.openxmlformats-package.relationships+xml')
    add(types,'Default',Extension='xml',ContentType='application/xml')

    def part(name,kind,root):
        parts['ppt/'+name+'.xml'] = root
        mime = 'theme' if kind=='theme' else 'presentationml.'+kind
        add(types,'Override',PartName='/ppt/'+name+'.xml',
            ContentType='application/vnd.openxmlformats-officedocument.'+mime+'+xml')

    def rels(path,*links):
        rel = ET.Element('Relationships',xmlns=BASE+'package/2006/relationships')
        for i,(kind,target) in enumerate(links,1):
            add(rel,'Relationship',Id=f'rId{i}',Type=NS['r']+'/'+kind,Target=target+'.xml')
        parts[path+'.rels'] = rel

    parts['[Content_Types].xml'] = types
    rels('_rels/',('officeDocument','ppt/presentation'))
    p = ET.Element('p:presentation',DECL)
    part('presentation','presentation.main',p)
    master,layout = 'slideMasters/slideMaster1','slideLayouts/slideLayout1'
    add(add(p,'p:sldMasterIdLst'),'p:sldMasterId',id=2147483648,**{'r:id':'rId1'})
    ids = add(p,'p:sldIdLst')
    add(p,'p:sldSz',cx=emu(1920),cy=emu(1080))
    add(p,'p:notesSz',cx=6858000,cy=9144000)
    links = [('slideMaster',master)]
    for i,doc in enumerate(slides,1):
        name = f'slides/slide{i}'
        part(name,'slide',doc)
        links.append(('slide',name))
        add(ids,'p:sldId',id=255+i,**{'r:id':f'rId{i+1}'})
        rels(f'ppt/slides/_rels/slide{i}.xml',('slideLayout','../'+layout))
    rels('ppt/_rels/presentation.xml',*links)
    m = ET.Element('p:sldMaster',DECL)
    part(master,'slideMaster',m)
    tree(m)
    add(m,'p:clrMap',bg1='lt1',tx1='dk1',bg2='lt2',tx2='dk2',hlink='hlink',folHlink='folHlink',
        **{f'accent{i}':f'accent{i}' for i in range(1,7)})
    add(add(m,'p:sldLayoutIdLst'),'p:sldLayoutId',id=2147483649,**{'r:id':'rId1'})
    rels('ppt/slideMasters/_rels/slideMaster1.xml',('slideLayout','../'+layout),('theme','../theme/theme1'))
    l = ET.Element('p:sldLayout',DECL|{'type':'blank','preserve':'1'})
    part(layout,'slideLayout',l)
    tree(l)
    add(add(l,'p:clrMapOvr'),'a:masterClrMapping')
    rels('ppt/slideLayouts/_rels/slideLayout1.xml',('slideMaster','../'+master))
    part('theme/theme1','theme',theme())
    buf = BytesIO()
    with ZipFile(buf,'w',compression=ZIP_DEFLATED) as z:
        for key,doc in parts.items():
            z.writestr(key,ET.tostring(doc,encoding='utf-8',xml_declaration=True))
    return buf.getvalue()


def export(svgs, output):
    """Create a fresh local PPTX. Validate the entire input before opening output."""
    target = Path(output)
    require(target.suffix.lower()=='.pptx','Choose a .pptx output')
    if target.exists():
        raise FileExistsError(target)
    slides,pages = [],[]
    for file in svgs:
        try:
            doc,stats = slide(Path(file).read_bytes())
        except (ET.ParseError,KeyError,ValueError,OverflowError) as exc:
            raise ValueError(f'{file}: {exc}') from exc
        slides.append(doc)
        pages.append(stats)
    require(slides,'Provide one or more Sheet SVG paths')
    data = package(slides)
    with ZipFile(BytesIO(data)) as z:
        require(z.testzip() is None,'Damaged PPTX package')
        for name in z.namelist():
            doc = ET.fromstring(z.read(name))
            if name.startswith('ppt/slides/slide'):
                keys = [n.get('id') for n in doc.findall('.//p:cNvPr',NS)]
                require(len(keys)==len(set(keys)),'Duplicate shape IDs')
                i = int(Path(name).stem[5:])-1
                require(len(doc.findall('.//a:t',NS))==pages[i]['texts'],'Lost text')
                require(len(keys)==pages[i]['objects']+pages[i]['groups']+1,'Lost objects')
    target.parent.mkdir(parents=True,exist_ok=True)
    with target.open('xb') as out:
        out.write(data)
    return dict(mode='lite',pages=pages,sha256=hashlib.sha256(data).hexdigest(),
                checks='zip+xml+shape-ids+text-count',text_metrics='estimated',visual_review='pending')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('svgs',nargs='+',type=Path)
    parser.add_argument('-o','--output',required=True,type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(export(args.svgs,args.output),indent=2))
    except (OSError,ValueError) as exc:
        parser.error(str(exc))
