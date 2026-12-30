"""Four compositions derived from the evidence in assets/cases. Not page templates."""
from business import heading,finishes,changes
from layout import width
from technical import subject,equipment
from office_art import symbol,neutral,share,support,phases,arrowhead

K='#202020';R='#C7000B';G='#484848';W='#FFFFFF';F='#F2F2F2'

def tx(s,x,y,t,z=28,c=K,b=False,a='middle',key=None):
    return s.text(x,y,t,z,c,b,a,id=key)

def phrase(s,x,y,parts,z=28,align='start',ink=K):
    """Inline focus with ordinary Chinese unit and subject. No standalone KPI tile."""
    def spec(p):
        if type(p)==str:return p,z,ink,False
        return p[0],p[1] if len(p)>1 else z+6,p[2] if len(p)>2 else R,True
    runs=[spec(p) for p in parts]
    import re
    def gap(t,size):
        return .26*size*len(re.findall(r'(?<=[一-鿿])(?=[A-Za-z0-9])|(?<=[A-Za-z0-9])(?=[一-鿿])',t))
    widths=[width(t,j,b)+gap(t,j) for t,j,_,b in runs]
    if align=='middle':x-=sum(widths)/2
    for (t,j,c,b),w in zip(runs,widths):
        tx(s,x,y,t,j,c,b,'start')
        x+=w

def field(s,x,y,w,h,title,z=32):
    top=heading(s,x,y,w,title,'roof',z)
    s.box(x,top,w,h-(top-y),finishes(s)['field'])
    return top

def wedge(s,x,y,w,h,down=False,hue='across'):
    # Solid tapered arrow, only used for a transfer of evidence or an actual step.
    if down:pts=[(x-w*.29,y),(x+w*.29,y),(x+w*.29,y+h*.51),(x+w*.5,y+h*.51),(x,y+h),(x-w*.5,y+h*.51),(x-w*.29,y+h*.51)]
    else:pts=[(x,y-h*.25),(x+w*.63,y-h*.25),(x+w*.63,y-h*.5),(x+w,y),(x+w*.63,y+h*.5),(x+w*.63,y+h*.25),(x,y+h*.25)]
    s.poly(pts,finishes(s)[hue])

