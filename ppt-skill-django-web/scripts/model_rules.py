"""Offline checks for a proposed relationship, before any geometry is chosen.

A model can supply semantic evidence that is not part of the visible page. Check
that it actually names the selection or return action. This is a consistency
check on the supplied evidence, not independent verification of the source.
"""
import re
from decimal import Decimal
from unicodedata import normalize

_CYCLES = {'cycle', 'feedback', 'dual_flywheel', 'flywheels'}
_PARALLEL = re.compile(
    r'(?<!非)(?<!不是)(?:并列|平级|并行推进|横向对比|可(?:以)?同时(?:开展|推进)|'
    r'无先后(?:关系|顺序)|不分先后|彼此独立|互不包含|不构成递进|非递进|'
    r'可(?:自由|灵活|任意)组合|平行推进|independent dimensions|parallel initiatives)')
_DENOM_CONFLICT = re.compile(
    r'不同(?:的)?(?:分母|母体|样本|批次|群体|人群|口径)|(?:分母|母体|样本|批次|口径)(?:各不相同|不同|不一[致样]?|变化)|'
    r'各自(?:的)?(?:分母|样本)|人次与人数|不可(?:直接)?比较|非(?:同批|同一批|同一口径)|different (?:cohorts|bases|denominators)')
_SAME = re.compile(r'同一?(?:批|组)|逐级子集|同一(?:群体|队列|样本|人群|客群|母体|集合)|same cohort')
_STAGE = re.compile(
    r'通过|满足|符合|达标|成功|达到|完成|达成|入围|选中|筛出|筛选|筛后|保留|留下|有效|获批|核准|'
    r'入选|合格|过审|转化|留存|激活|活跃|使用|续约|续费|签约|入职|成交|支付|付费|结算|交付|'
    r'超过|低于|少于|至少|门槛|及以上|以内|以外|取得|已.{1,15}|[≥≤<>=]|'
    r'pass(?:ed)?|approved|qualified|eligible|selected|paid|retained')
_RETURN = re.compile(
    r'回传|回填|回流|返回|回到|回写|回送|回报给|回馈|回执|反馈给|反馈至|回收后|'
    r'据此(?:调整|修改|更新|修订)|再(?:次)?(?:投入|训练|分配|预测|修订|更新|规划|校准)|'
    r'反向修订|反向调整|退回|写回|反馈后|反馈促使|反馈驱动|'
    r'反哺|反过来|回补|复投|feed(?:s)? back|reinvest')
_REPLY = re.compile(r'回传|回流|回写|回填|回送|回执|反馈给|反馈至|回复|答复|退回|返还|返回|写回|reply|return|feedback to|send back')
_ROUND = re.compile(r'下一(?:次|期|轮|周期|年|季度|月|日)|下(?:次|轮|期|月|周)|次(?:日|月|年)|新一轮|next (?:cycle|iteration|round)')
_DRIVER = re.compile(r'根据|依据|基于|因而|据此|记录|实际|复盘|结果|复核|差异|数据|反馈|触发|用于|驱动|影响|回顾|based on')
_ACTION = re.compile(
    r'调整|修正|修订|优化|更新|校正|校准|排序|预测|决策|改进|安排|改变|驱动|带动|促进|增加|提高|'
    r'投入|分配|修复|降低|生成|回流|写回|导入|复核|触发|影响|纳入|作为|用于|决定|形成|'
    r'训练|重新|回到|反哺|再投|迭代|制定|重估|重启|校验|约束|补充|纠正|'
    r'扩大|收紧|分派|排班|调度|采购|开发|调优|复用|改写|feeds? back|reinvest|adjust|update')
_GENERIC = re.compile(r'^(?:示例|待填(?:写)?|待补(?:充)?|未知|无|n/?a|tbd|true|false|\.+|x+|'
                      r'条件|筛选条件|筛选|阶段|步骤|环节|通过|达标|完成|反馈|回流|循环|闭环|'
                      r'下一轮|持续(?:优化|改进|循环|反馈)|反馈闭环|形成闭环|业务条件|'
                      r'(?:同一?|该|本)?(?:批次?)?(?:对象|群体|样本|母体|集合|范围|数据|口径)?)[0-9一二三四五六]*$')
