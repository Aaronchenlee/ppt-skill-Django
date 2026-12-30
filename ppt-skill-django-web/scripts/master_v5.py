"""Attach the light master to standard editable output, keeping local assets private."""
import json
from pathlib import Path
from copy import deepcopy
from zipfile import ZipFile

HOME = Path(__file__).resolve().parents[1] / 'assets/private'
LIGHT = HOME / 'huawei-light-16x9.pptx'
ICT = HOME / 'Huawei-ICT-2025-Native.pptx'
LIBRARIES = {'layout':'huawei-reusable-layouts.pptx','decision':'huawei-decision-evidence-pages.pptx'}

def run(a):
    from pptx import Presentation
    from pptx.oxml.ns import qn
    from io import BytesIO
    if a.catalog:
        result = {'master':LIGHT.is_file(), 'ict_reference':ICT.is_file()}
        for key, name in LIBRARIES.items():
            path = HOME / name
            result[key] = [[x.name for x in s.shapes if x.has_text_frame and x.text]
                           for s in Presentation(path).slides] if path.is_file() else None
        return result
    if not a.out or a.out.suffix.lower() != '.pptx' or a.out.exists():
        raise ValueError('请指定未占用的 -o 输出路径，扩展名为 .pptx')
    if a.sample:
        key, num = a.sample.split(':')
        deck = Presentation(HOME / LIBRARIES[key])
        keep = int(num)
        if not 1 <= keep <= len(deck.slides):
            raise ValueError('样页编号超出范围')
        for i, e in enumerate(list(deck.slides._sldIdLst),1):
            if i != keep:
                deck.part.drop_rel(e.rId)
                deck.slides._sldIdLst.remove(e)
        status = 'sample only: replace example text, data, charts and notes before use'
    else:
        path = a.template or LIGHT
        if not path.is_file():
            raise ValueError('缺少浅色母版，请通过 --template 指定 huawei-light-16x9.pptx')
        deck = Presentation(path)
        src = Presentation(a.input)
        if len(deck.slides)<3 or not len(src.slides) or abs(deck.slide_width/deck.slide_height-16/9)>.01:
            raise ValueError('需要浅色16:9底板及非空标准稿')
        layout = deck.slides[2].slide_layout
        for e in list(deck.slides._sldIdLst):
            deck.part.drop_rel(e.rId)
            deck.slides._sldIdLst.remove(e)
        for old in src.slides:
            if not {'_paper','_heading'} <= {x.name for x in old.shapes}:
                raise ValueError('仅支持本技能 make --pptx --lite 生成的标准稿')
            slide = deck.slides.add_slide(layout)
            tree = slide.shapes._spTree
            for x in list(slide.shapes):
                tree.remove(x.element)
            for x in old.shapes:
                if x.name == '_paper':
                    continue
                node = deepcopy(x.element)
                for item in node.iter():
                    for k,v in list(item.attrib.items()):
                        if k == qn('r:embed') and item.tag == qn('a:blip'):
                            _,rid = slide.part.get_or_add_image_part(BytesIO(old.part.related_part(v).blob))
                            item.set(k,rid)
                        elif k.startswith('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'):
                            raise ValueError('存在不支持的外部关系，请使用标准稿')
                tree.insert_element_before(node,'p:extLst')
                obj = slide.shapes[-1]
                obj.top = int(x.top * .90 * deck.slide_height/src.slide_height)
                obj.height = int(x.height * .90 * deck.slide_height/src.slide_height)
            if old.has_notes_slide:
                slide.notes_slide.notes_text_frame.text = old.notes_slide.notes_text_frame.text
        status = 'light master'
    buf = BytesIO()
    deck.save(buf)
    buf.seek(0)
    with ZipFile(buf) as archive:
        if archive.testzip():
            raise ValueError('PPTX 校验异常')
    check = Presentation(BytesIO(buf.getvalue()))
    if len(check.slides) != (1 if a.sample else len(src.slides)):
        raise ValueError('页数不符')
    with a.out.open('xb') as f:
        f.write(buf.getvalue())
    return {'mode':status,'pages':len(check.slides),'output':str(a.out)}
