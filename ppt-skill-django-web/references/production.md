# 制作与命令

以下是可选的严格双案审阅路径，需[增强环境](portable.md)。使用Python 3.11及以上版本，PNG可由内置渲染器完成。下文用POSIX命令举例，S变量指向技能根目录的绝对路径。命令行脚本会加载相邻模块，自绘代码参见运行说明。请把任务素材、试稿和日志放在工作区。输入原文只读。终端返回值 2 表示阻断。

```bash
export PYTHONPATH="$S/scripts:$PYTHONPATH"
python "$S/scripts/sources.py" extract input.docx -o extract.json
python "$S/scripts/sources.py" freeze input.docx selection.json -o frozen.json
python "$S/scripts/catalog.py" "同轴 近似" --n 2
python "$S/scripts/studio.py" inventory history.json old/*.png
python "$S/scripts/studio.py" render input.docx frozen.json plan.json A.svg B.svg history.json jobs/P10/r1
python "$S/scripts/studio.py" verify jobs/P10/r1
# 独立评审写完文件后再运行
python "$S/scripts/studio.py" check jobs/P10/r1
```

首次设计且没有任何历史图片时，inventory 命令只给输出名。Word 段落、表行分别用 p12、t2r3 这类键。selection.json 形如 {"P10":["p12","p13"]}。PDF、文本、PPTX 等先看 extract 的 records 与 warnings。用冻结版本解决脚注和跨段引用。内容变动要新建版本，不能覆盖已渲染的目录。源文可在隔离的内部工作区使用，向外发图时不要把原件一并外发。

## 设计

按实际内容写绘图脚本。from figures import * 可用 Sheet、配色与图法。看 ink.py 和 figures.py 的短函数签名。先参见drawing.md选择样式，调用 s=Sheet()，s.header('P10','章节','结论标题','可选副题')，s.group('work')，s.text(x,baseline,'文字',26,N,True,'middle')，s.label(...) 等绝对坐标画图。再用 s.foot('来源…')、s.save('A.svg')。业务流程用[业务关系与形状选用规则](routes.md)按节点和动作绘制。实体接线、部件曲面、轴向渐变和剖面可按实际对象自绘。使用前核验连接含义。两案须用相同业务组名、题干要点、主图裁区（可统一取两案外接范围），主案另做空间断言。要精确绑定标记，就在绘图函数中传 id='delta1' 等。可在正式渲染前试排，用 with proof.Press() as press 调用 press.draw(Path('A.svg').read_bytes())，返回 PNG 字节、去除实际文案的布局图、实测图元及碰撞列表。

## 信息密度与框图核验

设计前参见[信息密度与复杂框图](composition.md)。先登记读者需要查实的依据和条件，再处理宽度、位置和读法。按实际关系保留必要的查阅题。下列检查不限定题数、可见字数或栏数。

