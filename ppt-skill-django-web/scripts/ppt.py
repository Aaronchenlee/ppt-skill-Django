"""Create local, revision-specific previews and native editable PPTX without a service."""
import argparse
import base64
import html
import importlib
import json
import os
from pathlib import Path
import sys
import tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(HERE))
sys.dont_write_bytecode=True
from frame import digest,dump,load,sha,require,guard,estimate,spacing_alerts

def capabilities():
    from typefaces import report
    from office_check import probe
    fonts=report()
    deps={}
    for key,mod in [('Pillow','PIL.Image'),('numpy','numpy'),('fonttools','fontTools.svgLib.path'),
                    ('lxml','lxml.etree'),('python-pptx','pptx'),('python-docx','docx'),('PyMuPDF','pymupdf')]:
        try:
            importlib.import_module(mod)
            deps[key]=True
        except (ImportError,OSError,AttributeError):
            deps[key]=False
    png=all(deps[k] for k in ('Pillow','numpy','fonttools','lxml')) and fonts['ok']
    engine=None
    if png:
        from proof import Press
        with Press() as press:
            engine=press.version
    return dict(python=sys.version.split()[0],packages=deps,fonts=fonts,png=png,
                renderer=engine,writer='native' if png and deps['python-pptx'] else 'lite',
                office_check=probe(),pdf=deps['PyMuPDF'],svg=True,docx=True,pptx=True)

def doctor():
    needed = ('scripts/model_outcomes.py','scripts/model_intent.py','scripts/model_rules.py','scripts/model_peers.py','scripts/arrange.py','references/quality.md','scripts/model_input.py','scripts/model_scene.py','scripts/model_text.py',
              'scripts/model_spatial.py','scripts/model_cycles.py','scripts/model_paths.py','scripts/brief_scene.py','scripts/brief_input.py','scripts/role_art.py','scripts/logic_blocks.py',
              'scripts/visual_gate.py','references/brief.md','references/models.md','assets/models.json','assets/brief.json','assets/brief_modes.json','scripts/ink.py','scripts/consulting_icons.py','scripts/spatial.py',
              'scripts/speech.py','scripts/framework.py','scripts/row_diagrams.py',
              'scripts/organization_marks.py','scripts/mark_paths.py','scripts/photo_evidence.py',
              'assets/framework.json','assets/combined.json','assets/consulting-elements.png','references/relations.md',
              'references/subheads.md','references/presentation.md','scripts/scenes.py','scripts/technical.py','scripts/optics.py',
              'scripts/typefaces.py','scripts/artwork.py','scripts/office_check.py','scripts/flow.py',
              'scripts/arrow_audit.py','scripts/shape_flow.py','scripts/connectors.py','scripts/style_guard.py',
              'scripts/layout.py','scripts/fit_content.py','scripts/office_art.py','scripts/cycle_bands.py',
              'scripts/business.py','scripts/fabrication.py','scripts/composition.py','scripts/catalog.py',
              'scripts/proof.py','scripts/design_check.py','scripts/template_probe.py','scripts/gallery.py',
              'scripts/figures.py','scripts/cases.py','assets/flow.json','assets/example.json','assets/offline.html',
              'assets/artwork-index.png','assets/illustrated-layouts.png','assets/style.json','scripts/lite.py',
              'scripts/compose.py','scripts/public_design.py','scripts/native.py','scripts/portable_render.py','scripts/sources.py',
              'scripts/studio.py','references/portable.md','references/composition.md','references/native.md')
    names=['huawei','huawei_relations','design_patterns','chart_design_profiles','page_design_profiles','arrow_examples']
    files=[*needed,*('assets/design-knowledge/'+n+'.json' for n in names),
           *('assets/cases/'+n+'.json' for n in ('orders','network','revenue','inspection'))]
    missing=[p for p in files if not (ROOT/p).is_file()]
    if missing:
        return dict(missing_files=missing,notice='技能目录不完整。请保留 scripts、assets 和 references 的层次及原名。')
    from artwork import LABELS
    out=capabilities()
    out['catalog']={n:len(load(ROOT/'assets/design-knowledge'/(n+'.json'))['records']) for n in names}
    from public_design import ROUTES, guidance
    from catalog import search_arrows
    out['catalog']['arrow_examples']=len(search_arrows('*',1000))
    out['public_relations']=[guidance(r)['relation'] for r in ROUTES]
    out['artwork']=len(LABELS)
    from role_art import KINDS
    from brief_input import _MODES
    out['brief']=dict(modes=list(_MODES),subjects=list(KINDS),example='assets/brief.json')
    from model_input import catalog,JOINS
    out.update(version='4.0',models=list(catalog()),joins=list(JOINS))
    out['missing_files']=missing
    out['next']=f'python -X utf8 "{HERE / "ppt.py"}" make "{ROOT / "assets/models.json"}" trial --pptx'
    if not out['png']:
        out['notice']='精简模式可生成可编辑PPTX与SVG。真实字形和PNG可用增强环境或在浏览器中查看。'
    return out

