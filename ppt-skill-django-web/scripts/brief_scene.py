"""Compose an executive slide from facts. All positions are local to a measured slot."""
from xml.etree import ElementTree as ET
from dataclasses import dataclass
from functools import lru_cache
from math import ceil
import json, re

from ink import Sheet
from layout import fit, width
from frame import require
from spatial import surface
from consulting_icons import icon
from role_art import infer, paint


# Do not split a range, abbreviation, measure or paired punctuation merely to fill a line.
_TOKEN = re.compile(r'[约近超<>≤≥±]?\d[\d,.]*(?:[%％])?(?:[–—～~-]\d[\d,.]*[%％]?)?(?:万人|万件|亿元|万元|年|元|倍|天|人|小时|分钟|个百分点|个月|家|周)?|[A-Za-z]+[A-Za-z0-9.+/-]*|.',re.S)
_PAIRS = frozenset((
    '角色 语境 上下 下文 结果 业务 成本 管理 核算 目标 授权 责任 负责 人员 审批 权限 范围 智能 能体 '
    '机构 团队 产品 决策 指标 任务 收入 企业 部门 公司 机制 共享 岗位 判断 重构 跨职 职能 协同 组织 '
    '审查 质量 周期 开发 市场 运营 预算 执行 平台 交付 技术 方案 绩效 价值 投产 风险 产能 排期 投入 '
    '合作 服务 能力 时间 资源 条件 数据 使用 分工 系统 客户 需求 标准 合同 订单 整改 规划 审计 报告 '
    '考核 限制 渠道 保障 销售 重点 覆盖 生产 关键 调度 流程 模式 设计 材料 交易 费用 采购 环节 资本 '
    '投资 货款 试点 结算 售后 信息 建设 应用 资产 区域 经营 试验 升级 问题 异常 核心 回报 收益 研发 '
    '集团 纳入 总部 一线 扩张 处置 准入 交接 盈利 稳定 现金 门店 按期 分级 用户 跟进 清单 合规 梯队 '
    '配送 收款 偿付 定义 管控 归集 准则 统一 复用 释放 改善 效益 验收 重组 协调 监督 产出 一致 情况 '
    '投放 场景 办法 专业 具体 组合 匹配 数量 考察 达成 追责 赔付 赔偿 履约 分流 优先 价格 验证 排班 '
    '评估 约束 记录 领域 等级 交期 部署 对齐 触发 测量 报价 定价 逻辑 现场 节省 接管 '
).split())


@lru_cache(maxsize=2048)
def lines(value, room, size, bold=False, limit=2):
    """Fit whole words first. Balance short secondary labels without ellipses."""
    if not value:
        return ()
    if width(value,size,bold) <= room - 4:
        return (value,)
    if limit<2 or width(value,size,bold) > room*limit*1.04:
        raise ValueError('净宽不足，请提炼或重排：'+value[:45])
    parts=_TOKEN.findall(value)
    n=len(parts)
    allowed=[0]+[j for j in range(1,n) if parts[j][0] not in '，。、）】！？；”》％：)%,;】' and
                 parts[j-1][-1] not in '（《“【(、·' and not parts[j][0].isspace()]+[n]
    for count in range(2,limit+1):
        target=width(value,size,bold)/count
        @lru_cache(None)
        def search(i,remaining):
            if not remaining:
                return (0,()) if i==n else None
            best=None
            for j in ([n] if remaining==1 else allowed):
                if j<=i or n-j<remaining-1:
                    continue
                string=''.join(parts[i:j]).strip()
                if not string:continue
                a=width(string,size,bold)
                if a>room-4:break
                if len(string)==1:continue
                rest=search(j,remaining-1)
                if not rest:continue
                cost=((a-target)/max(target,1))**2
                if j<n:
                    if string[-1]+parts[j][0] in _PAIRS:cost+=2
                    if string[-1] in '，、；。':cost-=.16
                    if string[-1] in '在与和或由到将对及从为把的并':cost+=.33
                choice=(cost+rest[0],(string,)+rest[1])
                if best is None or choice[0]<best[0]:best=choice
            return best
        candidate=search(0,count)
        if candidate:return candidate[1]
    raise ValueError('无法完整换行，请精炼：'+value[:54])