def revenue(s,c,alt=False):
    data=changes(c['rows'],c['totals'])
    def amount(v,signed=False):
        return format(v/100,'+,.2f' if signed else ',.2f').replace('-','−')
    rows=[(n,amount(a),amount(b),amount(d,True),format(d/a*100,'+.1f').replace('-','−')+'%') for n,a,b,d in data]
    plus=sum(d for *_,d in data[:-1] if d>0)
    minus=-sum(d for *_,d in data[:-1] if d<0)
    gp=amount(plus);loss=amount(minus);net=amount(plus-minus)
    offset=f'{minus/plus*100:.1f}%';top=f'{data[0][3]/plus*100:.1f}%';dec=f'{-data[5][3]/minus*100:.1f}%'
    s.group('reconcile');t=finishes(s)
    glyphs=['car','radio','energy','phone','cloud','more']
    if not alt:
        field(s,88,231,1090,744,'六项业务销售收入及同比变化（亿元）')
        field(s,1220,231,612,744,'两项业务减收抵消过半增量')
        for x,v,a in zip([183,617,798,979,1147],['业务','2024年','2025年','同比增减','同比增幅'],['start']+['end']*4):
            tx(s,x,359,v,27,G,True,a)
        for i,row in enumerate(rows):
            y=438+81*i
            if i==6:y+=10
            if i%2==0:s.box(105,y-49,1056,70,W if i!=6 else '#EDEDED')
            if i<6:symbol(s,glyphs[i],141,y-11,44)
            for j,(x,value) in enumerate(zip([183,617,798,979,1147],row)):
                focus=(i,j) in ((0,3),(5,3),(6,3),(6,4))
                tx(s,x,y,value,32 if focus else 29,R if focus else K,i==6 or focus or j==3,'end' if j else 'start',f'cell{i}x{j}')
        # A single share of a disclosed base. Both sums stay next to the ring.
        share(s,1370,486,110,minus,plus,.14)
        tx(s,1370,482,offset,38,R,True)
        tx(s,1370,527,'抵消比例',26,K,True)
        for j,(cap,n) in enumerate([('四项业务合计增收',gp),('两项业务合计减收',loss)]):
            h=388+j*146
            tx(s,1660,h,cap,29,K,True)
            phrase(s,1660,h+59,[(n,36,K),'亿元'],26,'middle')
        phrase(s,1526,686,['智能汽车解决方案占增收额的',(top,32),'。'],27,'middle')
        phrase(s,1526,748,['其他业务占减收额的',(dec,32,K),'。'],27,'middle')
        support(s,1220,807,612,147,54)
        phrase(s,1526,875,[('公司净增收　',29,K),(net,36),'亿元'],27,'middle')
        phrase(s,1526,925,['相当于上年销售收入的',('2.2%',29,K)],26,'middle')
        tests=[['y',['cell'+str(i)+'x3' for i in range(7)],65],['row',['cell0x0','cell0x3','cell0x4'],10],['x',['cell6x'+str(i) for i in range(5)],110]]
    else:
        for j,(x,label,v) in enumerate(zip([273,732,1188,1647],['2024年销售收入','四项业务增收','两项业务减收','2025年销售收入'],[rows[-1][1],gp,loss,rows[-1][2]])):
            tx(s,x,280,label,29,K,True);phrase(s,x,344,[(v,37,R if j==3 else K),'亿元'],27,'middle')
            if j!=3:tx(s,x+229,320,'+−='[j],41,G,True)
        s.box(88,377,1744,513,F)
        for x,w,cap in [(102,251,'单位为亿元'),(367,928,'收入增长的业务'),(1309,509,'收入下降的业务')]:
            s.box(x,388,w,63,t['silver']);tx(s,x+w/2,429,cap,29,K,True)
        xs=[500,744,964,1174,1426,1687]
        for i,k in enumerate(['业务','2024年','2025年','同比增减','同比增幅']):
            y=550+i*76
            if i==0:
                for x,sym in zip(xs,glyphs):symbol(s,sym,x,487,43)
            if i%2:s.box(110,y-46,1700,66,W)
            tx(s,227,y,k,27,G,True)
            for j,x in enumerate(xs):
                red=i==3 and j in (0,5)
                value=rows[j][i]
                tx(s,x,y,value,26 if not i else 33 if red else 29,R if red else K,i in (0,3))
        phrase(s,960,956,['公司收入净增',(net,36),'亿元，同比增长',('2.2%',34),'。两项减收共抵消四项增收额的',(offset,34),'。'],29,'middle')
        tests=[]
    return 'matrix',tests,['reconcile']


