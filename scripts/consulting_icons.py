"""Editable consulting line icons. Keep a nearby, independently editable noun label."""
import math
import re


KINDS = {
    'strategy': '战略方向', 'collaboration': '团队协同', 'capability': '能力培养',
    'value': '价值创造', 'quality': '品质保障', 'access': '访问授权',
    'feedback': '意见反馈', 'diagnosis': '根因分析', 'tradeoff': '方案权衡',
    'review': '定期复盘', 'exception': '风险预警', 'innovation': '业务创新',
}

# Original paths in a 48-unit square, two editable contours per symbol.
# Use absolute point pairs only, so exported paths need no SVG transforms.
_PATHS = {
    'strategy': (
        'M24 4C35 4 44 13 44 24C44 35 35 44 24 44C13 44 4 35 4 24C4 13 13 4 24 4Z'
        'M24 4L24 8M44 24L40 24M24 44L24 40M4 24L8 24',
        'M34 14L28 28L14 34L20 20ZM20 20L28 28'),
    'collaboration': (
        'M11 24C5 24 5 33 11 33C17 33 17 24 11 24Z'
        'M3 42L3 40C3 31 19 31 19 40L19 42'
        'M37 24C31 24 31 33 37 33C43 33 43 24 37 24Z'
        'M29 42L29 40C29 31 45 31 45 40L45 42'
        'M5 21Q6 15 11 12M37 12Q42 15 43 21M21 42Q24 43 27 42',
        'M24 4C18 4 18 13 24 13C30 13 30 4 24 4Z'
        'M16 22L16 20C16 11 32 11 32 20L32 22'),
    'capability': (
        'M24 29Q15 23 4 25L4 40Q15 38 24 44Q33 38 44 40L44 25Q33 23 24 29L24 44',
        'M6 11L24 4L42 11L24 18ZM13 14L13 19Q24 25 35 19L35 14M42 11L42 19'),
    'value': (
        'M4 27L10 27L10 41L4 41ZM10 29L15 27L25 27C29 27 29 33 25 33L18 33'
        'M25 33L39 26C43 24 46 29 42 32L28 42Q26 44 22 43L10 39',
        'M14 10L19 4L33 4L38 10L26 22ZM23 4L21 10L26 22L31 10M14 10L21 10L31 10L29 4M31 10L38 10'),
    'quality': (
        'M24 4C32 4 38 10 38 18C38 26 32 32 24 32C16 32 10 26 10 18C10 10 16 4 24 4Z'
        'M13 27L7 41L15 38L19 44L24 32L29 44L33 38L41 41L35 27',
        'M24 10L26.5 15L32 16L28 20L29 25L24 22.5L19 25L20 20L16 16L21.5 15Z'),
    'access': (
        'M13 19L13 15C13 1 35 1 35 15L35 19'
        'M11 19L37 19Q41 19 41 23L41 36Q41 43 24 43Q7 43 7 36L7 23Q7 19 11 19Z',
        'M24 25C19 25 19 32 24 32C29 32 29 25 24 25ZM24 32L24 37'),
    'feedback': (
        'M34 22L34 10Q34 6 30 6L8 6Q4 6 4 10L4 22Q4 26 8 26L10 26L10 33L18 26L30 26Q34 26 34 22Z'
        'M12 13L26 13M12 19L21 19',
        'M34 17L40 17Q44 17 44 21L44 33Q44 37 40 37L38 37L38 43L30 37L21 37Q17 37 17 33L17 31'),
    'diagnosis': (
        'M23 10L23 18L8 18L8 27M23 18L31 18L31 21'
        'M18 4L28 4L28 10L18 10ZM4 27L12 27L12 35L4 35Z'
        'M28 28L34 28L34 34L28 34Z',
        'M31 21C36.52 21 41 25.48 41 31C41 36.52 36.52 41 31 41'
        'C25.48 41 21 36.52 21 31C21 25.48 25.48 21 31 21ZM38 38L44 44'),
    'tradeoff': (
        'M24 4L24 8M24 14L24 39L18 39L15 43L33 43L30 39L24 39'
        'M24 8C20 8 20 14 24 14C28 14 28 8 24 8Z'
        'M7 11L21 11M27 11L41 11',
        'M3 27L10 11L17 27L3 27C4 35 16 35 17 27M31 27L38 11L45 27L31 27C32 35 44 35 45 27'),
    'review': (
        'M17 39L9 39Q5 39 5 35L5 17L39 17L39 20M5 17L5 12Q5 8 9 8L35 8Q39 8 39 12L39 17'
        'M14 4L14 12M30 4L30 12M12 24L17 24M12 31L15 31',
        'M33 22C39.08 22 44 26.92 44 33C44 39.08 39.08 44 33 44'
        'C26.92 44 22 39.08 22 33C22 26.92 26.92 22 33 22ZM33 27L33 33L38 36'),
    'exception': (
        'M21 7Q24 2 27 7L44 36Q47 41 41 41L7 41Q1 41 4 36Z',
        'M24 16L24 27M24 32C22.5 32 22.5 34.5 24 34.5C25.5 34.5 25.5 32 24 32Z'),
    'innovation': (
        'M18 34Q18 31 15 28C6 17 14 6 24 6C34 6 42 17 33 28Q30 31 30 34Z'
        'M18 39L30 39M21 44L27 44M4 19L7 19M41 19L44 19M7 7L10 10M38 10L41 7',
        'M18 18L24 24L30 18M24 24L24 34'),
}


def icon(sheet, kind, x, y, size=48, *, focus=False):
    """Draw a 24–96 px square at (x, y) in the current group. Highlight only a focal noun."""
    if not isinstance(kind, str) or kind not in KINDS:
        raise ValueError('Unknown consulting icon')
    if not all(type(a) in (int, float) and math.isfinite(a) for a in (x, y, size)):
        raise ValueError('Expected finite pixel coordinates')
    if not 24 <= size <= 96 or x < 0 or y < 0 or x + size > 1920 or y + size > 1080:
        raise ValueError('Unreadable or out-of-frame icon')
    scale = size / 48
    width = max(1.25, 1.9 * scale)

    def position(pair):
        u = x + float(pair[1]) * scale
        v = y + float(pair[2]) * scale
        return f'{u:.2f} {v:.2f}'

    for i, path in enumerate(_PATHS[kind]):
        d = re.sub(r'([0-9.]+) ([0-9.]+)', position, path)
        shade = sheet.p['accent' if i and focus else 'structure']
        sheet.path(d, shade, width, stroke_linecap='round', stroke_linejoin='round')
