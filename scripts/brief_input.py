"""Normalize a coordinate-free business page. No generated facts or source lookups."""
import math
import re
from consulting_icons import KINDS as ICONS

# Keep aliases explicit: typoed facts must never disappear in a valid page.
_PAGE = dict(kind='类型', title='标题 结论型标题', lead='导语 总领句', mode='主关系 relation',
             heading='主图标题', center='中心对象 中心', centerDetail='中心说明',
             items='参与主体 要素', stats='数据 指标', constraint='共同约束 约束',
             case='案例 example', foundation='底座 落地条件 共同条件', foot='脚注',
             sources='来源', keep='保留', refs='原文键', secondary='附属关系')
_CAPTION = dict(title='标题', detail='说明', icon='图标')
_ITEM = dict(_CAPTION, subject='对象', action='职责', art='插图', value='值 数值', op='运算符')
_CASE = dict(title='标题', before='原状 调整前', after='现状 调整后', rows='分工',
             metric='指标 成效', note='限定 说明')
_MODES = dict(hub='中心构成 多主体共同实现业务结果 共同目标 主图与佐证',
              converge='多因一果 汇聚 汇合 收敛', spread='范围展开 展开 扩散',
              branch='分流 分支 条件分流 分级授权', compare='同位对照 对照 并列',
              layers='分层 架构 层级', support='共同支撑 共享支撑',
              formula='核算 成本核算 公式', change='前后变化 前后对照')
_MODE = {alias: key for key, words in _MODES.items() for alias in [key, *words.split()]}
_ICONS = (
    ('access', '权责|授权|权限|准入|访问控制|人机边界|判断边界|责任边界|审签|审批权|决定权'),
    ('collaboration', '协同|协作|分工|联合|跨部门|跨职能|联动|协商|配合'),
    ('tradeoff', '取舍|权衡|资源配置|产能去向|分配产能|资源调配'),
    ('exception', '风险|异常|预警|例外|中断|告警'),
    ('review', '复盘|定期|周期|按周|跟踪|回顾|审视'),
    ('feedback', '反馈|建议|诉求|回访|投诉|沟通'),
    ('diagnosis', '诊断|排障|溯源|根因|归因|排查'),
    ('quality', '验收|质量|品质|合格|达标|达成率|差错'),
    ('value', '营收|回报|收益|全成本|价值核算|利润|效益|增收|降本|节省'),
    ('innovation', '创新|创意|试验|探索|试点'),
    ('capability', '能力|人才|知识|培养|培训|技能|学习'),
    ('strategy', '战略|方向|业务域|优先|定位|聚焦|重点市场|增长点'),
)
_OPS = {'＋': '+', '-': '−', '－': '−', '*': '×', '/': '÷'}
_HAN = r'[\u3400-\u9fff\uf900-\ufaff]'
_TENTHS = dict(zip('一二三四五六七八九', range(1, 10)))


def _require(ok, field, message):
    if not ok:
        raise ValueError(f'{field} {message}')


def _obj(raw, schema, path):
    _require(isinstance(raw, dict), path, '须为对象')
    aliases = {word: key for key, alias in schema.items() for word in [key, *alias.split()]}
    parsed = {}
    for field, val in raw.items():
        key = aliases.get(field)
        _require(key, path, f'不支持字段 {field!r}，可用 {", ".join(schema)}')
        _require(key not in parsed, path, f'字段 {key} 重复，请只使用一种写法')
        parsed[key] = val
    return parsed


def _array(raw, path, low=0, high=None):
    _require(isinstance(raw, list), path, '须为数组')
    _require(len(raw) >= low and (high is None or len(raw) <= high), path,
             f'需要{low}至{high}项，内容过多时请拆分管理问题' if high else f'至少需要{low}项')
    return raw


def _text(raw, field, required=False, number=False):
    if number and (type(raw) is int or type(raw) is float and math.isfinite(raw)):
        raw = str(raw)
    _require(isinstance(raw, str), field, '须为字符串')
    _require(not re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]', raw),
             field, '含不可显示的字符')
    # Newlines and tabs are suggestions, never hard-coded text boxes.
    copy = ' '.join(raw.split())
    copy = re.sub(r'(?<=' + _HAN + r') (?=[A-Za-z0-9]|' + _HAN + ')', '', copy)
    copy = re.sub(r'(?<=[A-Za-z0-9%％]) (?=' + _HAN + ')', '', copy)
    copy = re.sub(r' +(?=[，。；、：！？）])|(?<=[（，。；、：！？]) +', '', copy)
    _require(not required or copy, field, '不可为空')
    return copy


