"""Search ICT layouts and reuse selected native shape families on the local light master."""
from copy import deepcopy
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / 'assets/local-references/ict-2025-native'
TAGS = [
    '封面 山景','说明 三栏','版本表','章节 三联图','愿景 斜切图 指标','客户 分层 共同底座','荣誉 证据 指标','生态 圆图 并列',
    '章节 三联图','演进 时间轴 双趋势','演进 分层 指标','策略 环形 辐射','供需 缺口 五栏','章节 树形','双循环 反馈 飞轮','章节 树形 导航',
    '架构 目标 分层','合作 双方 流程','角色 链路 圆图','时间轴 里程碑 照片','课程 矩阵 分层','课程 路径 分层','方案 选择矩阵','教材 产品阵列',
    '教材 三栏 证据','认证 架构 指标','时间轴 照片','认证 映射 对照','合作 项目 流程','师资 三栏 证据','成长 阶梯','平台 图文阵列',
    '竞赛 金字塔','联盟 分工','匹配 供需 桥接 图标','活动 四格 案例','章节 树形 导航','人才 矩阵 路径','章节 树形 导航','平台 多方交付 圆图',
    '章节 拼图','案例 左文右图','案例 时间轴 照片','案例 引语 证书','案例 流程 成果','案例 地图 时间轴','案例 合作 架构','案例 时间轴 引语',
    '案例 分层 架构','案例 引语 成果','案例 四格','案例 背景 成果 引语','人物 历程 四阶段','人物 历程 三阶段','人物 证书阵列','指标 表格 对照',
    '白皮书 封面 摘要','专刊 三栏','章节 照片','图标 五栏 齿轮 连接 增长 钞票 托举地球','移动端 手机阵列','结束页'
]


def search(query):
    return [{'page': i, 'tags': tags, 'preview': str(preview) if preview.is_file() else None}
            for i, tags in enumerate(TAGS, 1)
            for preview in [LIB / f'thumbs/{i}.png'] if all(t in tags for t in query.split())]


def native_group(slide, original, ids, name):
    from pptx.oxml.ns import qn
    from io import BytesIO
    group = slide.shapes.add_group_shape()
    group.name = name
    next_id = group.shape_id + 1
    for shape in original.shapes:
        if shape.shape_id not in ids:
            continue
        element = deepcopy(shape.element)
        element.xpath('./*/p:cNvPr')[0].set('id', str(next_id))
        next_id += 1
        for image in element.xpath('.//a:blip'):
            key = qn('r:embed')
            blob = original.part.related_part(image.get(key)).blob
            _, rid = slide.part.get_or_add_image_part(BytesIO(blob))
            image.set(key, rid)
        group.shapes._spTree.insert_element_before(element, 'p:extLst')
    if len(group.shapes) != len(ids):
        raise ValueError('原稿形状已变化，请核对 ' + name)
    group.shapes._recalculate_extents()
    return group


def build(spec, output, *, template=None, reference=None):
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.enum.text import PP_ALIGN
    from pptx.dml.color import RGBColor
    from pptx.oxml import parse_xml
    from pptx.oxml.ns import nsdecls
    pages = json.loads(spec.read_text(encoding='utf-8-sig'))['pages']
    if not pages:
        raise ValueError('缺少页面')
    from master_v5 import LIGHT, ICT
    if template is None and LIGHT.is_file():
        template = LIGHT
    if reference is None and ICT.is_file():
        reference = ICT
    template = template or ROOT / 'assets/templates/ppt-light-16-9.pptx'
    reference = reference or LIB / 'Huawei-ICT-2025-Native.pptx'
    if not template.is_file() or not reference.is_file():
        raise ValueError('原生图形需要 --template 浅色底板.pptx 和 --reference ICT原稿.pptx')
    deck = Presentation(template)
    source = Presentation(reference)
    if len(deck.slides) < 3 or len(source.slides) < 60:
        raise ValueError('请使用技能文档指定的底板和 ICT 原稿版本')
    layout = deck.slides[2].slide_layout
    entries = deck.slides._sldIdLst
    for entry in list(entries):
        deck.part.drop_rel(entry.rId)
        entries.remove(entry)

    def label(text, center, top, width, size=16, accent=False):
        if not isinstance(text, str) or not text.strip():
            raise ValueError('标签不能为空')
        lines = text.splitlines()
        if len(lines) > (3 if size in (14,16) and width in (2.15,4.25) else 1) or any(len(line) * size > width * 72 - 4 for line in lines):
            raise ValueError('请精简或分行：' + text)
        shape = slide.shapes.add_textbox(Inches(center-width/2), Inches(top),
                                         Inches(width), Pt(size*1.4*len(lines)))
        frame = shape.text_frame
        frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
        frame.text = text
        for paragraph in frame.paragraphs:
            paragraph.alignment = PP_ALIGN.CENTER
            for run in paragraph.runs:
                run.font.name = 'Microsoft YaHei'
                run.font.size = Pt(size)
                run.font.bold = accent or size >= 24
                run.font.color.rgb = RGBColor.from_string('BC001A' if accent else '22272D')
                run._r.get_or_add_rPr().append(parse_xml(f'<a:ea {nsdecls("a")} typeface="微软雅黑"/>'))

    for page in pages:
        slide = deck.slides.add_slide(layout)
        for shape in list(slide.shapes):
            slide.shapes._spTree.remove(shape.element)
        if len(page['title'].splitlines()) != 1:
            raise ValueError('标题请用一行')
        label(page['title'], 6.67, .49, 11.8, 26)
        slide.shapes[-1].text_frame.paragraphs[0].alignment = PP_ALIGN.LEFT
        kind = page['layout']
        if kind == 'icons':
            items = page['items']
            if len(items) != 5:
                raise ValueError('五栏需要五项')
            ranges = [(156,191),(108,155),(69,107),(3,35),(36,68)]
            for item, (start, stop) in zip(items, ranges):
                group = native_group(slide, source.slides[59], range(start, stop), item['name'])
                center = (group.left + group.width/2)/914400
                label(item['name'], center, 4.04, 2.15, 17, True)
                label(item['detail'], center, 4.82, 2.15, 14)
        elif kind == 'cycle':
            native_group(slide, source.slides[14], [45,46,*range(4,22)], '双循环与反馈箭头')
            for key, x in [('left',4.1),('right',8.56)]:
                label(page[key], x, 3.64, 1.08, 14, True)
            label(page['input'], 1.08, 3.54, 1.35, 14)
            label(page['output'], 11.9, 3.54, 1.85, 14)
            label(page['forward'], 3.04, 1.52, 2.5, 14)
            label(page['feedback'], 10.38, 5.72, 3.25, 14)
        elif kind == 'bridge':
            native_group(slide, source.slides[34], range(4,22), '供需双方与桥梁')
            label(page['left'], 6.66, 3.28, 1.6, 13)
            label(page['right'], 10.71, 3.28, 1.6, 13)
            label(page['platform'], 8.7, 2.13, 2.3, 15, True)
            label(page['action'], 3.02, 2.04, 4.25, 19, True)
            label(page['detail'], 3.02, 2.79, 4.25, 16)
            label(page['result'], 6.67, 5.1, 11.4, 19)
        else:
            raise ValueError('未知版式 ' + kind)
    from io import BytesIO
    data = BytesIO()
    deck.save(data)
    data.seek(0)
    if len(Presentation(data).slides) != len(pages):
        raise ValueError('页数不符')
    with output.open('xb') as stream:
        stream.write(data.getvalue())
    return {'pages': len(pages), 'file': str(output)}
