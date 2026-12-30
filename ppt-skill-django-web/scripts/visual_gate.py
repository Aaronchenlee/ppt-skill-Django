"""Semantic slide checks shared by the local preview and both PowerPoint writers.

The page plan describes the intended recipients, evidence and carrying areas.
Only inspect visible drawing objects, never the plan itself or unused definitions.
"""
from io import BytesIO
import json
import math
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from frame import guard, require
from lite import geometry, unit


def _tag(e):
    return e.tag.rsplit('}', 1)[-1]


def _clean(s):
    return ''.join(s.split())


def _has_ink(e):
    return (e.get('fill', 'black') != 'none' or
            (e.get('stroke', 'none') != 'none' and float(e.get('stroke-width', 1)) > 0))


def _drawing(e):
    """Reject card backgrounds and isolated small ornaments as relationship evidence."""
    kind = _tag(e)
    if kind in ('text', 'rect', 'line') or not _has_ink(e):
        return False
    if kind == 'image':
        return float(e.get('width')) >= 100 and float(e.get('height')) >= 60
    _, (_, _, w, h), _ = geometry(kind, e.attrib)
    if e.get('data-flow-part') == 'shape' or e.get('data-cycle-part') == 'arc':
        return max(w, h) >= 32 and min(w, h) >= 12
    # A consulting symbol is at most 96px. A spanning face, large core,
    # compositional object or routed handoff must be legible beyond that scale.
    return max(w, h) >= 97 and min(w, h) >= 19 and w*h >= 3900


def require_diagram(svg, relation):
    """Apply to custom whole-page diagrams. Ordinary tables and existing SVGs are unaffected."""
    root = guard(svg)
    body = [e for g in root.findall('{*}g') if not g.get('id').startswith('_') for e in g]
    require(any(_drawing(e) for e in body),
            f'“{relation}”缺少可辨认的主图。文字、矩形底色和小图标不能单独表达关系。请改用可组合框图，或为已有关系绘制主体。')


def _color(value):
    value = {'white': '#FFFFFF', 'black': '#000000'}.get(value, value).lstrip('#').upper()
    return ''.join(v*2 for v in value) if len(value) == 3 else value


def _stops(root):
    ramps = {}
    for g in root.findall('{*}defs/{*}linearGradient'):
        ramps['url(#' + g.get('id', '') + ')'] = [
            (round(unit(s.get('offset', 0))*100000), _color(s.get('stop-color', '')),
             unit(s.get('stop-opacity', 1))) for s in g]
    return ramps


def _ramp(e, ramps, paint='fill'):
    ref = e.get(paint, '')
    if not ref.startswith('url('):
        return []
    stops = ramps.get(ref, [])
    opacity = unit(e.get('opacity', 1))*unit(e.get(paint+'-opacity', 1))
    actual = [(pos, color, round(a*opacity*100000)) for pos, color, a in stops]
    require(len({r[0] for r in actual}) > 1 and len({r[1:] for r in actual}) > 1,
            '缺少有效的渐变颜色或透明度变化 ' + ref)
    return actual


def _contains(needle, chunks):
    require(isinstance(needle, str) and _clean(needle), '待核对的文字不能为空')
    value = _clean(needle)
    # Keep ranges and proportions intact. 7% does not match 37%.
    pattern = (r'(?<![0-9.])' if value[0].isdigit() else '') + re.escape(value)
    if value[-1].isdigit():
        pattern += r'(?![0-9.])'
    return any(re.search(pattern, s) for s in chunks)


def _rect(box, key):
    require(isinstance(box, (list, tuple)) and len(box) == 4
            and all(type(n) in (float, int) and math.isfinite(n) for n in box),
            '无效的位置或尺寸 ' + key)
    return box