def _fields(obj, keys, path, required=()):
    return {k: _text(obj.get(k, ''), path+'.'+k, k in required, k == 'value') for k in keys}


def _literal(s):
    # Narrow equivalence only. Keep signs, qualifiers, entities and units intact.
    s = s.rstrip('。').replace('％', '%')
    normalized = re.sub(r'(?<![一二三四五六七八九十])([一二三四五六七八九])成$',
                        lambda m: str(10*_TENTHS[m[1]])+'%', s)
    return re.sub(r'占(?=[0-9]+(?:\.[0-9]+)?%$)', '', normalized)


def _restatements(title):
    """Conservative Mandarin word-order variants with identical actors and actions."""
    title = _literal(title)
    variants = {title}
    match = re.fullmatch(r'([^。，；、：！？]+?)(负责|承担|审批|复核|执行|验收)([^。，；、：！？]+)', title)
    # Exclude modals and negations. Never turn an option or a ban into a duty.
    if match and not re.search('不|无|未|仍|可|只|须|应|需|由|仅|将|不得|允许|禁止|代为|暂|代替|负责|承担', match[1]):
        actor, verb, task = match.groups()
        if not re.search('若|如有|前提|仅当|除非|则|并|还需|且|仍|之后|之前|而非', task):
            variants.update(('由'+actor+verb+task, task+'由'+actor+verb))
    return variants


def _safe(before, after, keep):
    return all(t not in before or t in after for t in keep)


def _reduce(title, detail, path, keep, edits):
    """Drop an exact repeated heading/whole sentence, never extract a stray percentage."""
    if not detail:
        return detail
    headings = _restatements(title)
    labels = set(headings)
    out = []
    for part in re.findall(r'[^。；]+[。；]?|[。；]', detail):
        # A comma or semicolon can join a restriction, exception or negation.
        # Treat these boundaries conservatively even if the label repeats.
        if not out or out[-1].endswith('。'):
            prefix, sep, rest = part.partition('：')
            if sep and rest and _literal(prefix) in headings:
                part = rest
            # A shared subject remains in the heading when the second
            # clause adds detail. Keep contrast, exception and condition clauses intact.
            match = re.fullmatch(r'([^，,]+)[，,](.+)', part)
            if match and _literal(match[1]) in headings and not re.search(
                    r'^(?:但|而|否则|除|若|只有|仍|仅|需|须|前提|并非|不|待|方|才|还|也|再|可|由|在|则|如)|[；]',match[2]):
                part = match[2]
            if not part.endswith('；'):
                key = _literal(part)
                if key in labels:
                    continue
                labels.add(key)
        out.append(part)
    result = ''.join(out)
    if result != detail and _safe(detail, title + '\n' + result, keep):
        edits.append(path + ' 合并重复标题或整句')
        return result
    return detail


def _metric(value, label, path, keep, edits):
    # These fields share one visual unit. Remove only an exact adjacent
    # numeric caption, never another time base, comparison or denominator.
    if not re.search(r'\d', value) or not value.endswith(('%', '％', '元', '人', '天', '小时', '次', '倍')):
        return label
    alternatives = [value]
    if re.fullmatch(r'[1-9]0%', value):
        alternatives.extend([value[:-1]+'％', '一二三四五六七八九'[int(value[0])-1]+'成'])
    for alt in alternatives:
        short = ''
        if label.endswith(alt):
            first = label[:-len(alt)]
            if not re.search(r'(?:[+\-–—.~%％/÷×\d≈≥≤<>±约近逾超至到]|左右|超过|不足|低于|高于|至少|至多|不到|不及)(?:占比|为|：)?$', first):
                short = re.sub(r'(?:占比为|占比|占|为|：)$', '', first)
        elif label.startswith(alt):
            last = label[len(alt):]
            if last.startswith('的'):
                short = last[1:]
        if (short and not re.search(r'[\d%％]', short) and
                _safe(label, value + '\n' + short, keep)):
            edits.append(path + ' 合并同一指标内的重复数字')
            return short
    return label


