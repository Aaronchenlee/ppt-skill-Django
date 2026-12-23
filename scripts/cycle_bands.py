"""Closed, editable arc arrows for a documented repeating process. Use Flow.back for rework."""
from copy import deepcopy
from math import atan, cos, hypot, isfinite, pi, radians, sin, tau
from xml.etree import ElementTree as ET

from ink import num
from layout import width


def _segment(s, name, cx, cy, r, angle, step, direction, weight, highlight, index):
    # Leave air between the point and the next rounded tail. The point follows
    # the tangent at the shoulder, not the chord between adjacent steps.
    pad = max(step * .11, (weight / 2 + 10) / r)
    depth = 1.78 * weight
    start = angle - direction * (step - pad) / 2
    end = angle + direction * ((step - pad) / 2 - atan(depth / r))
    if direction * (end - start) * r < weight * 1.5:
        raise ValueError('弧段太短，请增大半径或将循环分组')
    def point(a, radial, along=0):
        x = cx + radial * cos(a) - along * direction * sin(a)
        y = cy + radial * sin(a) + along * direction * cos(a)
        return f'{num(x)} {num(y)}'
    outer, inner = r + weight / 2, r - weight / 2
    forward = int(direction > 0)
    path = (f'M {point(start, outer)} A {num(outer)} {num(outer)} 0 0 {forward} {point(end, outer)} '
            f'L {point(end, r + weight * 1.18)} L {point(end, r, depth)} L {point(end, r - weight * 1.18)} '
            f'L {point(end, inner)} A {num(inner)} {num(inner)} 0 0 {1-forward} {point(start, inner)} '
            f'A {num(weight/2)} {num(weight/2)} 0 0 {forward} {point(start, outer)} Z')
    # Orient each fade along travel, using axes supported by the native exporter.
    tilt = round((angle + direction * pi/2) / (pi/4)) * (pi/4)
    dx, dy = round(cos(tilt)), round(sin(tilt))
    grad = ET.SubElement(s.defs, 'linearGradient', id=name,
                         x1=str(int(dx < 0)), y1=str(int(dy < 0)),
                         x2=str(int(dx > 0)), y2=str(int(dy > 0)))
    colour = s.p['highlight'] if highlight else ('#DCE3EA' if s.profile == 'stage' else '#989898')
    for offset, opacity in [('0', '.14'), ('1', '1')]:
        ET.SubElement(grad, 'stop', {'offset': offset, 'stop-color': colour, 'stop-opacity': opacity})
    s.path(path, None, None, f'url(#{name})', data_cycle_part='arc', data_cycle_index=index)


def _intersects(a, b, gap=9):
    return (min(a[2], b[2]) + gap > max(a[0], b[0]) and
            min(a[3], b[3]) + gap > max(a[1], b[1]))


def _check(s, key, cx, cy, r, reach):
    """Measure actual glyphs before committing anything to the calling Sheet."""
    from frame import measure
    marks, errors = measure(ET.tostring(s.root, encoding='utf-8'))
    if errors:
        raise ValueError('请先排除文字重叠和越界 ' + str(errors[:2]))
    group = s.g.get('id')
    prior, fresh = [], []
    for obj, mark in zip((e for g in s.root.findall('g') for e in g), marks):
        if obj.get('data-cycle-key') == key:
            fresh.append(mark)
        elif mark['id'] == group or mark['kind'] == 'text':
            prior.append(mark['box'])
    for mark in fresh:
        x, y, u, v = mark['box']
        if x < s.left or y < s.top or u > s.right or v > s.bottom:
            raise ValueError('循环图超出正文区，请移动圆心或调整布局')
        if mark['kind'] == 'text':
            if any(_intersects(mark['box'], box) for box in prior):
                raise ValueError('循环图标签与其他对象过近，请留出独立空间')
            prior.append(mark['box'])
    for x, y, u, v in prior:
        near = hypot(max(x-cx, cx-u, 0), max(y-cy, cy-v, 0))
        far = hypot(max(abs(x-cx), abs(u-cx)), max(abs(y-cy), abs(v-cy)))
        if near < r + reach + 7 and far > r - reach - 7:
            raise ValueError('弧形箭头与标签或其他图元相碰，请调整位置、半径或缩短标签')


