"""Local fitting for the V3 model renderer. All sizes are in the same space as Sheet."""
from brief_scene import lines
from layout import width
from consulting_icons import icon
from frame import require


def ink(s):
    if s.profile=='stage':
        return ('#FFFFFF','#ECF1F7','#FFCE72','#C5D4E5')
    if s.profile=='strategy':
        return ('#16191C','#23272C','#16191C','#42494F')
    return (s.p['text'],'#363C42',s.p.get('title_color',s.p['structure']) if s.profile=='bnc' else '#C7000B','#505860')


def wrap(text,w,z=26,minimum=22,bold=False,limit=2):
    """Fit by actual advance width. Hard newlines remain breaks, never truncation."""
    if not text:return (),int(z)
    require(w>0 and limit>0,'文字没有可用空间')
    chunks=tuple(t.strip() for t in text.splitlines() if t.strip())
    for n in range(len(chunks),limit+1):
        for size in range(int(z),int(minimum)-1,-1):
            try:
                rows=tuple(r for t in chunks for r in lines(t,int(w),size,bold,1+n-len(chunks)))
                if len(rows)<=n:return rows,size
            except ValueError:continue
    raise ValueError(f'保留全部文字需要更大区域，请精炼或减少同页模块 {text[:50]}（净宽{int(w)}）')


def label(s,x,y,text,w,z=26,minimum=22,bold=False,color=None,limit=2,align='middle',gap=1.32):
    if not text:return 0
    rows,f=wrap(text,w,z,minimum,bold,limit)
    pitch=round(f*gap)
    for j,row in enumerate(rows):
        s.text(x,y+f*.36+(j-(len(rows)-1)/2)*pitch,row,f,color or ink(s)[0],bold,align)
    return f+(len(rows)-1)*pitch


def glyph(s,kind,x,y,size=48):
    if kind:icon(s,kind,x-size/2,y-size/2,size,focus=s.profile!='strategy')


def stack(s,rect,item,*,size=29,body=24,icon_size=0,limit=3,accent=False,align='middle',gap=11):
    x,y,w,h=rect
    k,d,r,g=ink(s)
    if isinstance(item,str):item={'title':item}
    align_x={'start':x,'middle':x+w/2,'end':x+w}[align]
    errors=[]
    for loss in range(max(size,body)-21):
        try:
            layout=[]
            if icon_size and item.get('icon'):
                layout.append((item['icon'],None,icon_size,False,g,icon_size))
            for key,z,b,col,lim in [('title',size,True,r if accent else k,2),('subtitle',body,True,g,2),('detail',body,False,d,limit)]:
                if item.get(key):
                    rows,f=wrap(item[key],w,max(22,z-loss),22,b,lim)
                    layout.append((None,rows,f,b,col,f+(len(rows)-1)*round(f*1.32)))
            air=max(5,gap-loss)
            used=sum(v[-1] for v in layout)+max(0,len(layout)-1)*air
            if used<=h+.1:break
        except ValueError as exc:errors.append(str(exc))
    else:raise ValueError(errors[-1] if errors else '图内文字超高，请精炼 '+item.get('title',''))
    ypos=y+(h-used)*.5
    for ic,rows,f,b,col,high in layout:
        if ic:glyph(s,ic,align_x+{'start':.5,'middle':0,'end':-.5}[align]*f,ypos+high/2,f)
        else:
            for i,v in enumerate(rows):
                s.text(align_x,ypos+f*.86+i*round(f*1.32),v,f,col,b,align)
        ypos+=high+air
    return used
