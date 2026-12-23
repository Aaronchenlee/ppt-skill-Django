"""V4: business vocabulary only. No file names, drawing operations or coordinates."""
import re
from brief_input import _obj, _array, _text, _foot, _MODES, _symbol, ICONS
from frame import require

# Stable keys are also the CLI discovery contract. The first alias is the display name.
CATALOG = {
 'peers':('peers',2,5,'平级表达 并列举措 平级 并列维度 parallel','同级要素，程序按主题、目标、支撑、字量及相邻页选择同位、环绕、扩散、底座、支柱或成效配对'),
 'dual_flywheel':('cycles',2,2,'双飞轮 双环联动 双循环 双环 dual_loop double_flywheel','两项持续机制由同一规则调节，中心写清调整对象'),
 'flywheels':('cycles',2,4,'多飞轮 联动飞轮 multi_flywheel','多个可独立运作的循环，共同条件放在环外'),
 'cycle':('cycles',3,6,'循环 闭环 循环图 loop','顺序回到起点，最后一步确有下一轮'),
 'feedback':('cycles',2,2,'反馈 反馈回路 feedback_loop','发出和反馈两个不同动作，保留触发条件'),
 'gears':('cycles',2,4,'齿轮 齿轮联动 联动 gear','相互带动的能力，齿轮大小不代表数值'),
 'venn':('spatial',2,3,'交集 韦恩图 文氏图 交叠环 venn_diagram','中心只放全部集合的共同部分'),
 'rings':('spatial',2,4,'同心圆 嵌套 分层覆盖 concentric','从内到外逐层包含，不表达比例'),
 'matrix':('spatial',4,4,'四象限 战略矩阵 象限 二维矩阵 quadrant','两根轴向右、向上递增，依次左上、右上、左下、右下'),
 'pyramid':('spatial',3,5,'金字塔 层级金字塔','从顶层到底层，宽度不表示数量'),
 'house':('spatial',2,5,'战略屋 能力屋 房屋图 strategy_house','共同目标作屋顶，支柱同级，底部为共同条件'),
 'radial':('spatial',3,6,'辐射 中心辐射 环绕 放射','同一主题的多个方面，无先后关系'),
 'tree':('paths',2,5,'逻辑树 决策树 问题树 指标树 拆解树 议题树 驱动树 logic_tree','由根问题展开，可给每个分支提供下一级children'),
 'fishbone':('paths',3,6,'鱼骨 鱼骨图 因果分析','多个原因指向同一个结果，假设需明确标注'),
 'funnel':('paths',3,5,'漏斗 筛选 逐级筛选','按筛选顺序收敛，宽度不编码数量'),
 'timeline':('paths',3,5,'路线图 里程碑 时间线 roadmap','依次发生的节点，间距不代表实际时长'),
 'bridge':('paths',2,4,'桥梁 过渡桥 跨越','跨越差距所需的共同条件，起点与终点用center和end'),
 'split_merge':('paths',2,4,'分汇 分流汇合 并行汇合 fork_join','同一来源拆成并行路径后汇合，不能把互斥分支当成并行'),
}
CLASSIC_USAGE=dict(
 hub='多个角色对同一结果负责，分工围绕共同目标。',
 converge='多个原因共同影响一项结果，先核准能否相加。',
 spread='共同能力向多个范围扩散，宽度不表示覆盖量。',
 branch='按互斥条件分流，detail填满足条件后的动作。',
 compare='同对象同口径比较，无先后关系。',
 layers='由上到下分层，区分上层使用与下层支撑。',
 support='并列业务共用下方基础，center为共用条件。',
 formula='同口径核算，每项附value，第二项起加op。',
 change='同一对象变化前后，顺序固定，保留可比口径。')
for key,aliases in _MODES.items():
    CATALOG[key]=('classic',1 if key=='hub' else 2,2 if key=='change' else 6,aliases,CLASSIC_USAGE[key])
