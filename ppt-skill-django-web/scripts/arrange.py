"""Rank admissible encodings and compare only the current deck's composition.
History is passed explicitly. There are no account, clock or random inputs.
"""
from itertools import product
from operator import itemgetter
import re

from frame import require
from layout import width

ALT={'compare','converge','branch','spread','hub','change','support','formula','layers'}
NAMES={'outcomes':'行动与成效配对','columns':'同位横排','fan':'目标展开','terrace':'共用底座','orbit':'对称环绕','pillars':'战略支柱'}

def roles(m):
    return m.get('choices', [m['type']])

def selected(entry):
    return entry.split('/')[-1].split('+') if entry else []

def equivalent(kind,n=0,alt=False):
    """Match the actual composition, including aliases used by older pages."""
    if kind=='hub' and n==3:return 'hub.B' if alt else 'columns'
    if kind=='compare':return 'terrace' if alt else 'columns'
    if kind=='radial' and n in (3,5):return 'orbit'
    if kind=='house':return 'pillars'
    return kind+('.B' if alt and kind in ALT else '')

def family(signature):
    topic=selected(signature)
    first=topic[0] if topic else ''
    if first in ('columns','fan','pillars','terrace','support','support.B'):return 'band'
    if first in ('outcomes','hub.B','spread','branch'):return 'rows'
    if first in ('orbit','radial','hub'):return 'round'
    return first

def history_of(meta):
    require(isinstance(meta,dict) and meta.get('schema')=='portable-preview/1','--previous 需要本项目的 preview.json')
    src=meta.get('source') or {}
    require(isinstance(src,dict) and isinstance(src.get('public_design'),list),'先前记录没有构图信息')
    out=[]
    for g in src['public_design']:
        sig=g.get('selected') if isinstance(g,dict) else None
        if not sig and isinstance(g,dict) and g.get('relations'):
            sig=('single' if len(g['relations'])==1 else str(g.get('join','parallel')))+'/'+'+'.join(g['relations'])
        if not sig and isinstance(g,dict) and g.get('mode') in ALT:
            sig='single/'+g['mode']
        if sig:
            require(isinstance(sig,str) and len(sig)<=150 and re.fullmatch('[a-zA-Z0-9_+./-]+',sig),'构图记录格式无效')
            out.append(sig)
    return out[-5:]

def _rate(m,layout,p):
    if m['type']!='peers':return 0,[]
    n=len(m['items'])
    lengths=[max((width(row,26) for row in t.get('detail','').splitlines()),default=0)+width(t.get('outcome',''),27,True) for t in m['items']]
    base={'outcomes':8,'columns':9,'fan':6,'terrace':5,'orbit':5,'pillars':6}[layout]
    why=[NAMES[layout]]
    def prefer(add,reason):
        nonlocal base
        base+=add
        if add>0:why.append(reason)
    if layout=='outcomes':
        if len(p['models'])>1 or p['rail']:prefer(-6,'')
        if n<=4:prefer(4,'逐项核对行动和结果')
        if max(lengths)>920:prefer(5,'为较长说明保留横向空间')
    if layout=='orbit':
        if m.get('center') and n in (3,4) and max(lengths)<365:prefer(8,'短标签围绕主题')
        if len(p['models'])>1 or p['rail']:prefer(-4,'')
        if max(lengths)>580 or len((m.get('center') or {}).get('title',''))>12:prefer(-9,'')
    if layout=='columns' and (any(t.get('outcome') for t in m['items']) or max(lengths)>500):
        prefer(6,'按相同基线比较说明和成效')
    if layout=='fan' and m['role'] in ('scope','goal'):prefer(12 if m['role']=='scope' else 7,'由共同来源覆盖各项' if m['role']=='scope' else '从同一目标展开')
    if layout=='pillars':
        prefer(6 if m.get('center',{}).get('detail') else 1,'共同目标由各项支撑')
    if layout=='terrace':
        if m['role']=='basis':prefer(14,'共同条件承托所有对象')
        if p['foundation']:prefer(-5,'')
    if n>=4 and layout=='columns':prefer(2,'多项沿同一轴对照')
    if m.get('pinned'):return 100,[NAMES[layout],'构图已指定']
    return base,why

