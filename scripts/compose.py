"""Structured, editable comparisons and serial phases. Use Sheet for custom diagrams."""
from xml.etree import ElementTree as ET
from frame import require
from ink import Sheet
from layout import width, wrap
from row_diagrams import _balanced, draw_evidence


def _line(value):
    require(isinstance(value,str) and value.strip() and not any(ord(c)<32 for c in value),
            '标题、列名和单元格必须为非空单行字符串。请在数值旁标明单位。')
    return value


def _table(page):
    cols, rows = page['columns'], page['rows']
    require(isinstance(cols,list) and isinstance(rows,list) and len(cols)>=2 and rows and
            all(isinstance(row,list) and len(row)==len(cols) for row in rows),
            'columns 每项为一列，各行必须等长，首列放对象名称。')
    return [[_line(c) for c in row] for row in [cols,*rows]]


def _widths(data, space, horizontal):
    """Reserve label width first, distribute remaining room using content width."""
    demand=[max(width(t,29,True) for t in col) for col in zip(*data)]
    if horizontal:
        key=max(198,min(390,demand[0]*1.14+60))
        return [key]+[(space-key)/(len(demand)-1)]*(len(demand)-1)
    weights=[max(122,min(1400,w))**.62 for w in demand]
    return [space*w/sum(weights) for w in weights]


def _plan(data, sizes, height, arrows):
    for base in (30,28,26,24):
        rows=[]
        for i,row in enumerate(data):
            lines=[]
            for j,(cell,w) in enumerate(zip(row,sizes)):
                bold=i==0 or j==0
                size=base+(2 if i==0 else 0)
                pad=88 if arrows and not i and j else 52
                try:
                    lines.append((_balanced(cell,w-pad,size,bold),size))
                except ValueError:
                    break
            if len(lines)!=len(row): break
            h=max(len(t)*z*1.40 for t,z in lines)+33
            rows.append((lines,h))
        if len(rows)==len(data) and sum(h for _,h in rows)<=height:
            gap=height-sum(h for _,h in rows)
            # Give multiline rows their share without turning labels into large cards.
            return [(row,h+gap*(h**.5)/sum(v**.5 for _,v in rows)) for row,h in rows]
    raise ValueError('当前方向放不下完整文字。请调换行列、分开独立问题或使用Sheet重排。')


def draw(page, number, profile, alternate=False):
    data=_table(page)
    kind=page.get('kind','compare')
    require(kind in ('matrix','compare','sequence'),'kind 仅支持 matrix、compare、sequence。其他关系请用 Sheet。')
    require(kind!='sequence' or len(data)>2,'连续阶段至少需要两个环节。')
    horizontal=(kind!='matrix')!=alternate
    focus=page.get('focus')
    require(focus is None or type(focus) is int and 0<=focus<len(data)-1,'focus 为从零开始的行序号。')
    s=Sheet(profile)
    p=s.p
    s.header(f'{number:02d}',page.get('topic',''),_line(page['title']),page.get('lead'))
    space=s.right-s.left
    note=page.get('note')
    tail=wrap(_line(note),space-84,28,True,limit=3) if note else []
    reserved=(58+len(tail)*41) if tail else 0
    if kind=='matrix' or not draw_evidence(s,data,kind,focus,page.get('icons'),alternate,s.bottom-s.top-reserved):
        # Retain the explicit lookup mode and the original dense input fallback.
        if horizontal:
            data=list(zip(*data))
        widths=_widths(data,space,horizontal)
        arrows=kind=='sequence' and horizontal and len(data[0])>2
        plan=_plan(data,widths,s.bottom-s.top-reserved,arrows)
        y=s.top
        for i,(row,h) in enumerate(plan):
            s.group('axis' if i==0 else f'strip{i}')
            x=s.left
            if not i and not arrows:
                s.box(x,y,space,h-5,p['tone'])
            elif i>0 and i%2==0:
                s.box(x,y,space,h-4,p['tone'])
            for j,((lines,z),w) in enumerate(zip(row,widths)):
                if not i and arrows and j:
                    cut=26 if j<len(widths)-1 else 0
                    b=x+w-6
                    mid=y+(h-5)/2
                    s.poly([(x,y),(b-cut,y),(b,mid),(b-cut,y+h-5),(x,y+h-5),
                            (x+(26 if j>1 else 0),mid)],p['tone'])
                emph=focus is not None and (j if horizontal else i)==focus+1 and (
                      (not i if horizontal else not j) or len(lines)==1 and len(lines[0])<=10)
                ink=p['highlight'] if emph else p['text']
                bold=not i or not j or emph
                center=horizontal and (i==0 or j==0 or all(len(parts)==1 for parts,_ in row))
                tx=x+w/2 if center else x+21
                for k,part in enumerate(lines):
                    ty=y+(h-5)/2+z*(.345+1.4*(k-(len(lines)-1)/2))
                    a,b=(j,i) if horizontal else (i,j)
                    s.text(tx,ty,part,z,ink,bold,'middle' if center else 'start',id=f'r{a}c{b}l{k}')
                x+=w
            y+=h
    if tail:
        s.group('boundary')
        offset=s.bottom-reserved+17
        s.box(s.left,offset,space,reserved-17,p['tone'])
        for i,t in enumerate(tail):
            s.text(960,offset+31+41*i+18,t,28,p['text'],True,'middle',id=f'note{i}')
    if page.get('foot'):
        s.foot(_line(page['foot']))
    return ET.tostring(s.root,encoding='utf-8')


