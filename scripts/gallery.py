"""Make an offline viewer from checked jobs. No approval or rebuild controls."""
import argparse, base64, html
from pathlib import Path
from studio import check,locked,review
from proof import digest,load,require,readpic,sig
esc=lambda v:html.escape(str(v),quote=True)
def img(path,alt):
    readpic(path)
    return '<img alt="'+esc(alt)+'" src="data:image/png;base64,'+base64.b64encode(path.read_bytes()).decode()+'">'
CSS="""
*{box-sizing:border-box}html{scroll-padding-top:81px}body{margin:0;background:#f4f5f6;color:#1D1D1A;font:15px/1.65 'Microsoft YaHei','Noto Sans CJK SC',sans-serif}
header{display:flex;justify-content:space-between;align-items:center;gap:20px;background:#22252a;color:#fff;padding:17px 4%}
header b{font-size:18px;}header span{color:#ebedf0}nav{z-index:3;position:sticky;top:0;background:#fff;display:flex;gap:8px;overflow-x:auto;align-items:center;padding:12px 4%;}
a{text-decoration:none;color:#363636}nav a{white-space:nowrap;padding:5px 11px;border-radius:3px;font-weight:600}nav a:hover,nav a.active{color:white;background:#c7000b}
main{max-width:1700px;margin:auto;padding:0 3.5% 44px}h1{font-size:clamp(24px,2.4vw,40px);line-height:1.3;margin:32px 0 6px}p{margin:5px 0 14px}h2{font-size:24px;margin:0}section{margin:29px auto 42px;max-width:1470px}section:target .id{background:#363636;color:#fff}
.tools,.tools>div{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.tools{justify-content:space-between;margin:14px 0}.id{font-weight:700;color:#363636;background:#e8e8e8;padding:2px 10px}
label,.save,summary{cursor:pointer;color:#363636;font-weight:600}label,.save{background:white;padding:7px 13px;border:0;border-radius:2px}
input[type=radio]{width:1px;height:1px;position:absolute;opacity:0}
.compare:checked~.tools .pair,.show:checked~.tools .c,.alt:checked~.tools .a{background:#363636;color:white;border-color:#363636}
.view{display:grid;gap:14px;align-items:start}figure{margin:0;display:none;background:#fff;box-shadow:0 5px 19px #163f5512}figure img{max-width:100%;height:auto;display:block;cursor:zoom-in}figure{min-width:0}figcaption{font-size:14px;padding:7px 14px;color:#555555;}
.compare:checked~.view .current,.compare:checked~.view .alternate,.show:checked~.view .current,.alt:checked~.view .alternate{display:block}.compare:checked~.view{grid-template-columns:1fr 1fr}
.status{color:#444B54}.stop{color:#c7000b}.abstract{margin:16px 0 0;font-size:16px}
details{margin-top:10px;padding:12px 20px;background:white}summary{font-size:15px}details p{margin-top:10px}small{color:#555555;overflow-wrap:anywhere}table{overflow-wrap:anywhere;border-collapse:collapse;width:100%;font-size:14px;margin-top:12px}td,th{padding:8px 10px;text-align:left;vertical-align:top}td:first-child{width:26%}td:last-child{width:17%;color:#363636}th{color:#222}thead,tbody tr:nth-child(even){background:#f2f2f2}
dialog{max-width:none;max-height:none;overflow:auto;width:100vw;height:100vh;border:0;padding:0;background:#162d3a;cursor:zoom-out}dialog img{display:block;max-width:none;margin:auto}dialog button{position:fixed;top:10px;right:20px;padding:10px 15px;border:none;cursor:pointer;font-size:16px}
.objects{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(153px,100%),1fr));gap:18px;margin:14px auto 18px}.objects a{display:flex;flex-direction:column;align-items:center;justify-content:flex-end;gap:8px;font-size:14px;padding:11px 5px}.objects a:hover,.objects a:focus{background:#f4f5f6;color:#c7000b}.objects img{height:88px;width:100%;max-width:164px;object-fit:contain}.objects .sign img{width:52px}.objects b{font-weight:400;color:#73777b}
@media(max-width:980px){header{display:block}header span{display:block;font-size:13px}.compare:checked~.view{grid-template-columns:1fr}label,.save{font-size:13px;padding:6px 9px}h2{font-size:20px}table{font-size:13px}td,th{padding:5px 3px}details{padding:9px 10px}}
@media print{nav,header,h1,main>p,.tools,details,.abstract,dialog,figure{min-width:0}figcaption{display:none!important}body,main{margin:0;padding:0;background:white}section{break-after:page;margin:0}.view{display:block!important}figure{display:none!important;box-shadow:none}.view .current{display:block!important}}
"""
JS="""
const popup=document.querySelector('dialog');
document.querySelectorAll('section').forEach(el=>{
 const pic=el.querySelector('.current img'),save=el.querySelector('.save');
 save.href=pic.src;
 el.querySelectorAll('figure img').forEach(p=>p.addEventListener('click',()=>{
  popup.querySelector('img').src=p.src; popup.showModal();popup.scrollTo(0,0)
 }));
});
popup.addEventListener('click',()=>popup.close());
function mark(){document.querySelectorAll('nav a').forEach(a=>a.classList.toggle('active',a.hash===location.hash))}
addEventListener('hashchange',mark);mark();
"""
def artwork_links(keys):
    if not keys:return ''
    from artwork import LABELS,SIGNS,KINDS,vector
    require(isinstance(keys,list) and len(keys)==len(set(keys)) and set(keys)<=set(LABELS),'Use unique, known illustration keys')
    links=[]
    for key in keys:
        name=esc(LABELS[key])
        uri='data:image/svg+xml;base64,'+base64.b64encode(vector(key)).decode('ascii')
        kind='sign' if key in SIGNS or key in KINDS else 'object'
        links.append(f'<a class="{kind}" href="{uri}" download="{name}.svg"><img alt="{name}" src="{uri}"><span>{name} <b>↓</b></span></a>')
    return (f'<details><summary>取用本组插图和图标　{len(keys)} 个 SVG</summary>'
            '<p>点击任一图形单独保存透明背景矢量图。示意图不代表特定产品型号或规格。</p>'
            '<div class="objects">'+''.join(links)+'</div></details>')

