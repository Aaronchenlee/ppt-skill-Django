"""Route process handoffs between measured, visible nodes in one Sheet group.

Current flows use filled shapes fitted to measured gaps. Unversioned plans
are accepted only to replay old, already rendered line-based diagrams.
"""
import json
import re
from decimal import Decimal
from collections import Counter
from xml.etree import ElementTree as ET
from connectors import bus, clean, stroke, _need
from ink import Sheet
from layout import width

GAP=15
THICK=5.5

def _union(boxes):
    x,y,u,v=zip(*boxes)
    return (min(x),min(y),max(u),max(v))

def _orient(p,axis):
    return p if axis=='x' else p[::-1]

def _box(b,axis):
    x,y,u,v=b
    return b if axis=='x' else (y,x,v,u)

def _mid(a,b):return round((a+b)/2,2)

def _hit(a,b,pad):
    return min(a[2],b[2])+pad>max(a[0],b[0]) and min(a[3],b[3])+pad>max(a[1],b[1])

def _span(p,q):
    return _union([(*p,*p),(*q,*q)])

def _text(t):
    return isinstance(t,str) and t.strip() and not any(c in t for c in '\r\n')

def _boundary(labels):
    """For a complementary pair on the same numeric threshold, check equality once."""
    if len(labels)!=2:return
    pattern=r'([^<>≤≥=0-9]*?)(<=|>=|<|>|≤|≥)(\d+(?:\.\d+)?)([%元天人万亿件小时个月]*)'
    pair=[re.fullmatch(pattern,re.sub(r'\s+','',t).translate(str.maketrans('％＜＞＝','%<>='))) for t in labels]
    if not all(pair):return
    a,b=pair
    if (a[1],Decimal(a[3]),a[4])!=(b[1],Decimal(b[3]),b[4]):return
    ops=[g[2].replace('<=','≤').replace('>=','≥') for g in pair]
    _need(set(ops) in ({'<','≥'},{'≤','>'}),'互斥条件重叠或遗漏，请让临界值只落入一个分支')

def _merge_label(mode,label):
    # Guard common unequivocal contradictions. Language and evidence still need review.
    t=re.sub(r'\s+','',label)
    if mode=='any':
        _need(not re.fullmatch(r'.{0,6}(?:均|全数|全部|都|同时)(?:通过|就绪|获批|确认|完成|到齐)(?:后)?|缺一不可',t),'任一满足与全部就绪的标注冲突')
    else:
        _need(not re.fullmatch(r'(?:任一|任意一|任一项|其中一项|任意一项)(?:通过|就绪|获批|确认|完成)(?:即可|后)?',t),'全部就绪与任一满足的标注冲突')

class Flow:
    """Add every visible node before routing. One plan per logical diagram."""
    def __init__(self,s):
        self.sheet=s
        self.group=s.g
        self.spec={'renderer':'shapes-1','profile':s.profile,'nodes':{},'edges':[]}

    def node(self,name,*keys):
        """Use the node's own ID or give all of its visible object IDs."""
        keys=list(keys or [name])
        _need(_text(name) and name not in self.spec['nodes'] and all(_text(k) for k in keys),'节点名应当唯一')
        self.spec['nodes'][name]=keys
        return self

    def _edge(self,kind,starts,ends,verb,labels,axis,mode,**options):
        self.spec['edges'].append(dict(kind=kind,starts=starts,ends=ends,verb=verb,
                                       labels=labels,axis=axis,mode=mode,**options))
        return self

    def send(self,start,end,verb,*,when='',axis='x',purpose='handoff',focus=False):
        return self._edge('send',[start],[end],verb,[when],axis,'',purpose=purpose,focus=focus)

    def split(self,start,choices,verb,*,mode,axis='x',form='auto'):
        """mode='one' selects one named condition, 'all' sends to every target."""
        _need(isinstance(choices,dict),'请提供接收节点与条件的对应关系')
        return self._edge('split',[start],list(choices),verb,list(choices.values()),axis,mode,form=form)

    def merge(self,starts,end,verb,*,mode,when,axis='x'):
        """Use mode='any' for alternatives or 'all' for required inputs."""
        _need(isinstance(starts,(tuple,list)),'需提供多个来源')
        return self._edge('merge',list(starts),[end],verb,[when],axis,mode)

    def back(self,start,end,verb,*,when,side='auto'):
        axis='auto' if side=='auto' else ('y' if side in ('left','right') else 'x')
        return self._edge('back',[start],[end],verb,[when],axis,side)

    def draw(self):
        s=self.sheet;g=self.group
        _need(g is s.g and not g.get('data-flow-spec'),'请在当前业务组内一次完成路由')
        _check_graph(self.spec)
        from frame import measure
        meta,problems=measure(ET.tostring(s.root,encoding='utf-8'))
        _need(not problems,'先处理图上已有的排版问题 '+str(problems[:2]))
        _need(self.spec.get('renderer')=='shapes-1','新图请使用业务形状箭头')
        stage=_build(self.spec,g.get('id'),meta)
        occupied={i.get('id') for i in s.root.iter()}
        _need(not any(i.get('id') in occupied for i in stage.paints),'箭头渐变与已有色名重复，请调整组名')
        s.defs.extend(stage.paints)
        g.set('data-flow-spec',json.dumps(self.spec,ensure_ascii=False,separators=(',',':')))
        g.extend(stage.s.g)
        return self

