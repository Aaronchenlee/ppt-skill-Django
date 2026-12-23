"""In-process preview of the supported native SVG subset, with no desktop or CLI.

Text bounds come from supersampled FreeType masks. Other bounds use fontTools
curve extrema and a stroke allowance. Joining, hinting, letter placement and
rounded edges are approximations, not measurements of an Office rendering.
"""
from functools import lru_cache
from io import BytesIO
from math import ceil, cos, dist, floor, sin, sqrt, tau
from PIL import Image, ImageChops, ImageDraw, __version__ as PIL_VERSION
import numpy as np
import layout
from native import geometry, _display_text

VERSION = f"python-preview-1 Pillow/{PIL_VERSION} (glyph masks, estimated vector bounds)"
SS = 4
ANCHOR = {'start': 0, 'middle': .5, 'end': 1}
SIZE = (1920, 1080)


@lru_cache(maxsize=48)
def _font(face, size):
    return face.font_variant(size=size)


def _text(node):
    val = node['value']
    x, y = node['box']
    z, ls = val['size'], val['spacing']
    content = _display_text(val['value'])
    if not content or len(content) > 4096 or z > 1080 or abs(ls) > 1920:
        raise ValueError('Empty or oversized label: ' + node['id'])
    pieces = []
    advance = 0
    for run, face in layout.runs(content, val['bold']):
        f = _font(face, round(z * SS))
        for part in run if ls else (run,):
            pieces.append((advance, f, part))
            advance += face.getlength(part) * z / face.size + ls
    left = x - ANCHOR[val['anchor']] * (advance-ls)
    cells = []
    for offset, f, txt in pieces:
        a, b, c, d = f.getbbox(txt, anchor='ls')
        ox, oy = round((left+offset)*SS), round(y*SS)
        cells.append((a+ox, b+oy, c+ox, d+oy, ox, oy, f, txt))
    l = floor(min(cell[0] for cell in cells)/SS)
    t = floor(min(cell[1] for cell in cells)/SS)
    w = ceil(max(cell[2] for cell in cells)/SS) - l
    h = ceil(max(cell[3] for cell in cells)/SS) - t
    if min(w,h) <= 0 or w*h > 3000000 or w > 8000:
        raise ValueError('Invalid text bounds: ' + node['id'])
    mask = Image.new('L', (w*SS,h*SS))
    pen = ImageDraw.Draw(mask)
    for *_, ox, oy, f, txt in cells:
        pen.text((ox-l*SS,oy-t*SS), txt, font=f, anchor='ls', fill=255)
    bbox = mask.getbbox()
    if not bbox:
        raise ValueError('No visible glyphs: ' + node['id'])
    bounds = [v/SS+base for v,base in zip(bbox,(l,t,l,t))]
    return bounds, (l,t), mask.resize((w,h),Image.Resampling.LANCZOS)