@dataclass
class Block:
    text:tuple
    size:int
    bold:bool=False
    @property
    def pitch(self):return round(self.size*1.38)
    @property
    def h(self):return 0 if not self.text else self.size+(len(self.text)-1)*self.pitch
    @property
    def w(self):return max([width(t,self.size,self.bold) for t in self.text] or [0])


def block(v,w,z,floor=22,b=False,limit=2):
    if not v:return Block((),z,b)
    for n in range(1,limit+1):
        for q in range(z,floor-1,-1):
            try:return Block(lines(v,int(w),q,b,n),q,b)
            except ValueError:pass
    raise ValueError('保留完整条件时空间不足，请简化所属字段：'+v[:54])


def shades(s, name, side=False):
    dark=s.profile=='stage'
    colors=('#223C5A','#142F4A') if dark else (('#F9FAFB','#EBEFF2') if side else ('#F5F7FA','#ECEEF0'))
    return s.gradient(name,*colors,True)


class Canvas:
    def __init__(self,p,index,profile):
        self.s=s=Sheet(profile)
        self.page=p
        self.num=0
        self.regions=[]
        self.align=[]
        self.red=s.p['accent'] if profile!='strategy' else s.p['text']
        self.gray=s.p['muted']
        self.text=s.p['text']
        self.sub='#35404B' if profile=='ict' else self.text
        if profile!='bnc':
            s.p.update(baseline=105,lead=169)
        self.x=s.left
        self.w=s.right-s.left
        lead=block(p['lead'],self.w,30,26,False,2)
        s.header(f'{index:02d}','',p['title'],lead.text[0] if lead.text else None)
        self.y=s.p['lead']+36 if p['lead'] else max(157,s.p['baseline']+46)
        if len(lead.text)>1:
            # Reuse the font size of the longer line, keeping the heading untouched.
            s.g.find("text[@id='leadSentence']").set('font-size',str(lead.size))
            s.text(self.x,s.p['lead']+lead.pitch,lead.text[1],lead.size,id='leadContinuation')
            self.y+=lead.pitch
        self.bottom=s.bottom
        if p['foot']:
            c=block(p['foot'],self.w-3,19,18,False,2)
            if len(c.text)>1:self.bottom-=23

    def zone(self,name,box,visual=False,gradient=False):
        self.regions.append(dict(prefix=name,box=[round(i,2) for i in box],visual=visual,gradient=gradient))
        self.s.group(name)

    def textat(self,v,x,cy,z,b=False,anchor='middle',color=None,key=None):
        self.num+=1
        key=key or 'field'+str(self.num)
        self.s.text(x,cy+z*.34,v,z,color or self.text,b,anchor,id=key)
        if anchor=='middle':self.align.append([key,round(x,2)])
        return key

    def write(self,pack,x,top,anchor='middle',color=None):
        key='block'+str(self.num+1)
        for j,row in enumerate(pack.text):
            self.textat(row,x,top+pack.size/2+pack.pitch*j,pack.size,pack.bold,anchor,color,key+f'Line{j}')
        return top+pack.h

    def symbol(self,kind,x,y,size):
        icon(self.s,kind,x-size/2,y-size/2,size,focus=True)

    def footer(self):
        if self.page['foot']:
            self.s.group('_source')
            c=block(self.page['foot'],self.w-3,19,18,False,2)
            self.write(c,self.x,self.s.p['foot']-c.h+3,'start',self.gray)

    def data_band(self,compact):
        stats=self.page['stats']
        if not stats:return
        x,y,w=self.x,self.y,self.w
        n=len(stats)
        # Allocate the extra space to the long statistical population labels.
        pads=26 if compact else 36
        gap=28 if n<5 else 22
        inner=w-pads*2-(n-1)*gap
        line=None
        for z in (27,26,25,24,23):
            nsize=min(39,int(z*1.45))
            widths=[width(a['value'],nsize,True)+24+width(a['label'],z,True) for a in stats]
            if sum(widths)+n*4<=inner:
                line=(z,nsize,widths)
                break
        if line:
            z,nsize,widths=line
            height=89 if compact else 104
            surplus=(inner-sum(widths))/n
            stacks=None
        else:
            size=min([fit(t['value'],inner/n,39,25,True) for t in stats])
            stacks=[block(t['label'],inner/n,25,22,True) for t in stats]
            height=size+max(k.h for k in stacks)+34
        self.zone('survey',(x,y,w,height),gradient=True)
        self.s.box(x,y,w,height,shades(self.s,'surveyTone'))
        cursor=x+pads
        for i,a in enumerate(stats):
            self.s.group('surveyItem'+str(i))
            if line:
                at=cursor+surplus/2
                self.textat(a['value'],at,y+height/2,nsize,True,'start',self.red)
                self.textat(a['label'],at+width(a['value'],nsize,True)+24,y+height/2,z,True,'start')
                cursor+=widths[i]+surplus+gap
            else:
                at=cursor+inner/n/2
                self.textat(a['value'],at,y+13+size/2,size,True,color=self.red)
                self.write(stacks[i],at,y+size+22)
                cursor+=inner/n+gap
        self.y+=height+(19 if compact else 28)

    def terrace(self,compact):
        items=self.page['foundation']
        if not items:return
        n=len(items)
        x,w=self.x,self.w
        # Titles and first lines share two baselines across all columns.
        room=(w-188)/n
        ksize=40 if n>4 or compact else 46
        target=27 if n>4 or compact else 29
        target2=24 if n>4 or compact else 26
        parts=[]
        for item in items:
            reserve=ksize+12 if item['icon'] else 0
            title=block(item['title'],room-reserve-12,target,22,True)
            details=block(item['detail'],room-14,target2,22)
            parts.append((title,details,reserve,item['icon']))
        dh=max(p[1].h for p in parts)
        th=max(max(p[0].h for p in parts),ksize)
        pad=12 if compact else 20
        height=th+dh+2*pad+14+(16 if dh else 0)
        y=self.bottom-height
        self.zone('base',(x,y,w,height),gradient=True)
        surface(self.s,'terrace',x,y,w,height)
        for i,(title,details,reserve,kind) in enumerate(parts):
            self.s.group('basePart'+str(i))
            mx=x+94+room*(i+.5)
            mid=y+pad+th/2
            if kind:self.symbol(kind,mx-(title.w+reserve)/2+ksize/2,mid,ksize)
            self.write(title,mx+reserve/2,mid-title.h/2)
            self.write(details,mx,y+pad+th+16,color=self.sub)
        self.bottom=y-(15 if compact else 25)

    def restriction(self,box):
        p=self.page['constraint']
        if not p:return box
        x,y,w,h=box
        k=p.get('icon')
        # The icon belongs to the common rule, never to an arbitrary party.
        extra=68 if k else 0
        a=block(p['title'],w-extra-35,29,24,True,1)
        v=p['detail']
        b=block(v,w-56-extra-a.w-34,26,22) if v else Block((),24)
        mh=max(50 if k else 38,b.h,a.h)
        mid=y+h-12-mh/2
        available=a.w+extra+(34+b.w if v else 0)
        start=x+(w-available)/2
        self.zone('boundary',(x,mid-mh/2,w,mh))
        if k:self.symbol(k,start+25,mid,50)
        self.write(a,start+extra,mid-a.h/2,'start')
        self.write(b,start+extra+a.w+34,mid-b.h/2,'start',self.sub)
        return x,y,w,h-mh-30

    def case(self,box):
        p=self.page['case']
        x,y,w,h=box
        # An isolated outcome should not consume a tall, half-empty panel.
        cap=215+len(p['rows'])*75+105*bool(p['metric'])+112*bool(p['before'])+58*bool(p['note'])
        if h>cap:
            y+=(h-cap)/2
            h=cap
            box=(x,y,w,h)
        self.zone('case',box,gradient=True)
        self.s.box(x,y,w,h,shades(self.s,'storyTone',True))
        room=w-52
        for d in range(0,8,2):
            try:
                title=block(p['title'],room,33-d,26,True)
                note=block(p['note'],room,max(21,23-d),20)
                change=None
                extra=0
                if p['before']:
                    left,right=p['before'],p['after']
                    try:
                        z=fit(left+right,room-116,36-d,24,True)
                        change=(Block((left,),z,True),Block((right,),z,True))
                    except ValueError:
                        # Keep the arrow attached to both visible endpoints, even if they wrap.
                        ratio=width(left,26,True)/width(left+right,26,True)
                        share=max(.29,min(.71,ratio))
                        rail=room-113
                        fits=[]
                        for frac in (share,.5,.4,.6):
                            for z in range(29-d//2,21,-1):
                                try:
                                    a=Block(lines(left,int(rail*frac),z,True,2),z,True)
                                    b=Block(lines(right,int(rail*(1-frac)),z,True,2),z,True)
                                except ValueError:continue
                                splits=sum(u[-1]+v[0] in _PAIRS for k in (a,b) for u,v in zip(k.text,k.text[1:]))
                                fits.append((z-abs(len(a.text)-len(b.text))-5*splits,(a,b)))
                                if not splits:break
                        require(fits,'案例的前后两项需简化，若是分工请用case.rows')
                        change=max(fits,key=lambda v:v[0])[1]
                    extra=max(v.h for v in change)+12
                result=None
                if p['metric']:
                    desc,val=p['metric']
                    z=fit(val,room*.62,40-d,25,True)
                    dz=fit(desc,room-width(val,z,True)-24,31-d,22,True)
                    result=(desc,val,dz,z)
                    extra+=z
                data=[]
                if p['rows']:
                    rz=max(23,28-d)
                    lw=max(width(r[0],rz,True) for r in p['rows'])
                    require(lw<room*.52,'案例角色过长')
                    for role,detail in p['rows']:
                        data.append((role,block(detail,room-lw-29,max(22,26-d),22)))
                rowh=sum(max(r.h,rz) for _,r in data)+15*max(0,len(data)-1)
                total=title.h+extra+rowh+note.h
                units=2.6+1.28*bool(change)+1.38*bool(result)+1.26*bool(data)+.78*bool(note)-1
                space=(h-total)/units
                require(space>=12,'案例信息过密，缩短解释，保留适用范围、指标口径和必要证据')
                break
            except ValueError:
                if d==6:raise
        mx=x+w/2
        cursor=self.write(title,mx,y+space*.88)
        if change:
            self.s.group('caseTransition')
            left,right=change
            remaining=room-left.w-right.w
            arrow_space=min(158,remaining*.85)
            first=mx-(left.w+right.w+arrow_space)/2
            cursor+=space*1.28+6
            high=max(left.h,right.h)
            flow=self.s.flow()
            for tag,side,at in (('old',left,first+left.w/2),('new',right,2*mx-first-right.w/2)):
                count=len(self.s.g)
                self.write(side,at,cursor+(high-side.h)/2)
                flow.node(tag,*[t.get('id') for t in self.s.g[count:]])
            flow.send('old','new','状态变化')
            flow.draw()
            cursor+=high+6
        if data:
            cursor+=space*1.26
            rw=max(r.w for _,r in data)
            axis=mx-(rw-lw+29)/2
            for j,(who,r) in enumerate(data):
                self.s.group(f'caseRole{j}')
                self.textat(who,axis,cursor+rz/2,rz,True,'end')
                self.write(r,axis+29,cursor+(max(r.h,rz)-r.h)/2,'start',self.sub)
                cursor+=max(r.h,rz)+15
            cursor-=15
        if result:
            self.s.group('caseResult')
            desc,val,dz,z=result
            cursor+=space*1.38
            axis=mx+(width(desc,dz,True)-width(val,z,True))/2
            self.textat(desc,axis-12,cursor+z/2,dz,True,'end')
            self.textat(val,axis+12,cursor+z/2,z,True,'start',self.red)
            cursor+=z
        if note.text:
            self.s.group('caseLimit')
            self.write(note,mx,cursor+space*.78,color=self.gray)


    def focus(self,cx,cy,r):
        p=self.page
        self.s.group('logicCenter')
        surface(self.s,'hub',cx-r/2,cy-r/2,r,r)
        title=block(p['center'],r*.715,min(43,int(.142*r)+2),24,True)
        detail=block(p['centerDetail'],r*.72,25,22)
        hh=title.h+(detail.h+10 if detail.h else 0)
        require(hh<=r*.64,'中心概念过长，请把说明放到中心说明字段或主图标题')
        art=infer(p['center'])
        free=r*.68-hh-17
        graphic=min(free,r*.334) if art and free>=52 else 0
        top=cy-(hh+(graphic+17 if graphic else 0))/2
        if graphic:
            paint(self.s,art,cx+(.075*graphic if art=='target' else 0),top+graphic/2,
                  graphic*(1.45 if art!='target' else 1),graphic)
            top+=graphic+17
        self.write(title,cx,top)
        if detail.h:self.write(detail,cx,top+title.h+10,color=self.sub)

    def subjects(self,items,box,vertical,offset):
        x,y,w,h=box
        count=len(items)
        slot=h/count
        for row,it in enumerate(items):
            self.s.group('logicItem'+str(offset+row))
            art=it['art'] or infer(it['title'])
            icon_name=it['icon'] if not art else ''
            cy=y+slot*(row+.5)
            z=min(32,round(w/12)+4)
            if vertical and count==1:
                title=block(it['title'],w-7,max(29,z),25,True)
                detail=block(it['detail'],w-11,27,23)
                th=title.h+(detail.h+17 if detail.h else 0)
                image_h=min(202,slot-th-36,slot*.555) if art or icon_name else 0
                require(image_h>=53 or not (art or icon_name),'主体图空间不足')
                require(slot>=th+12,'主体文字空间不足')
                if icon_name:image_h=min(92,image_h)
                above=image_h+23 if image_h else 0
                top=cy-(above+th)/2
                mx=x+w/2
                if art:paint(self.s,art,mx,top+image_h/2,min(w*.79,image_h*1.72),image_h)
                if icon_name:self.symbol(icon_name,mx,top+image_h/2,image_h)
                self.write(title,mx,top+above)
                if detail.h:self.write(detail,mx,top+above+title.h+17,color=self.sub)
            else:
                reserve=0
                if art:reserve=min(.27*w,slot*1.14,151)
                elif icon_name:reserve=min(.17*w,slot*.65,69)
                gap=(17 if reserve else 0)
                available=w-reserve-gap-6
                title=block(it['title'],available,31 if slot>=138 else 27,23,True)
                detail=block(it['detail'],available,26 if slot>=138 else 24,22)
                th=title.h+(detail.h+12 if detail.h else 0)
                require(th<slot-12,'角色解释过长，请合并重复内容或切换布局')
                at=x+min(max(0,(available-max(title.w,detail.w))/2),w*.07)
                if art:paint(self.s,art,at+reserve/2,cy,reserve,min(slot*.8,119))
                if icon_name:self.symbol(icon_name,at+reserve/2,cy,reserve)
                self.write(title,at+reserve+gap,cy-th/2,'start')
                if detail.h:self.write(detail,at+reserve+gap,cy-th/2+title.h+12,'start',self.sub)

    def joint(self,box,items):
        """One measured shared outcome spans the row of equally weighted peers."""
        from logic_blocks import _columns, _pictures
        from spatial import _COLORS, _ramp
        x,y,w,h=box
        # Complete a coherent image row from recognised subjects only. A lone
        # auto-selected icon would imply that one of the peers was privileged.
        pics=_pictures(items)
        if not all(kind for kind,name in pics):
            proposal=[it if it['art'] or it['icon'] else
                      dict(it,art=infer(it['title']) or infer(it['detail'])) for it in items]
            if all(it['art'] or it['icon'] for it in proposal):
                items=proposal
            elif not any(it['art'] for it in items):
                items=[dict(it,icon='') for it in items]
        # Keep sparse captions visually attached to the canopy on a full page.
        inside=min(h,555 if any(kind for kind,name in _pictures(items)) else 395)
        y+=(h-inside)/2
        h=inside
        # Plan both rows first. Long shared conditions belong with the target,
        # not in one of the three columns or in a detached footnote.
        for z in (32,30,28,26):
            try:
                title=block(self.page['center'],w*.84,z+4,24,True)
                detail=block(self.page['centerDetail'],w*.85,z-4,22)
                used=title.h+(detail.h+8 if detail.h else 0)
                cap=max(used+18,min(h*.17,102))
                depth=min(52,h*.078)
                gap=cap+depth+8
                columns=_columns(self.s,'logic','compare',(x,y+gap,w,h-gap),items,z)
                break
            except ValueError as exc:
                last=exc
        else:raise last
        s=self.s
        s.group('logicCenter')
        a,b,_,_,t=_COLORS[s.profile]
        edge=min(w*.06,cap*.83)
        fill=_ramp(s,((0,t,.88),(1,b,1)),True)
        s.poly([(x+edge,y),(x+w-edge,y),(x+w,y+cap),(x,y+cap)],fill)
        # Soft, non-directional shoulders repeat at the actual column pitch.
        pitch=(w+min(z,w/(9*len(items))))/len(items)
        fill=_ramp(s,((0,b,1),(1,a,.16)),True)
        for i in range(len(items)):
            cx=x+w*.5+(i-(len(items)-1)/2)*pitch
            half=min(pitch*.42,w*.15)
            top=y+cap
            s.path(f'M{cx-half} {top} Q{cx} {top+2*depth} {cx+half} {top} Z',None,None,fill)
        cursor=self.write(title,x+w/2,y+(cap-used)/2)
        if detail.h:self.write(detail,x+w/2,cursor+8,color=self.sub)
        columns()

    def hub(self,box,alt):
        x,y,w,h=box
        items=self.page['items']
        n=len(items)
        cy=y+h/2
        if n==3 and not alt:
            self.joint(box,items)
        elif n>1 and not alt:
            cx=x+w/2
            size=min(402,h*.931,w*.25)
            require(size>=171,'中心环空间不足')
            wings=min(w*.386,size*1.68)
            height=min(wings*.50,size*.80)
            surface(self.s,'wings',cx-wings/2,cy-height/2,wings,height)
            self.focus(cx,cy,size)
            count=ceil(n/2)
            side=(w-wings)/2-12
            self.subjects(items[:count],(x,y,side,h),True,0)
            self.subjects(items[count:],(x+w-side,y,side,h),True,count)
        else:
            # The hub provides scope. A face expands to the supported set, with no arrowhead.
            size=min(h*.808,w*.294,368)
            require(size>=174,'没有足够的中心展示空间')
            gap=min(w*.115,158)
            start=x+size+gap+37
            available=w+x-start
            rows=ceil(n/2) if available>880 and n>=4 else n
            surface(self.s,'spread',x+size+12,cy-h*.44,gap,h*.88,direction='right')
            self.focus(x+size/2+3,cy,size)
            if rows==n:
                self.subjects(items,(start,y,available,h),False,0)
            else:
                col=(available-23)/2
                self.subjects(items[:rows],(start,y,col,h),False,0)
                self.subjects(items[rows:],(start+col+23,y,col,h),False,rows)

    def diagram(self,box,alt):
        p=self.page
        x,y,w,h=self.restriction(box)
        self.zone('logic',(x,y,w,h),True,True)
        if p['heading']:
            pack=block(p['heading'],w-22,37,27,True)
            # A short destination in a transition heading is the focal term.
            words=re.fullmatch(r'(.+?(?:走向|转向|转为|升级为))(.+)',p['heading'])
            if len(pack.text)==1 and words and self.s.profile=='ict':
                a,b=words.groups()
                start=x+(w-pack.w)/2
                self.textat(a,start,y+6+pack.h/2,pack.size,True,'start')
                self.textat(b,start+width(a,pack.size,True)+3,y+6+pack.h/2,pack.size,True,'start',self.red)
            else:self.write(pack,x+w/2,y+6)
            dh=pack.h+25
            y+=dh
            h-=dh
        if p['mode']=='hub':
            self.hub((x,y,w,h),alt)
            return
        if p['centerDetail']:
            pack=block(p['centerDetail'],w-30,26,22)
            self.s.group('logicContext')
            self.write(pack,x+w/2,y+6,color=self.sub)
            y+=pack.h+22
            h-=pack.h+22
        from logic_blocks import paint as logic
        logic(self.s,p['mode'],(x,y,w,h),p['center'],p['items'],alt)

    def scene(self,alt,split,compact):
        p=self.page
        self.data_band(compact)
        self.terrace(compact)
        w=self.w
        x,y,h=self.x,self.y,self.bottom-self.y
        gap=34 if compact else 41
        require(h>198,'主图空间不足，先检查重复信息和过长的案例说明')
        story=p['case']
        if story:
            sw=round(w*split)
            w-=sw+gap
            origin=x+w+gap
            self.case((origin,y,sw,h))
        self.diagram((x,y,w,h),alt)
        self.footer()
        for g in list(self.s.root):
            if g.tag=='g' and len(g)==0:self.s.root.remove(g)

        texts=[p['heading'],p['center'],p['centerDetail']]
        for item in p['items']+p['foundation']+([p['constraint']] if p['constraint'] else []):
            texts.extend(item.get(k,'') for k in ('title','detail','value','op'))
        if story:
            texts.extend(story[k] for k in ('title','before','after','note'))
            texts.extend(story['metric'])
            for row in story['rows']:texts.extend(row)
        for pair in p['stats']:texts.extend([pair['value'],pair['label']])
        for el in self.s.root.iter('text'):
            if el.get('text-anchor')=='middle' and not el.get('id'):
                self.num+=1
                el.set('id','autoArt'+str(self.num))
        seen={a[0] for a in self.align}
        for el in self.s.root.iter('text'):
            if el.get('text-anchor')=='middle' and el.get('id') not in seen:
                self.align.append([el.get('id'),float(el.get('x'))])
        # Bind the original fields to their visible recipient, not simply to the slide.
        owners={'_heading':[p['title'],p['lead']], 'logic':[p['heading']],
                'logicCenter':[p['center']],'_source':[p['foot']]}
        owners['logicCenter' if p['mode']=='hub' else 'logicContext'] = (
            ([p['center']] if p['mode']=='hub' else [])+[p['centerDetail']])
        for seq,key in [('items','logicItem'),('stats','surveyItem'),('foundation','basePart')]:
            for i,row in enumerate(p[seq]):
                owners[key+str(i)]=[row.get(k) for k in ('title','detail','label','value')]
        if p['constraint']:
            owners['boundary']=[p['constraint'][k] for k in ('title','detail')]
        if story:
            owners.update(case=[story['title']],caseLimit=[story['note']],caseResult=story['metric'],
                          caseTransition=[story['before'],story['after']])
            for i,row in enumerate(story['rows']):owners['caseRole'+str(i)]=row
        owners={k:list(filter(None,values)) for k,values in owners.items() if any(values)}
        spec=dict(mode=p['mode'],items=len(p['items']),regions=self.regions,owners=owners,
                  texts=[t for t in texts if t],align=self.align,heading=p['title'],source=p['foot'])
        self.s.root.set('data-brief',json.dumps(spec,ensure_ascii=False,separators=(',',':')))
        return ET.tostring(self.s.root,encoding='utf-8')


def variants(p,index,profile,check,report):
    """Try different role layouts and evidence footprints. Never trim a fact to make it fit."""
    from public_design import confirm_body
    results=[]
    report['attempts']=[]
    failed=[]
    rich=p['case'] and (len(p['case']['rows'])>3 or any(len(b)>22 for _,b in p['case']['rows']))
    fractions=(.397,.357,.425,.315) if rich else (.353,.389,.316,.418)
    if not p['case']:fractions=(0,)
    for alt in (False,True):
        for compact in (False,True):
            for f in fractions:
                trial=dict(alternative=alt,compact=compact,caseWidth=f)
                try:
                    svg=Canvas(p,index,profile).scene(alt,f,compact)
                    if svg in results:continue
                    confirm_body(svg,p['keep'])
                    check(svg)
                except ValueError as exc:
                    trial['issue']=str(exc)[:240]
                    failed.append(trial['issue'])
                    report['attempts'].append(trial)
                    continue
                trial['candidate']='AB'[len(results)]
                report['attempts'].append(trial)
                results.append(svg)
                break
            else:continue
            break
    if not results:
        raise ValueError('完整保留事实时无法排版。'+' / '.join(list(dict.fromkeys(failed))[:4]))
    # A deeply constrained slide may have only one viable reading. Never pad with clones.
    if len(results)==1:
        report['notice']='仅一案满足当前空间和证据要求'
    return results