def inspection(s,c,alt=False):
    s.group('modelUse');t=finishes(s)
    tasks=[('board','电路板组件'),('carton','产品包装'),('frame','结构件')]
    if not alt:
        # Three different application models depend on the same foundational model.
        tx(s,570,279,'一个基础模型支持三类质检任务',32,K,True)
        u=neutral(s)
        s.box(88,314,965,653,u['fade'])
        for i,((kind,value),x) in enumerate(zip(tasks,[261,570,879])):
            subject(s,kind,x,414,1.13)
            tx(s,x,545,value,29,K,True,key='task'+str(i))
            s.poly([(x-68,642),(x-31,593),(x-57,593),(x,560),(x+57,593),(x+31,593),(x+68,642)],u['push'])
        s.box(111,641,919,90,u['silver'])
        phrase(s,570,697,['用',('数百张',35),'新产线图像微调，适配具体检测任务'],29,'middle')
        support(s,111,733,919,64,65)
        s.box(111,797,919,171,t['field'])
        subject(s,'model',300,864,1.10)
        tx(s,705,849,'质检基础模型',32,K,True,key='core')
        phrase(s,705,912,['用华为制造部门的',('20多万张',35),'图像训练'],27,'middle')
        symbol(s,'camera',1216,268,50)
        tx(s,1508,279,'一家电子企业的质检应用成效',32,K,True)
        for i,(key,value,detail) in enumerate([
                ('过检率','3%','合格品被误判为不合格'),
                ('漏检率','0.3%','不合格品被误判为合格')]):
            y=379+i*98
            s.box(1102,y-65,730,96,u['soft'])
            tx(s,1193,y,key,29,K,True)
            phrase(s,1380,y,['低于',(value,36)],27,'middle')
            tx(s,1652,y,detail,26)
        tx(s,1467,560,'案例未披露样本量和检测周期，结果仅适用于该企业。',25,G)
        symbol(s,'timer',1216,641,50)
        tx(s,1508,652,'模型训练与流程编排分别计时',32,K,True)
        for j,(k,v,b) in enumerate([('动作识别模型训练','1.5','小时'),('质检流程编排','30','分钟')]):
            y=751+98*j
            s.box(1102,y-65,730,96,u['soft'])
            tx(s,1172,y,k,29,K,True,'start');phrase(s,1655,y,[(v,36),b],28,'middle')
        tx(s,1467,933,'演讲另列这两项用时，未披露完整上线周期。',25,G)
        tests=[['x',['task0','task1','task2'],275],['row',['task0','task1','task2'],4],['y',['task1','数百张','core','20多万张'],46],['y',['过检率','漏检率','动作识别模型训练','质检流程编排'],72]]
    else:
        phases(s,88,235,1753,['训练基础模型','用产线样本微调','适配专业质检任务'],['assembly','flow','camera'],1)
        subject(s,'samples',208,446,.96);subject(s,'model',468,450,.80)
        arrowhead(s,336,449,42,45,'red')
        subject(s,'lineSample',962,440,1.15)
        for (kind,v),x in zip(tasks,[1358,1541,1739]):
            subject(s,kind,x,450,.77);tx(s,x,560,v,25,K,True)
        phrase(s,350,560,['华为制造部门提供',('20多万张',34),'图像'],27,'middle')
        phrase(s,951,560,['新产线提供',('数百张',34),'图像'],27,'middle')
        support(s,88,603,1744,61,64)
        s.box(88,664,1744,293,t['field'])
        tx(s,960,646,'检测效果与分项用时',30,K,True)
        for j,(cap,a,b,u) in enumerate([('案例效果',['过检率低于',('3%',34)],['漏检率低于',('0.3%',34)],'仅为一家电子企业结果，未披露样本量和周期。'),('实施用时',['动作识别模型训练',('1.5',34),'小时'],['质检流程编排',('30',34),'分钟'],'演讲另列两项用时，未披露完整上线周期。')]):
            y=762+j*119
            symbol(s,['camera','timer'][j],140,y-11,45)
            tx(s,246,y,cap,29,K,True)
            phrase(s,534,y,a,28,'middle');phrase(s,949,y,b,28,'middle')
            tx(s,1222,y,u,25,G,False,'start')
        tests=[]
    return 'branch',tests,['modelUse']