_NUMBER = re.compile(r'^(?:共|约|剩余|保留|留存)?\s*([+\-−]?\d+(?:,\d{3})*(?:\.\d+)?)\s*'
                     r'(亿|万|千)?\s*(%|[a-z\u4e00-\u9fff]{0,6})(?=$|[\s,。(、])')
_SCALE = {'亿': 100000000, '万': 10000, '千': 1000, None: 1}


def _text(v):
    if isinstance(v, dict):
        return ' '.join(_text(v.get(k)) for k in ('title', 'subtitle', 'detail', 'outcome')).strip()
    if isinstance(v, (list, tuple)):
        return ' '.join(_text(t) for t in v).strip()
    return normalize('NFKC', v).strip().lower() if isinstance(v, str) else ''


def _explicit(v):
    if not isinstance(v, str):
        return False
    compact = re.sub(r'[\W_]+', '', _text(v))
    return len(compact) >= 2 and not _GENERIC.fullmatch(compact) and not compact.isdigit()


def _terms(text):
    # A matching stage name, a shared compound, or a shared word can bind a
    # rule to its destination. Numbers alone cannot justify a relationship.
    chars = re.findall(r'[\u4e00-\u9fff]+', text)
    tokens = set(re.findall(r'[a-z]{2,}', text)) | {s[i:i+2] for s in chars for i in range(len(s)-1)}
    return tokens - {'通过', '符合', '入选', '完成', '达到', '阈值', '筛选', '达标', '合格', '结果', '门槛', '满足'}


def _number(row):
    for line in [_text(row.get('detail')), _text(row.get('title'))]:
        m = _NUMBER.match(line)
        if not m:
            # “报名100人” is as much a count as “100人”. Skip ambiguous
            # strings such as "第3轮" and mixed dates/thresholds.
            hits = re.findall(r'[+\-−]?\d+(?:,\d{3})*(?:\.\d+)?', line)
            if len(hits) == 1:
                tail = line[line.index(hits[0]):]
                if re.fullmatch(r'[+\-−]?[\d,.]+\s*[亿万千]?\s*(?:人|户|项|名|家|件|个|条|台|套|次|笔|份|单|家企业|人次|%)',tail):
                    m = _NUMBER.match(tail)
        if m:
            raw, scale, unit = m.groups()
            value = Decimal(raw.replace(',', '').replace('−', '-')) * _SCALE[scale]
            if value < 0 or (unit == '%' and value > 100):
                raise ValueError('漏斗阶段数量须为非负值，同一总体的百分比须在0%到100%之间')
            return value, unit
    return None


def _quantities(rows, evidence):
    measures = [_number(row) for row in rows]
    visible = [pair for pair in measures if pair]
    units = {u for _, u in visible}
    if len(units) > 1:
        raise ValueError('漏斗各阶段的计数单位或分母不一致，请统一计量口径或改为并列对照')
    if any(a[0] < b[0] for a, b in zip(visible, visible[1:])):
        raise ValueError('漏斗后续阶段数量超过前序阶段，请核实是否为同批对象的逐级子集')
    if 'denominators' in evidence:
        den = evidence['denominators']
        if (not isinstance(den, list) or len(den) != len(rows)
                or not all(isinstance(v, (str, int, float)) and not isinstance(v, bool)
                           and str(v).strip() for v in den)
                or len({_text(str(v)) for v in den}) != 1):
            raise ValueError('漏斗的 evidence.denominators 须按阶段列出同一基准，不能混用不同分母')
    bases = set()
    for r in rows:
        text = _text(r)
        for base in re.findall(r'占([^，。%、\s\d]{1,16}?)(?:的)?\s*\d+(?:\.\d+)?%', text):
            bases.add(base)
    if len(bases) > 1 or any(re.search('上(?:一步|阶段|一级|一阶段|一环节)|前一阶段', b) for b in bases):
        raise ValueError('漏斗中百分比的分母随阶段改变，请统一为对初始批次的占比或披露同口径数量')
    return len(visible) == len(rows) and bool(units - {'', '%'})