def tile(entry,idx):
    d=Path(entry['job'])
    p=load(d/'plan.json')
    if not p['gaps']:ref=check(d)
    else:
        r,p,f,m=locked(d)
        b=load(d/'blind.json')
        require(load(d/'first.json')==b['figures'],'first read mismatch')
        try:review(r,p,f,m,b,load(d/'review.json'))
        except ValueError as e:
            if str(e)!='source evidence still blocked':raise
        ref={'png_sha256':digest(d/'page.png')}
    status='<b class="stop">补证诊断 · 仍阻断</b>' if p['gaps'] else '<b class="status">主稿通过独立读图</b>'
    if entry.get('prior'):
        raise ValueError('历史稿仅用于工作区核对。对外图集只展示通过风格检查的新稿。')
    title=entry['name'];key='p'+str(idx)
    opts=[('show','c','主稿')]+[('alt','a','备选稿'),('compare','pair','两案对照')]
    fields=''.join(f'<input type="radio" class="{cl}" name="{key}" id="{key}{i}" '+('checked' if cl=='show' else '')+'>' for cl,i,_ in opts)
    labels=''.join(f'<label for="{key}{i}" class="{i}">{label}</label>' for cl,i,label in opts)
    page=esc(p['page']);version=esc(p['version']);label=esc(entry.get('number',p['page']))
    rev=load(d/'review.json');b=load(d/'blind.json')
    def figure(f,cap,k):return '<figure class="'+k+'">'+img(Path(f),cap)+'<figcaption>'+esc(cap)+'</figcaption></figure>'
    views=figure(d/'page.png','主稿  ·  '+page+' / '+version,'current')+figure(d/'other.png','备选构图  ·  供比较','alternate')
    link=entry.get('url','')
    if link and not link.startswith('https://'):raise ValueError('HTTPS source required')
    more=f'　<a href="{esc(link)}" target="_blank" rel="noreferrer noopener">查看业务来源</a>' if link else ''
    sample=entry.get('sample')
    if sample:
        from catalog import references
        index={x['id']:x for x in references()}
        material=index[sample['id']]
        if sample['page'] not in material['pages'] or not material['url'].startswith(('https://e.huawei.com/','https://consumer.huawei.com/')):
            raise ValueError('Unverified layout sample')
        more+=f'　<a href="{esc(material["url"])}" target="_blank" rel="noreferrer noopener">版式参照　{esc(material["title"])} 第{int(sample["page"])}页</a>'
    tr=''
    for q in p['questions']:
        k=q['id'];a,loc,quote=b['answers'][k]
        tr+='<tr><td>'+esc(q['question'])+'</td><td>'+esc(a)+'<br><small>'+esc(loc)+'　「'+esc(quote)+'」</small></td><td>'+esc(rev['references'][k])+'</td></tr>'
    block=f"""<section id="{key}">{fields}
<div class="tools"><div><span class="id">{page} / {version}</span><h2>{esc(title)}</h2>{status}</div>
<div>{labels}<a class="save" download="{label}-{version}.png">保存主稿 PNG</a></div></div>
<div class="view">{views}</div><p class="abstract">{esc(entry.get('note',''))}{more}</p>
{artwork_links(entry.get('artwork'))}
<details><summary>查看选稿依据与 {len(p['questions'])} 项读图记录</summary>
<p><b>选稿依据　</b>{esc(p['decision'])}</p><p><b>独立评审　</b>{esc(rev['finding'])}</p>
<p><b>遮题首读　</b>{esc(' '.join(b['figures']))}</p>
<small>主稿校验值　{ref['png_sha256']}</small>
<table><thead><tr><th>查阅问题</th><th>独立读图原答与位置</th><th>核对原文</th></tr></thead><tbody>{tr}</tbody></table></details></section>"""
    return f'<a href="#{key}">{label}　{esc(title)}</a>',block
def main():
    a=argparse.ArgumentParser();a.add_argument('config');a.add_argument('out');arg=a.parse_args()
    config=load(arg.config)
    nav,content=zip(*(tile(e,i) for i,e in enumerate(config['items'],1)))
    doc=f"""<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(config['title'])}</title><style>{CSS}</style><body>
<header><b>洞察报告高层汇报　/　图稿审阅</b><span>点击图稿查看原尺寸，按 Esc 退出</span></header>
<nav>{''.join(nav)}</nav><main><h1>{esc(config['title'])}</h1><p>{esc(config['intro'])}</p>{''.join(content)}</main>
<dialog><button>关闭　×</button><img alt="原尺寸图"></dialog><script>{JS}</script></body></html>"""
    with open(arg.out,'x',encoding='utf-8') as f:f.write(doc)
if __name__=='__main__':main()