def _verify_bindings(root, spec, chunks, ramps):
    """A portrait or auxiliary badge cannot replace the governing relation."""
    groups = {g.get('id'): g for g in root.findall('{*}g')}
    if 'logicCenter' not in groups and not any(k.startswith('logicItem') for k in groups):
        return
    require(chunks.get('logicCenter'), '缺少共同目标或比较口径')
    mode = spec['mode']
    require(spec['items'] <= len(groups), '主图缺少已声明的业务对象')
    for i in range(spec['items']):
        key = 'logicItem'+str(i)
        require(chunks.get(key), '主图业务对象或说明缺失 ' + key)
        if mode == 'branch':
            require(any(_tag(e) == 'polygon' and _ramp(e, ramps) for e in groups[key]),
                    '条件与处置动作之间缺少分支指向 ' + key)
    if mode == 'formula':
        require(any(v.startswith(('＝', '=')) for k in ('logicCenter', 'logicEquals', 'logicJoin')
                    for v in chunks.get(k, [])), '核算关系缺少结果等号')
    if mode == 'change':
        require(any(_tag(e) == 'polygon' and _ramp(e, ramps) for e in groups.get('logicJoin', [])),
                '缺少标示前后变化的形状箭头')
    if 'caseTransition' in spec.get('owners', {}):
        require(any(e.get('data-flow-part') for e in groups.get('caseTransition', [])),
                '对照案例缺少前后变化的箭头')
    # A shared visual must belong to the relation, not merely an item illustration.
    faces = [e for key in ('logic', 'logicSurface', 'logicCenter') for e in groups.get(key, [])]
    require(any(_drawing(e) and _ramp(e, ramps) for e in faces),
            '主区只有局部图标或插图，缺少表达关系的渐变主图')


def _verify(svg, marks):
    root = guard(svg)
    if 'data-brief' not in root.attrib:
        return {}
    spec = json.loads(root.get('data-brief'))
    require(isinstance(spec, dict) and spec.get('mode') and isinstance(spec.get('regions'), list)
            and type(spec.get('items')) is int and spec['items'] > 0, '缺少主关系或承载区计划')
    groups = root.findall('{*}g')
    pairs = [(g.get('id'), e) for g in groups for e in g]
    require(len(pairs) == len(marks), '可见图形与测量记录不一致，请重新渲染')
    ramps = _stops(root)
    labels, chunks = {}, {}
    for (group, e), m in zip(pairs, marks):
        require(m['id'] == group and m['kind'] == _tag(e) and
                m['key'] == e.get('id', m['key']), '测量对象变更 ' + m['key'])
        l, t, r, b = _rect(m['box'], m['key'])
        if m['kind'] != 'text':
            continue
        require(m['s'] == e.text and l < r and t < b, '文字缺失或与测量记录不符 ' + m['key'])
        labels[m['key']] = (m, e)
        chunks.setdefault(group, []).append(_clean(e.text))
    # A wrapped phrase can span lines of a group, never a title or a separate case.
    copy = [s for g, values in chunks.items() if not g.startswith('_')
            for s in values + [''.join(values)]]
    require(isinstance(spec.get('texts'), list) and spec['texts'], '未声明上屏内容')
    for text in spec['texts']:
        require(_contains(text, copy), '正文缺少关键原词或数字口径 ' + str(text))
    for field, role in (('heading', '_heading'), ('source', '_source')):
        if spec.get(field):
            parts = chunks.get(role, [])
            require(_contains(spec[field], parts + [''.join(parts)]),
                    '标题或来源未完整上屏 ' + str(spec[field]))

    for group, fields in spec.get('owners', {}).items():
        cells = chunks.get(group, [])
        for field in fields:
            require(_contains(field, cells+[''.join(cells)]),
                    '内容与所属对象不符 '+group+' '+str(field))
    if spec.get('models'):
        if spec.get('lead'):
            require(_contains(spec['lead'],[''.join(chunks.get('_heading',[]))]),'总领句丢失')
        for prefix,expected in spec['bindings'].items():
            visible=[]
            for group,values in chunks.items():
                if group.startswith(prefix):visible.extend(values+[''.join(values)])
            for phrase in expected:
                require(_contains(phrase,visible),'内容未出现在对应区域 '+prefix+' '+phrase)
    regions = {}
    for region in spec['regions']:
        key = region['prefix']
        require(isinstance(key, str) and key and key not in regions, '无效或重复的承载区名称')
        x, y, w, h = _rect(region['box'], key)
        require(min(x, y) >= -1 and min(w, h) > 0 and x+w <= 1921 and y+h <= 1081,
                '承载区越出版面 ' + key)
        parts = [(e, m) for (group, e), m in zip(pairs, marks) if group.startswith(key)]
        require(parts, '承载区没有内容 ' + key)
        graphics, ramps_used, count = 0, 0, 0
        for e, m in parts:
            l, t, r, b = m['box']
            if m['kind'] == 'text':
                tol = max(3, min(7, .16*m['z']))
                require(l >= x-tol and t >= y-tol and r <= x+w+tol and b <= y+h+tol,
                        f'文字超出所属区域 {key}，请调整宽度或重排 ' + m['s'])
                count += 1
                continue
            if _drawing(e) and min(r, x+w)-max(l, x) > 0 and min(b, y+h)-max(t, y) > 0:
                graphics += 1
            if _ramp(e, ramps) and (min(r, x+w)-max(l, x)) > 0 and (min(b, y+h)-max(t, y)) > 0:
                ramps_used += 1
        if region.get('visual') or key == 'logic':
            require(graphics, '承载区缺少关系图形 ' + key + '，不能仅用文字、矩形和小图标')
        if region.get('gradient') or key == 'logic':
            require(ramps_used, '承载区未实际使用渐变 ' + key)
        regions[key] = dict(texts=count, structure=graphics, gradients=ramps_used)
    require('logic' in regions and regions['logic']['texts'] >= spec['items'],
            '主图缺少业务对象或其说明')
    _verify_bindings(root, spec, chunks, ramps)
    for key, target in spec.get('align', []):
        require(key in labels and type(target) in (int, float) and math.isfinite(target),
                '未找到对应的居中文字 ' + str(key))
        m, e = labels[key]
        l, _, r, _ = m['box']
        # Punctuation has asymmetric ink. Independently check both the intended
        # anchor and actual measured centre so a stale measurement cannot pass.
        tolerance = min(14, max(4, .35*m['z']))
        require(abs((l+r)/2 - target) <= tolerance and
                (e.get('text-anchor') != 'middle' or abs(float(e.get('x'))-target) <= 2),
                '文字偏离所属中轴 ' + m['s'])
    return dict(mode=spec['mode'], regions=regions, evidence=len(spec['texts']),
                centers=len(spec.get('align', [])))


