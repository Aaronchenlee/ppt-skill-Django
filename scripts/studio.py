"""Offline PNG gate. Only a real independent read + primary evidence can advance a page."""
from pathlib import Path
import re,shutil,sys,argparse,json,itertools,tempfile,os
from proof import Press, readpic,distinct,novelty,inventory,sig,digest,dump,load,require,guard,sha,metrics,small
from sources import verify
from ink import cfg
from flow import validate as validate_routes
from arrow_audit import require_clear
from composition import box_distance, check_evidence, inspect_layout
from style_guard import enforce
def norm(s):return re.sub(r'[\W_]+','',str(s),flags=re.UNICODE).lower()
def valid(s,n=4):return isinstance(s,str) and len(norm(s))>=n and len(set(norm(s)))>=min(n,3)
def frozen_keys(fr,p):
    out={}
    for part in p.get('parts',[p['page']]):
        for k,v in fr['pages'][part].items():
            require(out.get(k,v)==v,'inconsistent shared locator');out[k]=v
    return out
def preflight(p,fr):
    require(all(p[k].strip() for k in ('page','version','author','decision','claim','intent')),'missing claim')
    require(p['mode'] in ('first','redesign'),'invalid route')
    require(type(p['gaps']) is list,'declare evidence gaps')
    require(valid(p['decision'],12) and norm(p['claim']) and valid(p['intent'],6),'empty reasoning')
    require(p['freeze']==fr['sha256'],'wrong source snapshot')
    keys=frozen_keys(fr,p)
    require(bool(p['questions']) and bool(p['units']),'missing obligations')
    require(len(set(norm(q['question']) for q in p['questions']))==len(p['questions']),'duplicate question')
    require(len(set(q['id'] for q in p['questions']))==len(p['questions']),'duplicate query ID')
    for q in p['questions']:
        require(q['id'] and valid(q['question']) and valid(q['expected']) and q['refs'] and all(keys.get(a) for a in q['refs']),'unbound question')
        require(q['groups'] and q['tokens'] and all(norm(s) for s in q['tokens']),'missing witnesses')
    for u in p['units']:
        require(u['groups'] and u['refs'] and all(keys.get(a) for a in u['refs']) and valid(u['relation'],6),'unbound figure')
        require(u['encoding'] in ('shared-axis','branch','converge','boundary','ratio','dual-scale','network','section','matrix','tree','path','statement','other'),'unknown figure function')
    require(all(set(u['refs']).intersection(x for q in p['questions'] if set(q['groups']) & set(u['groups']) for x in q['refs']) for u in p['units']),'main unit detached from questions')
    return keys
def inspect(p,fr,m,strict=True):
    preflight(p,fr)
    check_evidence(p,m)
    groups={a['id'] for a in m}
    def select(g):
        require(g and set(g)<=groups,'imaginary group '+str(g))
        return [a for a in m if a['id'] in g]
    for q in p['questions']:
        marks=select(q['groups'])
        shown=norm(' '.join(a['s'] for a in marks))
        require(all(norm(x) in shown for x in q['tokens']),'missing label '+q['id'])
    if _text_bound(p):
        assigned={g for u in p['units'] for g in u['groups']}
        require({g for g in groups if not g.startswith('_')}<=assigned,'纯文字页存在未绑定的视觉对象')
    for u in p['units']:
        marks=select(u['groups'])
        a,b,c,d=u['crop']
        require(0<=a<c<=1920 and 0<=b<d<=1080,'bad crop')
        statement=u['encoding']=='statement'
        if statement:
            pinned={key for q in p['questions'] if set(q['refs']) & set(u['refs'])
                    for key in q.get('evidence',{})}
            require(marks and all(t['kind']=='text' and t['s'].strip() and t['key'] in pinned
                                  and not t['id'].startswith('_') for t in marks),
                    '纯文字单元须将全部正文逐项绑定到有依据的查阅题')
        else:
            require(any(t['kind']!='text' for t in marks) and any(t['s'] for t in marks),'text-only or unlabeled figure')
        for t in marks:
            x,y,v,w=t['box']
            require(a<=x and b<=y and v<=c and w<=d,'cropped witness '+str(t['id'])+' '+str(t['box']))
        if strict and (not statement or len(marks)>1 or u.get('geometry')):relations(u,marks)
        elif not strict and 'geometry_alt' in u:relations(dict(geometry=u['geometry_alt']),marks)
    require(norm(p['claim']) in norm(''.join(t['s'] for t in m if t['id']=='_heading')),'title differs from the locked claim')
    require({g for g in groups if not g.startswith('_')}<=set(itertools.chain.from_iterable(e['groups'] for e in p['questions']+p['units'])),'unexamined business layer')