def check_svg(svg,profile,full):
    from style_guard import enforce
    from arrow_audit import require_clear
    frame=guard(svg)
    if frame.get('data-diagram'):
        from visual_gate import require_diagram
        require_diagram(svg,frame.get('data-diagram'))
    enforce(svg)
    require_clear(svg)
    if not full:
        marks,issues=estimate(svg)
        info=dict(bounds='estimated',glyphs='unverified',review=spacing_alerts(marks,svg))
        png=None
    else:
        from proof import Press
        from design_check import assess
        with Press() as press:
            png,_,marks,issues=press.draw(svg)
            info=assess(svg,profile,rendered=(png,marks,issues))
            info['renderer']=press.version
        require(not info['style_issues'],str(info['style_issues']))
    require(not issues,'须修复版面 '+str(issues[:3]))
    from composition import body_text, box_distance
    from speech import presentation
    info['presentation']=presentation(body_text(marks),{},box_distance)
    from visual_gate import verify
    if b'data-brief' in svg:
        info['brief']=verify(svg,marks)
    return png,marks,info


def _private_view(folder,items):
    """Standalone visual preview. Never includes frozen records, raw originals or hidden answers."""
    body=[]
    for i,variants in enumerate(items,1):
        views=[]
        for file in variants:
            uri='data:image/'+('png' if file.suffix=='.png' else 'svg+xml')+';base64,'
            url=uri+base64.b64encode(file.read_bytes()).decode('ascii')
            name=html.escape(file.stem)
            views.append(f'<figure><figcaption>{name}　<button>保存PNG</button></figcaption><img src="{url}" alt="{name}"></figure>')
        body.append(f'<section><h2>{i:02d}</h2>'+''.join(views)+'</section>')
    page="""<!doctype html><html lang="zh"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data: blob:; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>图稿对照</title><style>body{margin:3vw;background:#f2f4f7;font:16px/1.6 system-ui;color:#222}
main{max-width:1820px;margin:auto}section{display:flex;gap:18px;margin:24px 0 46px;flex-wrap:wrap}figure{margin:0;flex:1 1 500px}
img{width:100%;display:block;cursor:zoom-in}figcaption{margin-bottom:10px}button{border:0;color:#164f83;background:white;padding:8px 18px;cursor:pointer}
section.large figure{flex-basis:100%}h2{margin:0;color:#164f83}</style>
<main><h1>图稿对照</h1>点击图稿切换大图。请核对数据、例外条件和字体显示。浏览器导出的SVG预览可能替换字体。""" + ''.join(body) + """
</main><script>
for(const f of document.querySelectorAll('figure')){
 const img=f.querySelector('img');
 img.onclick=()=>f.parentElement.classList.toggle('large');
 f.querySelector('button').onclick=async()=>{
   await img.decode();const c=document.createElement('canvas'); c.width=1920;c.height=1080;
   c.getContext('2d').drawImage(img,0,0,1920,1080);
   const a=document.createElement('a');a.href=c.toDataURL('image/png');a.download=img.alt+'.png';a.click()
 }
}
</script></html>"""
    (folder/'preview.html').write_text(page,encoding='utf-8')