def verify(svg, marks):
    if b'data-brief' not in svg:
        return {}
    try:
        return _verify(svg, marks)
    except (KeyError, TypeError, AttributeError, IndexError) as exc:
        raise ValueError('无法读取语义框图验收信息 ' + str(exc)) from exc


def _gradient_in(node):
    rows = []
    for s in node.findall('{*}gradFill/{*}gsLst/{*}gs'):
        c = s.find('{*}srgbClr')
        require(c is not None, '导出渐变丢失颜色')
        a = c.find('{*}alpha')
        rows.append((int(s.get('pos')), c.get('val'), 100000 if a is None else int(a.get('val'))))
    return rows


def _text_check(e, shape, props):
    label = e.text
    expected = re.sub(r'[ \t\r\n]+', ' ', label).strip(' ')
    body = shape.find('{*}txBody')
    require(body is not None and ''.join(t.text or '' for t in body.findall('.//{*}t')) == expected,
            '导出后原生文字不一致 ' + label)
    pp = body.find('{*}p/{*}pPr')
    run = body.find('{*}p/{*}r/{*}rPr')
    fmt = body.find('{*}bodyPr')
    align, ratio = {'middle': ('ctr', .5), 'start': ('l', 0), 'end': ('r', 1)}[e.get('text-anchor', 'start')]
    z = float(e.get('font-size'))
    require(pp is not None and pp.get('algn') == align and fmt is not None and
            fmt.get('anchor') == 'ctr' and fmt.get('wrap') == 'none' and
            run is not None and int(run.get('sz', 0)) == round(50*z), '导出改变了文字排版 ' + label)
    transform = props.find('{*}xfrm')
    off, ext = transform.find('{*}off'), transform.find('{*}ext')
    x = (int(off.get('x')) + ratio*int(ext.get('cx')))/6350
    y = int(off.get('y'))/6350 + 1.06*z
    require(abs(x - float(e.get('x'))) < .02 and abs(y - float(e.get('y'))) < .02,
            '导出后文本框锚点偏移 ' + label)
    return run