def network(s,c,alt=False):
    s.group('access');t=finishes(s)
    nodes=[
        ('home','家庭网关','接收光功率','收光功率是否低于门限？'),
        ('split','光分路器（无源）','关联同端口用户告警','是否有多户同时告警？'),
        ('olt','局端设备','端口状态','报障时端口是否掉线？'),
        ('switch','汇聚交换机','上联流量','流量变化与报障是否同步？')]
    roles=[
        ('智能体只读调查','提交候选原因和对应证据','证据不足时标记待核'),
        ('工程师复核','补充核查，复核候选原因','决定是否发起变更'),
        ('授权工程师审批','审核变更申请','获批后按现行流程执行')]
    if not alt:
        s.box(88,233,1744,401,t['field'])
        xs=[436,824,1212,1600]
        # Lead to a single output of the passive splitter. Its other branches stay free.
        for j,d in enumerate(['M 516 354 C 603 354 613 329 704 329',
                             'M 944 345 C 1011 345 1036 364 1120 364',
                             'M 1315 349 C 1380 349 1424 358 1500 358']):
            s.path(d,'#74889B',6,id='fiber'+str(j))
        for j,((k,dev,what,q),x) in enumerate(zip(nodes,xs)):
            equipment(s,k,x,345,1.06)
            tx(s,x,458,dev,30,K,True,key='device'+str(j))
            tx(s,x,530,what,29,K,True,key='query'+str(j))
            tx(s,x,589,q,26,K,False,key='issue'+str(j))
        for i,(y,v) in enumerate([(380,'接入链路'),(530,'只读查询'),(589,'核查问题')]):
            tx(s,191,y,v,28,G,True)
        s.box(88,628,1744,76,t['silver'])
        phrase(s,960,677,[('告警关联',28,K),'　根据资源台账找出共用同一局端接入端口的用户，再比对告警记录中的发生时间。'],26,'middle')
        for j,(title,line1,line2) in enumerate(roles):
            x=[364,960,1556][j]
            symbol(s,['assess','engineer','permit'][j],x-18-15.5*len(title),767,49)
            tx(s,x+24,779,title,31,R,True,key='role'+str(j))
            tx(s,x,836,line1,27);tx(s,x,882,line2,27)
            if j!=2:arrowhead(s,x+296,823,62,54)
            if j==1:tx(s,x+296,772,'需变更时',24,G,True)
        phrase(s,960,969,[('操作限制',28,K),'　智能体不得修改配置或重启设备。单项异常只能作为线索，不能直接认定故障原因。'],26,'middle')
        tests=[['row',['device'+str(i) for i in range(4)],5],['x',['role0','role1','role2'],470]]
        for i in range(4):tests.append(['column',['device'+str(i),'query'+str(i),'issue'+str(i)],18])
    else:
        field(s,88,232,995,747,'从用户侧到网络侧逐段排查')
        field(s,1124,232,708,747,'谁能调查、确认和审批')
        for j,d in enumerate(['M 211 409 C 211 446 195.04 441 195.04 484',
                             'M 210 576 C 210 597 204 601 204 630',
                             'M 212 695 C 212 724 207 745 207 783']):
            s.path(d,'#74889B',5,id='uplink'+str(j))
        for j,(k,dev,what,q) in enumerate(nodes):
            y=386+135*j
            equipment(s,'splitV' if j==1 else k,210,y+9,.68)
            tx(s,428,y+9,dev,27,K,True)
            tx(s,808,y-10,what,29,K,True)
            tx(s,808,y+37,q,26)
        tx(s,587,909,'光分路器为无源设备，需通过资源台账识别同端口用户，',25,G)
        tx(s,587,952,'再比对告警记录，不能直接向分路器读取告警。',25,G)
        for j,(title,l1,l2) in enumerate(roles):
            y=357+185*j
            s.dot(1244,y+37,56,neutral(s)['top'])
            symbol(s,['assess','engineer','permit'][j],1244,y+36,54)
            tx(s,1342,y,title,31,R,True,'start')
            tx(s,1342,y+49,l1,27,K,False,'start')
            tx(s,1342,y+95,l2,27,K,False,'start')
            if j!=2:wedge(s,1244,y+103,63,44,True,'down')
            if j==1:tx(s,1353,y+136,'需变更时',24,G,True,'start')
        support(s,1124,866,708,98,44)
        tx(s,1478,929,'智能体不得修改配置或重启设备。',28,K,True)
        tests=[]
    return 'network',tests,['access']