def _bundle(folder,groups,profile,cap,provenance):
    items=[]
    pages=[]
    for i,group in enumerate(groups,1):
        views=[]
        variants=[]
        for j,svg in enumerate(group):
            k=f'P{i:02d}'+('ABCDE'[j])
            if isinstance(svg,tuple):
                svg,(png,_,report)=svg
            else:
                png,_,report=check_svg(svg,profile,cap['png'])
            path=folder/(k+'.svg')
            path.write_bytes(svg)
            if png:
                path=folder/(k+'.png')
                path.write_bytes(png)
            dump(folder/(k+'.json'),report)
            views.append(path)
            variants.append(dict(id=k,svg=sha(svg),png=sha(png) if png else None))
        items.append(views)
        pages.append(variants)
    _private_view(folder,items)
    out=dict(schema='portable-preview/1',profile=profile,pages=pages,source=provenance,
             renderer=cap['renderer'],independent_review='pending',acceptance='unrecorded')
    dump(folder/'preview.json',out)
    return out


def _selections(inputs,variant):
    """Resolve in manifest order. Never silently substitute a new vector for its preview."""
    chosen=[]
    for x in inputs:
        path=Path(x)
        if path.is_file():
            require(path.suffix.lower()=='.svg','输入需为Sheet SVG或预览目录')
            if (path.parent/'preview.json').exists():
                m=load(path.parent/'preview.json')
                entries=[v for row in m['pages'] for v in row if v['id']==path.stem]
                require(len(entries)==1,'文件与预览记录不匹配')
                chosen.append((path,entries[0],m['profile']))
            elif (path.parent/'manifest.json').exists() and path.name in {'page.svg','other.svg'}:
                chosen.extend(_selections([path.parent],'A' if path.name=='page.svg' else 'B'))
            else:
                chosen.append((path,None,None))
        elif (path/'preview.json').is_file():
            m=load(path/'preview.json')
            require(m['schema']=='portable-preview/1','未知预览版本')
            for i,row in enumerate(m['pages'],1):
                tag=f'P{i:02d}'+variant
                entry=next((v for v in row if v['id']==tag),None)
                require(entry is not None,'找不到 '+tag)
                chosen.append((path/(tag+'.svg'),entry,m['profile']))
        elif (path/'manifest.json').is_file():
            from studio import locked,check
            r,p,_,_=locked(path)
            require(not p['gaps'],'此页有未解决的证据缺口')
            reviewed=any((path/name).exists() for name in ('first.json','blind.json','review.json'))
            if reviewed:
                check(path)
            stem='page' if variant=='A' else 'other'
            chosen.append((path/(stem+'.svg'),dict(svg=r['files'][stem+'.svg'],png=r['files'][stem+'.png']),None))
        else:
            raise ValueError(f'没有找到可读取的预览或图稿 {path}')
    require(chosen and len(set(p.resolve() for p,_,_ in chosen))==len(chosen),'请选择不重复的页稿')
    return chosen


def export(inputs,out,cap,variant='A',profile='ict'):
    out=Path(out)
    receipt=out.with_suffix('.checks.json')
    require(out.suffix.lower()=='.pptx' and not out.exists() and not receipt.exists(),'请用新的 .pptx 文件名')
    entries=_selections(inputs,variant)
    selections=[]
    raw=[]
    for path,ref,style in entries:
        svg=path.read_bytes()
        if ref:
            require(sha(svg)==ref['svg'],'图稿已变更，请另建版本 '+str(path))
            if ref['png']:
                require(digest(path.with_suffix('.png'))==ref['png'],'预览图已变更 '+str(path))
                require(cap['png'],'核对既有PNG需恢复生成时的渲染环境。')
        png,marks,report=check_svg(svg,style or profile,cap['png'])
        if ref and ref['png']:
            require(sha(png)==ref['png'],'预览重放不一致，请核对字体和渲染器，变更后重新出图。')
        selections.append(dict(file=path.name,svg=sha(svg),replayed=bool(ref and ref['png']),
                               review=report.get('review',[])))
        raw.append((svg,marks))
    out.parent.mkdir(parents=True,exist_ok=True)
    if cap['writer']=='native':
        from native import build
        data,record=build(raw)
        record['mode']='native'
    else:
        import lite
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            paths=[]
            for i,(svg,_) in enumerate(raw):
                paths.append(d/f'{i}.svg')
                paths[-1].write_bytes(svg)
            record=lite.export(paths,d/'deck.pptx')
            data=(d/'deck.pptx').read_bytes()
    from visual_gate import verify_export
    audit=verify_export(raw,data)
    if audit:record['brief']=audit
    record.update(selection=selections,renderer=cap['renderer'],acceptance='unrecorded')
    with out.open('xb') as f:f.write(data)
    with receipt.open('xb') as f:f.write(json.dumps(record,ensure_ascii=False,indent=2).encode())
    return dict(pptx=str(out),pages=len(entries),mode=record['mode'],checks=str(receipt))


