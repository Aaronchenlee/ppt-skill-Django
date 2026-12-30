"""Editable analytical marks for light enterprise presentations.
The 48-unit symbols are independent paths. No fonts, embedded pictures or filters.
"""
from math import isfinite
import re
from xml.etree import ElementTree as ET

GRAPHITE='#42474C'
RED='#C7000B'
# Coordinates are in a fixed 48 unit square. Two paths allow a small optional signal.
SYMBOLS={
'car':('M5 34V24Q5 21 10 18L14 10Q15 8 19 8H29Q33 8 34 10L38 18Q43 21 43 24V34H5ZM10 18Q24 20 38 18M9 18L4 16M39 18L44 16M6 34V39H12V34M36 34V39H42V34M10 25L16 26M32 26L38 25','M20 29H28'),
'radio':('M15 42L24 17L33 42M19 31H29M18 39L29 32M30 39L19 32M14 42H34M15 6C7 12 7 22 15 28M33 6C41 12 41 22 33 28M19 11Q13 17 19 23M29 11Q35 17 29 23','M24 14C20 14 20 20 24 20C28 20 28 14 24 14Z'),
'energy':('M28 7C19 3 5 11 5 24C5 34 12 42 23 43M19 41L24 43L21 37M30 8C39 11 44 20 42 29Q40 38 32 41M26 5L30 8L25 11','M27 13L15 26H23L21 36L33 22H25Z'),
'phone':('M12 8Q12 4 16 4H32Q36 4 36 8V40Q36 44 32 44H16Q12 44 12 40ZM18 4L19 8H29L30 4','M21 38H27'),
'cloud':('M15 36H12C1 36 0 20 11 19C14 4 35 4 37 21C47 21 48 36 38 36H33','M24 42V23M17 30L24 23L31 30'),
'more':('M7 8L18 8L18 19L7 19ZM7 29H18V40H7ZM29 29H40V40H29Z','M34 5L42 13L34 21L26 13Z'),
'order':('M29 42H8V5H30L38 13V21M29 5V14H38M14 18H26M14 25H22M14 32H18','M23 40L25 33L38 20L43 25L30 38ZM35 23L40 28'),
'parts':('M5 24L14 19L24 24L14 30ZM5 24V36L14 42L24 36V24M14 30V42M24 24L34 19L43 24L34 30L24 24M43 24V36L34 42L24 36M34 30V42','M14 19V9L24 4L34 9V19M14 9L24 15L34 9M24 15V24'),
'assembly':('M4 42H27L25 36H6ZM10 36V29M21 36L24 28M10 27C10 19 22 19 22 27C22 35 10 35 10 27ZM12 21L21 9M21 23L28 13M24 5C17 6 19 16 26 15C33 14 31 4 24 5ZM30 8L41 15L38 21L27 15','M39 21L37 25M31 30L34 25H40L43 30M31 30L33 34M43 30L41 34'),
'accept':('M28 41H7V9H15M30 9H37V21M16 5H29V13H16ZM13 21H26M13 28H20','M44 33C44 19 23 19 23 33C23 47 44 47 44 33ZM28 33L32 37L39 29'),
'timer':('M41 27C41 4 7 4 7 27C7 50 41 50 41 27ZM20 4H28M24 4V10M36 14L40 10M38 8L42 12','M24 17V27L31 31'),
'assess':('M34 30C45 13 21 -2 10 11C-2 26 17 44 31 33L40 42Q44 44 44 39ZM32 33L35 30','M12 21L17 21L20 15L24 26L27 21H31'),
'engineer':('M9 21Q8 5 23 5Q39 5 37 21M4 21Q23 22 42 21M12 21Q12 35 24 35Q30 35 33 31M5 43Q7 35 15 33M22 5V13M27 5V13','M38 22Q45 21 42 29L39 36H31M31 36L28 36'),
'permit':('M24 4Q30 10 41 10V22Q41 35 24 44Q7 35 7 22V10Q18 10 24 4Z','M15 23L22 30L33 17'),
'camera':('M4 17V6H15M33 6H44V17M4 31V42H15M33 42H44V31M6 24Q24 2 42 24Q24 46 6 24Z','M24 18C16 18 16 30 24 30C32 30 32 18 24 18Z'),
'flow':('M5 6H18V18H5ZM30 30H43V42H30ZM18 12H36V22M31 18L36 23L41 18M30 36H12V26M7 30L12 25L17 30',''),
}
def symbol(s,key,x,y,size=46,ink=GRAPHITE,accent=None):
    """Draw one named object. Choose either monochrome or one matching focus hue."""
    if key not in SYMBOLS or not 24<=size<=60:raise ValueError('Unknown symbol or unreadable size')
    z=size/48
    def scale(d):
        # Scale H/V and handle absolute pairs. Paths use M L C Q H V Z only.
        out=[];index=0;cmd=''
        for item in re.findall(r'[A-Z]|-?[0-9.]+',d):
            if item.isalpha():
                cmd=item;index=int(cmd=='V');out.append(item)
            else:
                out.append(str(round((x if index==0 else y)+(float(item)-24)*z,2)))
                if cmd not in ('H','V'):index=1-index
        return ' '.join(out)
    for j,path in enumerate(SYMBOLS[key]):
        if path:s.path(scale(path),(accent or ink) if j else ink,2.25*z,stroke_linecap='round',stroke_linejoin='round')

