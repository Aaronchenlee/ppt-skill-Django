"""Search design references by relation or exact pattern ID. No automatic application."""
import argparse,json,re
from pathlib import Path
base=Path(__file__).parents[1]/'assets/design-knowledge'
# Keep the original index for explicit provenance lookup. Do not suggest retired marks.
UNSUITABLE=re.compile(r"(?<!支)柱|条形|条状|横条|浮柱|堆叠条|瀑布|[线].{0,4}分[隔段割]|分[隔割栏].{0,3}线|网格线|基线柱|刻度条|侧边强调|侧边色|侧色条|色条卡片|直方图|bar[-_ ]?chart|waterfall|histogram", re.I)
def references():
    """Official sources, including separate entries when two pages serve different aims."""
    for name in ('huawei','huawei_relations'):
        yield from json.loads((base/(name+'.json')).read_bytes())['records']


def search(q, n=6, huawei=False, *, lookup=False):
    """Search by intended reading. Exact source IDs remain available for provenance."""
    words=set(re.findall(r'[^，、,／/\s]+',q.lower()))
    if not words or n<=0:return []
    if not lookup:
        words -= {'矩阵','表格','查表'}
        if not words:return []
    ranked=[]
    for r in references():
        if words=={r['id'].lower()}:return [r]
        mode=r.get('mode')
        if mode=='lookup' and not lookup:continue
        # Only positive relation tags index the new cases, never misuse warnings.
        tags=set(r['relations'].lower().split())
        if r.get('page_focus'):tags.add(r['page_focus'].lower())
        hit=len(tags & words)
        partial=sum(any(w in t for t in tags) for w in words-tags)
        old_context=' '.join(str(r.get(k,'')) for k in ('title','observation')).lower()
        score=10*hit+4*partial
        if not mode and not score:
            score=sum(w in old_context for w in words)
        if score:
            priority={'lookup':-2,'drawing':-1,'preferred':2}.get(mode,1 if mode else 0)
            ranked.append((score,priority,r))
    if not huawei:
        for file in ('design_patterns','design_anti_patterns','chart_design_profiles','page_design_profiles'):
            for r in json.loads((base/(file+'.json')).read_bytes())['records']:
                if words=={r.get('id','').lower()}:return [r]
                full=json.dumps(r,ensure_ascii=False).lower()
                if UNSUITABLE.search(full):continue
                title=(str(r.get('title',''))+str(r.get('name',''))+str(r.get('relations',''))).lower()
                if not lookup and re.search('清单|表格|矩阵|查表|明细表',title):continue
                score=sum((w in full)+3*(w in title) for w in words)
                if score:ranked.append((score,0,r))
    return [r for _,_,r in sorted(ranked,key=lambda a:(a[0],a[1]),reverse=True)[:n]]


def search_arrows(q, n=6):
    """Find related examples by business relation first, then available space.

    Only positive tags count. Text describing misuse must not turn a warning
    into a match. An extension borrows a design, not a workflow or evidence.
    """
    data = json.loads((base/'arrow_examples.json').read_bytes())
    words = set(re.findall(r'[^\s,，、/]+', q.lower()))
    if not words or n <= 0 or words.intersection(data['undirected'].split()):
        return []
    rows = []
    # Page-specific extensions reuse the same source, limits and original page.
    for page in references():
        if not page.get('arrow'):continue
        key=page['id']
        data['sources'][key]={k:page[k] for k in ('title','url','format','sha256','page_count')}
        data['records'].append({**page['arrow'],'source':key,'page':page['pages'][0],
                                **{k:page[k] for k in ('observation','use','boundary')}})
    for r in data['records']:
        ext = r.get('extension', {})
        relations = set(r['relations'].split())
        borrowed = words.intersection(ext.get('relations', '').split())
        space = set(r['space'].split())
        if borrowed:
            space.update(ext['space'].split())
        # IDs and original names take priority over broad tags.
        match = len(words & relations) + len(borrowed)
        exact = r['id'].lower() in words or r['title'] in words
        fit = len(words & space)
        if exact or match or fit or words in ({'*'}, {'箭头'}, {'形状箭头'}):
            row = {**r, 'source':data['sources'][r['source']]}
            if borrowed:
                row = {**row, **{k:ext[k] for k in ('title','relations','space','boundary')},
                       'use':ext['guidance'], 'original_shape':r['title']}
                row.pop('extension')
                row['basis'] = ext['basis']
            rows.append(((exact, match, fit), row))
    # A layout match alone cannot substitute a different business relation.
    if any(exact or match for (exact, match, fit), _ in rows):
        rows = [(key,row) for key,row in rows if key[0] or key[1]]
    return [r for _,r in sorted(rows,key=lambda a:a[0],reverse=True)[:n]]


if __name__=='__main__':
    p=argparse.ArgumentParser()
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--huawei',action='store_true')
    mode.add_argument('--arrows',action='store_true',
                      help='按业务关系和空间检索官网箭头样例，例如“分流 两路 错层”。用“*”和 --n 14 查看所有类型。')
    p.add_argument('--lookup',action='store_true',help='必要明细很多、图示无法支持逐项查核时才检索表格。')
    p.add_argument('query')
    p.add_argument('--n',type=int,default=4)
    a=p.parse_args()
    rows=search_arrows(a.query,a.n) if a.arrows else search(a.query,a.n,a.huawei,lookup=a.lookup)
    print(json.dumps(rows,ensure_ascii=False,indent=2))
