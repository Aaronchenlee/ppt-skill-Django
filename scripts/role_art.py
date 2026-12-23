"""Subject illustrations for editable diagrams. Each figure fits one centred slot.
Choose by *object*, not by a whole sentence. No implied order or numeric encoding.
"""
import math
import re

from ink import num
from spatial import surface, _ramp


# Actual width and upper/lower extents measured from each object's foot point.
_BOX = {
    'team': (228, 108, 23), 'person': (156, 113, 16),
    'agent': (212, 121, 22), 'target': (80, 40, 40),
    'platform': (190, 113, 19), 'data': (174, 126, 18),
    'process': (148, 74, 74), 'shield': (136, 74, 74),
    'finance': (200, 113, 21), 'product': (184, 120, 19),
    'network': (200, 129, 21), 'building': (200, 140, 21)
}
KINDS = tuple(_BOX)

_NOUNS = (
    ('person','负责人|责任人|项目经理|产品经理|客户经理|审批人|一线专家|操作员|开发者|工程师|消费者|个人|主管|决策人'),
    ('team','团队|小组|人员|跨部门|员工|人工|专家组|客户群|人力|同事|业务人员|管理层|一线员工'),
    ('agent','智能体|智能助手|大模型|人工智能|机器人|智能客服|算法模型|虚拟助手'),
    ('platform','平台|底座|操作系统|基础设施|共性能力|能力中心|中台|支撑系统'),
    ('data','数据|知识库|信息库|资料库|主档|台账|档案|数据库|证据库'),
    ('process','流程|工序|工作流|作业链|业务链|工单流转|自动化|生产环节'),
    ('shield','风控|安全|授权|权限|合规|防护|安全保障|风险控制|审计|监督|内控|管控|边界'),
    ('finance','财务|成本|预算|利润|营收|收入|资金|定价|毛利|收益|费用|现金流|回报|支出|投资'),
    ('product','产品|商品|物料|零件|货物|库存|包裹|零部件|备件'),
    ('network','网络|组网|链路|互联|供应链|通信网|渠道网|协作网络'),
    ('building','企业|公司|集团|总部|组织机构|园区|分支机构|工厂|门店|事业部|法人|部门'),
    ('target','目标|成果|结果|成效|达成率|成功标准|交付标准|验收标准|考核指标'),
)
_TERMS = {word: kind for kind, words in _NOUNS for word in words.split('|')}
_TERMS.update({'人':'person', '客户':'person', '业务方':'team', '系统':'platform'})


_ACTIONS = re.compile(r'负责(?!人)|承担|执行|建设|维护|定义|交付|构建|决定|审批|复核|判断|核算|提供|确认|支持|校验|管理|制定|确保')


def infer(label, default=''):
    """Prefer a specific noun or head word. Do not guess between multiple subjects."""
    if not isinstance(label, str) or not label.strip():
        return default
    label = label.strip().lower()
    if label in KINDS:
        return label
    if label in _TERMS:
        return _TERMS[label]
    # A supplied subject may be fused with its action by the page planner.
    # Prefer 开发者 in 开发者构建产品 over the object following the verb.
    for action in _ACTIONS.finditer(label):
        noun = label[:action.start()].strip()
        if noun in _TERMS:
            return _TERMS[noun]
        if noun in ('agent','agents','ai','ai agent'):
            return 'agent'
    # Chinese qualifiers generally precede the noun, e.g. 数据平台, 产品团队.
    matches = [(len(t), k) for t, k in _TERMS.items() if len(t) >= 2 and label.endswith(t)]
    if matches and not re.search(r'与|和|及|、|或|＋|[+&]', label):
        return max(matches)[1]
    entities = {k for t, k in _TERMS.items() if len(t) >= 2 and t in label}
    if re.search(r'(?<![a-z0-9])(?:ai|agents?|llm)(?![a-z0-9])', label):
        entities.add('agent')
    if '人工智能' in label:
        entities.discard('team')
    return next(iter(entities)) if len(entities) == 1 else default