def diagram(page, number, profile, key='draw'):
    """A closed data vocabulary. Inputs cannot import modules or invoke arbitrary methods."""
    from office_art import symbol, share, phases
    from spatial import surface
    from consulting_icons import icon
    from business import heading, layer, table, metric
    from cycle_bands import cycle
    from technical import equipment, subject
    s=Sheet(profile)
    s.root.set('data-diagram',page.get('relation') or '主图与佐证')
    s.header(f'{number:02d}',page.get('topic',''),_line(page['title']),page.get('lead'))
    actions={'text':s.text,'box':s.box,'paragraph':s.paragraph,'label':s.label,'dot':s.dot,
             'oval':s.oval,'poly':s.poly,'path':s.path,'line':s.line}
    special=dict(surface=surface,icon=icon,symbol=symbol,share=share,phases=phases,heading=heading,layer=layer,table=table,
                 metric=metric,cycle=cycle,equipment=equipment,subject=subject)
    flow=None
    def apply():
        if flow and flow.spec['edges']:
            flow.draw()
        elif flow and flow.spec['nodes']:
            raise ValueError('无交接关系请用普通文字或对照，避免流程节点悬空。')
    rows=page[key]
    require(isinstance(rows,list) and 0<len(rows)<4000,'draw 需要有内容的命令数组')
    for i,row in enumerate(rows,1):
        require(isinstance(row,list) and len(row)>1,'每条绘图指令均需名称与参数')
        name,*args=row
        kwargs=args.pop() if isinstance(args[-1],dict) else {}
        try:
            if name=='group':
                apply()
                require(not args[0].startswith('_'),'以下划线开头的组名仅供系统图层使用')
                s.group(*args)
                flow=s.flow()
                continue
            require(flow is not None,'draw 首项应为 group')
            if name=='node':
                tag,x,y,who,what=args
                s.text(x,y-12,who,31,b=True,a='middle',id=tag)
                s.text(x,y+36,what,27,a='middle',id=tag+'Task')
                flow.node(tag,tag,tag+'Task')
            elif name in ('send','split','merge','back'):
                getattr(flow,name)(*args,**kwargs)
            elif name in special:
                special[name](s,*args,**kwargs)
            elif name in actions:
                actions[name](*args,**kwargs)
            else:raise ValueError('未知指令 '+str(name))
        except (TypeError,ValueError,KeyError) as exc:
            raise ValueError(f'{key} 第{i}项 {name} {exc}') from exc
    apply()
    if page.get('foot'):s.foot(_line(page['foot']))
    return ET.tostring(s.root,encoding='utf-8')