def _check_graph(plan):
    nodes=plan['nodes'];edges=plan['edges']
    _need(edges and nodes,'至少要有一项交接')
    used=[k for keys in nodes.values() for k in keys]
    _need(len(set(used))==len(used),'同一图元不可充当两个独立节点')
    incoming=Counter();outgoing=Counter();back=[];links=set()
    for e in edges:
        k,a,b,v,t,mode=e['kind'],e['starts'],e['ends'],e['verb'],e['labels'],e['mode']
        _need((e['axis'] in ('x','y') or (k=='back' and e['axis']==mode=='auto')) and k in ('send','split','merge','back'),'不支持的走向')
        _need(_text(v) and v.strip() not in ('并列','归属','同类','对比','比较','关联','相关','支撑','装饰','连接'),'无方向的关系请用对齐或共用底面')
        _need(a and b and set(a+b)<=set(nodes) and len(set(a+b))==len(a+b),'节点缺失、重复或自连')
        _need(len(t)==(len(b) if k=='split' else 1) and all(x=='' or _text(x) for x in t),'条件应为单行短语')
        _need((len(a)>1)==(k=='merge') and (len(b)>1)==(k=='split'),'分合流需要多个不同端点')
        if k=='send':
            _need(e.get('purpose','handoff') in ('handoff','stage','advance') and type(e.get('focus',False))==bool,'请说明交接、阶段或跃迁')
        if k=='split':
            _need(e.get('form','auto') in ('auto','rows','wings','fan','band'),'无法识别分流形式')
            _need(mode in ('one','all'),'请区分互斥选择和并发分发')
            if mode=='one':
                _need(all(t) and len({x.strip() for x in t})==len(t),'互斥路径需逐支标明不同条件')
                _boundary(t)
        if k=='merge':
            _need(mode in ('any','all') and t[0],'请说明任一获准还是全部就绪，并标出合流条件')
            _merge_label(mode,t[0])
        if k=='back':
            _need(t[0] and mode in {'x':('bottom','top'),'y':('left','right'),'auto':('auto',)}[e['axis']],'退回须注明触发条件和图外通道')
            back.append((a[0],b[0]))
            continue
        outgoing.update(a);incoming.update(b)
        links.update((i,j) for i in a for j in b)
    _need(not any(q>1 for q in incoming.values()),'同一接收动作请用一次merge汇入，独立任务请拆成不同接收节点')
    _need(not any(q>1 for q in outgoing.values()),'同一节点多路输出请用split区分条件')
    def downstream(n):
        seen=set();waiting=[n]
        while waiting:
            at=waiting.pop()
            for u,v in links:
                if u==at and v not in seen:
                    seen.add(v);waiting.append(v)
        return seen
    _need(set(nodes)==set(incoming)|set(outgoing),'存在未参与流程的节点')
    _need(all(n not in downstream(n) for n in nodes),'回路请单独用back并注明原因')
    _need(all(a in downstream(b) for a,b in back),'退回对象必须是本路径上游')
    # A mandatory join cannot wait for mutually exclusive alternatives, even
    # if one of those branches contains intermediate reviewers.
    for choice in (e for e in edges if e['kind']=='split' and e['mode']=='one'):
        arms=[{n}|downstream(n) for n in choice['ends']]
        for join in (e for e in edges if e['kind']=='merge' and e['mode']=='all'):
            required=[{i for i,arm in enumerate(arms) if n in arm} for n in join['starts']]
            relevant=[a for a in required if a]
            _need(not relevant or set.intersection(*relevant),'互斥分支不能要求全部到齐')

