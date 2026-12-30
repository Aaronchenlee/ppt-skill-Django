"""Export neutral illustrations as individual transparent SVGs, independent of slide text."""
import argparse
from pathlib import Path
from xml.etree import ElementTree as ET
from ink import Sheet
from technical import equipment,subject
from office_art import symbol,SYMBOLS
from style_guard import enforce
from consulting_icons import KINDS,icon
from spatial import SHAPES,surface

NETWORK=dict(home='家庭网关',split='光分路器',splitV='光分路器纵向',olt='局端设备',switch='汇聚交换机')
INDUSTRY=dict(board='电路板组件',carton='包装箱',frame='金属结构件',model='模型示意',
              samples='电路板样本',lineSample='结构件样本')
SIGNS=dict(car='汽车',radio='基站',energy='电力',phone='终端',cloud='云服务',more='其他业务',
           order='需求确认',parts='备料',assembly='装配',accept='验收',timer='用时',
           assess='诊断',engineer='工程师',permit='审批',camera='视觉检测',flow='流程')
LABELS={**NETWORK,**INDUSTRY,**SIGNS,**KINDS,**{k:v[0] for k,v in SHAPES.items()}}

def vector(key):
    """Generate using local drawing functions only. No arbitrary SVG input."""
    if key not in LABELS:raise ValueError('Unknown artwork')
    s=Sheet()
    s.root.remove(s.g)
    s.group('Art')
    if key in SHAPES:
        shape_w,shape_h=320,round(320/SHAPES[key][1])
        w,h=shape_w+8,shape_h+8
        surface(s,key,4,4,shape_w,shape_h,direction='right' if key=='exchange' else 'up')
    elif key in KINDS:
        w=h=54
        icon(s,key,3,3,48)
    elif key in SYMBOLS:
        w=h=54
        symbol(s,key,27,27,48)
    else:
        w,h=272,166
        (equipment if key in NETWORK else subject)(s,key,w/2,h/2)
    s.root.attrib.update({'width':str(w*4),'height':str(h*4),'viewBox':f'0 0 {w} {h}'})
    used=ET.tostring(s.g,encoding='unicode')
    for n in list(s.defs):
        if '#'+n.attrib['id']+')' not in used:s.defs.remove(n)
    buf=ET.tostring(s.root,encoding='utf-8',xml_declaration=True)
    enforce(buf)
    return buf

def export(out,keys):
    if not keys or len(set(keys))!=len(keys):raise ValueError('Select distinct objects')
    docs={LABELS[k]:vector(k) for k in keys}
    out=Path(out)
    out.mkdir(parents=True,exist_ok=False)
    for name,raw in docs.items():
        with (out/(name+'.svg')).open('xb') as f:f.write(raw)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path)
    p.add_argument('keys',nargs='*',help='Leave empty to export the full set')
    a=p.parse_args();export(a.directory,a.keys or list(LABELS))