def _position(e, props, name):
    # Both writers map a 1920×1080 SVG to DrawingML in half-point units.
    tr = props.find('{*}xfrm')
    off, ext = tr.find('{*}off'), tr.find('{*}ext')
    after = [int(x)/6350 for x in
             (off.get('x'), off.get('y'), ext.get('cx'), ext.get('cy'))]
    before = geometry(_tag(e), e.attrib)[1]
    # The two path engines can approximate curved contours slightly differently.
    require(max(abs(x-y) for x,y in zip(after, before)) < .65,
            '导出后图形大小或位置发生改变 ' + name)


def _export_page(svg, marks, doc):
    verify(svg, marks)
    root = guard(svg)
    ramps = _stops(root)
    source = [g for g in root.findall('{*}g') if len(g)]
    tree = doc.find('{*}cSld/{*}spTree')
    groups = tree.findall('{*}grpSp')
    require(len(groups) == len(source), '导出后图形分组丢失')
    require(not doc.findall('.//{*}pic') and not doc.findall('.//{*}graphicFrame'),
            '语义页中出现了非原生替代图')
    text_count = paint_count = drawing_count = 0
    for g, group in zip(source, groups):
        name = g.get('id')
        info = group.find('{*}nvGrpSpPr/{*}cNvPr')
        require(info is not None and info.get('name') == name, '导出后分组不一致 ' + name)
        tr = group.find('{*}grpSpPr/{*}xfrm')
        require(tr.find('{*}off').attrib == tr.find('{*}chOff').attrib and
                tr.find('{*}ext').attrib == tr.find('{*}chExt').attrib, '导出后分组坐标变更 ' + name)
        shapes = [e for e in group if _tag(e) in ('sp', 'cxnSp')]
        require(len(shapes) == len(g), '导出后丢失原生图形或文字 ' + name)
        for e, shape in zip(g, shapes):
            props = shape.find('{*}spPr')
            require(props is not None, '导出后缺失形状属性 ' + name)
            if _tag(e) == 'text':
                fill = _text_check(e, shape, props)
                text_count += 1
            else:
                fill = props
                drawing_count += 1
                _position(e, props, name)
                if _tag(e) in ('path', 'polygon', 'polyline'):
                    require(props.find('{*}custGeom/{*}pathLst/{*}path/*') is not None,
                            '导出后矢量路径丢失 ' + name)
                else:
                    require(props.find('{*}prstGeom') is not None or props.find('{*}custGeom') is not None,
                            '导出后原生图元丢失 ' + name)
            for key, target in [('fill', fill), ('stroke', props.find('{*}ln'))]:
                expected = _ramp(e, ramps, key)
                if expected:
                    require(target is not None and _gradient_in(target) == expected,
                            '导出后渐变缺失或色阶发生改变 ' + name)
                    paint_count += 1
    return dict(texts=text_count, graphics=drawing_count, gradients=paint_count, groups=len(groups))


def verify_export(raw, data):
    """Re-open in-memory PPTX and compare all semantic pages against the rendered SVGs."""
    pages = [(i, svg, marks) for i, (svg, marks) in enumerate(raw, 1) if b'data-brief' in svg and 'data-brief' in guard(svg).attrib]
    if not pages:
        return []
    reports = []
    with ZipFile(BytesIO(data)) as z:
        for i, svg, marks in pages:
            try:
                doc = ET.fromstring(z.read(f'ppt/slides/slide{i}.xml'))
                reports.append(dict(page=i, **_export_page(svg, marks, doc)))
            except (ValueError, KeyError, AttributeError, TypeError, ET.ParseError) as exc:
                raise ValueError(f'第{i}页导出核对失败 ' + str(exc)) from exc
    return reports