def produce(groups,output,profile,cap,pptx,source=None,variant='A'):
    dest=Path(output)
    require(not dest.exists(),'目标目录已存在，请另建版本 '+str(dest))
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        folder=Path(temp)/'content'
        folder.mkdir()
        m=_bundle(folder,groups,profile,cap,source)
        require(m['pages'],'至少需要一个页面')
        if pptx:
            export([folder],folder/'deck.pptx',cap,variant,profile)
        folder.rename(dest)
    return dict(directory=str(dest),pages=len(m['pages']),preview='PNG' if cap['png'] else 'SVG',
                pptx=str(dest/'deck.pptx') if pptx else None,writer=cap['writer'] if pptx else None,
                renderer=cap['renderer'],review='pending')


def make(spec,output,cap,pptx,variant='A',source=None,alternatives=2,previous=None):
    from compose import draw,diagram
    data=load(spec)
    require(isinstance(data.get('pages'),list) and data['pages'],'缺少 pages')
    from public_design import plan,confirm_body
    planned=[]
    for i,p in enumerate(data['pages'],1):
        try:planned.append(plan(p))
        except (KeyError,ValueError,TypeError) as exc:
            raise ValueError(f'P{i:02d} {exc}') from exc
    normalized=[page for page,_ in planned]
    provenance={'spec':digest(spec),'public_design':[guide for _,guide in planned]}
    if source:
        from sources import freeze
        fr=freeze(source,{f'P{i:02d}':p['refs'] for i,p in enumerate(normalized,1)})
        provenance.update(original=fr['source_sha256'],selection=fr['selection'],freeze=fr['sha256'],
                          warnings=fr['warnings'],visuals=fr['visuals'])
    elif any(p.get('refs') for p in normalized):
        raise ValueError('有原文键时用 --source 指定原件。')
    from arrange import history_of
    history=history_of(load(Path(previous))) if previous else []
    profile=data.get('profile','ict')
    limit=max(alternatives,1+'ABCDE'.index(variant))
    def scenes():
        for i,(page,guide) in enumerate(planned,1):
            try:
                if page['kind'] in ('brief','model'):
                    if page['kind']=='model':
                        from model_scene import variants as briefs
                    else:from brief_scene import variants as briefs
                    cache={}
                    def validate(svg):
                        cache[svg]=check_svg(svg,profile,cap['png'])
                    if page['kind']=='model':
                        drafts=briefs(page,i,profile,validate,guide,history,limit)
                        opts=guide['candidates']
                        chosen=next((o for o in opts if o['candidate']==variant),opts[0])
                        sig=guide['selected']=chosen['signature']
                        guide['repeat']=bool(history and history[-1]==sig)
                        if guide['repeat']:guide['repeat_reason']='关系、净空或显式选项限制。保留原意，复核是否需要同版比较。'
                        history.append(sig)
                    else:
                        drafts=briefs(page,i,profile,validate,guide)
                        from arrange import equivalent
                        readings=[r for r in guide['attempts'] if r.get('candidate')]
                        sigs=['single/'+equivalent(page['mode'],len(page['items']),r['alternative']) for r in readings]
                        if len(sigs)==2 and history and sigs[0]==history[-1] and sigs[1]!=sigs[0]:
                            drafts.reverse()
                            sigs.reverse()
                            readings[0]['candidate']='B'
                            readings[1]['candidate']='A'
                        guide['selected']=sigs[1] if len(sigs)>1 and variant=='B' else sigs[0]
                        guide['repeat']=bool(history and history[-1]==guide['selected'])
                        history.append(guide['selected'])
                        drafts=drafts[:limit]
                    yield [(svg,cache[svg]) for svg in drafts]
                    continue
                history.append('legacy/'+page['kind'])
                if page['kind']=='framework':
                    from framework import variants as frameworks
                    variants=frameworks(page,i,profile)
                elif page.get('kind')=='diagram':
                    variants=[diagram(page,i,profile,k) for k in ('draw','other') if k in page]
                    require('draw' in page,'缺少 draw')
                    if len(variants)==2:
                        require(variants[0]!=variants[1],'两案完全相同')
                else:
                    variants=[draw(page,i,profile,alt) for alt in (False,True)]
                for svg in variants:
                    confirm_body(svg,page.get('keep'))
                yield variants
            except (KeyError,ValueError) as e:
                raise ValueError(f'P{i:02d} {e}') from e
    return produce(scenes(),output,profile,cap,pptx,provenance,variant)