- 按[观点提炼](subheads.md)先核对本页要点。若分区之间容易混淆，可在 plan.json 加入 `"subheads":{"ruleTitle":["itemA","itemB"]}`，用固定的可见文字ID把本区小标题与其正文依据对应起来。用 `business.heading(...,id="ruleTitle")` 或 `s.text(...,id="ruleTitle")` 标记小标题。正文用 `s.text` 或表格的 `cell_ids`。两案中每一对需同属一个主图，主标题、页脚、小标题自身或另一小标题不能充当证据。两案刻意用不同的标题组织时，仅登记可共用的对应项。查看 `composition.subheads` 里的标题和对应正文，`same_as_body` 只提示逐字重复。判断准确性、范围和简洁度须另行读图核实。
- 采用[机构标识](drawing.md#机构标识)时把函数返回的清单写入 plan.json 的 `logo_sources`。主稿与备选可以用不同方向，也可只在更合适的一稿使用。共用同一机构名称ID和同一正式图源，分别核验。来源记录只留在工作稿。
- 若一个限定词、比较符、数值单位或权限动词不可换错，在对应查阅题增加 `"evidence":{"scopeText":"仅限签约客户","ruleText":"等待时间≥两周"}`。键为自行设置的可见正文文字ID，值为该对象完整文字。这个示例不要求同时出现范围和阈值。仅绑定确实需要原样保留的短语。两案可以移动并重组它们，需保留对应ID、业务组和完整原意。处理器忽略排版空白，不丢弃符号。仅出现在标题、脚注或错误分组中的原词不能通过。若事先写入 `brief.json`，登记摘要后不得在计划中删改。其余事实由查阅题与实际读图验证。
- 易错配的条件或数字可在 `units[].geometry` 加入 `["nearer",["ruleText","subject","otherSubject"],0]`。按实测可见边界，首项必须比后面的干扰项更靠近第二项。末值是所需的最小净距差。跨组共用条件不按邻近关系强行分配。若内容确实在某个共同区域内部，可用 `["within",["sharedArea","itemA","itemB"],0]` 检查首个对象外接矩形对其余对象的包含及内缩量。真实曲面和非矩形视觉归属另行目检。备选可在同一单元用 `geometry_alt` 独立定义断言，无须沿用主稿坐标和结构。
- 运行 `python3 "$S/scripts/design_check.py" --plan plan.json A.svg B.svg`。查看 `composition` 中的 `header_or_footer_only`、`verify_split_or_reworded` 与 `multiple_locations`，逐项核对只在标题或页脚命中、拆行改写、同词多处命中的风险。重复项和最紧邻的行只作定位提示。对比同一裁区两稿的 `text_box_share` 时注意它只统计实际文字外接框，不识别图形语义和有效留白。不要据此增删内容或打分。正式渲染在 `measure.json` 的 `composition.main` 和 `composition.other` 自动记录两案结果。
- 查阅两案的 `presentation` 提示。`equivalent_shares` 标出邻近位置可能以中文和阿拉伯数字重复表述的占比，`prose_runs` 给出疑似连续解说的文本对象组。按对象标识查看图面，先确认对象、指标、分母、期间、阈值和近似程度。重复则删或合并到图注，含义不同就保留并标清。连排文句先尝试改用关系图或就近短注。提示仅供定位，不自动删词、不据此评分。空结果仍要目检同义改写、跨区重复和整段解说。

## 任务定义

plan.json 示例仅说明字段，按原文替换。每个不同指标、关键交接、决策条件和不能推断的结论都需查阅题。不要用一个宽泛问题替代原有问题。通过报告的 definitions 和表格限定核实 refs。

```json
{
  "page":"P10","version":"r1","author":"design-team","mode":"first",
  "freeze":"frozen.json 中的 sha256 字段","claim":"与整页实际标题逐字一致的结论",
  "intent":"本页必须回答的业务问题","decision":"两案采用不同主图的实际取舍理由，说明哪种误读得到解决",
  "gaps":[],
  "units":[{"encoding":"branch","groups":["work"],"refs":["p12"],"crop":[55,180,1870,984],
    "relation":"同一约束下若干可选动作并列",
    "geometry":[["x",["唯一的左标签","唯一的右标签"],200]]}],
  "questions":[{"id":"q1","question":"条件满足后谁承担责任？","expected":"基于原文的具体完整回答","refs":["p12"],
    "groups":["work"],"tokens":["原图关键短语","另一关键数字"]}]
}
```

- mode 为 first 或 redesign。历史重做须提交完整旧图清单。render 的 A 是择优案，B 是另一完整可行图稿。输出两个 PNG、图稿和结构图、裁图、来源副本、几何实测和不可混用的清单。文字边界依据所选引擎测量，曲线描边允许引擎差异。不要给矢量图嵌入脚本、外链、不可见元素或底图。
- 图组是直接子级 g 的 id。_heading 和 _source 可单独用于题目，不能代替主图。所有业务组必须被核。小范围重排要先保留旧版，再用 proof.local_delta 比较指定区域外是否零变化。
- encoding 可为 shared-axis、branch、converge、boundary、ratio、dual-scale、network、section、matrix、tree、path、other。每主图至少一组有业务含义的几何核验。x/y 为文案或 id 的实际中心依次递增，第三项为最小距离；row/column/baseline 为最大偏差，ratio 为两对象高度预期比。裁图按左、上、右、下像素确定，完整包住组。多个单元分别核验，不用平均分。
- 如果全幅图只为陈述或对照已知事实，且恰当的呈现确实是纯文字，可用 `encoding="statement"`。每个正文文字对象均须有独立ID，逐一绑定有原文依据的 `evidence`。不得将图形伪装成此类单元。只有一句时按真实可见字形和裁区核验，不要求再造几何关系。多个文字对象仍须核相对位置。普通图形单元的完整性、两案差异与盲读要求不变。只请求一句文案时按原要求直接给文字。
- groups 与 tokens 用于核实际可见词，文字清单不是语义判断。check专用于已有独立答卷的页，核对审查记录。没有独立答卷时只运行verify和audit。工作区交付见[原生交付](native.md)，不得把生成文件当成用户签收。

## 原始问题与审版交接

在设计前单独保留 brief.json。格式为 {"P10":[{"id":"q1","question":"题目","expected":"关键答案与限定","refs":["p12"]}]}。同一文件可含多页。先登记 pin，在另一份只读记录中留存。评审前核对题干、必答项、顺序、原文锚点和预期答案。组合页在 plan.json 里用 parts 指定原页顺序。重放选项在相同渲染器和字体环境下核查两张整页、结构图和所有坐标。摘要可以发现错用记录，无法代替可信身份或独立取证。

```bash
python "$S/scripts/studio.py" pin frozen.json brief.json
# 另存上条命令的输出，在出图后从早先登记的摘要读取 PIN
python "$S/scripts/studio.py" audit jobs/P10/r1 brief.json "$PIN" --replay
python "$S/scripts/gallery.py" gallery.json review.html
```

gallery.py 专用于有完整独立评审记录的图稿。没有答卷时使用ppt.py生成的preview.html。gallery.json 使用 {"title":"图稿审阅","intro":"按页核对业务结论","items":[{"name":"业务问题","job":"jobs/P10/r1","note":"结论适用边界"}]}。每项可加 url 指向公开 HTTPS 业务来源。主稿与另一构图支持并排查看。历史稿供内部比对，交付图集不嵌入历史稿。所有输入路径从当前工作目录解析。生成物只展示当前图片和对照、盲答与出处，含补证缺口的诊断单列标红。HTML 及其下载按钮均无批准效力。

对历史项目重验时，可直接使用一份只读项目副本。在原项目以外的新目录，用原件、frozen.json、plan.json、page.svg、other.svg 和 history.json 依次作为 render 的六项输入，最后给出新的输出目录。只做确定性比对，不把复现旧稿计为新设计，也不能复制回执到新业务任务。
