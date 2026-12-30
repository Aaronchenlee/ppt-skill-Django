"""Measure a local set of author-selected groups in Sheet units. No drawing."""
from dataclasses import dataclass
from math import ceil, isfinite
from typing import NamedTuple, Sequence

from layout import width, wrap


@dataclass(frozen=True)
class Line:
    text: str
    z: float = 26
    bold: bool = False
    keep: bool = False  # The entire phrase must stay on one line.


@dataclass(frozen=True)
class Group:
    key: str
    lines: Sequence[Line]
    priority: float = 1
    pad: float = 0  # Internal whitespace on each side.


class Box(NamedTuple):
    key: str
    x: float
    y: float
    w: float
    h: float
    rows: tuple  # (x, baseline, text, z, bold) per visible row


class Plan(NamedTuple):
    axis: str
    boxes: tuple[Box, ...]


def _measure(g, x, y, w, h):
    room = w - 2*g.pad
    if room <= 0:
        return None
    used = 2*g.pad
    rows = []
    for line in g.lines:
        text, z, bold = line.text, line.z, line.bold
        step = ceil(1.4*z)
        limit = int((h-used)/step)
        if limit < 1:
            return None
        if width(text, z, bold)+4 <= room+1e-8:
            parts = [text]
        elif line.keep:
            return None
        else:
            try:
                parts = wrap(text, room, z, bold, limit=limit)
            except ValueError:
                return None
        for part in parts:
            rows.append((x+g.pad, y+used-g.pad+z, part, z, bold))
            used += step
    return Box(g.key, x, y, w, used, tuple(rows))


def _widths(groups, available, height):
    natural = [2*g.pad+4+max(width(l.text, l.z, l.bold) for l in g.lines) for g in groups]
    spare = available-sum(natural)
    if spare >= 0:
        total = sum(g.priority for g in groups)
        return [w+spare*g.priority/total for w,g in zip(natural,groups)]

    # Find each group's narrowest usable width at the specified height.
    sizes = []
    for g, preferred in zip(groups,natural):
        low, high = 0, min(available,preferred)
        best = _measure(g,0,0,high,height)
        if not best:
            return None
        while high-low > .001:
            mid = (low+high)/2
            trial = _measure(g,0,0,mid,height)
            if trial:
                high, best = mid, trial
            else:
                low = mid
        # A binary search may overshoot an exact fit by a fraction of a pixel.
        tight = 2*g.pad+4+max(width(t,z,b) for _,_,t,z,b in best.rows)
        sizes.append(tight if tight < high and _measure(g,0,0,tight,height) else high)
    spare = available-sum(sizes)
    if spare < 0:
        return None
    # First relieve wrapping pressure. Stop giving space to groups already at
    # full width, even if they have a much higher priority than their peers.
    for _ in groups:
        if spare <= .001:
            break
        weights = [(n-s)*g.priority for n,s,g in zip(natural,sizes,groups)]
        total = sum(weights)
        sizes = [min(n,s+spare*k/total) for n,s,k in zip(natural,sizes,weights)]
        spare = available-sum(sizes)
    return sizes


def fit_groups(groups, rect, *, gap=0, axis='auto'):
    """Try a row ('x') or stack ('y') within (x,y,w,h), in the given order.

    gap reserves space between neighbors, as a scalar or one value per pair.
    auto prefers fewer priority-weighted line breaks, then a horizontal row.
    Boxes report the height actually needed, leaving any unused area free.
    """
    groups = tuple(groups)
    x,y,w,h = rect
    if axis not in ('auto','x','y') or not all(map(isfinite,rect)) or min(w,h) <= 0:
        raise ValueError('请提供有效的方向和可用矩形')
    if not groups or len({g.key for g in groups}) != len(groups):
        raise ValueError('请提供语义组，每组使用唯一标识')
    gaps = (gap,)*(len(groups)-1) if isinstance(gap,(int,float)) else tuple(gap)
    if len(gaps) != len(groups)-1 or any(not isfinite(d) or d < 0 for d in gaps):
        raise ValueError('请为每对相邻组提供非负净距')
    for g in groups:
        if (not g.key.strip() or not g.lines or not isfinite(g.priority) or g.priority <= 0
                or not isfinite(g.pad) or g.pad < 0):
            raise ValueError('组名、内容、优先级或留白无效')
        if any(not l.text.strip() or l.text.splitlines() != [l.text]
               or not isfinite(l.z) or l.z <= 0 for l in g.lines):
            raise ValueError('请逐行提供非空原文和有效字号')

    def trial(direction):
        widths = _widths(groups,w-sum(gaps),h) if direction=='x' else [w]*len(groups)
        if not widths:
            return None
        boxes = []
        left,top = x,y
        for g,size,d in zip(groups,widths,(*gaps,0)):
            box = _measure(g,left,top,size,y+h-top)
            if not box:
                return None
            boxes.append(box)
            if direction=='x':
                left += size+d
            else:
                top += box.h+d
        return Plan(direction,tuple(boxes))

    choices = [trial(a) for a in (('x','y') if axis=='auto' else (axis,))]
    plans = [p for p in choices if p]
    if not plans:
        raise ValueError('原字号和净距下空间不足，请扩大区域、改换方向或按业务关系重组')
    return min(plans,key=lambda p: sum(len(b.rows)*g.priority for b,g in zip(p.boxes,groups)))
