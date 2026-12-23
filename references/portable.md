# 本地执行与输入格式

整目录移植。以包含SKILL.md、scripts、references、assets的目录为技能根，建议外部目录名用 `ppt-skill-Django`。界面名为“ppt-skill-Django”。不识别界面元数据的宿主可按英文名 `ppt-skill-django` 显式调用，或直接把SKILL.md作为任务说明并开放目录读取。仅将正文粘贴到对话会丢失执行程序、样本与字库查找逻辑。

## 新建复合分析页

默认用[V4关系与组合](models.md)。原有[业务数据直出](brief.md)仍可使用。一次填写主图、数据、案例、共同约束和底座，界面与JSON都不需要坐标。旧稿或交叉连接再查后面的专用格式。

```text
python -X utf8 "S/scripts/ppt.py" make "S/assets/models.json" v4 --pptx
python -X utf8 "S/scripts/ppt.py" make "S/assets/brief.json" joint --pptx
python -X utf8 "S/scripts/ppt.py" make "S/assets/brief_modes.json" modes --pptx
```

## 自检与环境选择

以下命令中的S替换为实际根目录，示例在任务工作区运行。所有输出使用新目录和新文件名。退出码0表示命令成功，2表示输入、环境或核对有问题。按报错修复，不能跳过已有的核验失败。

```text
python -X utf8 "S/scripts/ppt.py" doctor
python -X utf8 "S/scripts/ppt.py" demo sample
python -X utf8 "S/scripts/ppt.py" examples complex-samples --pptx
python -X utf8 "S/scripts/ppt.py" guide 共同支撑 双向交换 跨层分路
python -X utf8 "S/scripts/ppt.py" make "S/assets/framework.json" framework-test --pptx
python -X utf8 "S/scripts/ppt.py" make "S/assets/combined.json" combined-test --pptx
python -X utf8 "S/scripts/ppt.py" make "S/assets/flow.json" flow-test --pptx
```

| 环境 | 可以直接做什么 | 需要另核什么 |
|---|---|---|
| Python标准库 | 资料抽取、样本检索、版面估算、SVG、离线HTML、六种局部造型、十二个咨询图标、形状箭头、可编辑PPTX、结构检查 | 中文字体、真实字宽、图片渲染和目标端重开。浏览器打开preview.html可保存PNG |
| Pillow、fontTools、numpy、lxml及可用字体 | Python本地PNG、字形边界、图像比较、两稿重放与局部像素核对 | 曲线描边和字体提示可能有差异。Inkscape 1.4及以上可选 |
| 再有python-pptx | 模板探测、原生对象映射、修改副本、保存重开检查 | 模板标识需按实际模板处理。缺此包仍能用内置写入器 |
| PyMuPDF | PDF文本抽取、扫描页提醒、缺系统中文字体时提供内存后备 | 不含OCR。加密或扫描材料先取得可读副本 |
| LibreOffice、PyMuPDF、Pillow | 本地PPTX转PDF、PNG、逐页文字与参照对照 | 目标电脑的PowerPoint实机效果仍需另核 |
| 只能用本地浏览器 | 打开assets/offline.html，粘贴JSON或选文件，更新预览，保存单页PNG或整套PPTX | 支持英文键brief的hub组合页、四类框图、对照、阶段及必要明细，每页一案。不解析原件、自定义draw或嵌入外部照片，无法执行脚本的聊天窗口也无法自行保存文件 |

framework-test用同一份[框图数据](../assets/framework.json)生成四页双案。无Python时直接在离线排版页打开该JSON，复核本地字体和自动换行。不同渲染方式可独立调整位置，不承诺跨引擎像素相同。demo验证两页简报。examples从本地数据重新绘制经营分析、制造质检、网络排障与订单交付四组复杂案例，两案共八幅，--pptx只导出四张主稿。例图仅验证本地制作能力。

不需要全局安装。若允许安装增强依赖，可在工作区用 `python -m venv .ppt-env` 新建隔离环境。用该目录下的 `bin/python` 或Windows的 `Scripts/python.exe` 替代以下python，也用它运行后续命令。联网时用 `python -m pip install -r "S/requirements.txt"`。离线时在相同系统、架构和Python版本的联网机器执行 `python -m pip download --only-binary=:all: -r "S/requirements.txt" -d wheels`，带入文件夹后执行 `python -m pip install --no-index --find-links wheels -r "S/requirements.txt"`。安装失败时继续用可用路径。若系统环境混有损坏的第三方包，用 `python -S -X utf8` 只加载标准库。不要把虚拟环境一起复制到另一台机器。