NAMES={a:t for t,row in CATALOG.items() for a in [t,*row[3].split()]}
JOINS={'parallel':'并列 对照 compare','transition':'推导 推进 递进 leads_to then','support':'支撑 supports','stack':'上下 上下对照','exchange':'双向交换','focus':'主次','overview':'总分'}
def name(k):
    return NAMES.get(k.strip().replace('-','_').lower()) if isinstance(k,str) else None
def route(p):
    if p.get('kind')=='model' or set(p)&{'intent','业务关系'}:return True
    if ('draw' in p or 'other' in p) and not set(p)&{'model','models','mechanism','主图','框图','图组'}:return False
    mode=p.get('mode',p.get('主关系',p.get('type',p.get('relation',''))))
    return bool(set(p)&{'models','model','主图','框图','图组','mechanism'}
                or name(mode) in CATALOG and name(mode) not in _MODES
                or (name(mode) and ('rail' in p or '侧栏' in p)))
def catalog():
    return {k:dict(label=row[3].split()[0],count=list(row[1:3]),use=row[4]) for k,row in CATALOG.items()}

def text(v,path,need=True):
    if isinstance(v,list):v='\n'.join(_text(t,path,True) for t in _array(v,path,1,5))
    if isinstance(v,str) and '\n' in v:
        return '\n'.join(_text(t,path,True) for t in v.splitlines() if t.strip()) or _text('',path,need)
    return _text(v,path,need,True)

def item(raw,path,*,tree=False,center=False,auto=False,peer=False):
    if isinstance(raw,str):raw={'title':raw}
    if isinstance(raw,list):
        a=_array(raw,path,1,6)
        raw={'title':a[0],'detail':a[1:]} if len(a)>1 else {'title':a[0]}
    keys=dict(title='标题 名称',detail='说明 内容 content body',icon='图标')
    if peer:keys['outcome']='结果 成效 impact'
    if center:keys['subtitle']='副标题'
    if tree:keys['children']='子项'
    p=_obj(raw,keys,path)
    out={'title':_text(p.get('title',''),path+'.title',True),
         'detail':text(p.get('detail',''),path+'.detail',False),
         'icon':_text(p.get('icon',''),path+'.icon')}
    require(not out['icon'] or out['icon'] in ICONS,path+' 图标可选 '+', '.join(ICONS))
    if auto and not out['icon']:
        preferred=(('access',r'安全|合规|准入|授权|身份|权限|接管'),
                   ('strategy',r'场景选择|优先|选址|市场|战略|取舍'),
                   ('diagnosis',r'数据|语义|知识|归因|原因|诊断'),
                   ('feedback',r'流程|告知|协商|争议|客诉|反馈'),
                   ('tradeoff',r'测算|核算|预算|成本|分配|分摊|归属|贡献'),
                   ('collaboration',r'协同|团队|组织|共建|分工'))
        out['icon']=next((k for k,pat in preferred if re.search(pat,out['title'])),'')
        if not out['icon']:_symbol(out,path,[])
    if peer and 'outcome' in p:out['outcome']=_text(p['outcome'],path+'.outcome',True)
    if center:out['subtitle']=_text(p.get('subtitle',''),path+'.subtitle')
    if 'children' in p:out['children']=[_text(t,path+'.children',True) for t in _array(p['children'],path+'.children',1,3)]
    return out

def section(x,where,n=6):
    vals=_array(x,where,0,n)
    rows=[item(i,where+f'[{j}]',auto=True) for j,i in enumerate(vals)]
    if not all(r['icon'] for r in rows) and not any(isinstance(t,dict) and (t.get('icon') or t.get('图标')) for t in vals):
        for row in rows:row['icon']=''
    return rows
def metrics(x,where):
    a=[]
    for i,v in enumerate(_array(x,where,0,5)):
        if isinstance(v,list):
            _array(v,where,2,2)
            v={'value':v[0],'label':v[1]}
        p=_obj(v,dict(value='数值 值',label='口径 标签 说明 detail title'),where)
        a.append([_text(p.get(k,''),where+'.'+k,True,True) for k in ('value','label')])
    return a

