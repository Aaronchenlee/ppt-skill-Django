# V4 业务关系、候选构图与组合框图

在任务目录保存 UTF-8 JSON。把下文的 S 换为包含 SKILL.md 的绝对路径。只传业务事实、标签和关系，不传坐标、颜色、SVG、绘图指令或代码。先运行 `python -X utf8 "S/scripts/ppt.py" relations` 看业务关系，`models` 查看图形清单。按需运行 `python -X utf8 "S/scripts/ppt.py" guide 双飞轮 逻辑树`，返回每个关系可直接修改的单页样例。例子只用于理解字段，不能当作本次事实。

## 关系先于图形

新稿按下表与 `relations` 选择真实关系。在单图 `model` 或每个子图内填写 `intent`。可只填业务关系，让程序选图，也可沿用符合事实的旧版 `type`。两者都填时会查冲突。禁止仅根据关键词、数字大小、要素数量或示例外观判断。

|材料中能证明的关系|intent|需要保留的证据|
|---|---|---|
|多个举措可同时实施|parallel|共同主题或目标、各自的动作和预期成效|
|不同对象的同口径对照|comparison|基准、主体、统计条件|
|先后发生，未体现筛选|sequence|顺序与里程碑|
|同一批对象逐级取子集|filter|共同批次、每一步筛选条件、统一的数量单位和分母|
|一个问题拆成多个部分|breakdown|根问题和拆分口径|
|原因指向共同现象|driver|区分已证实的原因和待验证假设|
|两条独立轴决定策略|classification|两个不同的 axes 与四个区域内的策略|
|两个对象往返|feedback|明确回传了什么|
|末步改变下轮起点|cycle|上轮结果及其触发的改变|
|每个循环都能持续运行|flywheel|各环分别有回流依据，双环共同调节还要写明调节动作|

### 平级项目的等权呈现

`intent: parallel` 接收2至5项。只有组内对象确实同级时才放在同一组。角色由 `role` 表示，中心内容填 `center`。默认不填 `layout`，由程序比较语义、字宽、空间和本项目最近页的实际构图。只有用户明确要求特定表现或整套同口径比较时才固定。可选范围如下。

|role|何时使用|可尝试的 layout|
|---|---|---|
|topic|中性主题，可省略中心|columns 同位横排、orbit 对称环绕、有中心时可用 fan 展开|
|goal|各举措服务于同一个目标|columns、fan、orbit、pillars 目标与支柱|
|basis|各项共用同一条件|terrace 共用底座、columns|
|scope|一个来源覆盖多个方向|fan、columns|
|comparison|各项须逐列比较|columns|

- orbit 至少三项。topic 或 goal 各项均有行动 `detail` 与成效 `outcome` 时，增加 `outcomes` 逐行配对。只能从本项行动指向其成效。不要把项目名称、对照数据或空泛愿景硬填为成效。
- 中性主题可以省略，目标或支撑条件须有材料依据。没有中心时用相同基线或对称构图，不得凭空补一个第三层结论。三项平级禁止使用左右数量不等的两组和暗示先后的箭头。
- 单页中不同模型各自选图。版面约束可能淘汰候选。相邻页优先减少同类构图重复，不改变业务关系。若这是固定口径对照，允许保留重复版式。 `plan` 只预判，`make` 的实际首选、尝试与退回情况在 `preview.json → source.public_design`。分次出页须显式用 `--previous 上一批/preview.json`。只取最近的选定构图，未传时无外部历史。手动混选导出不会回写预览记录。

### 如何提供关系依据

- 逐级筛选使用 `evidence` 对象，`cohort` 说明同批对象，`filters` 对应第二阶段到末阶段，每项具体写明该步条件，与阶段名对应。可加 `denominators` 写各阶段共用的分母。逐步下降的比例、调查中不同答案和前后独立样本均不足以推导漏斗。只在确有嵌套关系时使用。
- 双向往返、循环与飞轮的 `evidence.feedback` 示例为“用本轮退货原因调整下一轮抽检比例”。多个循环用字符串数组，按图中次序每环一条。纯日程、同一计划的多个方面均不构成闭环。
- 旧稿如已在图内写明依据可被识别。自动检查只验证部分一致性，不负责事实核验。若依据尚不明确，优先保留真实的同级、先后或对照关系，不补造解释。

