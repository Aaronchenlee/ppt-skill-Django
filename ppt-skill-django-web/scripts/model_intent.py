"""Choose a relationship before admitting any geometric template.

A producer supplies the business connection. Counts affect feasibility but
never imply filtering, causality, grouping or a feedback mechanism.
"""
from frame import require

# intent -> preferred renderer, synonyms, meaning. The user may also name
# an existing renderer directly. No example names or customer text here.
INTENTS={
 'parallel':('peers','并列 平级 并行 同级 并列举措 并列维度 dimensions peers','同一主题下的多个同级要素，无先后或包含关系'),
 'comparison':('compare','对照 同位比较 benchmark','同一基准下比较不同对象'),
 'filter':('funnel','淘汰 筛选 逐级筛选 selection','同批对象逐级取子集，须说明群体和各级条件'),
 'sequence':('timeline','先后 阶段 时序 milestones','一次性先后顺序，不暗示筛选'),
 'cycle':('cycle','循环 闭环','末步影响下一轮的起点'),
 'feedback':('feedback','反馈 往返','两方发送与反馈，说明反馈改变的动作'),
 'flywheel':('flywheels','联动循环 飞轮','每环分别存在反馈，两个环共用调节机制时用双飞轮'),
 'classification':('matrix','二维分类 二维取舍 quadrant','两条独立坐标轴决定策略'),
 'breakdown':('tree','分解 拆解','一个根问题或指标向下拆解'),
 'driver':('fishbone','归因 成因 原因','多项原因或假设指向同一现象'),
 'intersection':('venn','集合交集 交集','共同部分与各自部分'),
 'containment':('rings','包含 嵌套','从内向外逐层包含'),
 'dependency':('support','支撑 共同支撑 共享基础','中心为所有对象的共享基础'),
 'pillars':('house','目标支柱 共同支柱','支柱共同支撑目标，目标和底层条件分开'),
 'scope':('spread','覆盖 展开','同一来源覆盖多个对象'),
 'branch':('branch','条件 路由','不同条件决定不同处置动作'),
 'coordination':('split_merge','分汇 协同交付','并行完成不同动作后共同交付'),
 'transition':('change','变化 前后','同一对象变化前后'),
 'accounting':('formula','核算 计算','由同一口径的量进行运算'),
 'structure':('layers','层级 分层','由上至下，各层是依赖关系'),
 'alignment':('hub','分工 角色分工','围绕同一成果分配职责'),
 'convergence':('converge','多因一果 汇聚','多因素共同产生一个结果'),
 'gap':('bridge','跨越 差距','明确起点、终点和跨越条件'),
 'coupling':('gears','联动 互相带动','多个持续相互带动的能力'),
}
ALIASES={a:i for i,(_,keys,_) in INTENTS.items() for a in [i,*keys.split()]}
ALLOWED={'parallel':('peers','radial','compare','hub'),'comparison':('compare','peers'),
         'flywheel':('dual_flywheel','flywheels'),'structure':('pyramid','layers'),
         'dependency':('support','peers'),'scope':('spread','peers'),
         'pillars':('house','peers'),'alignment':('hub','peers')}
LAYOUTS={'outcomes':'成效配对 举措与成效','columns':'横排 同位 并排','orbit':'环绕 三角 三角环绕','fan':'扩散 扇形','terrace':'底座 共用底座','pillars':'支柱 战略屋'}
ROLES={'topic':'主题 维度','goal':'目标 战略目标','basis':'共同条件 共享基础','scope':'覆盖 来源','comparison':'同位 对比'}
def alias(v,table,field):
    key=next((k for k,labels in table.items() if isinstance(v,str) and v.strip() in [k,*labels.split()]),None)
    require(key,field+' 可用 '+', '.join(table))
    return key

def resolve(p, direct, path):
    """Preserve explicit instructions. If a declared encoding contradicts a
    relationship, stop with a correction before any template is tried."""
    raw=p.get('intent','')
    require(isinstance(raw,str),path+'.intent 须为业务关系名称')
    i=ALIASES.get(raw.strip().lower(),'')
    require(i or not raw,path+'.intent 未识别，请用 ppt.py relations 查看可选关系')
    k=direct
    if 'type' in p and not k and p['type']!='auto':
        if not i and isinstance(p['type'],str) and p['type'] in ALIASES:
            i=ALIASES[p['type']]
        else:raise ValueError(path+'.type 未识别，请用 ppt.py models 查看图形')
    if not k and i:
        k=INTENTS[i][0]
        if i=='flywheel' and (('left' in p and 'right' in p) or
             ('center' in p and isinstance(p.get('items'),list) and len(p['items'])==2)):
            k='dual_flywheel'
        if i in ('comparison','scope','dependency','alignment','pillars') and ('layout' in p or 'role' in p):k='peers'
    if not k and 'left' in p and 'right' in p:k='dual_flywheel'
    if not k and 'axes' in p:k='matrix'
    if not k and isinstance(p.get('items'),list) and any(isinstance(t,dict) and ('children' in t or '子项' in t) for t in p['items']):k='tree'
    require(k,path+' 关系不明确，请指定 intent。并列同级用 parallel，先后用 sequence，逐级筛选用 filter 并提供筛选依据')
    if i:
        candidates=ALLOWED.get(i,(INTENTS[i][0],))
        require(k in candidates,f'{path} 关系 {i} 与 {k} 冲突。请用 '+', '.join(candidates)+'，或仅保留真实 intent 让程序选图')
    require(k=='peers' or not {'layout','role'}&p.keys(),path+' 仅并列图配置 layout 或 role，其他关系由程序确定图形')
    if k!='peers':return k,i,{}
    implied={'comparison':'comparison','scope':'scope','dependency':'basis','pillars':'goal'}.get(i)
    role=alias(p.get('role',implied or 'topic'),ROLES,path+'.role')
    require(not implied or role==implied,path+'.role 与业务关系不符，应为 '+str(implied))
    allowed={'topic':('columns','orbit','fan'),'goal':('columns','fan','orbit','pillars'),
             'scope':('fan','columns'),'basis':('terrace','columns'),'comparison':('columns',)}[role]
    if 'center' not in p:
        require(role in ('comparison','topic'),path+' 需要 center 说明实际的目标、来源或支撑条件')
    n=len(p['items']) if isinstance(p.get('items'),list) else 0
    options=[z for z in allowed if (z!='orbit' or n>=3) and (z in ('columns','orbit') or 'center' in p)]
    pinned=p.get('layout','auto')
    if pinned!='auto':
        layout=alias(pinned,LAYOUTS,path+'.layout')
        if layout=='outcomes' and role in ('topic','goal'):options.append(layout)
        require(layout in options,path+' 此角色、节点数量或中心条件不支持 '+layout+'，可用 '+', '.join(options))
        options=[layout]
    return k,i or 'parallel',dict(role=role,choices=options,pinned=pinned!='auto')


def describe():
    return {i:dict(use=use,default=k,alternatives=ALLOWED.get(i,[k])) for i,(k,_,use) in INTENTS.items()}
