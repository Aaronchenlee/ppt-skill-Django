"""Render authored vectors locally with Inkscape or the portable backend. Compare form, not copy."""
import io, shutil, base64, os, re
from pathlib import Path
import numpy as np
from PIL import Image
import xml.etree.ElementTree as X
import copy,subprocess,tempfile

from frame import sha, digest, canonical, sig, dump, load, require, guard

class Press:
    """Measure glyph ink in the selected local renderer. Keep it fixed for replay."""
    def __enter__(self):
        choice=os.getenv('PPT_RENDERER','auto').strip().lower()
        require(choice in ('auto','inkscape','python'),'PPT_RENDERER must be auto, inkscape or python')
        self.backend='python'
        from typefaces import report
        fonts=report()
        require(fonts['ok'],'；'.join(fonts['errors']))
        custom=fonts['private']
        if choice=='inkscape' or (choice=='auto' and not custom and shutil.which('inkscape')):
            try:
                self.version=subprocess.check_output(['inkscape','--version'],text=True,
                    encoding='utf-8',errors='replace',timeout=10,stderr=subprocess.STDOUT).strip()
                release=re.search(r'Inkscape\s+(\d+)\.(\d+)',self.version,re.I)
                if choice=='inkscape' or (release and tuple(map(int,release.groups())) >= (1,4)):
                    self.backend='inkscape'
            except (OSError,subprocess.SubprocessError) as exc:
                if choice=='inkscape':
                    raise ValueError('Inkscape unavailable. Use PPT_RENDERER=python for local rendering.') from exc
        if self.backend=='python':
            from portable_render import VERSION
            self.version=VERSION
        return self
    def __exit__(self,*_):pass
    def draw(self,svg):
        root=guard(svg)
        X.register_namespace('','http://www.w3.org/2000/svg')
        X.register_namespace('xlink','http://www.w3.org/1999/xlink')
        m=[]
        for g in root.findall('{*}g'):
            for e in g:
                kind=e.tag.split('}')[-1]
                require(kind!='g','use flat named groups')
                if not e.get('id'):e.set('id','auto'+str(len(m)))
                m.append(dict(id=g.get('id'),key=e.get('id'),kind=kind,s=e.text or '',z=float(e.get('font-size','0'))))
        require(len(m)>0 and len(m)<5000,'empty or oversized scene')
        if self.backend=='python':
            from portable_render import rasterize
            im,dims=rasterize(X.tostring(root,encoding='utf-8'))
        else:
            try:
                im,dims=self._inkscape(root)
            except (OSError,subprocess.SubprocessError) as exc:
                raise ValueError('Inkscape export failed. Re-run drawing and preview together with PPT_RENDERER=python.') from exc
        require(im.size==(3840,1080),'wrong render size')
        labels=[];bad=[]
        for t in m:
            require(t['key'] in dims,'missing drawn object '+t['key'])
            t['box']=dims[t['key']]
            x,y,u,v=t['box']
            if x<-.1 or y<-.1 or u>1920.1 or v>1080.1:bad.append(['overflow',t])
            if t['kind']!='text':continue
            for a in labels:
                l,h,r,d=a['box']
                if min(r,u)-max(l,x)>.4 and min(d,v)-max(h,y)>.4:
                    bad.append(['overlap',a['s'],t['s']])
            labels.append(t)
        if b'data-logo-for' in svg:
            from organization_marks import audit_logos
            # Some renderers add a second, unlabelled visibility pass.
            audit_logos(guard(svg),m)
        if b'data-flow-' in svg:
            from flow import validate
            validate(svg,m)
        def png(x):
            buf=io.BytesIO();im.crop((x,0,x+1920,1080)).save(buf,'PNG');return buf.getvalue()
        return png(0),png(1920),m,bad
    @staticmethod
    def _inkscape(root):
        root.set('width','3840');root.set('viewBox','0 0 3840 1080')
        clone=X.SubElement(root,'g',{'transform':'translate(1920,0)'})
        for g in root.findall('{*}g'):
            if g is clone or g.get('id','_').startswith('_'):continue
            for e in g:
                if e.tag.endswith("image"):
                    # Different photos in the same slot are not a new composition.
                    X.SubElement(clone, "rect", fill="#7294A6",
                                 **{k:e.get(k) for k in ("x","y","width","height")})
                    continue
                if e.tag.endswith("text"):
                    # Fixed marks retain typographic placement, ignoring every character.
                    sz=float(e.get("font-size"));width=175 if sz>=32 else 122
                    left=float(e.get("x"))-{"end":width,"middle":width/2}.get(e.get("text-anchor"),0)
                    X.SubElement(clone,"rect",x=str(left),y=str(float(e.get("y"))-sz*.72),width=str(width),height=str(sz*.65),fill="#7294A6")
                    continue
                dup=copy.deepcopy(e);dup.attrib.pop('id',None);clone.append(dup)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'scene.svg';p.write_bytes(X.tostring(root,encoding='utf-8'))
            out=Path(d)/'img.png'
            result=subprocess.run(['inkscape',str(p),'--export-area-page','--export-background=white','--export-background-opacity=1','--query-all','-o',str(out)],capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=70,check=True)
            dims={}
            for row in result.stdout.splitlines():
                if row.count(',')!=4:continue
                k,*v=row.split(',');x,y,w,h=map(float,v)
                dims[k]=[round(z,2) for z in (x,y,x+w,y+h)]
            im=readpic(out)
        return im,dims