def relations(u,marks):
    """Common relationship checks refer to measured labels/objects. Never certify meaning."""
    def find(k):
        a=[m for m in marks if m['key']==k or (m['s'] and norm(m['s'])==norm(k))]
        require(len(a)==1,'ambiguous anchor '+str(k));return a[0]['box']
    require(u.get('geometry'),'no spatial test')
    for op,keys,tol in u['geometry']:
        require(type(tol) in (int,float) and tol>=0 and len(keys)>=2,'invalid spatial test')
        boxes=[find(k) for k in keys]
        xs,ys=zip(*[((x+v)/2,(y+w)/2) for x,y,v,w in boxes])
        if op in ('x','y'):
            seq=xs if op=='x' else ys
            ok=all(b-a>=max(1,tol) for a,b in zip(seq,seq[1:]))
        elif op in ('column','row','baseline'):
            seq={'column':xs,'row':ys,'baseline':[b[3] for b in boxes]}[op]
            ok=max(seq)-min(seq)<=min(tol,24)
        elif op=='ratio':
            require(len(keys)==2 and tol>0,'need two measurable objects')
            a,b=boxes;ok=abs((a[3]-a[1])/(b[3]-b[1])-tol)<.005
        elif op=='nearer':
            # Label, its subject, then other plausible recipients.
            require(len(boxes)>=3,'nearer needs label, subject and alternatives')
            chosen=box_distance(boxes[0],boxes[1])
            competing=min(box_distance(boxes[0],b) for b in boxes[2:])
            ok=chosen<competing and chosen+tol<=competing
        elif op=='within':
            a,b,c,d=boxes[0]
            ok=all(a+tol<=x and b+tol<=y and r+tol<=c and v+tol<=d for x,y,r,v in boxes[1:])
        else:raise ValueError('unknown geometry test')
        require(ok,'spatial invariant failed '+str((op,keys,tol)))
def layout(svg):
    """Topology surrogate ignores IDs, copy, font, palette and stroke cosmetics."""
    keys='x y x1 y1 x2 y2 cx cy width height r rx ry d points'.split()
    def clean(e):
        return [e.tag.split('}')[-1]]+[re.sub(r'[ ,]+',' ',e.get(k,'')) for k in keys]
    return sig(sorted(clean(e) for g in guard(svg).findall('{*}g') if not g.get('id','_').startswith('_') for e in g))
def compare_svg(a,b):
    for svg in (a,b):
        guard(svg)
        enforce(svg)
    require(layout(a)!=layout(b),'unchanged geometry (copy / punctuation / color only)')
def _text_bound(p):
    # This selects the declared mode. inspect verifies each visible object.
    return bool(p['units']) and all(u['encoding']=='statement' for u in p['units'])

def prevent_relabel(out,full,p):
    # Check prior siblings on the same page, not only the supplied external archive.
    for mf in out.parent.glob('*/manifest.json'):
        old=load(mf)
        if old.get('page')==p['page']:
            require(old['version']!=p['version'],'revision id reused')
            require(digest(mf.parent/'page.png')==old['files']['page.png'],'historical file changed')
            require(readpic(full).tobytes()!=readpic(mf.parent/'page.png').tobytes(),'same pixels under new version')