def neutral(s):
    if hasattr(s,'industrial_inks'):return s.industrial_inks
    defs={
        'pale':('v',['#F6F7F8','#FFFFFF','#ECEDEF']),
        'top':('v',['#FCFCFC','#F6F6F6','#E4E5E7']),
        'silver':('h',['#E4E6E8','#F6F7F7','#FFFFFF','#F4F5F5','#E1E3E5']),
        'soft':('v',['#ECEDEE','#F7F8F8','#FEFEFE']),
        'fade':('v',['#F0F1F2','#FAFAFA','#FFFFFF']),
        'gray':('h',['#E2E4E6','#A8AEB3','#7F868D']),
        'red':('h',['#F6E5E6','#E6878B','#C7000B']),
        'push':('v',['#ADB3B7','#E1E3E5','#FAFAFA']),
        'steel':('v',['#9AA2A9','#535A60']),
        'focus':('v',['#DF3840','#BA0009']),
        'rim':('v',['#F8F8F9','#E3E5E7']),
        'roll':('h',['#E7E8E9','#FCFCFC','#FFFFFF','#F5F5F6','#E9EAEB']),
    }
    out={}
    for name,(axis,colors) in defs.items():
        k='finish_'+name
        node=ET.SubElement(s.defs,'linearGradient',id=k,x1='0%',y1='0%',x2='100%' if axis=='h' else '0%',y2='0%' if axis=='h' else '100%')
        for j,c in enumerate(colors):
            ET.SubElement(node,'stop',{'offset':str(j/(len(colors)-1)),'stop-color':c})
        out[name]=f'url(#{k})'
    s.industrial_inks=out
    return out

def share(s,x,y,r,part,whole,weight=.14):
    """One true part-to-whole arc. Radius is independent of the measure."""
    if (not all(isfinite(float(v)) for v in (part,whole,r,weight)) or
            not 0<=part<=whole or whole<=0 or not .08<=weight<=.32 or r<36):
        raise ValueError('Proportion requires a known, comparable base')
    c=neutral(s);width=weight*r
    s.dot(x,y,r,'none','#DCDFE1',width)
    if part==whole:s.dot(x,y,r,'none',c['focus'],width)
    elif part:s.ring(x,y,r,-90,-90+360*float(part/whole),c['focus'],width)
    return part/whole

def arrowhead(s,x,y,w=48,h=40,ink='gray'):
    """Short paired chevrons only for a real hand-off, never as separators."""
    tint=neutral(s)[ink]
    for n in [-.23,.23]:
        a=x+n*w
        s.poly([(a-.28*w,y-h/2),(a,y-h/2),(a+.30*w,y),(a,y+h/2),(a-.28*w,y+h/2),(a+.02*w,y)],tint)

def support(s,x,y,w,h,depth=32):
    """A continuous common plane. Ends coincide with the items it supports."""
    if w<2*depth or h<28:raise ValueError('Invalid common plane')
    s.poly([(x,y+h),(x+depth,y),(x+w-depth,y),(x+w,y+h)],neutral(s)['top'])

def phases(s,x,y,w,names,icons,focus=None,h=85,prefix=None):
    """Interlocked, equal-width process. Icons have no quantitative meaning."""
    if not 2<=len(names)<=6 or len(names)!=len(icons):raise ValueError('Process labels')
    if h<60 or (focus is not None and focus not in range(len(names))):raise ValueError('Invalid strip or stage')
    if not all(k in SYMBOLS for k in icons):raise ValueError('Unknown pictogram')
    step=w/len(names)
    if step<200:raise ValueError('Insufficient usable width per step')
    t=neutral(s);xs=[]
    for j,(v,key) in enumerate(zip(names,icons)):
        a=x+j*step;b=a+step-13;d=31
        s.poly([(a,y),(b-d,y),(b,y+h/2),(b-d,y+h),(a,y+h),(a+d,y+h/2)],t['roll'],id=prefix+str(j) if prefix else None)
        u=(a+b)/2;ink=RED if j==focus else '#252728'
        span=step-2*d-21
        sz=30 if len(v)*30+54<span else 26
        if len(v)*sz+54>span:raise ValueError('Shorten the phase labels')
        start=u-(len(v)*sz+54)/2
        symbol(s,key,start+19,y+h/2,44,ink)
        s.text(start+55,y+h/2+.34*sz,v,sz,ink,True)
        xs.append(u)
    return xs
