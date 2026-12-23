"""Physical typography, whitespace and composition tools in 1920×1080 SVG units."""
from functools import lru_cache
from pathlib import Path
import json, re, unicodedata, os
from typefaces import font, runs, report

style=json.loads((Path(__file__).resolve().parents[1]/'assets/style.json').read_text(encoding='utf-8'))
_faces={'estimated':True} if os.environ.get('PPT_METRICS')=='estimate' else report()
for _role in ("latin", "cjk"):
    if _role in _faces:
        style[_role] = _faces[_role]["family"]

@lru_cache(maxsize=8192)
def width(text,z,bold=False):
    if _faces["estimated"]:
        def em(ch):
            if unicodedata.east_asian_width(ch) in ("F", "W", "A"):return 1.0
            if ch in "ilI!.,:;' |":return .36
            if ch in "WM@%":return .98
            if ch.isupper():return .76
            return .64
        return sum(em(ch) for ch in str(text))*z*(1.04 if bold else 1.01)
    return sum(face.getlength(t) for t,face in runs(text,bold))*z/256

def fit(text,room,z,floor,bold=False):
    if not str(text).strip() or '\n' in str(text) or floor<18 or floor>z:
        raise ValueError('Empty line, multiline copy or invalid type size')
    for candidate in range(z,floor-1,-1):
        if width(str(text),candidate,bold)<=room-3:return candidate
    raise ValueError(f'Copy needs more room at {floor}px. Edit or recompose: {text}')

def wrap(text,room,z,bold=False,limit=3):
    """Keep identifiers, amounts, comparisons, and closing punctuation intact."""
    if '\n' in text:raise ValueError('Use separate paragraphs for explicit line breaks')
    tokens=re.findall(r'(?:[<>≤≥约近超±+−-]?\d[\d,.]*(?:[%％+]|万亿元|亿元|万元|万张|万亿|亿|万|倍|个百分点|分钟|小时|年|元|天)?|[A-Za-z][A-Za-z0-9./+-]*|.)',text)
    rows=[];part=''
    for t in tokens:
        if width(part+t,z,bold)>room-4:
            tail=''
            if t[0] in '，。、）】！？；”）》％：' or part.endswith(('（','《','“','【')):
                old=re.findall(r'[A-Za-z0-9.,%+/-]+|.',part)
                tail=old[-1] if old else ''
                part=part[:-len(tail)] if tail else part
            if not part.strip():raise ValueError('Unbreakable token too long: '+t)
            rows.append(part.strip());part=tail
        part+=t
    if part.strip(): rows.append(part.strip())
    if not rows or len(rows)>limit or any(width(t,z,bold)>room for t in rows):
        raise ValueError('Recompose this paragraph: '+text)
    return rows

def spans(x,x2,weights,gap=36):
    if not weights or min(weights)<=0 or gap<0:raise ValueError('Invalid grid')
    usable=x2-x-gap*(len(weights)-1)
    if usable<=0:raise ValueError('Insufficient width')
    out=[]
    for weight in weights:
        w=usable*weight/sum(weights);out.append((x,w));x+=w+gap
    return out

def heading(s,page,topic,title,subtitle=None):
    p=s.p
    s.page=str(page);s.topic=str(topic or '')
    s.group('_heading')
    z=fit(title,p['right']-p['title_x'],p['title'],p['title_floor'],True)
    s.text(p['title_x'],p['baseline'],title,z,p.get('title_color',p['text']),True,id='mainTitle')
    if subtitle:
        z=fit(subtitle,p['right']-p['left'],p['lead_size'],26)
        s.text(p['left'],p['lead'],subtitle,z,p['text'],id='leadSentence')
    s.top=p['top'] if subtitle else p['compact']
    return s.top

def footer(s,source):
    p=s.p
    s.group('_source')
    if s.profile=='bnc':
        x=p['left'];end=p['right']
    else:
        x=p['left']+72
        s.text(p['left'],p['foot'],getattr(s,'page','') or '·',20,p['muted'],id='folio')
        topic=getattr(s,'topic','')
        end=p['right']
        if topic:
            s.text(end,p['foot'],topic,20,p['muted'],False,'end',id='sectionLabel')
            end-=width(topic,20)+50
    s.text(x,p['foot'],source,fit(source,end-x,20,18),p['muted'],id='evidence')