class _Route:
    def __init__(self,plan,group,meta):
        _check_graph(plan)
        self.s=Sheet(plan['profile']).group(group)
        self.ink='#CBD4DE' if self.s.profile=='stage' else '#737B82'
        self.boxes={}
        items={m['key']:m['box'] for m in meta if m['id']==group}
        for name,keys in plan['nodes'].items():
            _need(keys and all(k in items for k in keys),'缺少同组可见节点 '+name)
            self.boxes[name]=_union([items[k] for k in keys])
        self.blocked=[(m['key'],m['box']) for m in meta if m['kind']=='text' or m['id']==group]
        self.blocked.extend(self.boxes.items())
        self.parts=[]
        self.frame=self.s.left,165,self.s.right,self.s.bottom
        self.group=group

    def _mark(self,role):
        return dict(data_flow_part=role,data_flow_edge=str(self.index))

    def _reserve(self,box,kind):
        x,y,u,v=self.frame
        _need(x<=box[0] and y<=box[1] and u>=box[2] and v>=box[3],'流程超出正文区，请预留外圈回路')
        for key,b in self.blocked:
            _need(not _hit(b,box,8),f'箭头或条件压到 {key}，请移开节点或扩大通道')
        for i,b,t in self.parts:
            if i==self.index and kind!='label' and t!='label':continue
            _need(not _hit(b,box,9),f'交接 {i+1} 与 {self.index+1} 发生交叉或过近，请调整节点顺序')
        self.parts.append((self.index,box,kind))

    # Remaining line primitives are retained only for unversioned archive replay.
    def _line(self,pts,head):
        pts=clean(pts)
        for a,b in zip(pts,pts[1:]):
            self._reserve(_span(a,b),'stem')
        if head:
            x,y=pts[-1];a,b=pts[-2]
            u=x if a==x else x+(19 if a>x else -19)
            v=y if b==y else y+(19 if b>y else -19)
            self._reserve(_span((u-(9 if a==x else 0),v-(9 if y==b else 0)),
                                (x+(9 if a==x else 0),y+(9 if y==b else 0))),'tip')
        stroke(self.s,pts,self.ink,THICK,head,**self._mark('line'))

    def _caption(self,a,b,t):
        if not t:return
        h=25;w=width(t,h,True)
        x,y=map(_mid,a,b)
        if a[1]==b[1]:
            _need(abs(a[0]-b[0])>=w+12,'条件比可用直段长，请加宽通道或简化条件 '+t)
            y-=18
        else:
            _need(abs(a[1]-b[1])>=49,'竖向条件没有足够空间')
            x+=w/2+19;y+=8
        self._reserve((x-w/2,y-23,x+w/2,y+3),'label')
        self.s.text(x,y,t,h,self.s.p['text'],True,'middle',**self._mark('label'))

    def draw(self,idx,e):
        self.index=idx
        axis=e['axis'];kind=e['kind'];labels=e['labels']
        def point(p):return _orient(p,axis)
        def at(name,right):
            x,y,u,v=_box(self.boxes[name],axis)
            return ((u+GAP) if right else (x-GAP),_mid(y,v))
        starts=[at(n,True) for n in e['starts']]
        ends=[at(n,False) for n in e['ends']]
        x,y=starts[0];u,v=ends[0]
        if kind=='back':
            lo=e['mode'] in ('bottom','right')
            def port(n):
                l,t,r,b=_box(self.boxes[n],axis)
                return _mid(l,r),b+GAP if lo else t-GAP
            a,b=port(e['starts'][0]),port(e['ends'][0])
            _need(a[0]-b[0]>80,'退回须从下游指向上游，请检查退回方向或按角色标注权限')
            boxes=[_box(r,axis) for r in self.boxes.values()]
            margin=width(labels[0],25,True)+55 if axis=='y' else 70
            lane=max(r[3] for r in boxes)+(95 if axis=='x' else 70) if lo else min(r[1] for r in boxes)-margin
            self._line([point(p) for p in (a,(a[0],lane),(b[0],lane),b)],True)
            self._caption(point((a[0]-18,lane)),point((b[0]+18,lane)),labels[0])
            return
        _need(min(a for a,b in ends)-max(a for a,b in starts)>=36,'主流方向应一致，节点间请留出箭头与文字的空间')
        if kind=='send':
            if abs(v-y)<=10:
                y=v=_mid(y,v)
            if y==v:
                self._line([point((x,y)),point((u,v))],True)
                self._caption(point((x,y)),point((u-20,v)),labels[0])
            else:
                _need(u-x>=88 and abs(y-v)>=32,'同一排动作请对齐，跨行请留足转角空间')
                lane=_mid(u,x)
                self._line([point(p) for p in [(x,y),(lane,y),(lane,v),(u,v)]],True)
                self._caption(point((x,y)),point((lane-17,y)),labels[0])
            return
        join=kind=='merge'
        common=(u,v) if join else (x,y)
        ports=starts if join else ends
        reach=max(a for a,b in ports) if join else min(a for a,b in ports)
        span=abs(reach-common[0])
        _need(span>=92,'分合流空间不足，请给每个分支留出明确直段')
        # Keep a single trunk. Reserve the long side for the condition, not for more heads.
        offset=max(35,min(78,span*.29))
        limits=[(span,t) for t in labels] if join else [(a-common[0],t) for (a,b),t in zip(ports,labels)]
        for space,t in limits:
            if t:offset=max(32,min(offset,space-(50+width(t,25,True) if axis=='x' else 87)))
        lane=round(reach+offset if join else common[0]+offset,2)
        ports=[(p,common[1] if abs(q-common[1])<=10 else q) for p,q in ports]
        legs,joints=bus(point(common),[point(p) for p in ports],lane,join,axis)
        for pts,receive in legs:self._line(pts,receive)
        for j,k in joints:self.s.dot(j,k,THICK*.8,self.ink,**self._mark('junction'))
        for (a,b),label in zip([common] if join else ports,labels):
            self._caption(point((lane+18,b)),point((a-20,b)),label)


