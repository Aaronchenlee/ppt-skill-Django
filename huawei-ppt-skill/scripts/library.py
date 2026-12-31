"""Offline native PowerPoint library. Requires python-pptx >= 1.0 and Pillow."""
from pathlib import Path
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE as T
from pptx.oxml.ns import qn
from PIL import Image
from zipfile import ZipFile
from io import BytesIO
from hashlib import sha256
import argparse,json,sys
from collections import Counter

def walk(shapes):
    for s in shapes:
        yield s
        if s.shape_type==T.GROUP: yield from walk(s.shapes)

def extract(source,nums,dest):
    p=Presentation(source)
    ids=p.slides._sldIdLst
    old=list(ids)
    if not nums or len(set(nums))!=len(nums) or not all(1<=i<=len(old) for i in nums):
        raise ValueError('Use distinct page numbers within the source deck')
    for i,node in enumerate(old,1):
        ids.remove(node)
        if i not in nums: p.part.drop_rel(node.rId)
    for i in nums: ids.append(old[i-1])
    for key in ('custShowLst','extLst'):
        for node in p._element.findall(qn('p:'+key)): p._element.remove(node)
    if dest.exists(): raise FileExistsError(dest)
    p.save(dest)
    if len(Presentation(dest).slides)!=len(nums): raise ValueError('Please check internal slide links')

def build(a):
    root=a.out
    root.mkdir(parents=True,exist_ok=False)
    for name in ['pages','media','preview']: (root/name).mkdir()
    p=Presentation(a.source)
    tags=a.tags.read_text(encoding='utf-8-sig').splitlines() if a.tags else []
    if tags and len(tags)!=len(p.slides): raise ValueError('Expected one tag line per slide')
    z=ZipFile(a.source)
    media={}
    for name in z.namelist():
        if not name.startswith('ppt/media/'): continue
        key=Path(name).name
        if Path(key).suffix.lower() not in ('.png','.jpg','.jpeg','.gif','.webp'):continue
        data=z.read(name)
        with Image.open(BytesIO(data)) as im: w,h=im.size
        (root/'media'/key).write_bytes(data)
        media[key]=dict(file=key,w=w,h=h,related=[],uses=[],sha256=sha256(data).hexdigest())
    pages=[]
    for n,s in enumerate(p.slides,1):
        shapes=list(walk(s.shapes))
        blocks=[(x.top or 0,x.text.strip()) for x in shapes if x.has_text_frame and x.text.strip()]
        title=next((v for _,v in sorted(blocks,key=lambda x:x[0]) if any('一'<=c<='龥' for c in v)),blocks[0][1] if blocks else str(n))
        pics=[]
        for el in s._element.iter(qn('a:blip')):
            rid=el.get(qn('r:embed'))
            if rid:
                k=Path(str(s.part.related_part(rid).partname)).name
                if k in media and k not in pics: pics.append(k);media[k]['uses'].append(n)
        for rel in s.part.rels.values():
            if not rel.is_external and rel.reltype.endswith('/image'):
                k=Path(str(rel.target_part.partname)).name
                if k in media and k not in pics and n not in media[k]['related']: media[k]['related'].append(n)
        preview=''
        if a.thumbs and (a.thumbs/f'{n}.png').exists():
            preview=f'preview/{n}.png'
            (root/preview).write_bytes((a.thumbs/f'{n}.png').read_bytes())
        tag=tags[n-1] if tags else '其他'
        tables=[' '.join(c.text for c in x.table.iter_cells()) for x in shapes if x.has_table]
        pages.append(dict(n=n,title=' '.join(title.split()),tags=tag,category=tag.split()[0],preview=preview,
            text=' '.join(' '.join(v for _,v in blocks).split())+' '+' '.join(tables),pics=pics,
            groups=sum(x.shape_type==T.GROUP for x in shapes),texts=len(blocks),tables=len(tables),charts=sum(x.has_chart for x in shapes)))
        extract(a.source,[n],root/f'pages/P{n:02}.pptx')
    index=dict(source=sha256(a.source.read_bytes()).hexdigest(),pages=pages,media=list(media.values()))
    data=json.dumps(index,ensure_ascii=False)
    (root/'index.json').write_text(data,encoding='utf8')
    html=Path(__file__).with_name('gallery.html').read_text(encoding='utf8')
    (root/'index.html').write_text(html.replace('__INDEX__',data.replace('<',r'\u003c')),encoding='utf8')
    print(len(pages),len(media),Counter(x['category'] for x in pages))

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('source',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('--thumbs',type=Path)
    ap.add_argument('--tags',type=Path)
    ap.add_argument('--pick',nargs='+',type=int)
    a=ap.parse_args()
    from restore_ict import SOURCE, restore
    if a.source.resolve() == SOURCE: restore()
    if a.pick:extract(a.source,a.pick,a.out)
    else:build(a)