### 从示例生成可填写文件

先选与业务匹配的关系。给 guide 加 --out 可把可编辑的业务数据放到新文件。多个图名默认每图一页，加 --join 时合成一页。示例来自不同主题，合图后逐图替换，确认标题、事实、单位、限定和方向一致，再运行 make。不要保留示例事实或占位标题。

```text
python -X utf8 "S/scripts/ppt.py" guide 双飞轮 --out single.json
python -X utf8 "S/scripts/ppt.py" guide 交集 逻辑树 --join transition --out pair.json
```

## 先确定图与图的关系

问清每个图要回答什么。只有一个核心问题且附带证据时，保留一张主图。附加数据、案例和共同条件用页面字段。同一页有两个或三个必要的判断，再将 `model` 换成 `models` 数组并选择 `join`。未指定时并列。图数和节点数是当前绘制器的输入范围，不要求凑数。标题尽量写结论，节点放短语和说明，避免宣讲词。

|join|图数|选用依据|
|---|---|---|
|parallel|2或3|同一问题的互补视角，或同基准比较。无需方向标记|
|focus|2|第一图解释主张，第二图只解释局部。第一图获得更多横向空间|
|transition|2|左图结论确实是右图输入，用宽形状箭头表示推导。仅有关联时用并列|
|exchange|2|双方在相同规则下互传同一对象。不同去回动作优先单图 feedback|
|support|2|第二图支撑上方第一图，扩散面覆盖上图。若底部只需平列几条条件，用 foundation|
|stack|2|宽图需要上下对照，前后无因果|
|overview|3|第一图总领，另两图分别解释不同部分。不要放三个无关问题|

```json
{"profile":"ict","pages":[{"kind":"model","title":"改造预算应优先投向反复停工的产线","lead":"先定位停工集中在哪些环节，再按成因决定改造内容。","models":[{"intent":"filter","evidence":{"cohort":"本月运行的24条产线","filters":["筛出有停工记录的产线","筛出同一故障复发的产线"]},"heading":"筛出反复停工的产线","items":[["运行产线","24条"],["有停工记录","9条"],["同一故障复发","4条"]]},{"type":"tree","heading":"复发原因决定改造方向","center":"核对故障记录","items":[["物料异常","复核来料标准"],["工装磨损","检查更换周期"],["操作偏差","调整作业指引"]]}],"join":"transition","constraint":{"title":"立项前提","detail":"根因须经现场复核，未确认前不采购设备。"},"foot":"模拟案例。漏斗宽度不表示比例。"}]}
```

## 主图字段

`model` 内用 `intent` 或 `type` 指明关系，填写 `items` 或对应专用字段，可加图标题 `heading`。节点可以写 `"名称"`、`["名称","说明"]` 或 `{"title":"名称","detail":"说明","icon":"quality"}`。新图的 `center` 可用同样写法或加 `subtitle`，一行能表达清楚时不加副标题。名称、说明、限定和单位使用字符串。不确定图标就省略。多图中每一图也用这套字段。下一表所列为新图可接受的节点数。

