"""Show equal initiatives by pairing each action with its own expected outcome.
The supporting topic is separate from the three or more independent transfers.
"""
from frame import require
from layout import width
from model_spatial import _tones,_compact
from model_text import label,glyph,ink,wrap
from ink import num

def draw(s,m,rect,p):
    x,y,w,h=rect
    items=m['items']
    n=len(items)
    require(all(t.get('outcome') for t in items),'结果配对需要每个举措均提供 outcome')
    center=m.get('center')
    dark,body,focus,_=ink(s)
    light,mid,shade,deep,sub1,sub2=_tones(s)
    cy=y+h/2
    pitch=h/n
    require(w>850 and pitch>=76,'行动与成效配对需要更宽或更高的图位')
    # Keep continuous negative space behind actions. A single fan groups
    # the rows; a short gradient arrow links only the action to its own result.
    root=min(w*.173,h*.83,310) if center else 0
    off=root+w*.053 if center else 0
    total=w-off
    ar=min(108,total*.077)
    gap=min(24,total*.022)
    usable=total-3*gap-ar
    has_icon=any(v.get('icon') for v in items)
    size=min(69,pitch*.49,total*.05) if has_icon else 0
    icon=size+12 if size else 0
    require(pitch>=size+4,'图标区高度不足')
    remaining=usable-icon
    # Retain the same widths and font sizes throughout, using the most
    # demanding actual label rather than the number of Chinese characters.
    def measure(key,cap):
        return max((width(row,cap,key!='detail') for t in items for row in t.get(key,'').splitlines()),default=0)
    title=min(remaining*.35,max(remaining*.218,measure('title',30)+8))
    action=min(remaining*.44,max(remaining*.33,measure('detail',25)+10))
    effect=remaining-title-action
    if effect<remaining*.28:action-=remaining*.28-effect;effect=remaining*.28
    slots=[]
    for key,room,max_z in [('title',title,30),('detail',action,26),('outcome',effect,29)]:
        for z in range(max_z,21,-1):
            try:
                rows=[wrap(t.get(key,''),room,z,z,key!='detail',2)[0] for t in items]
                if all(len(r)<2 or pitch>2.34*z+9 for r in rows):break
            except ValueError:continue
        else:raise ValueError('配对图的'+key+'文字过长，请精简或换同位横排')
        slots.append((room,z))
    s.group(p+'Center')
    if center:
        reach=off-9
        grad=s.gradient(p+'Reach',shade,s.p['paper'],False)
        for j in range(n):
            yy=y+(j+.5)*pitch
            t=pitch*.37
            def pt(xx,v):return num(x+xx)+' '+num(v)
            path=('M'+pt(root*.50,cy-9)+' Q'+pt(root*.92,yy-t)+' '+pt(reach,yy-t)
                  +' L'+pt(reach,yy+t)+' Q'+pt(root*.92,yy+t)+' '+pt(root*.50,cy+9)+' Z')
            s.path(path,None,None,grad)
        s.dot(x+root/2,cy,root/2,s.gradient(p+'Outer',shade,mid,True))
        s.dot(x+root/2,cy,root*.46,s.gradient(p+'Core',sub1,sub2,True))
        _,_,paint=_compact(center,root*.746,root*.59,33,24)
        paint(s,x+root/2,cy)
    grad=s.gradient(p+'Result',mid,deep,False)
    for j,t in enumerate(items):
        s.group(p+'Item'+str(j))
        yy=y+(j+.5)*pitch
        left=x+off
        if t.get('icon'):glyph(s,t['icon'],left+size*.5,yy,size)
        left+=icon
        for i,key in enumerate(('title','detail','outcome')):
            room,z=slots[i]
            if i==2:
                tip=min(30,pitch*.206,ar*.32)
                end=left+ar
                neck=end-tip
                st=tip*.47
                s.poly([(left,yy-st),(neck,yy-st),(neck,yy-tip),(end,yy),(neck,yy+tip),
                        (neck,yy+st),(left,yy+st)],grad)
                left=end+gap
            if t.get(key):
                label(s,left,yy,t[key],room,z,z,key!='detail',body if i==1 else dark,2,'start')
            left+=room+gap