自动查找本地中西文字体。可在进程启动前设置PPT_FONT_CJK、PPT_FONT_LATIN指向合法的本地字体文件，集合索引示例为 `font.ttc#2`，各自可另加_BOLD变量。PPT_RENDERER可用auto、python或inkscape，也可对出图和导出传 `--renderer python`。私有字体自动走内置渲染。仅预览使用内存字体时，接收端仍需匹配字体。未安装Office不影响制作。PPT_SOFFICE可指向本机soffice程序。

## 公共设计库与逐页校验

用 `python -X utf8 "S/scripts/ppt.py" guide` 查看主关系词表。加一个或多个关系词（如 `guide 共享 汇合`）可读取随包 pattern、layout、verify、boundary 和参考原页边界。根据材料核对每一项，缺少前提时改换图法。一般对照不强加状态字典。单次退回不等于周期，关联分析不等于方向已证实。需要其他图法时用 catalog.py 深查并按业务定制。所有方法文件只读。

- 兼容旧稿可省略 kind 或用 auto 并声明 relation。对照、并列、情景、权责、状态和诊断优先做对象与证据的同位对照。阶段要求真实顺序。明细只有逐项查找不可替代或用户指定时才显式用matrix。沿用旧稿可只写原有 kind。
- 需要精确指定跨层分路、局部覆盖、交接、闭环及设备场景时才用diagram。提供实际 draw，另案用 other。多个关系选最易误判的一个作主关系。make 会按主关系和绘图命令读取规则，把设计参考单独列入工作区 preview.json 的 source.public_design，不会把参考内容写入PPT。自动选图负责确定布局类型，不替代模型设计自定义框图。
- 可选 keep 是逐页原词数组，如 `"keep":["提交变更申请","运维主管"]`。选择有业务意义的完整短语，强制在各案正文或共同条件中出现，标题、总领句、脚注不计。不要要求跨单元格拼接长句。存在性检查不能证明归属正确，仍要对照原文检查角色、单位和数字。反馈与模板要求仅用于本次任务。

## 抽取、设计与执行

```text
python -X utf8 "S/scripts/sources.py" extract report.docx -o extract.json
python -X utf8 "S/scripts/catalog.py" --huawei "阶段 支撑" --n 2
python -X utf8 "S/scripts/catalog.py" --arrows "分流 两路"
python -X utf8 "S/scripts/ppt.py" make deck.json r1 --source report.docx
python -X utf8 "S/scripts/ppt.py" export r1/P01B.svg r1/P02A.svg -o selected.pptx
```

检查extract.json中的records、visuals、warnings和blocked。原文段落、表行、PPT对象、PDF页和文本行常见键为p1、t1r1、slide1s1、pg1和l1。提供原件时每页都写入refs，指向同一份原件的有效键，保留核实摘要。模拟或粘贴内容没有原件时省去refs与--source。多份原件分开登记，按页写清口径和来源，保留对照索引。逐页核对事实由模型负责，程序只验证键存在及对应原件摘要。需要逐题比对或锁定原词时走[严格制作](production.md)。

```json
{"profile":"ict","pages":[{"kind":"compare","relation":"权责","icons":["review","access"],"title":"批量变更须经审批，值班员只能发起申请","lead":"按影响范围分配操作权限，逐一核对申请人与批准人。","columns":["对象","值班员权限","批准人"],"rows":[["只读查询","直接查询","无需审批"],["批量变更","提交变更申请","运维主管"]],"foot":"模拟案例，仅说明输入格式。"}]}
```

每页title为结论，lead、topic、note、foot为可选的总领、章节、共同条件和出处。所有单元格为非空字符串，第一列为比较对象。compare按对象归并依据，matrix逐行查阅，sequence按第一列的真实先后关系铺开。compare和sequence可提供与数据行等长的icons。图标只帮助辨识主体。只有当大量资料必须逐一核实时才接受自动回退到明细排法，否则拆分或重画。可用focus指定从零开始的重点数据行。整套profile为ict、strategy、stage或bnc。内置示例见[两页数据](../assets/example.json)。模型自行编排，不能把示例中的数字或结论当作用户材料。若预估布局不可读，缩短重复表述、按管理问题拆分或重画。

## 四类结构化框图

使用[四类示例](../assets/framework.json)。两端共用的输入为kind="framework"、relation、title、center、items。按需增加centerDetail、lead、topic、note、foot与keep。items为至少两个对象，每个有title，可加detail和icon。总条件放note，局部条件跟随该项。不要同时提供columns、rows、focus、icons或draw。