def _funnel(model, local, context, raw, strict):
    rows = model['items']
    titles = [_text(r['title']) for r in rows]
    if (model.get('intent') in ('parallel', 'peers', '平级', '并列')
            or _PARALLEL.search(local) or _PARALLEL.search(context)):
        raise ValueError('平级或可并行推进的内容不能画漏斗，请改用 peers 或 compare')
    if len(set(titles)) != len(rows):
        raise ValueError('漏斗各级须标明不同的保留条件，请区分重复的阶段名称')
    if raw is None or raw == '':
        raw = {}
    if not isinstance(raw, dict) or set(raw)-{'filters','cohort','denominators'}:
        raise ValueError('漏斗请用 evidence.cohort 写出同批对象，并用 evidence.filters 逐项说明筛选条件')
    if _DENOM_CONFLICT.search(' '.join((local, context, _text(raw.get('cohort')), _text(raw.get('filters'))))):
        raise ValueError('不同分母、不同样本不能合成漏斗，请统一对象和口径或改用 compare')
    counted = _quantities(rows, raw)
    if 'cohort' in raw or 'filters' in raw:
        if not _explicit(raw.get('cohort')):
            raise ValueError('漏斗缺少可识别的共同对象，请在 evidence.cohort 写明哪一批对象')
        rules = raw.get('filters')
        if (not isinstance(rules, list) or len(rules) != len(rows)-1
                or not all(_explicit(r) for r in rules)
                or len(set(_text(r) for r in rules)) != len(rules)):
            raise ValueError(f'漏斗 evidence.filters 需要 {len(rows)-1} 个具体且不同的筛选条件，每次保留哪些对象须可核对')
        for i, rule in enumerate(rules, 1):
            rule = _text(rule)
            if not (_STAGE.search(rule) or _STAGE.search(titles[i])):
                raise ValueError(f'漏斗第{i+1}级缺少可核验的门槛或保留动作，若是平行任务请用 peers')
            if not _terms(rule).intersection(_terms(_text(rows[i]))) and titles[i] not in rule:
                raise ValueError(f'evidence.filters[{i-1}] 未对应第{i+1}级“{titles[i]}”，请把阶段名或关键条件写入该项')
        return '已核对同批对象、逐级筛选条件与可识别的阶段数值'
    # Never infer a filter from descending values or the word "funnel".
    if ((_SAME.search(local+' '+context) or (not strict and counted))
            and all(re.search(r'通过|达标|达到|入围|筛选|留存|获批|入选|保留|合格|过审|成交|签约|投产|approved|retained|qualified|passed',t) for t in titles[1:])):
        return '材料已标明共同批次和各级入选动作，仍需确认后级均为前级子集'
    raise ValueError('漏斗需要同批对象及每步保留条件，数量递减不能证明逐级筛选。请补 evidence.cohort、evidence.filters，或改用 peers、timeline')


def _returns(text, kind):
    if not _explicit(text):
        return False
    # A schedule (e.g. next month) alone does not close a loop. A feedback
    # exchange needs a return message, other cycles can reuse a prior result.
    if kind == 'feedback':
        if not _REPLY.search(text):
            return False
    elif not (_RETURN.search(text) or (_ROUND.search(text) and _DRIVER.search(text))):
        return False
    if re.search(r'无(?:需)?(?:任何)?(?:回传|反馈|回流|下一轮)|不(?:再|会|用于|作|影响)?(?:回传|反馈|回流|进入下一轮|下轮|下一轮|回写|回到|再投入)|仅一次|一次性结束', text):
        return False
    # Remove stock language before checking for a concrete object or action.
    rest = re.sub(r'本轮|下一轮|下一次|下一周期|新一轮|本次|持续|形成|循环|反馈|闭环|触发|过程|结果|回路|开始|结束', '', text)
    rest = re.sub(r'[\W_]', '', _ACTION.sub('', _REPLY.sub('', _RETURN.sub('', _ROUND.sub('', rest)))))
    return len(rest) >= 2 and (kind == 'feedback' or bool(_ACTION.search(text)))