def model(raw,path):
    from model_intent import resolve
    p=_obj(raw,dict(type='类型 mode relation 关系 主关系',intent='业务关系 语义',evidence='关系依据',role='中心含义',layout='构图',heading='标题 headingText',center='中心 主题 start',
             items='要素 节点',axes='坐标轴 双轴',end='终点',left='左环',right='右环',governor='调节器'),path)
    k='matrix' if p.get('type')=='矩阵' else name(p.get('type',''))
    k,i,options=resolve(p,k,path)
    if 'left' in p or 'right' in p or 'governor' in p:
        require(k=='dual_flywheel' and 'left' in p and 'right' in p and 'items' not in p,path+' 的left、right只用于双飞轮，勿同时填items')
        p['items']=[p['left'],p['right']]
        if 'governor' in p:
            require('center' not in p,path+' 调节机制请只填一次')
            p['center']=p['governor']
    family,lo,hi,_,_=CATALOG[k]
    rows=_array(p.get('items'),path+'.items',lo,hi)
    res={'type':k,'heading':_text(p.get('heading',''),path+'.heading')}
    res.update(options)
    if i:res['intent']=i
    if 'evidence' in p:res['evidence']=p['evidence']
    if family=='classic':
        from brief_input import normalize
        require(isinstance(p.get('center'),str),path+' 基础关系的center请填写短句')
        rows=[{key:val for key,val in zip(['title','detail'],_array(r,path+'.items',1,2))}
              if isinstance(r,list) else r for r in rows]
        b=normalize(dict(kind='brief',title='组合框图',mode=k,center=p['center'],items=rows))
        res.update(items=b['items'],center=b['center'],classic=b)
    else:
        res['items']=[item(r,f'{path}.items[{i}]',tree=k=='tree',peer=k=='peers',auto=k=='peers') for i,r in enumerate(rows)]
        if 'center' in p:res['center']=item(p['center'],path+'.center',center=True)
    if k=='peers':
        complete=all(t.get('outcome') and t.get('detail') for t in res['items'])
        if res['pinned'] and res['choices']==['outcomes']:
            require(complete,path+' 成效配对需要每项 detail 和 outcome，不能把举措误当成结果')
        if complete and not res['pinned'] and res['role'] in ('topic','goal'):
            res['choices'].append('outcomes')
    if 'end' in p:
        require(k in ('bridge','split_merge'),path+' 只有bridge和split_merge使用end')
        res['end']=item(p['end'],path+'.end',center=True)
    if k=='matrix':
        res['axes']=[_text(a,'axes',True) for a in _array(p.get('axes'),path+'.axes',2,2)]
    else:require('axes' not in p,'axes 仅用于四象限')
    return res

def _mechanism(src):
    """Accept a previously hand-assembled two-loop brief without code or draw commands."""
    m=_obj(src,dict(left='value',right='risk',center='governor'),'mechanism')
    out={'type':'dual_flywheel','left':m.get('left'),'right':m.get('right')}
    if 'center' in m:
        c=m['center']
        if isinstance(c,list) and len(c)>2:
            c=dict(title=c[0],subtitle=c[1],detail=c[2:])
        out['center']=c
    return out