def _paint(frames, origin, mask, paint):
    ink, alpha = paint
    if isinstance(ink, str):
        color = tuple(bytes.fromhex(ink))
        if alpha < 1:
            mask = mask.point(lambda x: x*alpha)
    else:
        angle, stops = ink
        w, h = mask.size
        xs, ys = (np.arange(w)+.5)/w, (np.arange(h)+.5)[:,None]/h
        dx,dy = ((1,0),(1,1),(0,1),(-1,1),(-1,0),(-1,-1),(0,-1),(1,-1))[angle//45]
        # The exporter supports axial and diagonal objectBoundingBox gradients.
        axis = (dx*xs + (dx<0) + dy*ys + (dy<0))/(abs(dx)+abs(dy))
        positions, colors, alphas = zip(*stops)
        channels = zip(*(bytes.fromhex(c) for c in colors))
        def ramp(values):
            return Image.fromarray(np.interp(axis,positions,values).round().astype('uint8'))
        color = Image.merge('RGB', tuple(ramp(c) for c in channels))
        mask = ImageChops.multiply(mask, ramp([a*alpha*255 for a in alphas]))
    for frame in frames:
        frame.paste(color, (*origin,origin[0]+mask.width,origin[1]+mask.height), mask)


def _paths(trace):
    """Flatten quadratic, cubic and fontTools-converted arc segments for masks."""
    pts = []
    for op, args in trace:
        if op == 'moveTo':
            if pts:
                yield pts
            pts = [args[0]]
        elif op == 'lineTo':
            pts.append(args[0])
        elif op in ('closePath','endPath'):
            if op == 'closePath' and pts[0] != pts[-1]:
                pts.append(pts[0])
            yield pts
            pts = []
        elif op in ('curveTo','qCurveTo'):
            vectors = [pts[-1],*args]
            length = sum(dist(a,b) for a,b in zip(vectors,vectors[1:]))
            steps = min(512, max(3, ceil(2.5*sqrt(length))))
            for k in range(1,steps+1):
                t = k/steps
                u = 1-t
                weights = (u**2,2*t*u,t*t) if len(args)==2 else (u**3,3*t*u*u,3*t*t*u,t**3)
                pts.append(tuple(sum(i*j for i,j in zip(axis,weights)) for axis in zip(*vectors)))
        else:
            raise ValueError('Unsupported path operator ' + op)
    if pts:
        yield pts


def _dashed(points, dash):
    if not dash:
        yield points
        return
    if min(dash) < .05:
        raise ValueError('Subpixel dashes cannot be verified')
    index, remaining = 0, dash[0]
    for a, b in zip(points,points[1:]):
        total = dist(a,b)
        pos = 0
        def at(t):
            return tuple(i+(j-i)*t/total for i,j in zip(a,b))
        while total-pos > 1e-8:
            span = min(remaining,total-pos)
            if index%2 == 0:
                yield (at(pos),at(pos+span))
            pos += span
            remaining -= span
            if remaining < 1e-8:
                index = (index+1)%len(dash)
                remaining = dash[index]


def _polygon_mask(mask, contours):
    """Preserve holes in oppositely wound, compound freeforms."""
    oriented = []
    for pts in contours:
        if len(pts) < 3:
            continue
        area = sum(a*d-c*b for (a,b),(c,d) in zip(pts,pts[1:]+pts[:1]))
        oriented.append((1 if area>=0 else -1,pts))
    if len({sign for sign,_ in oriented})<2:
        draw = ImageDraw.Draw(mask)
        for _,pts in oriented:
            draw.polygon(pts,fill=255)
        return mask
    coverage = np.zeros((mask.height,mask.width),dtype=np.int16)
    for sign,pts in oriented:
        xs,ys = zip(*pts)
        l,t = max(0,min(xs)),max(0,min(ys))
        r,b = min(mask.width,max(xs)+1),min(mask.height,max(ys)+1)
        if r<=l or b<=t:
            continue
        tile = Image.new('L',(r-l,b-t))
        ImageDraw.Draw(tile).polygon([(u-l,v-t) for u,v in pts],fill=1)
        coverage[t:b,l:r] += sign*np.asarray(tile,dtype=np.int16)
    return Image.fromarray((coverage!=0).astype('uint8')*255)


def _shapes(node, frames):
    kind = node['kind']
    x,y,w,h = node['box']
    if kind == 'line':
        x,y,w,h = min(x,w),min(y,h),abs(w-x),abs(h-y)
    offset = node['width']/2 if node['stroke'] else 0
    bounds = (x-offset,y-offset,x+w+offset,y+h+offset)
    if min(x,y)<-4096 or max(x+w,y+h)>8192 or offset > 1080:
        raise ValueError('Oversized drawing: ' + node['id'])
    left, top = floor(bounds[0]), floor(bounds[1])
    width, height = ceil(bounds[2])-left, ceil(bounds[3])-top
    if min(width,height)<=0 or width*height>3500000:
        raise ValueError('Invalid drawing bounds: ' + node['id'])
    def xy(u,v):
        return (round((u-left)*SS),round((v-top)*SS))
    paths = []
    if kind == 'path':
        paths = list(_paths(node['value']))
    elif kind == 'line':
        a,b,c,d = node['box']
        paths = [[(a,b),(c,d)]]
    elif kind == 'ellipse' and node['dash']:
        n = max(64,ceil(7*sqrt(max(w,h))))
        paths = [[(x+w*(1+cos(tau*k/n))/2,y+h*(1+sin(tau*k/n))/2) for k in range(n+1)]]
    elif kind == 'rect':
        paths = [[(x,y),(x+w,y),(x+w,y+h),(x,y+h),(x,y)]]
    for part in ('fill','stroke'):
        paint = node[part]
        if not paint or (part=='fill' and kind=='line'):
            continue
        if kind=='rect' and part=='fill' and not offset and (x,y,w,h)==(left,top,width,height):
            _paint(frames,(left,top),Image.new('L',(width,height),255),paint)
            continue
        mask = Image.new('L',(width*SS,height*SS))
        draw = ImageDraw.Draw(mask)
        scale = max(1,round(node['width']*SS))
        if kind=='ellipse' and (part=='fill' or not node['dash']):
            pad = offset if part=='stroke' else 0
            a,b = xy(x-pad,y-pad)
            c,d = xy(x+w+pad,y+h+pad)
            draw.ellipse((a,b,max(a,c-1),max(b,d-1)),fill=255 if not pad else None,outline=255,width=scale if pad else 1)
        elif part=='fill':
            mask = _polygon_mask(mask,([xy(*p) for p in points] for points in paths))
        else:
            for points in paths:
                for line in _dashed(points,node['dash']):
                    if len(line)<2:
                        continue
                    coords = [xy(*p) for p in line]
                    draw.line(coords,255,width=scale,joint='curve' if node['join']=='round' else None)
                    if node['cap']=='round' and coords[0]!=coords[-1]:
                        for u,v in (coords[0],coords[-1]):
                            r=(scale-1)/2
                            draw.ellipse((u-r,v-r,u+r,v+r),fill=255)
        _paint(frames,(left,top),mask.resize((width,height),Image.Resampling.LANCZOS),paint)
    return [round(v,2) for v in bounds]


def rasterize(svg):
    """Return both forms and the bounds used by Press.draw and flow validation."""
    page, form = (Image.new('RGB', SIZE, 'white') for _ in range(2))
    placeholders = ImageDraw.Draw(form)
    dims = {}
    for group in geometry(svg):
        body = not group['id'].startswith('_')
        for node in group['children']:
            key = node['id']
            if node['kind'] == 'image':
                x,y,w,h = node['box']
                a,b,r,t = (round(v) for v in (x,y,x+w,y+h))
                with Image.open(BytesIO(node['value']), formats=['JPEG', 'PNG']) as original:
                    patch = original.convert('RGBA').resize((r-a,t-b), Image.Resampling.LANCZOS)
                page.paste(patch,(a,b),patch.getchannel('A'))
                placeholders.rectangle((a,b,r-1,t-1),fill='#7294A6')
                dims[key] = [round(v,2) for v in (x,y,x+w,y+h)]
                continue
            if node['kind'] != 'text':
                dims[key] = _shapes(node,(page,form) if body else (page,))
                continue
            dims[key], origin, mask = _text(node)
            _paint((page,),origin,mask,node['fill'])
            if body:
                val = node['value']
                x, y = node['box']
                z = val['size']
                w = 175 if z>=32 else 122
                left = x-w*ANCHOR[val['anchor']]
                placeholders.rectangle((left,y-.72*z,left+w-1,y-.07*z),fill='#7294A6')
    pair = Image.new('RGB', (3840,1080))
    pair.paste(page)
    pair.paste(form,(1920,0))
    return pair,dims