|type|数量|判断与字段约定|
|---|---|---|
|peers|2–5|平级多构图，字段和可用构图见上文|
|dual_flywheel|2|两个持续运转的机制，顺序为左、右。共同调节写 center，说明调节标准和动作。也可用 left、right、governor 取代 items、center|
|flywheels|2–4|多个循环共用运行条件。无需联动时不要强加中心|
|cycle|3–6|按发生顺序列出，最后一项会触发下一轮。一次性过程用 timeline|
|feedback|2|两端各自发出什么写在对应 detail。center 放复核或触发机制|
|gears|2–4|能力互相带动，写明如何作用。平行职责用 radial|
|venn|2–3|周围写各自部分，center 是共同部分。面积无数量含义。三集合不能只靠中心表达每一对的交集|
|rings|2–4|从内向外逐层包含，别把独立类别塞进同心圆|
|matrix|4|必填 axes 数组，先横轴后纵轴，向右、向上增加。节点依次左上、右上、左下、右下。说明分界值与依据，不用作明细表|
|pyramid|3–5|从顶到底的层级关系，宽度不代表规模|
|house|2–5|center.title 是目标，items 是共同支柱，center.detail 是底层条件。单独一组页面级共用能力再用 foundation|
|radial|3–6|同一中心的多个平行维度，无先后|
|tree|2–5|center 放根问题。各分支可加 children，填1至3个子项字符串。分支动作简单时只填 detail|
|fishbone|3–6|center 放待解释的现象，items 放原因或假设与验证办法。交代证据是否充分|
|funnel|3–5|同一批对象逐级筛选，detail 放阶段值。核对集合嵌套，宽度不代表数量|
|timeline|3–5|按时间排序，保留节点条件。间距不代表时长|
|bridge|2–4|由 center 到 end，items 放跨越差距的条件|
|split_merge|2–4|由 center 拆成并行任务，完成后汇入 end。互斥条件用 branch|

九种基础关系可独立或混合放入 model 和 models。需要字符串 center。hub 为围绕目标的角色分工，converge 为多因一果，spread 为覆盖，branch 为条件分流，compare 为同位比较，layers 为分层，support 为共同底座，formula 为核算，change 为前后变化。hub 接收1至6项，change 固定两项，其他为2至6项。branch 每项须填处置动作 detail。formula 各项填 title、value，从第二项起填 op，支持 +、−、×、÷。需专用主体插图时参看[原有字段](brief.md)。沿用旧版 before、after、rows、metric 等案例格式时直接使用原有 kind=brief，保留其单图接口。

## 页面配套内容

这些字段都与 title 同级，用到再填。按图、依据和条件的真实归属选择。不要把各区填满作为目标。

|字段|内容|
|---|---|
|title、lead|标题必填。导语概括关键判断或差异|
|stats、statNote|至多五对 `[["比例","调查对象与口径"]]`。用 statNote 写共同统计条件。不能把计划与现状相除|
|rail、railTitle|最多五条短论据，使用节点格式。只在有共同依据需要逐条回应时设侧栏。标题可选|
|foundation、foundationTitle、basis|最多五个共享条件，使用节点格式。可加公共名称及“研究归纳”等归属。只与一项有关的限制跟随该项|
|constraint|一个节点，说明触发边界与处置动作|
|case|对象，填 title、detail、metrics 和 note。指标为一至三对数值与口径，例如 `[["2天","平均复核时间"]]`。note 说明周期、范围及限制|
|sources、foot|来源定位如 `[["调查","S1","3、8–10"]]`，脚注放必要口径。refs 指向真实原件键，配合 --source 使用|
|keep|字符串数组，保护正文和来源词，包括单位和否定词。标题本身不替代正文论据|

可选 icon 为 access、collaboration、tradeoff、exception、review、feedback、diagnosis、quality、value、innovation、capability、strategy。模型只选择语义，程序决定是否有足够空间放入。中文键可用标题、导语、主图、图组、组合、类型、要素、中心、说明、侧栏、底座等，不要在同一对象混用同义字段。顶层保持英文 pages。若输入沿用早期双环数据，保留 survey、mechanism、platform、issues 和 case 的原结构，无需转换为 draw。

## 执行和复核

1. 先用 `python -X utf8 "S/scripts/ppt.py" plan deck.json` 检查。通过后用 `python -X utf8 "S/scripts/ppt.py" make deck.json r1 --pptx`。需要更多可行备选可加 `--alternatives 5`。无第三方包可加 `--lite`。多页共用一个 pages 数组。试跑所有新图和组合可将输入换为 [models.json](../assets/models.json)。
2. 报错时定位具体页和字段。先核对节点数量、图与字段是否匹配。文字过密先删重复表述，合并同口径证据，换并列或上下组合，必要时拆页。保留单位和例外，勿删校验、补坐标或在包外画图。
3. 核对 preview.html 与导出检查。验证各图有独立渐变结构、文字仍在所属区，且桥接方向、环内口径、共同与各自部分、侧栏证据与标题相符。机器检查无法确认事实和推论。只在实际目检后报告目检。
