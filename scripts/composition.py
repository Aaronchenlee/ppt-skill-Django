"""Read a diagram against the author's decision questions, without copy quotas.

The measurements compare two readings of the SAME material. They do not
predict quality, recommend filler or turn whitespace into a failure.
"""
from collections import defaultdict
from math import hypot
import re
import unicodedata

from frame import require
from speech import presentation


def _literal(t):
    # Preserve operators, minus signs, units and qualifications. An ordinary
    # token search can confuse "<" with "≤", 5% with 15% or a loss with a gain.
    return re.sub(r'\s+', '', unicodedata.normalize('NFC', t))


def body_text(marks):
    return [m for m in marks if m['kind']=='text' and not m['id'].startswith('_')]


def check_evidence(plan, marks):
    """Optional exact bindings for wording which must survive both layouts."""
    by_key={m['key']:m for m in body_text(marks)}
    _subheads(plan,by_key)
    logos={key for key,m in by_key.items() if 'logo_sha256' in m}
    if logos:
        require(logos==set(plan.get('logo_sources',{})),'请核对整组机构与标识来源')
    for key in logos:
        m=by_key[key]
        asset=plan['logo_sources'][key]
        require(asset.get('sha256')==m['logo_sha256'] and asset.get('name')
                and asset['name'] in m['s'] and str(asset.get('source') or '').strip(),
                '请核对机构与标识来源 '+key)
    for q in plan['questions']:
        if 'evidence' not in q:continue
        evidence=q['evidence']
        require(isinstance(evidence,dict) and evidence,'需列明要保留的正文证据 '+q['id'])
        for key,value in evidence.items():
            require(isinstance(value,str) and _literal(value) and isinstance(key,str)
                    and not re.fullmatch(r'auto\d+',key),'请使用固定图元ID及可见原词')
            m=by_key.get(key)
            require(m is not None and m['id'] in q['groups'],
                    f"{q['id']} 正文依据未出现在指定业务组 {key}")
            require(_literal(value)==_literal(m['s']),
                    f"{q['id']} 关键表述不符，请检查范围、正负号、单位或权限 {key}")


def _subheads(plan,by_key):
    """Return the visible title and its own support together for human reading."""
    claims=plan.get('subheads',{})
    require(isinstance(claims,dict),'小标题与正文请按文字ID登记')
    review=[]
    for key,ids in claims.items():
        require(isinstance(ids,list) and ids and all(isinstance(i,str) for i in ids)
                and len(ids)==len(set(ids)) and not set(ids).intersection(claims),
                '请用独立的正文证据核对小标题 '+key)
        require(all(i in by_key and not re.fullmatch(r'auto\d+',i) for i in [key,*ids]),
                '小标题或正文依据未出现在图中 '+key)
        title=by_key[key]
        support=[by_key[i] for i in ids]
        for t in support:
            require(any({title['id'],t['id']}<=set(u['groups']) for u in plan['units']),
                    '小标题与依据不在同一主图 '+key)
        review.append(dict(key=key,title=title['s'],support=[t['s'] for t in support],
                           same_as_body=any(_literal(t['s'])==_literal(title['s']) for t in support)))
    return review


def box_distance(a,b):
    """Euclidean gap between visible bounding boxes, independent of direction."""
    return hypot(max(a[0]-b[2],b[0]-a[2],0),max(a[1]-b[3],b[1]-a[3],0))


def _closest(texts):
    # Look at actual glyph gaps in neighboring lines. Ignore type changes
    # within one baseline and pairs in disjoint columns.
    rows=sorted(texts,key=lambda t:t['box'][1])
    best=None
    for i,top in enumerate(rows):
        x,y,r,b=top['box']
        for j in range(i+1,len(rows)):
            nxt=rows[j]
            u,v,s,w=nxt['box']
            if v<b or min(r,s)<=max(x,u):continue
            gap=v-b
            if best is None or gap<best[0]:best=gap,top,nxt
            break
    if best is None:return None
    gap,a,b=best
    return dict(pair=[a['key'],b['key']],gap_px=round(gap,2))


def _matches(phrase,marks):
    # Find individual text objects for review, never concatenate across cells.
    # A split phrase is a manual lookup, not automatically lost information.
    t=_literal(phrase)
    if not t:return []
    pattern=(r'(?<![0-9])' if t[0].isdigit() else '')+re.escape(t)
    if t[-1].isdigit():pattern+=r'(?![0-9])'
    return [m['key'] for m in marks if re.search(pattern,_literal(m['s']))]


def inspect_layout(marks,plan=None):
    """Locate weak evidence and pressure points. No universal target or score."""
    texts=body_text(marks)
    repeated=defaultdict(list)
    for m in texts:repeated[_literal(m['s'])].append(m['key'])
    result={'closest_lines':_closest(texts),
            'repeated_labels':[keys for keys in repeated.values() if len(keys)>1]}
    if not plan:return result
    result["presentation"]=presentation(texts,plan,box_distance)
    if plan.get('subheads'):
        result['subheads']=_subheads(plan,{m['key']:m for m in texts})
    reading={}
    for q in plan['questions']:
        group=[m for m in texts if m['id'] in q['groups']]
        anchors=q.get('evidence',{})
        hits={t:_matches(t,group) for t in q['tokens']}
        missed=[word for word,keys in hits.items() if not keys]
        ignored=[m for m in marks if m['id'].startswith('_') and m['kind']=='text']
        margin=[word for word in missed if _matches(word,ignored)]
        reading[q['id']]=dict(bound=list(anchors),
                              header_or_footer_only=margin,
                              verify_split_or_reworded=[word for word in missed if word not in margin],
                              multiple_locations={w:k for w,k in hits.items() if len(k)>1})
    result['questions']=reading
    units=[]
    for u in plan['units']:
        x,y,r,b=u['crop']
        group=[m for m in texts if m['id'] in u['groups']]
        area=sum(max(0,min(r,c)-max(x,a))*max(0,min(b,d)-max(y,t))
                 for a,t,c,d in (m['box'] for m in group))
        units.append(dict(encoding=u['encoding'],groups=u['groups'],
                          text_box_share=round(area/((r-x)*(b-y)),4) if r>x and b>y else None,
                          closest_lines=_closest(group)))
    result['units']=units
    return result