def _cycle(model, local, context, raw, strict):
    kind, rows = model['type'], model['items']
    multi = kind in ('dual_flywheel', 'flywheels')
    if re.search(r'没有(?:任何)?(?:回流|反馈|下一轮)|无回流|无反馈|不再(?:回传|进入下一轮)|一次性结束',local+' '+context):
        raise ValueError('材料明确无回流，不能使用闭环或飞轮，请核实是否为一次性流程')
    if len({_text(r['title']) for r in rows}) < 2:
        raise ValueError('循环或往返需有不同的动作或对象，请核对重复名称')
    if isinstance(raw, dict) and set(raw)-{'feedback'}:
        raise ValueError('循环关系的依据请填入 evidence.feedback')
    if raw:
        value = raw.get('feedback') if isinstance(raw, dict) else raw
        statements = value if isinstance(value, list) else [value]
        count = len(rows) if multi else 1
        if len(statements) != count or not all(isinstance(v, str) for v in statements):
            raise ValueError(f'请在 evidence.feedback 提供{count}项回流依据，说明什么结果会改变下一轮动作')
        normalized = [_text(v) for v in statements]
        if len(set(normalized)) != count or not all(_returns(t, kind) for t in normalized):
            raise ValueError('回流依据须写清反馈内容及其作用，多飞轮各环须独立说明。一次性步骤请改用 timeline，平级内容用 peers')
        return '已核对各环的回流依据' if multi else '已核对返回动作或下轮调整依据'
    if multi:
        if all(_returns(_text(r), kind) for r in rows):
            return '各环内容都含可识别的回流机制'
        if not strict:
            center = _text(model.get('center'))
            if (all(_text(r.get('detail')) for r in rows) and re.search(r'持续|反复|累积|循环|滚动', context+' '+local)
                    and re.search(r'权衡|取舍|依据|根据|按月|复核|调节', center)
                    and re.search(r'调整|扩大|收紧|修订|更新|重新|决定', center)):
                return '原有双环数据含持续机制及共同调节动作，须复核各环依据'
    elif any(_returns(_text(t),kind) for t in [model.get('heading'),model.get('center'),*rows]) or _returns(context, kind):
        return '材料中含可识别的返回动作或下轮调整依据'
    raise ValueError('未找到真实回流。请在 evidence.feedback 写明返回内容和下一轮调整动作，多个飞轮逐环提供。一次性过程改用 timeline')


def check(model, context='', *, strict=True):
    """Return the reason for accepting the normalized model, or raise ValueError."""
    kind = model['type']
    local = _text([model.get('heading'), model.get('center'), model.get('items')])
    context = _text(context)
    raw = model.get('evidence')
    if raw is not None and not isinstance(raw, (str, dict)):
        raise ValueError('evidence 应为依据说明或结构化对象')
    if isinstance(raw, dict) and kind in _CYCLES | {'funnel'}:
        names = {'同批对象':'cohort', '群体':'cohort', '筛选条件':'filters', '分母':'denominators',
                 '反馈':'feedback', '回流':'feedback', '回流依据':'feedback'}
        mapped = {names.get(k,k): v for k,v in raw.items()}
        if len(mapped) != len(raw):
            raise ValueError('关系依据存在重复字段，每项请只用一种写法')
        raw = mapped
    if kind == 'funnel':
        return _funnel(model, local, context, raw, strict)
    if kind in _CYCLES:
        return _cycle(model, local, context, raw, strict)
    if kind == 'matrix':
        axes = model.get('axes')
        if not isinstance(axes, (list, tuple)) or len(axes) != 2:
            raise ValueError('四象限需要两个明确的业务维度，请提供 axes')
        dims = [re.sub(r'^(?:低|高)|(?:高低|高|低|强弱|大小|多少)$|[\W_]', '', _text(k)) for k in axes]
        if len(set(dims)) < 2 or any(not d or d in ('x', 'y', '横轴', '纵轴', '维度', '指标') for d in dims):
            raise ValueError('四象限需要两个不同的业务维度，同一指标的高低不能拆成两根轴')
        return '四象限两条业务轴名称已区分'
    return '按声明的关系核对节点与版面'