def _build(plan,group,meta):
    if 'renderer' in plan:
        from shape_flow import ShapeRoute
        _need(plan['renderer']=='shapes-1','无法识别流程绘制版本')
        route=ShapeRoute(plan,group,meta)
    else:
        route=_Route(plan,group,meta)
    order=enumerate(plan['edges'])
    if 'renderer' in plan:
        order=sorted(order,key=lambda pair:pair[1]['kind']=='back')
    for index,e in order:route.draw(index,e)
    return route

def validate(svg,meta):
    """Rebuild from bounds in the same rendering environment. Never trust recorded coordinates or just IDs."""
    if b'data-flow-' not in svg:return
    root=ET.fromstring(svg)
    groups=root.findall('{*}g')
    def sig(e):
        attrs={k:v for k,v in e.attrib.items() if k!='id'}
        return e.tag.split('}')[-1],attrs,e.text
    artwork=[e for g in groups for e in g]
    _need(len(artwork)==len(meta),'图层与实测记录数量不一致')
    prior=[]
    for g in groups:
        data=g.get('data-flow-spec')
        actual=[n for n in g if n.get('data-flow-part')]
        if not (data or actual):continue
        _need(data and actual,'流程声明与实际走线不一致')
        plan=json.loads(data)
        group=g.get('id')
        plain=[m for m,e in zip(meta,artwork) if m['id']!=group or not e.get('data-flow-part')]
        route=_build(plan,group,plain)
        for other in prior:
            for _,box,_ in route.parts:
                _need(not any(_hit(box,b,9) for _,b,_ in other.parts),'不同流程发生交叉，请调整分组或节点位置')
                _need(not any(_hit(box,b,8) for b in other.boxes.values()),'箭头进入其他流程的节点')
            for _,box,_ in other.parts:
                _need(not any(_hit(box,b,8) for b in route.boxes.values()),'箭头进入其他流程的节点')
        prior.append(route)
        _need([sig(e) for e in actual]==[sig(e) for e in route.s.g],
              '箭头与当前节点或条件不符，重新计算路径')
        if 'renderer' in plan:
            paints={p.get('id'):p for p in root.findall('{*}defs/{*}linearGradient')}
            for paint in route.paints:
                found=paints.get(paint.get('id'))
                _need(found is not None and [sig(x) for x in found.iter()]==[sig(x) for x in paint.iter()],
                      '箭头渐变与计划不一致，请重新计算路径')
            labels=[meta[artwork.index(node)] for node in actual if node.get('data-flow-part')=='label']
            _need(len(labels)==len(route.label_boxes),'条件标注数量与预留区域不匹配')
            for label,slot in zip(labels,route.label_boxes):
                a,b,c,d=slot
                l,t,r,v=label['box']
                _need(l>=a-1 and t>=b-1 and r<=c+1 and v<=d+1,'条件字形超出预留区域 '+label['s'])
            continue
        for node in actual:
            if node.get('data-flow-part')!='label':continue
            label=meta[artwork.index(node)]
            for j,span,kind in route.parts:
                if kind!='label':
                    _need(not _hit(span,label['box'],7),'条件字形碰到箭头，请加大间距')
