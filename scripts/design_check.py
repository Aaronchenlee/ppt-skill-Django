"""Inspect actual SVG rendered bounds, template clearances and contrast. Never grants approval."""
import argparse, json, re, sys
from pathlib import Path
from xml.etree import ElementTree as ET
from statistics import median
from frame import spacing_alerts
import numpy as np
from proof import Press, guard, readpic, load
from native import preflight
from layout import style
from style_guard import violations
from arrow_audit import hand_drawn,blocking
from composition import check_evidence, inspect_layout

def lum(c):
    rgb=np.asarray(c,float)/255
    rgb=np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
    return float(rgb @ [.2126,.7152,.0722])

def intersects(bounds,r):
    a,b,c,d=bounds
    return min(c,r['x']+r['w'])-max(a,r['x'])>1 and min(d,r['y']+r['h'])-max(b,r['y'])>1

def assess(svg,profile='ict',template=None,plan=None,*,rendered=None):
    root=guard(svg);p=style['profiles'][profile]
    geometry=preflight(svg)['geometry']
    tags=[e for g in root.findall('{*}g') for e in g]
    if rendered is None:
        with Press() as press:
            full,_,items,issues=press.draw(svg)
    else:
        full,items,issues=rendered
    pixels=np.asarray(readpic(full));alerts=[]
    def warn(item,code):alerts.append([item['key'],code])
    body=[e for e in items if not e['id'].startswith('_')]
    texts=[e for e in body if e['kind']=='text']
    title=next((e for e in items if e['key']=='mainTitle'),None)
    if not title:alerts.append(['_heading','check_custom_title'])
    elif not template and abs(title['box'][0]-p['title_x'])>15:warn(title,'check_title_edge')
    if template:
        if any(t.startswith('non_16_9') for t in template['warnings']):
            alerts.append(['template','use_native_aspect_ratio'])
        region=(template.get('title') or {}).get('text_rect_px')
        if region and title:
            a,b,c,d=title['box']
            if (a<region['x']-4 or b<region['y']-4 or c>region['x']+region['w']+4 or d>region['y']+region['h']+4):
                warn(title,'outside_template_title')
    ratio=[]
    for t,el in zip(items,tags):
        if t['id']=='_paper':continue
        if template:
            for g in template['protected_regions']:
                if intersects(t['box'],g['rect_px']):warn(t,'protected_region_'+g['id'])
        if t['kind']!='text':continue
        x,y,r,b=t['box']
        if t in texts:
            if t['z']<22:warn(t,'small_business_label')
            if y<p['compact']-8 or b>p['bottom']+6 or x<p['left']-6 or r>p['right']+6:warn(t,'check_body_bounds')
        if t['id']=='_source' and t['z']<18:warn(t,'small_source')
        # The most frequent color inside the actual ink rectangle approximates
        # the background. An image, gradient or crossing needs visual review.
        color=el.get('fill','')
        if not re.fullmatch(r'#[0-9A-Fa-f]{6}',color):continue
        a=pixels[max(0,int(y)-2):int(b)+3,max(0,int(x)-2):int(r)+3]
        if not a.size:continue
        bg=lum(np.median(a.reshape(-1,3),axis=0))
        fg=lum(list(bytes.fromhex(color[1:])))
        contrast=(max(bg,fg)+.05)/(min(bg,fg)+.05)
        ratio.append(contrast)
        if contrast < (3 if t['z']>=31 else 4.4):warn(t,'check_text_contrast')
    if not body:alerts.append(['body','missing_figure'])
    if texts:
        typical=median(t['z'] for t in texts)
        for item in texts:
            if re.search(r'\d',item['s']) and (item['z']>typical*1.45 or item['z']>=min(44,title['z'] if title else 44)):
                warn(item,'oversize_number')
    if len({t['z'] for t in texts})>10:alerts.append(['body','many_type_sizes'])
    if plan is not None:check_evidence(plan,items)
    alerts.extend(spacing_alerts(items,svg))
    arrows=hand_drawn(svg)
    alerts.extend(['flow',x] for x in arrows)
    return dict(profile=profile,composition=inspect_layout(items,plan),style_issues=violations(svg)+blocking(arrows),ink_issues=issues,review=alerts,native_geometry=geometry,
                title_size=title['z'] if title else None,body_labels=len(texts),
                body_median=median(t['z'] for t in texts) if texts else None,
                approx_contrast_min=round(min(ratio),2) if ratio else None)

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('pages',type=Path,nargs='+')
    a.add_argument('--profile',choices=style['profiles'],default='ict')
    a.add_argument('--template',type=Path,help='JSON from template_probe.py')
    a.add_argument('--plan',type=Path,help='用本页查阅题定位正文证据和误读风险')
    args=a.parse_args()
    blocked=False
    for path in args.pages:
        try:
            result=assess(path.read_bytes(),args.profile,load(args.template) if args.template else None,
                          load(args.plan) if args.plan else None)
        except ValueError as exc:
            print(json.dumps(dict(file=str(path),error=str(exc)),ensure_ascii=False))
            blocked=True
            continue
        print(json.dumps(dict(file=str(path),**result),ensure_ascii=False))
        blocked=blocked or bool(result['ink_issues'] or result['style_issues'])
    sys.exit(2 if blocked else 0)