def normalize(page):
    raw=dict(page)
    old='mechanism' in raw
    if old:
        require('model' not in raw,'mechanism和model请只提供一项')
        raw['model']=_mechanism(raw.pop('mechanism'))
    if not any(f in raw for f in ['model','models','主图','框图','图组']):
        keys='intent 业务关系 语义 evidence 关系依据 role 中心含义 layout 构图 type mode 主关系 relation 关系 heading items center axes end left right governor 要素 节点 中心 主题 坐标轴 双轴 终点 左环 右环 调节器'.split()
        raw['model']={k:raw.pop(k) for k in keys if k in raw}
    p=_obj(raw,dict(kind='类型',title='标题',lead='导语 总领句',model='主图 框图',models='图组',join='组合',
        rail='侧栏 issues',railTitle='侧栏标题',stats='指标 数据',statNote='数据说明',foundation='底座',
        foundationTitle='底座标题',basis='归纳 依据',case='案例',constraint='约束',foot='脚注',keep='保留',refs='原文键',sources='来源',
        survey='调查',platform='平台'), 'model')
    require(p.get('kind','auto') in ('auto','model','diagram','brief'),'请使用 kind=model')
    require(('model' in p)!=('models' in p),'model与models二选一')
    arr=[p['model']] if 'model' in p else _array(p['models'],'models',1,3)
    models=[model(m,'models['+str(i)+']') for i,m in enumerate(arr)]
    how=_text(p.get('join','parallel'),'join',True)
    join=next((j for j,a in JOINS.items() if how in [j,*a.split()]),None)
    require(join,'可用组合 '+', '.join(JOINS))
    if len(arr)==1:require('join' not in p,'join仅用于多图')
    if len(arr)==3:require(join in ('parallel','overview'),'三图只允许parallel或overview。overview第一图总领，另两图并列。')
    if len(arr)==2:require(join!='overview','overview需要总图和两张分图')
    r=dict(kind='model',models=models,join=join)
    if old:r['legacy_mechanism']=True
    for name in ('title','lead','railTitle','foundationTitle','basis','statNote'):
        r[name]=_text(p.get(name,''),name,name=='title')
    r['foot']=_foot(p)
    if 'survey' in p:
        v=_obj(p['survey'],dict(stats='',header='',scope='',source=''),'survey')
        require(not {'statNote','stats'}.intersection(p),'调查数据不可重复填写')
        p['stats']=v.get('stats')
        r['statNote']='\n'.join(_text(v[k],k,True) for k in ('header','scope') if k in v)
        if 'source' in v:r['foot']='　'.join(filter(None,[r['foot'],_text(v['source'],'source',True)]))
    if 'platform' in p:
        v=_obj(p['platform'],dict(heading='',basis='',items=''),'platform')
        require(not {'foundation','foundationTitle','basis'}.intersection(p),'平台支撑不可重复填写')
        p['foundation']=v.get('items')
        r['basis']=_text(v.get('basis',''),'basis')
        r['foundationTitle']=_text(v.get('heading',''),'heading')
    r['rail']=section(p.get('rail',[]),'rail',5)
    r['foundation']=section(p.get('foundation',[]),'foundation',5)
    r['stats']=metrics(p.get('stats',[]),'stats')
    for a,b in [('railTitle','rail'),('foundationTitle','foundation'),('basis','foundation'),('statNote','stats')]:
        require(not r[a] or r[b],a+' 缺少 '+b)
    if 'constraint' in p:r['constraint']=item(p['constraint'],'constraint')
    if 'case' in p:
        v=_obj(p['case'],dict(title='标题',detail='说明 fact',note='限定 scope',metrics='指标',benefit='return',time='工时'),'case')
        case={k:_text(v.get(k,'案例' if k=='title' else ''),'case.'+k,k=='title') for k in ('title','detail','note','benefit','time')}
        case['metrics']=metrics(v.get('metrics',[]),'case.metrics')
        require(len(case['metrics'])<=3 and not (case['metrics'] and (case['benefit'] or case['time'])),'案例请用1至3项metrics或文字成效，勿重复')
        require(case['metrics'] or case['detail'] or case['benefit'] or case['time'],'案例至少需要事实或成效')
        r['case']=case
    r['keep']=[_text(v,'keep',True) for v in _array(p.get('keep',[]),'keep')]
    if 'refs' in p:
        r['refs']=[_text(v,'refs',True) for v in _array(p['refs'],'refs',1)]
        require(len(set(r['refs']))==len(r['refs']),'原文键重复')
    return r
