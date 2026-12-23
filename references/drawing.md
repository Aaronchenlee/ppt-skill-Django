# 绘图接口与算例

按[运行说明](portable.md)选择环境。完整双案检测需要增强依赖，使用内置渲染时无需安装额外程序。以下为增强环境中的POSIX命令示例。仅有标准库时使用 `python -X utf8 "S/scripts/ppt.py" preview A.svg B.svg -o candidates`，JSON输入直接用make。无需安装额外命令行工具。指定微软雅黑或Arial时先查目标环境是否安装，缺失时说明预览替代字体，原生版换回后重测。全部业务文件放在新的工作目录。S为本技能根目录。默认用浅色ict。旧版带分割线的样式和按长度编码数字的接口已停止绘制。

```bash
export PYTHONPATH="$S/scripts:$PYTHONPATH"
python3 "$S/scripts/catalog.py" --huawei "分层 支撑" --n 2
python3 "$S/scripts/catalog.py" "阶段 对照" --n 2
python3 "$S/scripts/template_probe.py" template.pptx --page 1 > probe.json
python3 "$S/scripts/design_check.py" --profile bnc --template probe.json A.svg B.svg
```

无模板时略去探测和--template。用--profile传入strategy、ict、stage或bnc。style_issues列出侧色条、内容分割线和条柱类图形，ink_issues列出越界与文字重叠。两种问题都会阻止对外出图。review提示人工查看字号、净空和对比。工具读取实测字形和背景色估测对比，深色页按页边估算底色。存在局部图案、渐变、同色遮挡或线条穿字时必须查看实图。图形预检只说明矢量语法可读取。

## 从空页开始

```python
from ink import Sheet
from business import heading, layer
s=Sheet('ict')
top=s.header('01','体系设计','三条业务线共用同一套质量标准','各团队按同一规则验收，异常品交由质量部复核。')
s.group('scope')
x=s.left
w=s.right-x
y=heading(s,x,top,w,'共享验收标准覆盖三条业务线')
layer(s,x,y+55,w,96,'业务线',['组装','测试','包装'])
layer(s,x,y+170,w,96,'验收依据',['统一质量标准'])
# 按原文继续绘制例外、证据与责任归属，再用 s.foot(...) 和 s.save('A.svg')。
```

此片段仅演示接口，不含独立评审。制作时先核实覆盖范围。s.cols([3,2],gap=44)返回两个(x,宽)元组。s.label(x,基线,可用宽度,文字,z=28,floor=24)测量字宽，空间不足抛出错误。s.paragraph(x,首行基线,宽度,文字,z=26,limit=3)按宽换行，返回下一行基线。留足段距后再排下一区。遇到长标题或不可断术语先重写或换构图，不把字号减到下限以下。s.p中text、accent、structure、muted、tone、edge随配置变化，深色图要显式传入相应颜色。

## 机构标识