def orders(s,c,alt=False):
    s.group('orderReview');t=finishes(s)
    names=['需求确认','备料','装配','验收']
    before=['2天','8天','5天','3天','18天']
    after=['1天','9天','3天','3天','16天']
    delta=['缩短1天','增加1天','缩短2天','持平','净缩短2天']
    if not alt:
        tx(s,88,261,'虚构的设备订单试点，试点前后各100笔完整同类订单。四个环节串行，耗时无重叠。',26,G,False,'start')
        xs=phases(s,318,296,1216,names,['order','parts','assembly','accept'],1,84,'phase')+[1678]
        tx(s,206,351,'每笔平均耗时',29,K,True)
        s.box(1535,296,297,84,t['silver'])
        symbol(s,'timer',1604,338,46)
        tx(s,1706,349,'交付周期',30,K,True)
        for i,(label,vals) in enumerate(zip(['试点前','试点后','耗时变化'],[before,after,delta])):
            y=443+i*86
            if i!=1:s.box(88,y-56,1744,80,F)
            tx(s,208,y,label,29,K,True)
            for j,(x,v) in enumerate(zip(xs,vals)):
                emphasis=j==1 and i>0
                tx(s,x,y,v,35 if emphasis or (j==4 and i==2) else 30,R if emphasis else K,j==4 or i==2,key=f'stage{i}x{j}')
        support(s,88,662,1744,77,61)
        tx(s,960,711,'需求确认和装配合计缩短3天，备料多用1天，验收用时不变。',28,K,True)
        s.box(88,739,1744,242,t['field'])
        tx(s,480,816,'缩短交付周期，建议优先排查备料',30,R,True)
        phrase(s,480,873,['备料耗时最长，占总周期的',('56.25%',35),'（9天／16天）。'],26,'middle')
        tx(s,480,930,'仅备料用时增加。客户尚未给出下一轮改善目标。',25,G)
        tx(s,1330,816,'提高按期率，建议逐笔核查14笔逾期订单',30,K,True)
        tx(s,1330,873,'按期交付率由82%（82笔）升至86%（86笔），提高4个百分点。',26,K,False)
        tx(s,1330,930,'客户未披露逾期原因，不能认定备料导致逾期。',26,G)
        tests=[['x',names,260],['row',['stage2x'+str(i) for i in range(5)],9]]
        for i in range(len(names)):tests.append(['column',['phase'+str(i)]+['stage'+str(j)+'x'+str(i) for j in range(3)],8])
    else:
        field(s,88,232,860,744,'各环节对平均交付周期的影响')
        for x,v in zip([252,435,611,810],['串行环节','试点前','试点后','变化']):
            tx(s,x,365,v,27,G,True)
        for i,n in enumerate(names+['交付周期']):
            y=453+i*89
            if i==1 or i==4:s.box(104,y-54,828,79,W if i==1 else F)
            symbol(s,['order','parts','assembly','accept','timer'][i],147,y-11,46,R if i==1 else G)
            for j,(x,v) in enumerate(zip([252,435,611,810],[n,before[i],after[i],delta[i]])):
                tx(s,x,y,v,30 if j<3 else 28,R if i==1 else K,j==0 or i in (1,4))
        tx(s,518,899,'四个环节串行，耗时无重叠。',26,G)
        tx(s,518,949,'虚构的设备订单试点，前后各100笔完整同类订单。',25,G)
        for j,(cap,lines) in enumerate([
            ('哪些环节带动周期缩短？',['需求确认和装配合计缩短3天，备料多用1天。','验收用时持平，平均交付周期由18天降至16天。']),
            ('若要继续提速，建议优先排查备料',['备料占试点后总周期的56.25%（9天／16天）。','客户尚未给出下一轮改善目标。']),
            ('若要提升按期率，建议逐笔核查14笔逾期订单',['按期交付从82笔（82%）增至86笔（86%），','按期率提高4个百分点。客户未披露逾期原因，','不能认定备料导致逾期。'])]):
            y=286+239*j
            s.box(994,y-49,838,211 if j!=2 else 259,t['field'])
            tx(s,1413,y,cap,31,R,True)
            for k,v in enumerate(lines):tx(s,1413,y+66+k*53,v,27)
        tests=[]
    return 'path',tests,['orderReview']