def candidates(p,history):
    """Ordered semantic possibilities, never adding causal links to vary a page."""
    models=p['models']
    has_choice=any(m['type']=='peers' for m in models)
    real_alt=any(m['type'] in ALT for m in models)
    choices=[]
    for layouts in product(*(roles(m) for m in models)):
        # With peers, rank actual changes of form (not the grey backdrop of the same form).
        for alt in ((False,True) if not has_choice else (False,)):
            score,why=0,[]
            signs=[]
            for j,(m,t) in enumerate(zip(models,layouts)):
                val,reason=_rate(m,t,p)
                score+=val
                why+=reason
                signs.append(equivalent(t,len(m['items']),alt))
            key=(p['join'] if len(models)>1 else 'single')+'/'+'+'.join(signs)
            if alt:score-=1
            if has_choice or real_alt:
                for delta,prior in enumerate(reversed(history[-4:])):
                    if key==prior:score-=(22,13,6,3)[delta]
                    elif has_choice and signs[0] in selected(prior):score-=(12,6,3,1)[delta]
                    elif has_choice and family(prior)==family(key):
                        score-=(7,3,1,0)[delta]
            if history and key!=history[-1] and (has_choice or real_alt) and not any(m.get('pinned') for m in models):
                why.append('与前页构图不同')
            for z in signs:
                if z in NAMES and signs.count(z)>1:score-=2
            choices.append(dict(score=score,layout=layouts,signature=key,alt=alt,reason=why))
    return sorted(choices,key=itemgetter('score'),reverse=True)


def choose(p,index,profile,check,report,scene,history,limit):
    from frame import guard
    from visual_gate import _contains
    ranked=candidates(p,history)
    errors=[]
    out=[]
    chosen=[]
    n=len(p['models'])
    record=report['attempts']=[]
    fractions=(.322,.36,.295,.393) if p['rail'] else (0,)
    if p['rail'] and (max(len(i['detail']) for i in p['rail'])>44 or len(p['rail'])>=5):fractions=(.36,.393,.322,.295)
    ratios=(.60,.55,.65) if p['join']=='focus' else ((.5,.56,.44) if n==2 else (.5,))
    # Try slot widths and compaction without changing the declared business relation.
    seen=set()
    for cand in ranked:
        if len(out)>=limit:break
        named=cand['signature']
        models=[dict(m,layout=t) if m['type']=='peers' else m for m,t in zip(p['models'],cand['layout'])]
        trial=dict(p,models=models)
        attempt=dict(signature=named,why=cand['reason'],score=cand['score'],tried=0)
        record.append(attempt)
        for compact,f,ratio in product((False,True),fractions,ratios):
            attempt['tried']+=1
            try:
                svg=scene(trial,index,profile,cand['alt'],f,ratio,compact)
                if svg in seen:break
                parts=[]
                for group in guard(svg).findall('{*}g'):
                    if group.get('id')=='_heading':continue
                    vs=[''.join((t.text or '').split()) for t in group.findall('{*}text')]
                    parts.extend(vs+[''.join(vs)])
                for term in p['keep']:
                    require(_contains(term,parts),'所需原词或数字未完整呈现 '+term)
                check(svg)
            except ValueError as e:
                error=str(e)[:220]
                if error not in errors:errors.append(error)
                attempt['last_issue']=error
                continue
            code='ABCDE'[len(out)]
            attempt.update(candidate=code,compact=compact,rail=f,ratio=ratio)
            chosen.append(dict(candidate=code,signature=named,layouts=list(cand['layout']),reason=cand['reason']))
            seen.add(svg)
            out.append(svg)
            break
    if not out:
        raise ValueError(' / '.join(errors[:5]) or '无有效组合，请调整关系或精简说明')
    report['candidates']=chosen
    report['selected']=chosen[0]['signature']
    if len(out)==1:report['notice']='仅输出可行且不同的构图'
    return out