def examples(out,cap,pptx):
    from ink import Sheet
    import scenes
    from xml.etree import ElementTree as ET
    def groups():
        for name in ('revenue','inspection','network','orders'):
            c=load(ROOT/'assets/cases'/(name+'.json'))
            variants=[]
            for alt in (False,True):
                sheet=Sheet(c['profile'])
                sheet.header(c['page'],c['topic'],c['claim'],c['lead'])
                getattr(scenes,name)(sheet,c,alt)
                sheet.foot(c['foot'])
                variants.append(ET.tostring(sheet.root,encoding='utf-8'))
            yield variants
    return produce(groups(),out,'ict',cap,pptx,{'kind':'design_examples'})


def previous_renderer(paths):
    """Reuse the recorded rendering family, then still require byte-level replay."""
    families=set()
    for entry in paths:
        d=entry if entry.is_dir() else entry.parent
        if (d/'preview.json').is_file():
            version=load(d/'preview.json').get('renderer')
        elif (d/'manifest.json').is_file() and (d/'measure.json').is_file():
            version=load(d/'measure.json').get('engine')
        else:
            continue
        if version is None: families.add('lite')
        elif version.startswith('python-preview-'): families.add('python')
        elif version.startswith('Inkscape '): families.add('inkscape')
    require(len(families)<=1,'选定图稿使用了不同渲染器，请在同一环境重绘并核对。')
    return next(iter(families),None)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    sub=ap.add_subparsers(dest='command',required=True)
    sub.add_parser('doctor',help='检查运行模式、字体、可选组件和本地资产')
    pl=sub.add_parser('plan',help='在绘图前逐页检查关系和候选构图')
    pl.add_argument('spec',type=Path)
    pl.add_argument('--previous',type=Path)
    sub.add_parser('relations',help='按业务意图发现图形及其输入条件')
    sub.add_parser('models',help='列出无坐标框图、要素数量与组合方式')
    g=sub.add_parser('guide',help='按业务关系查随包设计库，列出构图依据与误读风险')
    g.add_argument('relations',nargs='*')
    g.add_argument('-o','--out',type=Path,help='在工作目录创建可填写的业务JSON，不覆盖已有文件')
    g.add_argument('--join',help='将两三个关系放在同一页，配合 --out 使用')
    for cmd in ['demo','make','preview','export','examples']:
        p=sub.add_parser(cmd)
        if cmd=='make':
            p.add_argument('spec',type=Path)
            p.add_argument('--source',type=Path)
            p.add_argument('--alternatives',type=int,choices=range(1,6),default=2,help='每页至多尝试输出几种可行构图')
            p.add_argument('--previous',type=Path,help='可选，仅参照本次项目上一份 preview.json 的构图类型')
        if cmd in ('preview','export'):
            p.add_argument('inputs',nargs='+',type=Path)
            p.add_argument('-o','--out',required=True,type=Path)
            p.add_argument('--profile',choices=['ict','bnc','strategy','stage'],default='ict')
        else:
            p.add_argument('out',type=Path)
        if cmd in ('make','examples'):
            p.add_argument('--pptx',action='store_true',help='同时导出可编辑PPTX')
        if cmd in ('make','export'):
            p.add_argument('--variant',choices=list('ABCDE'),default='A')
        p.add_argument('--lite',action='store_true',help='纯结构校验，SVG预览与精简导出')
        p.add_argument('--renderer',choices=['python','inkscape','auto'])
    ict = sub.add_parser('ict', help='检索 ICT 原页或按业务 JSON 复用原生图形')
    mode = ict.add_mutually_exclusive_group(required=True)
    mode.add_argument('--find', help='版式关键词')
    mode.add_argument('--spec', type=Path)
    ict.add_argument('-o', '--out', type=Path)
    ict.add_argument('--template', type=Path)
    ict.add_argument('--reference', type=Path)
    m=sub.add_parser('master', help='V5 浅色母版与原生样页')
    options=m.add_mutually_exclusive_group(required=True)
    options.add_argument('--catalog', action='store_true')
    options.add_argument('--input', type=Path)
    options.add_argument('--sample', help='layout:1 或 decision:1')
    m.add_argument('--template',type=Path)
    m.add_argument('-o','--out',type=Path)
    a=ap.parse_args()
    if a.command=='master':
        import master_v5
        print(json.dumps(master_v5.run(a),ensure_ascii=False,indent=2))
        return 0
    if a.command == 'ict':
        import ict_native
        if a.spec and not a.out:
            ict.error('--spec 需要 --out')
        result = (ict_native.build(a.spec, a.out, template=a.template, reference=a.reference)
                  if a.spec else ict_native.search(a.find))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if a.command=='plan':
        from public_design import plan
        from arrange import candidates,history_of,equivalent
        history=history_of(load(a.previous)) if a.previous else []
        data=load(a.spec)
        require(isinstance(data.get('pages'),list) and data['pages'],'缺少 pages')
        rows=[]
        for j,raw in enumerate(data['pages'],1):
            try:
                page,guide=plan(raw)
                if page['kind']=='model':
                    options=candidates(page,history)
                    keys=list(dict.fromkeys(c['signature'] for c in options))
                    sig=keys[0]
                    rows.append(dict(page=j,intents=guide['intents'],decision=guide['rationale'],
                                first=sig,why=options[0]['reason'],candidates=keys[:5],
                                repeat=bool(history and history[-1]==sig)))
                else:
                    sig='single/'+equivalent(page.get('mode',page['kind']),len(page.get('items',[])))
                    rows.append(dict(page=j,first=sig))
                history.append(sig)
            except (ValueError,KeyError,TypeError) as e:
                rows.append(dict(page=j,error=str(e)))
        ok=not any('error' in v for v in rows)
        print(json.dumps(dict(ok=ok,pages=rows,notice='仅预检语义与候选构图，实际版面以 make 排版校验为准。'),ensure_ascii=False,indent=2))
        return 0 if ok else 2
    if a.command=='relations':
        from model_intent import describe,LAYOUTS,ROLES
        print(json.dumps(dict(version='4.0',relations=describe(),layouts=LAYOUTS,roles=ROLES),ensure_ascii=False,indent=2))
        return 0
    if a.command=='models':
        from model_input import JOINS,catalog
        print(json.dumps(dict(version='4.0',models=catalog(),join=JOINS),ensure_ascii=False,indent=2))
        return 0
    if a.command=='guide':
        from public_design import guidance,ROUTES
        routes={'主图与佐证':'hub','中心构成':'hub','共同支撑':'support','范围展开':'spread',
                '同位对照':'compare','对照':'compare','多因一果':'converge','分层':'layers',
                '分流':'branch','架构':'layers','并列':'compare'}
        from model_input import name, catalog
        def selection(r):
            from model_intent import INTENTS,ALIASES
            key='peers' if r=='并列' else name(r) or (INTENTS[ALIASES[r]][0] if r in ALIASES else None)
            if key:
                example=None
                for template in ('models','brief_modes','brief'):
                    for page in load(ROOT/('assets/'+template+'.json'))['pages']:
                        ms=page.get('models') or [page.get('model',page)]
                        for obj in ms:
                            if name(obj.get('type',obj.get('mode','hub')))==key:
                                example={k:v for k,v in obj.items() if k in ('heading','items','center','axes','end','left','right','governor','intent','evidence','role')}
                        if example:break
                    if example:break
                proposal=dict(kind='model',title='替换为结论',model=dict(type=key,**(example or {})),foot='模拟示意')
                if key=='peers' and r in ALIASES and INTENTS[ALIASES[r]][0]==key:
                    proposal['model'].pop('type')
                    proposal['model']['intent']=ALIASES[r]
                result=dict(relation=r,**catalog()[key],schema='references/models.md',
                            example={'pages':[proposal]},notice='示例只演示字段，请替换全部事实和口径。')
                if r in ROUTES:result.update(guidance(r))
                return result
            guide=guidance(r)
            if r in routes:
                guide['new_page']={'kind':'brief','mode':routes[r],'schema':'references/brief.md',
                                   'use':'新页先按语义输入，组合框图用kind=model'}
            return guide
        require(not a.join or a.out,'--join 需配合 --out 指定业务文件')
        if a.out:
            from model_input import normalize
            require(a.relations and a.out.suffix.lower()=='.json','请提供至少一个图名和新的 .json 文件')
            pages=[]
            for relation in a.relations:
                guide=selection(relation)
                require('example' in guide,'请用 models 列出的图名生成业务样例')
                pages.append(guide['example']['pages'][0])
            if a.join:
                pages=[dict(kind='model',title='替换为结论',models=[p['model'] for p in pages],
                            join=a.join,foot='模拟示意')]
            for page in pages:normalize(page)
            with a.out.open('x',encoding='utf-8') as f:
                f.write(json.dumps({'pages':pages},ensure_ascii=False,indent=2)+'\n')
            print(json.dumps(dict(spec=str(a.out),pages=len(pages),notice='已写入模拟示意，请替换全部业务内容再执行 make。'),ensure_ascii=False))
            return 0
        print(json.dumps([selection(r) for r in a.relations] if a.relations else list(dict.fromkeys([*ROUTES,*catalog()])),
                         ensure_ascii=False,indent=2))
        return 0
    if a.command=='doctor':
        result=doctor()
        print(json.dumps(result,ensure_ascii=False,indent=2))
        return 2 if result['missing_files'] else 0
    os.environ.pop('PPT_METRICS',None)
    if a.command=='export' and not a.lite and not a.renderer:
        previous=previous_renderer(a.inputs)
        if previous=='lite':a.lite=True
        elif previous and os.getenv('PPT_RENDERER','auto')=='auto':a.renderer=previous
    if a.renderer:os.environ['PPT_RENDERER']=a.renderer
    cap=dict(png=False,renderer=None,writer='lite') if a.lite else capabilities()
    if not cap['png']:os.environ['PPT_METRICS']='estimate'
    if a.command=='export':
        result=export(a.inputs,a.out,cap,a.variant,a.profile)
    elif a.command=='preview':
        result=produce(([p.read_bytes()] for p in a.inputs),a.out,a.profile,cap,False)
    elif a.command=='examples':
        result=examples(a.out,cap,a.pptx)
    elif a.command=='demo':
        result=make(ROOT/'assets/example.json',a.out,cap,True)
    else:
        result=make(a.spec,a.out,cap,a.pptx,a.variant,a.source,a.alternatives,a.previous)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0


if __name__=='__main__':
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f'{type(exc).__name__} {exc}',file=sys.stderr)
        raise SystemExit(2)
