"""Read-only, offline design guidance. Business facts come exclusively from the job."""
from functools import lru_cache
import re
from catalog import base, search_arrows
from frame import load, require, guard

# Primary relationship -> default layout family, public construction and boundary notes.
ROUTES = {
    '对照': ('compare','PG-03','H01'),
    '并列': ('compare','PG-09','HX02A'),
    '情景': ('compare','CT-21','H01'),
    '矩阵': ('matrix','HX04B','HX04B'),
    '权责': ('compare','CT-18','HX03B'),
    '状态': ('compare','HX08A','HX08A'),
    '诊断': ('compare','HX08B','HX08B'),
    '阶段': ('sequence','AR-03','H02'),
    '共享': ('diagram','CT-11','H09'),
    '分层': ('diagram','PG-07','HX01A'),
    '分流': ('diagram','AR-04','H02'),
    '汇合': ('diagram','AR-06','H08'),
    '交接': ('diagram','AR-01','H02'),
    '闭环': ('diagram','CT-13','H07'),
    '场景': ('diagram','PG-10','H05'),
    '架构': ('diagram','PG-07','H04'),
    '主图与佐证': ('diagram','PG-01','HX01B'),
    '中心构成': ('framework','HX12A','HX12A'),
    '共同支撑': ('framework','CT-11','HX13A'),
    '范围展开': ('framework','HX11A','HX11A'),
    '双向交换': ('framework','AR-13','HX07A'),
    '跨层分路': ('diagram','AR-14','HX07B'),
    '同位对照': ('diagram','HX08A','HX08A'),
    '多因一果': ('diagram','HX05A','HX05A'),
    '整体价值': ('diagram','HX01B','HX01B'),
    '机构标识': ('diagram','HX06A','HX06A'),
    '现场证据': ('diagram','HX09A','HX09A'),
    '跨页展开': ('diagram','HX13B','HX13B'),
}
FRAMEWORKS={key for key,(kind,*_) in ROUTES.items() if kind=='framework'}
SURFACES={'plinth':'场景','terrace':'共同支撑','spread':'范围展开','hub':'中心构成',
          'wings':'中心构成','exchange':'双向交换'}
CHECKS={
    '中心构成':['共同判断','同级要素','逐项证据','无先后或占比含义'],
    '共同支撑':['共享条件','受益对象','覆盖边界'],
    '范围展开':['同一来源','覆盖范围','不表示数量或因果'],
    '双向交换':['传递双方','两向载荷相同','真实双向传递','各自权限'],
    '跨层分路':['起点','各路径的终点','未参与层'],
    '状态':['同一对象','可比口径','无数据与未开展分开'],
    '诊断':['失效位置','具体影响','补足机制','假设与实绩分开'],
    '矩阵':['大量必查明细或用户明确指定','行列含义','单位和例外'],
    '同位对照':['同一对象','口径与顺序','变化点'],
    '多因一果':['贡献项','总结果','口径','能否相加'],
    '整体价值':['共同受益对象','适用范围'],
    '机构标识':['正式来源','识别对象','共用对齐轴','视觉大小'],
    '现场证据':['对象与情境','可核实图源','对应页备注'],
    '跨页展开':['原有术语','展开顺序','新增证据或条件'],
}
DIRECTIONS={
    '中心构成':'同级依据围绕中心判断，数量和证据决定位置。无共同比较中心时改用并列。',
    '范围展开':'源头贴扩散面的窄端，受益对象放宽端。覆盖范围不表示办理顺序、流量或因果。',
    '共同支撑':'共用条件在实际受益项下方写一次，局部约束留在所属对象旁。',
    '权责':'按角色就近放允许的动作、决定权与触发条件。按条件分路，不把权限默认排成表格。',
    '矩阵':'仅在用户要求或大量必要信息须逐项查找且图示会丢失事实时使用。常规选项先试同位对照。',
    '状态':'同一对象的前后状态同位对照，明确区分无数据和未开展。',
}
DEFAULT = dict(matrix='矩阵', compare='对照', sequence='阶段')
OPS = dict(split='分流',merge='汇合',cycle='闭环',send='交接',layer='共享',equipment='场景')


@lru_cache(maxsize=1)
def library():
    records = {}
    for name in ('design_patterns','huawei','huawei_relations'):
        for row in load(base/(name+'.json'))['records']:
            records[row['id']] = row
    records.update({r["id"]:r for r in search_arrows("*",1000)})
    return records


def guidance(relation):
    require(relation in ROUTES, '未知主关系，可用 '+ '、'.join(ROUTES))
    kind, rule, ref = ROUTES[relation]
    r, h = library()[rule], library()[ref]
    return dict(relation=relation, kind=kind, pattern=rule,
                layout=DIRECTIONS.get(relation) or r.get('layout_rules') or r['use'],
                verify=CHECKS.get(relation) or r.get('required_facts') or ['起点','接收动作','方向依据'],
                boundary=r.get('invariant') or r['boundary'],
                reference=ref, reference_limit=h['boundary'])