class _Pen:
    """Map local coordinates into Sheet's flat, editable SVG vocabulary."""
    def __init__(self, sheet, x, y, scale):
        self.s, self.x, self.y, self.k = sheet, x, y, scale
        def tone(a, b, vertical=True):
            return _ramp(sheet, ((0,a,1),(1,b,1)), vertical)

        stage = sheet.profile == 'stage'
        blue = sheet.profile == 'bnc'
        self.hi = '#FFFFFF'
        self.gray = tone('#F6F8FB', '#CAD3DB')
        self.light = tone('#FFFFFF', '#BCCAD8', False)
        self.side = tone('#9BA9B8', '#495966')
        self.steel = tone('#CBD3DC', '#667583', False)
        self.slate = tone('#C4CCD4', '#718091')
        self.ink = tone('#5092BC', '#154D83') if blue else tone('#818D9B', '#344352')
        self.red = sheet.p['accent']
        self.front = tone('#FFD850', '#EE9900', False) if stage else tone('#EE4B52', '#A4000A', False)
        self.focus = tone('#FBDD7B', '#D98800') if stage else tone('#DF3840', '#BA0009')

    def pt(self, x, y):
        return self.x + x*self.k, self.y + y*self.k

    def dot(self, x, y, r, fill):
        self.s.dot(*self.pt(x,y), r*self.k, fill)

    def oval(self, x, y, w, h, fill):
        self.s.oval(*self.pt(x,y), w*self.k, h*self.k, fill, None, None)

    def poly(self, fill, *pts):
        self.s.poly([self.pt(*p) for p in pts], fill)

    def path(self, fill, *commands):
        self.s.path(' '.join(c if isinstance(c,str) else ' '.join(map(num,self.pt(*c)))
                             for c in commands), None, None, fill)

    def base(self, w):
        if w*self.k*.185 >= 14:
            surface(self.s, 'plinth', *self.pt(-w/2,-w*.088), w*self.k, w*self.k*.185)
        else:
            # Small slots cannot accommodate the five full plinth facets.
            self.oval(0, .018*w, w/2, .078*w, self.steel)
            self.oval(0,-.009*w, .49*w, .077*w, self.gray)

    def layer(self, x, y, w, h, d, top, left, right):
        self.s.slab(*self.pt(x,y), w*self.k, h*self.k, d*self.k, top, left, right)


def _portrait(p, x, y, scale, focus):
    def pt(u,v):
        return x+scale*u,y+scale*v
    p.path(p.front if focus else p.steel, 'M', pt(-32,-4),
           'C', pt(-31,-36), pt(-25,-45), pt(0,-45),
           'C', pt(25,-45), pt(31,-36), pt(32,-4), 'Q', pt(0,7), pt(-32,-4), 'Z')
    p.dot(*pt(0,-67), 18.4*scale, p.focus if focus else p.ink)
    if focus:
        p.poly(p.hi, pt(-10,-43), pt(10,-43), pt(0,-22))


def _team(p):
    p.base(227)
    _portrait(p,-55,-16,.91,False)
    _portrait(p,55,-16,.91,False)
    _portrait(p,0,-1,1.23,True)


def _person(p):
    p.base(154)
    _portrait(p,0,-1,1.3,True)


def _agent(p):
    p.base(210)
    p.layer(0,-35,77,22.5,10,p.gray,p.slate,p.ink)
    p.layer(0,-48,68,20,7,p.gray,p.front,p.focus)
    p.layer(0,-57,65,19,7,p.hi,p.steel,p.side)
    for x,y,w,h,r,f in [(-46,-120,100,81,15,p.side),(-53,-120,100,82,15,p.light),
                         (-47,-114,88,70,12,p.ink)]:
        p.s.box(*p.pt(x,y), w*p.k, h*p.k, f, rx=r*p.k)
    size = int(37*p.k)
    if size >= 22:
        p.s.text(*p.pt(-3,-66), 'AI', size, p.hi, True, 'middle')
    else:
        # Keep a recognisable face at icon scale without adding tiny live text.
        for dx in (-18,12):
            p.dot(dx,-81,7,p.hi)
    p.dot(39,-112,4.3,p.red)


def _target(p):
    for r,c in ((32,p.ink),(27,p.hi),(21,p.side),(16,p.hi),(10,p.front)):
        p.dot(-6,6,r,c)
    p.poly(p.red,(-7,4),(16,-19),(16,-26),(28,-38),(28,-28),(38,-28),
           (26,-16),(19,-16),(-4,7))


def _platform(p):
    p.base(188)
    for y,w,top,left,right in [(-37,84,p.light,p.slate,p.ink),(-56,81,p.gray,p.steel,p.side),
                               (-75,78,p.gray,p.front,p.focus)]:
        p.layer(0,y,w,w*.3,11,top,left,right)
    for x,y in [(0,-98),(-34,-87),(34,-87),(0,-76)]:
        p.layer(x,y,29,9,9,p.light,p.slate,p.side)


def _data(p):
    p.base(172)
    for i,y in enumerate((-35,-68,-101)):
        # Stacked cylinders with joined, curved sidewalls.
        p.path(p.steel,'M',(-54,y),'L',(-54,y+22),'C',(-54,y+46),(54,y+46),(54,y+22),
               'L',(54,y),'Z')
        p.oval(0,y,54,18,p.light)
        p.oval(0,y,49,15,p.gray)
        for j in range(2):
            p.dot(26+j*11, y+26-j*3, 2.9, p.red if i==2 and j==0 else p.hi)