| relation | center和items的对应 | 何时改用自定义画法 |
| --- | --- | --- |
| 中心构成 | 一个共同判断和同级支撑依据 | 存在多级包含、真实回路或上下游 |
| 共同支撑 | 共用规则与所有受益对象 | 底座只覆盖一部分或有多层规则 |
| 范围展开 | 同一来源与覆盖对象 | 多来源分别作用于不同对象 |
| 双向交换 | 同一个传递对象和恰好两个参与方 | 两向载荷或触发条件不同 |

icon名称按用途选用。方向strategy、协同collaboration、能力capability、价值value、质量quality、权限access、反馈feedback、诊断diagnosis、权衡tradeoff、复盘review、预警exception、创新innovation。可不提供图标。参看[组件索引](../assets/consulting-elements.png)与[构图边界](relations.md)。

脚本按实测或估计的字宽、要素数量及剩余空间比较构图。检查是否出现同一比例换一种说法重复、例外错配或连续宣讲句。超过可读范围时重排，不截断证据。浏览器入口不处理自定义命令。正式机构标识与[照片举证](native.md#照片证据与备注)使用增强环境下的本地Sheet。纯标准库仍可使用所有咨询图标和框图形状。

## 自由构图

用[组合构图](../assets/combined.json)了解同页的多种关系。第一页将准入边界和净收益分开，不画流程箭头。第二页在局部共享条件上增加真实交接，底座只托住适用角色。图中内容为演示，迁移时重新确定对象、范围、事实和净空。另见[分支与退回](../assets/flow.json)。每个diagram页的draw是指令数组，other可提供同一内容的另一套完整指令。每项首个字符串为动作名，其后为位置参数，末尾可附一个关键字参数对象。无脚本求值。坐标为1920×1080，文案y对应基线。先放group。以下均以Sheet接口为准。

- `["group","scope"]` 建立原生业务组。组名用英文、数字、短横线或下划线，首字符用字母。每个新组开始前自动完成前一组流程。
- `["text",120,310,"结论",32,"#202020",true,"start",{"id":"pointA"}]` 写一行文本。可用box、dot、oval、label、paragraph、poly、path、line。技术实物可用subject、equipment，小图标用symbol。表格、共享层、环图可用table、layer、share、cycle。参数见[绘图接口](drawing.md)，无需传入画布本身。
- `["surface","terrace",190,700,1120,128]` 只承托适用对象。另有plinth、spread、wings、hub和exchange。带方向的图形spread与exchange可在末尾用对象指定direction，例如 `["surface","exchange",760,410,400,70,{"direction":"right"}]`。hub的宽高相同。用 `["icon","review",210,340,50,{"focus":true}]` 在对象旁放图标，文字独立绘制。参数从图形左上角起算。
- `["node","n1",300,460,"角色","动作"]` 登记两行可见节点。再用send、split、merge、back，按[流程规则](routes.md)指定条件及方向。例如 `["send","proposal","review","提交方案",{"when":"涉及跨区"}]`。verb记录业务含义，具体动作应写进可见node，触发条件用when上屏。节点、分支和合流须同组。单纯并列关系直接用文本对齐。纯标准库模式以估算位置计算路径，核对箭尖与条件。
- 以上兼容接口仅用于检查、理解已有旧稿。新制页只调用标准入口，严禁编写临时绘图代码。用 `plan` 预检，实际选择以 `make` 输出中的构图记录为准。

## 版本与故障定位

输出目录内P01A为首选，B至E为按需生成的可行备选。preview.html可离线对照，不保留原文附件。preview.json记录页序、来源摘要和图稿标识。仅在明确需要时加--pptx，默认导出A。指定全套备选时用--variant B。仅部分页面有备选时逐项列SVG，按传入顺序成册。检查deck.checks.json及逐页提示。严禁以篡改记录、复制回执、改名或更换渲染环境来消除核验错误。

- 启动异常先核对技能根、完整目录、UTF-8、Python版本和工作区读写权限。外部工具不识别调用名称时按实际能力调用本地文件、命令或浏览器。
- 画面不一致时对照生成和导出时的renderer、字体路径和字体版本。在新环境重新生成并复核，保留旧稿。只有图片而无SVG时须重新分解内容，不能恢复原对象身份。
- 不具备图像理解或独立评审工具时，仍完成可用的自动检查。标注未目检或未独立复核，不制造独立意见、外部身份或签收。若需正式审签，交给用户实际使用的审签流程。
