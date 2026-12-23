"""Align local, verified SVG marks to existing body text without embedding files."""
from collections.abc import Mapping
from hashlib import sha256
from layout import width
from mark_paths import fit_mark
from frame import require


def _touches(a,b):
    return min(a[2],b[2])>max(a[0],b[0]) and min(a[3],b[3])>max(a[1],b[1])


def place_logos(s,labels,assets,*,axis,center,size):
    """labels maps text ID to organization; assets maps name to (SVG bytes, source).
    size is a shared (width, height) or a mapping of every text ID to its own
    slot for optical balance. Both modes preserve the common axis and aspect.
    Call after layout. No change to the sheet if any asset cannot be used.
    """
    require(axis in ('column','row') and labels,'请选择机构列或表头行')
    require(type(center) in (int,float) and 0 < center < (1920 if axis=='column' else 1080),
            '请预留有效的机构对齐轴')
    sizes=size if isinstance(size,Mapping) else dict.fromkeys(labels,size)
    require(set(sizes)==set(labels),'图位须逐一对应全部机构文字ID')
    nodes={n.get('id'):(g,n) for g in s.root.findall('g') if not g.get('id','_').startswith('_')
           for n in g if n.tag=='text' and n.get('id')}
    require(len(set(labels.values()))==len(labels),'同一机构请共用一个标识')
    slots=[];sources={};prepared=[]
    used={e.get('data-logo-sha') for e in s.root.iter() if 'data-logo-sha' in e.attrib}
    for key,name in labels.items():
        dims=sizes[key]
        require(isinstance(dims,(list,tuple)) and len(dims)==2 and
                all(type(v) in (int,float) and 0 < v <= limit for v,limit in zip(dims,(1920,1080))),
                '请预留有效图位 '+key)
        w,h=dims
        require(key in nodes and name in assets and name.strip(),'缺少名称或正式图源，请整组改用文字')
        group,t=nodes[key]
        require(name in t.text,'标识与机构名称不匹配 '+key)
        raw,source=assets[name]
        require(isinstance(source,str) and source.strip(),'需登记标识来源 '+key)
        x,y,z=(float(t.get(k)) for k in ('x','y','font-size'))
        if axis=='column':
            cx,cy=center,y-.34*z
        else:
            factor={'start':.5,'middle':0,'end':-.5}[t.get('text-anchor','start')]
            cx,cy=x+factor*width(t.text,z,t.get('font-weight')=='700'),center
        slot=(cx-w/2,cy-h/2,cx+w/2,cy+h/2)
        require(not any(_touches(slot,other) for other in slots),'相邻标识图位重叠')
        slots.append(slot)
        paths=fit_mark(raw,(slot[0],slot[1],w,h))
        digest=sha256(raw).hexdigest()
        require(digest not in used,'请核对重复标识')
        used.add(digest)
        sources[key]=dict(name=name,source=source,sha256=digest)
        prepared.append((group,key,paths,digest,' '.join(map(str,slot))))
    previous=s.g
    try:
        for group,key,paths,digest,box in prepared:
            s.g=group
            for j,(d,color) in enumerate(paths):
                s.path(d,None,None,color,id=f'{key}_logo_{j}',data_logo_for=key,
                       data_logo_sha=digest,data_logo_box=box,data_logo_axis=axis)
    finally:
        s.g=previous
    return sources


def audit_logos(root,items):
    """Measure the entire mark, including separate paths. Do not infer authenticity."""
    by_id={m['key']:m for m in items}
    parts={}
    for e in root.iter():
        key=e.get('data-logo-for')
        if key is None:continue
        obj=by_id.get(e.get('id'))
        require(obj and obj['kind']=='path','标识缺少独立路径')
        parts.setdefault(key,[]).append((obj,e))
    if not parts:return
    slots=[];seen=set();lane=None
    for key,paths in parts.items():
        label=by_id.get(key)
        require(label and label['kind']=='text' and not label['id'].startswith('_'),'缺少机构名称 '+key)
        marks={(e.get('data-logo-sha'),e.get('data-logo-axis'),e.get('data-logo-box')) for _,e in paths}
        require(len(marks)==1,'标识路径分组不一致')
        digest,axis,raw=marks.pop()
        require(digest and digest not in seen and axis in ('column','row') and raw,'请检查重复标识和对齐方向')
        seen.add(digest)
        box=list(map(float,raw.split()))
        l,t,r,b=box
        require(0<=l<r<=1920 and 0<=t<b<=1080,'标识图位越界')
        shared=0 if axis=='column' else 1
        across=1-shared
        mid=[(l+r)/2,(t+b)/2]
        if lane is None:lane=(axis,mid[shared])
        require(lane[0]==axis and abs(mid[shared]-lane[1])<.1,'标识没有共用对齐轴')
        bounds=label['box']
        require(bounds[across]<=mid[across]<=bounds[across+2],'标识与对应行列错位 '+key)
        require(not any(_touches(box,other) for other in slots),'机构图位重叠')
        slots.append(box)
        for obj,_ in paths:
            x,y,u,v=obj['box']
            require(obj['id']==label['id'] and l-.1<=x<u<=r+.1 and t-.1<=y<v<=b+.1,'标识超出预留图位 '+key)
        for m in items:
            if m['kind']=='text':
                require(not _touches(box,m['box']),'标识图位与文字重叠 '+m['key'])
        label['logo_sha256']=digest