def _process(p):
    def gear(dy, tone):
        pts=[]
        for i in range(9):
            for phase,r in ((-.5,56),(-.27,56),(-.2,68),(.2,68),(.27,56)):
                a=(i+phase)*2*math.pi/9-math.pi/2
                pts.append((math.cos(a)*r,math.sin(a)*r+dy))
        p.poly(tone,*pts)
    gear(5,p.ink)
    gear(-3,p.steel)
    p.dot(0,-3,44,p.ink)
    p.dot(0,0,41,p.gray)
    p.dot(0,0,31,p.focus)
    p.dot(0,2,20,p.ink)
    p.dot(0,0,18,p.hi)


def _shield(p):
    def crest(dx,dy,k,c):
        def pt(x,y):
            return x*k+dx,y*k+dy
        p.path(c,'M',pt(0,-70),'Q',pt(28,-51),pt(60,-49),
               'L',pt(60,-14),'C',pt(60,30),pt(35,53),pt(0,71),
               'C',pt(-35,53),pt(-60,30),pt(-60,-14),'L',pt(-60,-49),
               'Q',pt(-28,-51),pt(0,-70),'Z')
    crest(4,1,1,p.side)
    crest(-2,-1,1,p.steel)
    crest(-2,-1,.89,p.gray)
    crest(-2,-1,.79,p.ink)
    p.poly(p.hi,(-36,-3),(-27,-12),(-10,5),(23,-28),(32,-19),(-10,23))


def _finance(p):
    p.base(198)
    for y in (-23,-42,-61,-80):
        p.oval(-28,y,50,16,p.side)
        p.oval(-28,y-7,50,16,p.steel)
        p.oval(-28,y-12,50,16,p.gray)
        p.oval(-28,y-12,41,11,p.light)
    for x,r,fill in [(38,45,p.side),(32,46,p.steel),(32,42,p.hi),(32,39,p.gray)]:
        p.dot(x,-46,r,fill)
    # The object can denote cost or funding in any currency.
    p.poly(p.focus,(32,-73),(58,-51),(32,-21),(6,-51))
    p.poly(p.hi,(32,-60),(46,-50),(32,-34),(18,-50))


def _product(p):
    p.base(182)
    p.layer(0,-88,68,30,58,p.light,p.slate,p.ink)
    p.poly(p.focus,(-42,-76.5),(-30,-71.2),(-30,-40),(-36,-47),(-42,-45))
    p.poly(p.front,(-42,-76.5),(26,-106.5),(38,-101.2),(-30,-71.2))
    p.poly(p.hi,(14,-36),(38,-47),(38,-37),(14,-26))


def _network(p):
    p.base(198)
    # Three hosts connected to one hub; the links terminate in their nodes.
    nodes = [(0,-110),(-66,-25),(66,-25)]
    for a,b in zip(nodes,nodes[1:]+nodes[:1]):
        p.s.path('M%s %s L%s %s'%tuple(num(t) for t in (*p.pt(*a),*p.pt(*b))),'#99A6B3',4*p.k)
    for x,y in nodes:
        p.s.path('M%s %s L%s %s'%tuple(num(t) for t in (*p.pt(x,y),*p.pt(0,-55))),'#728292',5*p.k)
        p.dot(x,y,18,p.steel)
        p.dot(x,y,13,p.ink)
        p.dot(x-3,y-4,5,p.light)
    p.dot(0,-55,26,p.gray)
    p.dot(0,-55,22,p.front)
    p.dot(-6,-63,6,p.focus)


def _building(p):
    p.base(198)
    def tower(x,y,w,d,n):
        h=w*.35
        p.layer(x,y,w,h,d,p.gray,p.slate,p.ink)
        for i in range(n):
            for sign in (-1,1):
                a,b=x+sign*w*.14,x+sign*w*.86
                u,v=y+12+15*i+h*.86,y+12+15*i+h*.14
                f=p.front if i==0 and sign==-1 else p.light
                p.poly(f,(a,u),(b,v),(b,v+6),(a,u+6))
    tower(-22,-121,43,96,5)
    tower(40,-79,36,65,3)


_DRAW = (_team,_person,_agent,_target,_platform,_data,_process,_shield,
         _finance,_product,_network,_building)
_PAINTERS = dict(zip(KINDS,_DRAW,strict=True))


def paint(s, kind, cx, cy, w, h):
    """Fit in the current group, with no slide-relative positioning or labels."""
    if (not isinstance(kind,str) or kind not in _BOX or
            not all(type(v) in (int,float) and math.isfinite(v) for v in (cx,cy,w,h)) or
            min(w,h)<14 or cx<w/2 or cy<h/2 or cx+w/2>1920 or cy+h/2>1080):
        raise ValueError('角色插图名称无效、尺寸过小或超出版面')
    width,up,down = _BOX[kind]
    scale = min(w / width,h / (up+down))
    foot = cy+(up-down)*scale/2
    _PAINTERS[kind](_Pen(s,cx,foot,scale))
    return cx-width*scale/2,foot-up*scale,cx+width*scale/2,foot+down*scale
