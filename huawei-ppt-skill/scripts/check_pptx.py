"""Check an editable PPTX and render it for visual review."""
import argparse
import posixpath
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

PLACEHOLDER = re.compile(r'\b(?:TODO|Lorem ipsum|XXX)\b|\[insert\b|此页为图表配色示意|示例数据，仅占位|替换为原始出处', re.I)


def check_package(path, errors):
    with ZipFile(path) as package:
        bad = package.testzip()
        if bad:
            errors.append(f'ZIP 损坏 {bad}')
        names = set(package.namelist())
        for name in names:
            if not name.endswith(('.xml', '.rels')):
                continue
            root = ET.fromstring(package.read(name))
            if not name.endswith('.rels'):
                continue
            base = posixpath.dirname(posixpath.dirname(name))
            for rel in root:
                if rel.get('TargetMode') == 'External':
                    continue
                target = unquote(rel.attrib['Target'].split('#', 1)[0])
                if not target:
                    continue
                resolved = posixpath.normpath(posixpath.join(base, target)).lstrip('/')
                if resolved not in names:
                    errors.append(f'失效引用 {name} → {target}')


def layout_key(layout):
    return (layout.name, layout.slide_master._element.cSld.get('name'),
            tuple((p.placeholder_format.idx, p.left, p.top, p.width, p.height)
                  for p in layout.placeholders))


def slide_shapes(shapes):
    for shape in shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from slide_shapes(shape.shapes)
        else:
            yield shape


def text_report(deck, output):
    lines = []
    for number, slide in enumerate(deck.slides, 1):
        lines.append(f'## 第 {number} 页')
        for shape in slide_shapes(slide.shapes):
            if shape.has_text_frame and shape.text.strip():
                lines.append(shape.text)
            if shape.has_table:
                for row in shape.table.rows:
                    lines.append(' | '.join(cell.text for cell in row.cells))
            if shape.has_chart:
                lines.extend(f'图表系列 {series.name}' for series in shape.chart.series)
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            lines.append('备注')
            lines.append(slide.notes_slide.notes_text_frame.text)
        lines.append('')
    output.write_text('\n'.join(lines), encoding='utf-8')


def inspect(args):
    deck = Presentation(args.deck)
    errors = []
    check_package(args.deck, errors)
    if args.text_report:
        text_report(deck, args.text_report)
    if args.pages is not None and len(deck.slides) != args.pages:
        errors.append(f'页数 {len(deck.slides)}，预期 {args.pages}')
    if args.baseline:
        base = Presentation(args.baseline)
        if (deck.slide_width, deck.slide_height) != (base.slide_width, base.slide_height):
            errors.append('页面尺寸与基准不同')
        keys = {layout_key(layout) for master in base.slide_masters for layout in master.slide_layouts}
    native = 0
    chart_parts = {}
    for number, slide in enumerate(deck.slides, 1):
        if args.baseline and layout_key(slide.slide_layout) not in keys:
            errors.append(f'第 {number} 页版式与基准不匹配')
        for shape in slide_shapes(slide.shapes):
            texts = [shape.text] if shape.has_text_frame else []
            if shape.has_table:
                texts.extend(cell.text for cell in shape.table.iter_cells())
            for value in texts:
                if not args.allow_examples and PLACEHOLDER.search(value):
                    errors.append(f'第 {number} 页占位内容 {value[:60]}')
            if getattr(shape, 'has_chart', False):
                native += 1
                part = shape.chart.part
                if part.chart_workbook.xlsx_part is None:
                    errors.append(f'第 {number} 页图表缺少嵌入工作簿')
                if part.partname in chart_parts:
                    errors.append(f'第 {number} 页与第 {chart_parts[part.partname]} 页共享图表部件')
                chart_parts[part.partname] = number
    if native < args.min_charts:
        errors.append(f'原生图表 {native} 个，预期至少 {args.min_charts} 个')
    return errors, len(deck.slides)


def render(deck, output, pages):
    soffice = shutil.which('soffice') or shutil.which('libreoffice')
    poppler = shutil.which('pdftoppm')
    if not soffice or not poppler:
        raise SystemExit('缺少 soffice 或 pdftoppm，需用可用渲染器另行完成逐页视觉检查')
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise SystemExit('渲染目录须为空，避免混用旧预览')
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        subprocess.run([soffice, f'-env:UserInstallation={(folder / "profile").as_uri()}',
                        '--headless', '--convert-to', 'pdf', '--outdir', str(folder),
                        str(deck.resolve())], check=True, timeout=120)
        pdf = folder / (deck.stem + '.pdf')
        subprocess.run([poppler, '-r', '120', '-png', str(pdf), str(output / 'slide')],
                       check=True, timeout=120)
    count = len(list(output.glob('slide-*.png')))
    if count != pages:
        raise SystemExit(f'渲染 {count} 页，预期 {pages} 页')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('deck', type=Path)
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--pages', type=int)
    parser.add_argument('--min-charts', type=int, default=0)
    parser.add_argument('--allow-examples', action='store_true')
    parser.add_argument('--text-report', type=Path)
    parser.add_argument('--render-dir', type=Path, required=True)
    args = parser.parse_args()
    errors, pages = inspect(args)
    if errors:
        raise SystemExit('\n'.join(errors))
    render(args.deck, args.render_dir, pages)
    print(f'结构检查通过，已渲染 {pages} 页。请逐页检查溢出、遮挡和字体替换。')


if __name__ == '__main__':
    main()