def plan(page):
    require(isinstance(page,dict),'每页必须是包含业务字段的对象')
    from model_input import route,normalize as model_page
    if route(page):
        data=model_page(page)
        from model_rules import check
        results=[]
        siblings=len(data['models'])>1
        for j,m in enumerate(data['models']):
            # In split pages a neighbour's words are not evidence for a local feedback loop.
            scope=data['title']+' '+data['lead'] if not siblings else m.get('heading','')
            try:
                legacy=data.get('legacy_mechanism') or (m['type']=='dual_flywheel' and not m.get('intent') and not m.get('evidence'))
                results.append(check(m,scope,strict=not legacy))
            except ValueError as exc:
                raise ValueError(f"主图{j+1} {m['type']} {exc}") from exc
        return data,dict(kind='model',relations=[m['type'] for m in data['models']],join=data['join'],
                         rationale=results,intents=[m.get('intent',m['type']) for m in data['models']])
    kind=page.get('kind')
    brief_fields={'mode','主关系','中心对象','参与主体','约束','数据','底座','标题','类型',
                  'stats','case','example','foundation','constraint','sources','secondary',
                  'heading','案例','来源','主图标题','共同约束','落地条件','指标','附属关系'}
    if (kind=='brief' or (kind in (None,'auto') and
                         (brief_fields.intersection(page) or
                          ('center' in page and 'items' in page and page.get('relation') not in FRAMEWORKS and
                           (page.get('relation') or not {'note','topic'}.intersection(page)))))):
        from brief_input import normalize
        data=normalize(page)
        relation=dict(hub='中心构成',converge='多因一果',spread='范围展开',branch='分流',
                      compare='同位对照',layers='分层',support='共同支撑',formula='整体价值',change='对照')
        guide=guidance(relation[data['mode']])
        guide.update(kind='brief',mode=data['mode'],edits=data['edits'])
        return data,guide
    rows=[row for key in ('draw','other') for row in page.get(key,[]) if isinstance(row,list) and row]
    ops=[row[0] for row in rows if isinstance(row[0],str)]
    inferred=[]
    for row in rows:
        key=row[0]
        item=SURFACES.get(row[1]) if key=='surface' and len(row)>1 and isinstance(row[1],str) else OPS.get(key) if isinstance(key,str) else None
        if item and item not in inferred:inferred.append(item)
    rel=page.get('relation')
    has_items='items' in page
    if not rel:
        if kind=='diagram' or ops:
            rel=(inferred or ['主图与佐证'])[0]
        elif has_items or kind=='framework':
            rel='中心构成'
        else:
            rel=DEFAULT.get(kind or 'compare')
    require(isinstance(rel,str),'请给出主关系 relation 或明确 kind')
    guide=guidance(rel)
    if kind in (None,'auto'):
        kind='diagram' if ops else guide['kind']
    require(kind in ('diagram','matrix','sequence','compare','framework'),'不支持的 kind')
    if kind!='framework' and brief_fields.intersection(page):
        raise ValueError(kind+'不能忽略组合字段 '+','.join(sorted(brief_fields.intersection(page)))+'，请改用brief或核对数据')
    if kind=='framework':
        extra=set(page)-{'kind','relation','title','topic','lead','center','centerDetail','items','note','foot','keep','refs'}
        require(not extra,'framework不支持 '+','.join(sorted(extra))+'，如需多个区域请改用kind=brief')
    require(not has_items or kind=='framework','items 仅用于 framework，不可忽略要素及证据')
    require(kind=='diagram' or not any(k in page for k in ('draw','other')),'draw 和 other 只能用于 diagram')
    require(kind!='sequence' or rel=='阶段','只有实际先后阶段可用 sequence，其他关系请使用对照或自定义框图')
    require(kind=='diagram' or guide['kind']!='diagram','复合关系请用 diagram 并明确对象与条件')
    if kind!='diagram':
        require((rel in FRAMEWORKS)==(kind=='framework'),'主关系和图式不匹配，请核对中心、覆盖范围或传递对象')
        if kind=='framework':
            require(not any(k in page for k in ('columns','rows','focus','icons')),'请按要素就近写证据，不要混入表格字段')
    if kind=='matrix':
        guide['check']='明细是否均需逐项查阅？可用图保真时改用 compare 或自定义构图。'
    if kind=='diagram' and rel in ('并列','共享','分层','权责','对照','中心构成','范围展开','共同支撑'):
        guide['check']='主关系无先后方向。局部交接单独查证，勿将并列对象画成串行。'
    if 'back' in ops:
        guide['return_check']='核对退回条件和重做对象，单次返工并不等于周期。'
    guide['additional']=[guidance(r) for r in inferred if r!=rel]
    guide['kind']=kind
    return dict(page,kind=kind,relation=rel),guide


def confirm_body(svg,terms):
    """Check verbatim anchors within one body object or a wrapped table cell, never the title."""
    if terms is None:
        return
    require(isinstance(terms,list) and all(isinstance(t,str) and t.strip() for t in terms),
            'keep 应为关键原词数组')
    chunks={}
    root_is_brief=b'data-brief' in svg
    for g in guard(svg).findall('{*}g'):
        group=g.get('id','')
        if group.startswith('_'):
            continue
        for i,t in enumerate(g.findall('{*}text')):
            label=t.get('id','')
            m=re.fullmatch(r'(r\d+c\d+l|note)\d+',label)
            cell=m[1] if m and (group.startswith('strip') or group in ('axis','boundary')) else i
            fw=re.fullmatch(r'((?:item[0-9]+|core)(?:Title|Detail))Line[0-9]+',label)
            if fw and (group=='focusArea' or re.fullmatch('element[0-9]+',group)):
                cell=fw[1]
            if root_is_brief:
                prefix=re.fullmatch('(.+)Line[0-9]+',label)
                if prefix:cell=prefix[1]
            chunks.setdefault((group,cell),[]).append(t.text or '')
    text=[''.join(''.join(v).split()) for v in chunks.values()]
    if root_is_brief:
        for g in guard(svg).findall('{*}g'):
            if not g.get('id','').startswith('_'):
                text.append(''.join(''.join(e.text or '' for e in g.findall('{*}text')).split()))
    for term in terms:
        key=''.join(term.split())
        expr=(r'(?<![\d.])' if key[0].isdigit() else '')+re.escape(key)+(r'(?![\d.])' if key[-1].isdigit() else '')
        require(any(re.search(expr,s) for s in text),'正文缺少关键原词或数字口径：'+term)