def render(source,freeze,plan,svg,other,history,out):
    out=Path(out)
    require(not out.exists(),'immutable job already exists')
    p,fr,h=map(load,(plan,freeze,history))
    verify(source,fr,p['freeze']);preflight(p,fr)
    sv,alt=[Path(x).read_bytes() for x in (svg,other)]
    compare_svg(sv,alt)
    # Existing locked publications stay readable. New drafts cannot repeat a known
    # double arrival combined with a different family of directional marks.
    require_clear(sv);require_clear(alt)
    with Press() as press:
        full,shape,meta,issues=press.draw(sv)
        otherpage,shape2,othermeta,problems=press.draw(alt)
        version=press.version
    require(not issues and not problems,'geometry '+str(issues+problems))
    inspect(p,fr,meta);inspect(p,fr,othermeta,False)
    prevent_relabel(out,full,p)
    diff=distinct(shape,shape2,bound_text=_text_bound(p))
    require(metrics(small(full),small(otherpage))['change']>=.13,'cosmetic second page')
    near=novelty(full,h,p['mode']=='redesign')
    altnear=novelty(otherpage,h,p['mode']=='redesign')
    out.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        d=Path(tmp);input_name='input'+Path(source).suffix.lower()
        for src,dst in [(source,input_name),(freeze,'frozen.json'),(history,'history.json'),(plan,'plan.json')]:shutil.copyfile(src,d/dst)
        for k,v in [('page.svg',sv),('other.svg',alt),('page.png',full),('other.png',otherpage),('form.png',shape),('other-form.png',shape2)]: (d/k).write_bytes(v)
        for i,unit in enumerate(p['units']):
            readpic(full).crop(tuple(unit['crop'])).save(d/f'figure{i+1}.png')
        readings={'main':inspect_layout(meta,p),'other':inspect_layout(othermeta,p)}
        dump(d/'measure.json',{'engine':version,'objects':meta,'alternative':othermeta,
                               'difference':diff,'novelty':near,'alternative_novelty':altnear,
                               'issues':issues,'composition':readings})
        dump(d/'questions.json',[{'id':q['id'],'question':q['question']} for q in p['questions']])
        manifest={'page':p['page'],'version':p['version'],'source':input_name,'files':{x.name:digest(x) for x in d.iterdir()}}
        dump(d/'manifest.json',manifest)
        d.rename(out)
    return sig(manifest)
def locked(job):
    d=Path(job);r=load(d/'manifest.json')
    p=load(d/'plan.json');fr=load(d/'frozen.json')
    required={'frozen.json','page.svg','other.svg','page.png','other.png','form.png','other-form.png','measure.json','history.json','plan.json','questions.json',r['source']}
    required.update('figure%d.png'%(i+1) for i in range(len(p['units'])))
    require(set(r['files'])==required and re.fullmatch(r'input\.[a-z0-9]+',r['source']),'manifest incomplete')
    for k,h in r['files'].items():require(digest(d/k)==h,'changed '+k)
    require((p['page'],p['version'])==(r['page'],r['version']),'revision drift')
    verify(d/r['source'],fr,p['freeze']);m=load(d/'measure.json')
    inspect(p,fr,m['objects']);inspect(p,fr,m['alternative'],False)
    validate_routes((d/'page.svg').read_bytes(),m['objects'])
    validate_routes((d/'other.svg').read_bytes(),m['alternative'])
    require(not m['issues'],'geometry')
    require(load(d/'questions.json')==[{'id':q['id'],'question':q['question']} for q in p['questions']],'unrelated questionnaire')
    compare_svg((d/'page.svg').read_bytes(),(d/'other.svg').read_bytes())
    pic=readpic(d/'page.png')
    require(pic.size==(1920,1080) and readpic(d/'other.png').size==pic.size,'invalid full image')
    for i,u in enumerate(p['units']):
        crop=readpic(d/f'figure{i+1}.png');ref=pic.crop(tuple(u['crop']))
        require(crop.size==ref.size and crop.tobytes()==ref.tobytes(),'wrong figure crop')
    distinct(d/'form.png',d/'other-form.png',bound_text=_text_bound(p))
    novelty(d/'page.png',load(d/'history.json'),p['mode']=='redesign')
    return r,p,fr,m
def review(r,p,fr,m,blind,result):
    require(blind['manifest']==sig(r) and result['blind']==sig(blind),'stale review')
    require(all(isinstance(v,list) and len(v)==3 for v in blind['answers'].values()),'malformed answer')
    require(blind['reviewer']==result['reviewer'] and valid(blind['reviewer']) and norm(blind['reviewer'])!=norm(p['author']),'self review')
    require(valid(blind['reading'],18) and len(blind['figures'])==len(p['units']) and all(valid(s,12) for s in blind['figures']),'missing independent reading')
    ids={q['id'] for q in p['questions']}
    require(set(blind['answers'])==ids==set(result['references']),'incomplete answers')
    seen=set()
    for q in p['questions']:
        k=q['id'];answer,location,quote=blind['answers'][k]
        require(valid(answer,6) and valid(location,2) and len(norm(quote))>=2 and norm(answer) not in seen,'empty or duplicate answer '+k)
        seen.add(norm(answer))
        require(any(norm(quote) in norm(a['s']) for a in m['objects'] if a['s'] and a['id'] in q['groups']),'missing visual locator '+k)
        require(result['references'][k] in q['refs'],'wrong source '+k)
        nums=lambda s:set(re.findall(r'(?<![.\d])\d+(?:\.\d+)?(?=\s*[%％])',s))
        require(nums(answer)<=nums(' '.join(a['s'] for a in m['objects'])),'unsupported percentage in answer '+k)
    require(valid(result['finding'],12) and result['blockers']==[] and result['verdict']=='pass','independent rejection')
    require(len(result['scores'])==1+len(p['units']),'missing unit score')
    for score in result['scores']:
        require(len(score)==10 and all(type(a) is int and a in (1,2) for a in score) and sum(score)>=max(18,cfg['min_score']) and all(score[i-1]==2 for i in set(cfg['critical'])|{1,2,3,4,5,6,10}),'rubric')
    require(not p['gaps'],'source evidence still blocked')