按[机构对照](illustration.md#机构对照)判断是否需要。先排可编辑名称和业务内容，按实测空间在名称左侧为纵排预留一列，或在表头上方为横排预留一行。给机构名称分配可复用的文字ID。仅在保留大量不可省略的查阅明细且图示会丢信息时，表格可用 `business.table(...,cell_ids={(0,0):"orgA",(1,0):"orgB"})` 指定单元格ID，首个正文行、列从0起算，表头行用−1。若字标中已带全称，可用同行含原名的说明文字绑定，避免额外重复。横排以名称文字中心定位，宜使用居中名称。

```python
from organization_marks import place_logos
# labels 由实际对照对象生成，包含该组全部机构。file 和 source 分别为已核验的本地路径与出处。
labels = {item.text_id: item.name for item in cohort}
assets = {item.name: (item.file.read_bytes(), item.source) for item in cohort if item.file}
plan["logo_sources"] = place_logos(s, labels, assets, axis=axis,
                                   center=lane_center, size=(slot_w, slot_h))
```

- 在所有文字排定后、保存前调用。纵排用 `axis="column"` 和共用横坐标，标识对齐各行。横排用 `axis="row"` 和共用纵坐标，标识对齐各列。图位尺寸来自该组可用的净空，保留标识原始长宽比、颜色与画布留白。不得因个别标识很宽而缩小整页正文。根据光学重量和品牌规范核实最终尺寸。可以用 `size={key: slots[key] for key in labels}` 按全部文字ID分别定图位，用同一对齐轴，禁止遗漏、拉伸或压扁。
- 仅接收本地静态SVG字节。需要viewBox、纯色填充和可分解的几何路径。支持简单分组、平移、正缩放和常见形状。曲线近似须核对。拒绝外链、脚本、CSS、描边、滤镜、活动文字、遮罩和裁切。矢量版本缺失或无法保真时，换正式兼容版本，仍不合适则改用整组名称。不得临摹或绕过安全检查。无外链，也不自动下载。
- 返回的清单含名称、出处和文件摘要。绘图时要把原标与机构核对，检查返回项数是否对应全部代表机构。渲染自动检查图位错行、越界、文字遮挡、对齐轴与重复素材，带计划检查名称、摘要及来源字段。脚本不能判断机构真伪、合作关系或品牌授权。原生重建沿用独立路径和文字，保存重开后再核对轮廓和留白。

可在命名正文组内调用[底座、扩散面、中心环与咨询图标](relations.md#可复用的局部形状)，或插入[带单页来源的照片](native.md#照片证据与备注)。

## 按证据调用组件

先按[信息密度与复杂框图](composition.md)拆出需一起阅读的内容。可先用 `fit_content.fit_groups` 在可用矩形中按实际文字测量，再决定组件尺度。`s.cols` 仅适合已知权重的对照，同类对象需要对齐才共用列宽。

|函数|使用条件与返回|
|---|---|
|business.changes(行,双期合计)|行格式为(名称,前期,本期)。按原值核平两期，返回含变化量的行和合计行。写清是否可加、分母是否一致。|
|business.table(s,x,y,w,列权重,表头,行)|仅用于无法靠图示承载的大量查阅明细。隔行浅底、无网格，按列对齐对象、基准、结果、差值。缺值保留“未披露”，单列有多种单位时分开标注。|
|business.metric(s,x,y,w,值,单位,标签)|同一基线就地标数，默认标签27px、重点35px。多组指标逐条配对，不排巨型数字墙。|
|business.heading(s,x,y,w,文字,kind)|局部标题使用plain或center。仅在实际聚合下属内容时用roof，返回标题下边界。可用finishes(s)取得共用灰底field、横向浅底silver、底座paper，按内容选用，勿逐条加框。|
|business.sequence(s,x,y,w,阶段列表)|只对有连续顺序的环节使用。各阶段等宽，返回中线列表，耗时写在各自环节下。末尾的合计独立，不作为流程下一步。|
|`fit_content.fit_groups(groups,rect,gap=...,axis=...)`|试排一组相邻文字，保留条件与字号，返回各组位置及逐行基线。不会自动画框、安排业务顺序或推断箭头。|
|`s.flow()`|新流程先读[流程与箭头](routes.md)。先登记接收动作和条件，再按净空和文字挑选闭合渐变形状。用图元实测边界校验两案。|
|`cycle_bands.cycle`|原文确认的持续运作机制可用分段弧形箭头。条件返工改用 `s.flow()` 的 `back`。|
|business.fan(s,(x,y),端点列表) 和 layer(s,x,y,w,h,层名,对象列表)|仅作无业务判断的物理分接或合并，reverse=True反向汇聚。横贯层只表示实际支撑。层级、条件、因果不可混用。|
|technical.subject(s,kind,x,y,k) 和 equipment(s,kind,x,y,k)|按真实节点定位。前者含board、carton、frame、model、samples、lineSample，后者含home、split、splitV、olt、switch。k为统一比例。设备含义应有近旁标签，尺寸无数量含义。|
|office_art.symbol(s,key,x,y,size=46)|行首或阶段词旁的单色图标，尺寸24至60px，以(x,y)为中心。图标与实物的选用及独立导出见[用图方法](illustration.md)。|
|office_art.phases(s,x,y,w,names,icons,focus=None,h=85,prefix=None)|浅底等宽阶段返回各阶段中心，focus为从0开始的重点序号。prefix生成可供几何核对的阶段图形ID。图文合计宽度超出时缩短名称或另排。|
|office_art.share(s,x,y,r,part,whole)|据同口径分子分母计算小圆环，半径与数值无关。函数返回原始比例，标签、单位与依据由调用者写。接近零或满量时优先直接标数。|
|office_art.support(s,x,y,w,h) 和 arrowhead(s,x,y)|底面宽度对应共同结论的覆盖范围。独立方向标限于实体示意。业务交接使用s.flow()。|
|figures.py 和 ink.py|保留分支、汇聚、分数、弧线、剖面、共享轴等底层画法。特殊对象可自绘，流程按上面的统一接口处理。|

## 完整复跑（可选增强路径）

```bash
python3 "$S/scripts/cases.py" revenue trials/revenue/r1
python3 "$S/scripts/cases.py" inspection trials/inspection/r1
python3 "$S/scripts/cases.py" network trials/network/r1
python3 "$S/scripts/cases.py" orders trials/orders/r1
python3 "$S/scripts/design_check.py" --profile ict trials/inspection/r1/job/{page,other}.svg
```

四个独立用例各有一份核查材料，分别验证可加的正负增量、基础训练与下游微调、物理拓扑与权限划分、交付周期与按期率。assets/cases中的JSON保存事实、问题和原文定位。scripts/scenes.py是四组完整构图的参考实现，布局按案例编排，不能直接换标题当作新业务页。迁移时复用函数并为新原文重新定义布局、题目和几何断言。命令只生成工作区内两案与重放结果，不含盲读成绩。先用--step prepare登记题目，再用--step draw基于同一目录绘制亦可。重做时prepare阶段重复传入--prior 旧稿路径，历史图只登记用于内部查重。任一成图发生变化都要重新盲读。

## 拦截与回看

style_guard.py检查图元本身及组合，识别竖色条、细矩形、独立线条、相邻描边格、共享边界的数值条、瀑布阶梯和堆叠片段。自绘SVG也要通过ppt.py检查，要求更严时使用studio.py。保留的物理连接确实应接到端口，不能用虚构的端口或无含义箭头绕过检查。发生误报时验证几何与业务含义，再修正图元或检查逻辑并复测。

几何相同的图形可能有不同语义。审稿时对每个不等长的底面问“是否靠长度读数”，对每条线问“起点、终点和动作分别是什么”。等长数值条、成片白底伪卡片与藏在插图内的分割符需要肉眼复核。主图和备选都需核对。保留真实的设备接线、分流与汇聚。审阅历史稿只核对改动点，不直接展示。