def readpic(p):
    with Image.open(io.BytesIO(p) if isinstance(p,bytes) else p) as img:
        rgb=img.convert('RGB')
        if 'A' in img.getbands():rgb=Image.alpha_composite(Image.new('RGBA',img.size,'white'),img.convert('RGBA')).convert('RGB')
        return rgb
def small(img):
    im=readpic(img).convert('L').resize((96,54),Image.Resampling.LANCZOS)
    a=np.asarray(im,dtype=float)
    # White-paper inversion saturates every pixel on a dark slide. Estimate
    # vertical gradients from the blank outer gutters on stage profiles.
    gutters=np.concatenate([a[:,:2],a[:,-2:]],axis=1)
    if np.median(gutters)<110 and np.mean(gutters<140)>.85:
        marks=np.abs(a-np.median(gutters,axis=1,keepdims=True))
    else:
        marks=255.-a
    return np.clip(marks*1.6,0,255).astype('uint8')
def metrics(a,b):
    a,b=a.astype(float),b.astype(float)
    area=np.maximum(a,b).sum()
    def grid(x):return x.reshape(6,9,8,12).mean((1,3))
    return {'change':round(float(abs(a-b).sum()/max(area,1)),5),
            'mass_shift':round(float(abs(grid(a)-grid(b)).sum()/max(np.maximum(grid(a),grid(b)).sum(),1)),5)}
def distinct(a,b,*,bound_text=False):
    x,y=small(a),small(b)
    # A verified textual statement can have a small footprint. The ordinary
    # figure guard, nonempty images and difference tests remain independent.
    require(min(x.sum(),y.sum())>(0 if bound_text else 11000),'empty composition')
    d=metrics(x,y)
    require(d['change']>=.34 and d['mass_shift']>=.24,'same composition or cosmetic change '+str(d))
    return d
def inventory(files):
    by_id={}
    for p in files:
        im=readpic(p)
        by_id.setdefault(sha(im.tobytes()),{'sha256':digest(p),'labels':[],'thumbnail':base64.b64encode(small(p).tobytes()).decode()})['labels'].append(str(p))
    return by_id
def novelty(full,history,mandatory=True):
    require(bool(history) or not mandatory,'missing reference inventory')
    thumb=small(full);out=[]
    pic=sha(readpic(full).tobytes())
    for k,row in history.items():
        d=metrics(thumb,np.frombuffer(base64.b64decode(row['thumbnail']),dtype='uint8').reshape(54,96))
        require(k!=pic and d['change']>.095,'historical duplicate or near-copy '+str(row['labels'][0]))
        out.append({**d,'old_rgb':k})
    return {'count':len(out),'nearest':sorted(out,key=lambda a:a['change'])[:3]}

def local_delta(old,new,rects):
    a,b=readpic(old),readpic(new)
    require(a.size==b.size==(1920,1080),'frames differ')
    mask=(np.asarray(a)!=np.asarray(b)).any(2)
    count=int(mask.sum());require(count,'no visual change')
    for x,y,u,v in rects:
        require(0<=x<u<=1920 and 0<=y<v<=1080,'bad edit boundary')
        mask[y:v,x:u]=False
    require(not mask.any(),'unauthorized change outside repair area')
    return count
