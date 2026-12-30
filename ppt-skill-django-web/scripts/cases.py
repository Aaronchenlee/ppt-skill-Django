"""Executable worked examples. Stage sources before drawing, retain two real alternatives."""
from pathlib import Path
import argparse, json
from sources import freeze
from proof import dump,load,sig,inventory
from studio import render,audit
from ink import Sheet
import native

HOME=Path(__file__).resolve().parents[1]/'assets/cases'
def prepare(case,d,prior=()):
    d.mkdir(parents=True,exist_ok=False)
    c=load(HOME/(case+'.json'))
    dump(d/'case.json',c)
    src=d/'facts.txt';src.write_text('\n'.join(c['source']+[c.get('url','')]).strip()+'\n',encoding='utf-8')
    fr=freeze(src,{c['page']:['l'+str(i+1) for i in range(len(c['source']))]})
    brief={c['page']:[{'id':'q'+str(i+1),'question':q,'expected':a,'refs':['l'+str(n) for n in (k if isinstance(k,list) else [k])]} for i,(q,a,k,_) in enumerate(c['qa'])]}
    dump(d/'brief.json',brief);dump(d/'frozen.json',fr);dump(d/'history.json',inventory(prior))
    (d/'pin').write_text(sig([fr['sha256'],brief]),encoding='ascii')

def make(case,d):
    import scenes
    if (d/'job').exists():raise FileExistsError('Use a new version directory')
    c=load(d/'case.json')
    if c!=load(HOME/(case+'.json')):raise ValueError('Re-prepare changed case in a new directory')
    page=c['page'];fr=load(d/'frozen.json');brief=load(d/'brief.json')
    if sig([fr['sha256'],brief])!=(d/'pin').read_text().strip():raise ValueError('Brief changed')
    for i,name in enumerate(['A','B']):
        s=Sheet(c['profile']);s.header(page,c['topic'],c['claim'],c['lead'])
        encoding,tests,groups=getattr(scenes,case)(s,c,bool(i))
        if i==0:
            unit=dict(encoding=encoding,groups=groups,refs=list(fr['pages'][page]),
                      relation=c['intent'],crop=[48,209,1872,998],geometry=tests)
        s.foot(c['foot']);s.save(d/(name+'.svg'))
        raw=(d/(name+'.svg')).read_bytes()
        native.preflight(raw)
    plan=dict(page=page,version=d.name,mode='redesign' if load(d/'history.json') else 'first',author='case-designer',
              freeze=fr['sha256'],units=[unit],gaps=[],**{k:c[k] for k in ('intent','claim','decision')},
              questions=[dict(q,groups=unit['groups'],tokens=row[3]) for q,row in zip(brief[page],c['qa'])])
    dump(d/'plan.json',plan)
    render(d/'facts.txt',d/'frozen.json',d/'plan.json',d/'A.svg',d/'B.svg',d/'history.json',d/'job')
    return audit(d/'job',d/'brief.json',(d/'pin').read_text().strip(),True)

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('case',choices=['revenue','inspection','network','orders'])
    a.add_argument('directory',type=Path)
    a.add_argument('--prior',type=Path,action='append',default=[],help='Earlier PNG, repeat once per image')
    a.add_argument('--step',choices=['prepare','draw','both'],default='both')
    args=a.parse_args()
    if args.step in ['both','prepare']:prepare(args.case,args.directory,args.prior)
    if args.step in ['both','draw']:print(json.dumps(make(args.case,args.directory),ensure_ascii=False))
