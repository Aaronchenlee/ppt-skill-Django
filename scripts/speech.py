"""Local prompts for human review. Never change copy or assess correctness."""
from collections import defaultdict
from itertools import combinations
import re
import unicodedata


_SHARES = re.compile(r'(?<![\d.一二两三四五六七八九十])'
                     r'(?:(?P<percent>100|[1-9]?\d)(?:\.0+)?%|一半|'
                     r'(?P<tenth>[一二两三四五六七八九十])成(?:半)?(?![一二三四五六七八九十\d]))')
_LIMIT = re.compile(r'[<>≤≥≈±+−~至÷×=]|以上|以下|以内|以外|超过|高于|低于|'
                    r'不及|不足|不到|至少|至多|多于|少于|超$|逾$|近$|过$|[–—-]')
_SENTENCE = re.compile(r'[，。；！？,;!?]|\.$|因此|由于|如果|所以|从而|才能|仍需|'
                       r'但是|同时|否则|需要|意味着|以便|进而|因为|只有')


def _share(text):
    text = re.sub(r'\s+', '', unicodedata.normalize('NFKC', text))
    found = list(_SHARES.finditer(text))
    if len(found) != 1:
        return None
    match = found[0]
    left, right = text[:match.start()], text[match.end():]
    if _LIMIT.search(left) or _LIMIT.search(right) or re.match(r'[多余上下]', right):
        return None
    numeric = match['percent'] is not None
    if numeric:
        value = int(match['percent'])
    elif match['tenth']:
        value = 10 * '零一二三四五六七八九十'.index(match['tenth'].replace('两', '二'))
        value += 5 if match[0].endswith('半') else 0
    else:
        value = 50
    # Keep named metrics, periods and populations. Do not equate two
    # explicit labels by value alone, even if their subjects overlap.
    left = re.sub(r'(?:[:约为占是]|大约|达到|占比)+$', '', left)
    right = re.sub(r'^(?:左右|的)', '', right).rstrip('。.')
    return value, numeric, left + right


def _pairs(rows, distance):
    shares = []
    for m in rows:
        share = _share(m['s'])
        if share and not share[2]:
            # A highlighted number may be a separate object on its label's baseline.
            x, _, _, b = m['box']
            z = m['z']
            left = [t for t in rows if 0 <= x - t['box'][2] <= 1.5*z
                    and abs(b - t['box'][3]) <= .4*z]
            if left:
                prefix = max(left, key=lambda t: t['box'][2])['s']
                if not _SHARES.search(unicodedata.normalize('NFKC', prefix)):
                    share = _share(prefix + m['s'])
        if share:
            shares.append((m, share))
    for (a, (x, num, name)), (b, (y, other, label)) in combinations(shares, 2):
        if x != y or num == other or (name and label and name != label):
            continue
        if distance(a['box'], b['box']) <= 4 * max(a['z'], b['z']):
            yield [a['key'], b['key']]


def _runs(rows):
    # Group by physical line, independent of SVG paint order. Parallel
    # cells on repeated baselines are weak evidence for continuous prose.
    lines = []
    for m in sorted(rows, key=lambda t: t['box'][3]):
        if not lines or m['box'][3] - lines[-1][0]['box'][3] > .4 * m['z']:
            lines.append([])
        lines[-1].append(m)
    pending = []
    for line in lines:
        for m in line:
            x, y, r, b = m['box']
            z = m['z']
            for run in reversed(pending):
                prev = run[-1][0]
                l, _, right, bottom = prev['box']
                if b - bottom > 2.1 * z or y < bottom - .1 * z:
                    continue
                if abs(prev['z'] - z) > .1 * z or min(abs(x-l), abs(x+r-l-right)/2) > .5 * z:
                    continue
                if len(run) > 1 and abs(b - 2*bottom + run[-2][0]['box'][3]) > .4 * z:
                    continue
                run.append((m, len(line)))
                break
            else:
                pending.append([(m, len(line))])
    for run in pending:
        if len(run) < 3 or all(n > 1 for _, n in run):
            continue
        if sum(bool(_SENTENCE.search(m['s'])) for m, _ in run) >= 2:
            yield [m['key'] for m, _ in run]


def presentation(texts, plan, distance):
    groups = defaultdict(list)
    for m in texts:
        if m['key'] not in plan.get('subheads', {}) and m.get('z', 0) > 0:
            groups[m['id']].append(m)
    return dict(equivalent_shares=[p for rows in groups.values() for p in _pairs(rows, distance)],
                prose_runs=[r for rows in groups.values() for r in _runs(rows)])