def check(job):
    d=Path(job);r,p,fr,m=locked(d)
    blind=load(d/'blind.json');result=load(d/'review.json')
    require(load(d/'first.json')==blind['figures'],'inconsistent first read')
    review(r,p,fr,m,blind,result)
    return dict(page=p['page'],version=p['version'],png_sha256=r['files']['page.png'],svg_sha256=r['files']['page.svg'],
                source_sha256=fr['source_sha256'],review_sha256=digest(d/'review.json'),bundle_sha256=sig([r,blind,result]))
def tie_brief(p,rows):
    """Compare with the separately frozen obligations, including the answer keys."""
    names=('id','question','expected','refs')
    def snapshot(items):return [{k:x[k] for k in names} for x in items]
    if 'questions' in rows and 'page' in rows:
        require(rows['page']==p['page'] and rows['freeze']==p['freeze'],'another source or task')
        expected=rows['questions']
    else:
        expected=[q for page in p.get('parts',[p['page']]) for q in rows[page]]
    require(expected and snapshot(expected)==snapshot(p['questions']),'obligations differ from original brief')
    for before,after in zip(expected,p['questions']):
        if 'evidence' in before:
            require(before['evidence']==after.get('evidence'),'protected body evidence changed '+before['id'])
    return len(expected)

def audit(job,brief,pin,replay=False):
    """Strict handoff or regression. Diagnostic output is not an approval."""
    d=Path(job);r,p,f,m=locked(d)
    rows=load(brief)
    require(sig([f['sha256'],rows])==pin,'source or brief changed')
    count=tie_brief(p,rows)
    if replay:
        with Press() as press:
            for svg,png,shape,meta in [('page.svg','page.png','form.png','objects'),
                                        ('other.svg','other.png','other-form.png','alternative')]:
                full,form,objects,issues=press.draw((d/svg).read_bytes())
                require(not issues and sha(full)==r['files'][png] and sha(form)==r['files'][shape]
                        and sig(objects)==sig(m[meta]),'image, layout or measurements do not match SVG')
    return dict(page=p['page'],version=p['version'],brief_pin=pin,manifest=sig(r),questions=count,
                gaps=p['gaps'],replayed_both=bool(replay))

def main():
    a=argparse.ArgumentParser(description=__doc__)
    subs=a.add_subparsers(dest='cmd',required=True)
    b=subs.add_parser('render',aliases=['render-preview'])
    for k in 'source freeze plan svg other history out'.split():b.add_argument(k)
    b=subs.add_parser('inventory');b.add_argument('out');b.add_argument('images',nargs='*')
    for k in ('check','verify','digest'):subs.add_parser(k).add_argument('path')
    b=subs.add_parser('audit');b.add_argument('job');b.add_argument('brief');b.add_argument('pin')
    b.add_argument('--replay',action='store_true')
    b=subs.add_parser('pin');b.add_argument('freeze');b.add_argument('brief')
    opts=vars(a.parse_args());cmd=opts.pop('cmd')
    if cmd in ('render','render-preview'):print(render(**opts))
    elif cmd=='audit':print(json.dumps(audit(**opts)))
    elif cmd=='pin':print(sig([load(opts['freeze'])['sha256'],load(opts['brief'])]))
    elif cmd=='digest':print(sig(load(opts['path'])))
    elif cmd=='inventory':
        require(not Path(opts['out']).exists(),'inventory exists')
        dump(opts['out'],inventory(opts['images']))
    elif cmd=='verify':print(sig(locked(opts['path'])[0]))
    else:print(json.dumps(check(opts['path'])))
if __name__=='__main__':
    try:main()
    except Exception as exc:print('BLOCKED:',type(exc).__name__,str(exc),file=sys.stderr);sys.exit(2)