def _symbol(row, path, edits):
    art = row.get('art', '')
    icon = row['icon']
    _require(not (art and icon), path, '同一对象只选art或icon')
    if art:
        from role_art import KINDS
        _require(art in KINDS, path+'.art', '可用 '+', '.join(KINDS))
        return
    _require(not icon or icon in ICONS, path+'.icon', '可用 '+', '.join(ICONS))
    suggested = next((name for name, rule in _ICONS if re.search(rule, row['title'])), '')
    if not icon:
        row['icon'] = suggested
    elif {icon, suggested} == {'access', 'collaboration'}:
        row['icon'] = suggested
        edits.append(path + ' 按标题区分权责与协同图标')


def _item(raw, path, keep, edits, mode=None, index=0):
    if isinstance(raw, str):
        title, _, detail = raw.partition('：')
        raw = {'title': title, 'detail': detail}
    obj = _obj(raw, _ITEM if mode else _CAPTION, path)
    row = _fields(obj, _CAPTION, path)
    if mode:
        row.update(_fields(obj, ('art', 'value', 'op'), path))
        if 'subject' in obj or 'action' in obj:
            _require(not row['title'], path, 'title 与对象加职责只能选一种')
            subject = _text(obj.get('subject', ''), path+'.subject', True)
            action = _text(obj.get('action', ''), path+'.action')
            if action.startswith(subject):
                row['title'] = action
            else:
                joiner = ' ' if re.search('[A-Za-z]$', subject) and re.match('[A-Za-z]', action) else ''
                row['title'] = subject + joiner + action
        if mode == 'formula':
            _require(row['value'], path+'.value', '须填入金额、数量或带口径的变量')
            row['op'] = _OPS.get(row['op'], row['op'])
            if index:
                _require(row['op'] in ('+', '−', '×', '÷'), path+'.op', '请明确 +、−、× 或 ÷')
            else:
                _require(not row['op'], path+'.op', '首项不用运算符')
        else:
            _require(not (row['value'] or row['op']), path, 'value和op仅用于formula，其他模式请把数据写入detail')
    _require(row['title'], path+'.title', '须有标题或主体名称')
    row['detail'] = _reduce(row['title'], row['detail'], path+'.detail', keep, edits)
    if mode == 'branch':
        _require(row['detail'], path+'.detail', '请写明满足该条件后的动作或接收方')
    _symbol(row, path, edits)
    return row


def _measurement(raw, path, keep, edits, reverse=False):
    if isinstance(raw, list):
        pair = _array(raw, path, 2, 2)
        value, label = pair[::-1] if reverse else pair
    else:
        d = _obj(raw, dict(value='值 数值', label='口径 标题 名称 title'), path)
        value, label = d.get('value', ''), d.get('label', '')
    value = _text(value, path+'.value', True, True)
    label = _text(label, path+'.label', True)
    _require(_literal(label) != _literal(value), path+'.label', '需说明指标含义或口径')
    return dict(value=value, label=_metric(value, label, path+'.label', keep, edits))


def _case(raw, keep, edits):
    obj = _obj(raw, _CASE, 'case')
    case = _fields(obj, ('title', 'before', 'after', 'note'), 'case', ('title',))
    _require(bool(case['before']) == bool(case['after']), 'case', 'before和after须成对')
    _require(not case['before'] or case['before'] != case['after'], 'case', '相同值没有前后变化，请写清变化内容')
    case['rows'] = []
    for i, row in enumerate(_array(obj.get('rows', []), 'case.rows')):
        path = f'case.rows[{i}]'
        if isinstance(row, dict):
            d = _obj(row, dict(role='角色 对象', task='动作 任务 职责'), path)
            row = [d.get('role', ''), d.get('task', '')]
        pair = [_text(x, path, True) for x in _array(row, path, 2, 2)]
        _require(pair[0] != pair[1], path, '须分别填写角色与任务')
        case['rows'].append(pair)
    case['metric'] = []
    if 'metric' in obj and obj['metric'] != []:
        metric = _measurement(obj['metric'], 'case.metric', keep, edits, True)
        case['metric'] = [metric['label'], metric['value']]
    _require(case['before'] or case['metric'] or case['rows'], 'case', '须有变化、分工或实测数据')
    return case


def _pages(val, path):
    # Verify page-number syntax only. File/record existence is sources.freeze's job.
    parts = []
    values = _array(val, path, 1) if isinstance(val, list) else [val]
    for value in values:
        text = _text(value, path, True, True)
        for item in re.split('[,，、]', text):
            m = re.fullmatch(r'\s*(?:第|[pP][pP]?\.?)?\s*([1-9][0-9]*)\s*'
                             r'(?:[-—–至~]\s*([1-9][0-9]*)\s*)?页?\s*', item)
            _require(m and (not m[2] or int(m[2]) >= int(m[1])), path, '需正页码或升序范围，如3、11–12、17')
            parts.append(m[1] + ('–'+m[2] if m[2] else ''))
    return '、'.join(parts)


