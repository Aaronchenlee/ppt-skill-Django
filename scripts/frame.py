"""Shared checks and deterministic serialization, including standard-library mode."""
import hashlib, json, re
from pathlib import Path
from xml.etree.ElementTree import fromstring

def sha(data):return hashlib.sha256(data).hexdigest()
def digest(path):return sha(Path(path).read_bytes())
def canonical(obj):return json.dumps(obj,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':')).encode()
def sig(obj):return sha(canonical(obj))
def dump(p,obj):Path(p).write_bytes(canonical(obj))
def load(p):
    def unique(pairs):
        data=dict(pairs);require(len(data)==len(pairs),'repeated JSON key');return data
    return json.loads(Path(p).read_text(encoding='utf-8-sig'),object_pairs_hook=unique)
def require(b,message):
    if not b:raise ValueError(message)
def guard(svg):
    require(b"<!" not in svg and b"<?" not in svg,"unsafe XML")
    require(len(svg)<32*1024*1024 and b"\x00" not in svg,"invalid/oversized SVG")
    root=fromstring(svg)
    require(root.tag=='{http://www.w3.org/2000/svg}svg' and root.get('viewBox')=='0 0 1920 1080','SVG frame')
    tags='svg defs linearGradient stop g rect circle ellipse line path polygon polyline text'.split()
    ids=set()
    require(root.get('width')=='1920' and root.get('height')=='1080','unexpected size')
    require(all(x.tag.split('}')[-1] in ('defs','g') for x in root),'wrap objects in groups')
    require(all(g.get('id') for g in root.findall('{*}g')),'missing group name')
    # Only direct body pictures can opt into the inert inline-data subset.
    photos={e for g in root.findall('{*}g') if not g.get('id').startswith('_')
            for e in g.findall('{*}image')}
    for n in root.iter():
        tag=n.tag.split('}')[-1]
        if tag=='image':
            from photo_evidence import decode
            require(n in photos and n.get('id') not in ids,'unbound or duplicate photo')
            decode(n)
            ids.add(n.get('id'))
            continue
        require(tag in tags,'unsupported SVG tag '+tag)
        for k,v in n.attrib.items():
            k=k.split('}')[-1].lower()
            require(not k.startswith('on') and k not in ['style','href','transform','src','visibility','display'] and ('url' not in v.lower() or re.fullmatch(r'url\(#[\w-]+\)',v)),'external / hidden SVG content')
            if k=='id':
                require(v not in ids and re.fullmatch('[A-Za-z_][A-Za-z0-9_-]*',v),'duplicate/invalid id');ids.add(v)
            if k.endswith('opacity'):require(.12<=float(v)<=1,'invisible object')
        if tag=='text':
            require(float(n.get('font-size','0'))>=18 and n.text and n.text.strip(),'empty/tiny text')
            require(n.get('fill')!='none','invisible text')
    return root

def estimate(svg):
    """Approximate only. This never produces PNG bytes or a measured quality verdict."""
    from lite import geometry
    from layout import width
    root=guard(svg)
    marks, problems, labels = [], [], []
    for group in root.findall('{*}g'):
        for e in group:
            a=e.attrib
            key=a.get('id','auto'+str(len(marks)))
            name=e.tag.split('}')[-1]
            z=float(a.get('font-size',0))
            if name=='image':
                x,y,w,h=(float(a[k]) for k in ('x','y','width','height'))
                box=[x,y,x+w,y+h]
            elif name=='text':
                x,y=float(a['x']),float(a['y'])
                bold=a.get('font-weight') in ('bold','600','700','800','900')
                w=width(e.text,z,bold)+float(a.get('letter-spacing',0))*(len(e.text)-1)
                x-=w*{'start':0,'middle':.5,'end':1}[a.get('text-anchor','start')]
                box=[x,y-.88*z,x+w,y+.18*z]
                for older,(l,t,r,b) in labels:
                    if min(r,box[2])-max(l,box[0])>2 and min(b,box[3])-max(t,box[1])>2:
                        problems.append(['estimated_overlap',older,key])
                labels.append((key,box))
            else:
                _,(x,y,w,h),_=geometry(name,a)
                box=[x,y,x+w,y+h]
            if box[0]<-1 or box[1]<-1 or box[2]>1921 or box[3]>1081:
                problems.append(['estimated_overflow',key,box])
            marks.append(dict(id=group.get('id'),key=key,kind=name,s=e.text or '',z=z,box=box))
    require(0<len(marks)<5000,'empty or oversized scene')
    if b'data-flow-' in svg:
        from flow import validate
        validate(svg,marks)
    return marks,problems


def measure(svg):
    from layout import _faces
    if not _faces['estimated']:
        try:
            from proof import Press
            import native
        except ImportError:
            return estimate(svg)
        with Press() as p:
            return p.draw(svg)[2:]
    return estimate(svg)

def spacing_alerts(marks,svg):
    """Estimate exposure to office suites adding space at CJK/number boundaries."""
    labels = [m for m in marks if m['kind']=='text']
    change = re.compile(r'(?<=[\u3400-\u9fff])(?=[A-Za-z0-9])|(?<=[A-Za-z0-9])(?=[\u3400-\u9fff])')
    elements=[e for g in guard(svg).findall('{*}g') for e in g]
    anchors={m['key']:e.get('text-anchor','start') for m,e in zip(marks,elements) if m['kind']=='text'}
    alerts = []
    for m in labels:
        allowance = .25*m['z']*len(change.findall(m['s']))
        if not allowance: continue
        x,y,r,b = m['box']
        leftgap,rightgap = x,1920-r
        for other in labels:
            if m is other: continue
            left,top,right,bottom = other['box']
            if min(bottom,b)-max(top,y)>min(bottom-top,b-y)*.3:
                if left>=r:rightgap=min(rightgap,left-r)
                if right<=x:leftgap=min(leftgap,x-right)
        anchor=anchors[m['key']]
        gap={'start':rightgap,'end':leftgap,'middle':2*min(leftgap,rightgap)}[anchor]
        if gap<allowance:
            alerts.append([m['key'],'mix_spacing'])
    return alerts