def cycle(s, cx, cy, r, steps, *, center='', clockwise=True, emphasis=None, start=-90):
    """Draw 3–8 ordered actions around a ring of radius r in the current business group.

    First label is at the top by default (start in degrees, 0 at right). Emphasis
    is a zero-based index. The caller must establish that the last action leads
    back to the first. This symbol does not imply shares, durations or exceptions.
    """
    if s.g.get('id', '_').startswith('_'):
        raise ValueError('请先用 s.group() 创建独立业务组')
    if not isinstance(steps, (tuple, list)) or not 3 <= len(steps) <= 8:
        raise ValueError('持续循环需要3至8个依次发生的动作')
    texts = list(steps) if center == '' else [*steps, center]
    if not all(isinstance(x, str) and x.strip() and x.splitlines() == [x] and
               not any(ord(c) < 32 for c in x) for x in texts):
        raise ValueError('循环动作与中心标题应为非空单行短语')
    if type(clockwise) is not bool or (emphasis is not None and
                                       (type(emphasis) is not int or not 0 <= emphasis < len(steps))):
        raise ValueError('方向为布尔值，强调项应为单个有效动作索引')
    if not all(type(v) in (int, float) and isfinite(v) for v in (cx, cy, r, start)) or r < 64:
        raise ValueError('请使用有限坐标并为循环箭头留足半径')
    step = tau / len(steps)
    weight = min(32, max(13, r * min(.11, .12 * step)))
    reach = 1.18 * weight
    if min(cx-s.left, s.right-cx, cy-s.top, s.bottom-cy) < r + weight/2:
        raise ValueError('循环图超出正文区，请移动圆心或调整布局')
    direction = 1 if clockwise else -1
    angles = [radians(start % 360) + direction * i * step for i in range(len(steps))]
    # Shift labels along their own radial normal, accounting for the full width
    # and height of the text rectangle. Keep type consistent across the cycle.
    for size in range(min(30, max(25, round(r * .16))), 23, -1):
        placed, boxes = [], []
        for text, a in zip(steps, angles):
            dx, dy = cos(a), sin(a)
            w, h = width(text, size, True) / 2 + 2, .59 * size
            radial = r + reach + 14 + abs(dx) * w + abs(dy) * h
            x, y = cx + dx * radial, cy + dy * radial
            box = (x-w, y-h, x+w, y+h)
            if (x-w < s.left or x+w > s.right or y-h < s.top or y+h > s.bottom or
                    any(_intersects(box, prior) for prior in boxes)):
                break
            placed.append((x, y + size * .35, text, size))
            boxes.append(box)
        if len(placed) == len(steps):
            break
    else:
        raise ValueError('循环动作文字放不下，请缩短标签或重新布局')
    if center:
        for z in range(min(38, size + 7), 24, -1):
            if hypot(width(center, z, True)/2 + 2, .6*z) <= r - reach - 10:
                placed.append((cx, cy + z * .35, center, z))
                break
        else:
            raise ValueError('中心标题过长，请缩短或留空')
    trial = deepcopy(s)
    occupied = {e.get('id', '') for e in s.root.iter()}
    number = 1
    while any(name.startswith(f'cycle{number}_') for name in occupied):
        number += 1
    key = f'cycle{number}_'
    for i, a in enumerate(angles):
        _segment(trial, key+str(i), cx, cy, r, a, step, direction, weight, emphasis == i, i)
    for i, (x, y, t, z) in enumerate(placed):
        is_step = i < len(steps)
        trial.text(x, y, t, z, s.p['text'], True, 'middle',
                   data_cycle_part='step' if is_step else 'center', data_cycle_index=i if is_step else None)
    added = trial.g[len(s.g):]
    for node in added:
        node.set('data-cycle-key', key)
    _check(trial, key, cx, cy, r, reach)
    s.defs.extend(trial.defs[len(s.defs):])
    s.g.extend(added)
    return added