def _foot(p):
    foot = _text(p.get('foot', ''), 'foot')
    _require(not re.search(r'(?:页码|出处|来源|引用).{0,5}见.{0,3}(?:正文|旁注|旁标|上文|下方|图中|图旁)', foot),
             'foot', '请直接提供可定位的来源，如sources中的用途、编号和页码')
    by_use = {}
    for i, source in enumerate(_array(p.get('sources', []), 'sources')):
        path = f'sources[{i}]'
        if isinstance(source, list):
            source = dict(zip(('use', 'id', 'pages'), _array(source, path, 3, 3)))
        obj = _obj(source, dict(use='用途 作用', id='编号 文件', pages='页码'), path)
        names = _fields(obj, ('use', 'id'), path, ('use', 'id'))
        _require(not any(re.fullmatch(r'(?i:待补|待查|未知|TBD|N/A|\?+|-+)', n) for n in names.values()),
                 path, '缺少来源编号或用途')
        ref = names['id'] + '(' + _pages(obj.get('pages', ''), path+'.pages') + ')'
        refs = by_use.setdefault(names['use'], [])
        _require(ref not in refs, path, '相同用途的来源重复')
        refs.append(ref)
    sources = [use+' '+'、'.join(refs) for use, refs in by_use.items()]
    return '　'.join(sources + ([foot] if foot else []))


def normalize(raw):
    """Resolve one brief. Return independent, fully typed rendering data and an edit log."""
    p = _obj(raw, _PAGE, 'brief')
    _require(p.get('kind', 'brief') in ('auto', 'brief'), 'kind', '请使用brief或auto')
    mode = _MODE.get(_text(p.get('mode', 'hub'), 'mode', True))
    _require(mode, 'mode', '可用 '+', '.join(_MODES))
    out = _fields(p, ('title', 'lead', 'heading', 'center', 'centerDetail'), 'brief', ('title','center'))
    edits = []
    keep = [_text(k, 'keep', True) for k in _array(p.get('keep', []), 'keep')]
    out.update(kind='brief', mode=mode, edits=edits, keep=keep, foot=_foot(p))
    if 'refs' in p:
        keys = _array(p['refs'], 'refs', 1)
        _require(all(isinstance(k, str) and k and k == k.strip() for k in keys) and len(set(keys)) == len(keys),
                 'refs', '须为原件中唯一、非空的原文键列表')
        out['refs'] = list(keys)
    for title, field in [('title', 'lead'), ('center', 'centerDetail')]:
        out[field] = _reduce(out[title], out[field], field, keep, edits)
    lo, hi = (1 if mode == 'hub' else 2), (2 if mode == 'change' else 6)
    raw_items = _array(p.get('items', []), 'items', lo, hi)
    out['items'] = [_item(it, f'items[{i}]', keep, edits, mode, i) for i, it in enumerate(raw_items)]
    out['stats'] = [_measurement(it, f'stats[{i}]', keep, edits)
                    for i, it in enumerate(_array(p.get('stats', []), 'stats', 0, 5))]
    out['foundation'] = [_item(it, f'foundation[{i}]', keep, edits)
                         for i, it in enumerate(_array(p.get('foundation', []), 'foundation', 0, 6))]
    out['case'] = None if p.get('case') is None else _case(p['case'], keep, edits)
    out['constraint'] = None if p.get('constraint') is None else _item(p['constraint'], 'constraint', keep, edits)
    for name in _array(p.get('secondary', []), 'secondary'):
        key = _text(name, 'secondary', True)
        if key in ('案例', '旁证'):
            match = out['case']
        elif key.endswith('前后对照'):
            match = out['case'] and out['case']['before']
        elif key in ('底座', '共同支撑', '共同实施条件', '共同条件', '落地条件'):
            match = out['foundation']
        elif key in ('数据', '调研数字'):
            match = out['stats']
        elif key in ('共同约束', '权责边界'):
            match = out['constraint']
        else:
            raise ValueError('secondary 不支持附属关系 '+key+'，请在对应结构中填写实际证据')
        _require(match, 'secondary', key+'缺少对应证据，请填写case、foundation、stats或constraint')
    return out
