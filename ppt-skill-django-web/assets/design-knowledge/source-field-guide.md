# 候选知识库字段与调用说明

版本 P1.5-S2 0.1.0-candidate。JSON 使用 UTF-8，四套主档案共用 version、kind、status、records。schema 目录下有相应的 JSON Schema，可校验必填字段和类型。catalog.py可检索这四套档案及huawei.json的原稿索引。

| 文件 | 主键 | 核心字段 | 消费环节 |
| --- | --- | --- | --- |
| page_design_profiles.json | id 为 A-001–029 | thesis 与 evidence 为结论和页面证据，takeaway 为管理记忆点，layout、regions 为布局和角色，module_relation、hierarchy、reading、closure 分别承载模块关系、层级、读序、收口，density 与 visual 为可视判读，transfer 与 boundary 为跨业务迁移和边界 | 从页任务比较主图范围、佐证、收口和阅读路径 |
| chart_design_profiles.json | id 为 B-001–036 | target、relation_types 记录目标和观察到的关系。composition、nodes、connections、hierarchy、graphic_language、reading 记录构图。mechanism、advantage 说明为什么有效。capacity、mutable、invariant、decomposition、native、applications、exclusions、validation 支持迁移选择与验收 | 根据证据抽取图意、选型、试制和验收 |
| design_patterns.json | PG 为整页；CT 为图；GOV-01 为原创 | relations 为明确支持的关系标签，required_facts 为必要证据类别，invariant 为不可变语义，capacity_budget 为候选容量，mutable 为可变结构，counterexample 和 anti_patterns 给出负例与验收指针 | 硬检索后比较构图，检查配方输出 |
| design_anti_patterns.json | id 为 AP | features、cause、manifestation、impact、remedy、exception、review_signal、gate 给出典型征兆、例外和否决类型 | 独立视觉与语义验收 |
| semantic_graph.json | 各索引键为真实样本或模式ID | page_to_chart、chart_to_page 及分别的模式标签。R 是原报告语境。partial_analogues 仅代表可借局部机制 | 回到原页比对设计语义，支持双向追溯 |
| evidence_manifest.json | 阶段、样本或 S 源材料编号 | 原发布机构、原链接、PDF 页、原印刷页、SHA-256、裁切、预览方式、使用条件 | 事实复核、授权判断、研究样本定位 |
| 抽样检索与迁移结果.json | 抽中 B 样本 ID | 固定样本池、提问、人工归一化、选型、反例和边界 | 复现五题知识级验收，不用于发布 |

## 单位与证据

regions 的 box 和 provenance.crop 均为左上原点的 [x0,y0,x1,y1]，按原页宽高的百分比计。regions 为研究者估读，provenance.crop 继承第一阶段登记。chart_bbox_coverage_percent 为已登记单图外接框并集在原页的占比，内含留白、注释。A-015 无独立图登记。stage1_context 是原版页图关系。证据页以 PDF 实页为准，印刷页为辅助定位。

同一记录可以关联多个模式。用户业务需求的原文证据须在调用时重新确认。样本的 evidence 只证明原 PDF 确有该构图或标注。sample ID、pattern ID 和 source ID 均不能充当 PPT 原生素材证书。关系标签和必要事实中，把同屏、覆盖、归属、时序、反馈、因果、估计分别保存。相似图形不能提供欠缺的证据。

## 预期调用顺序

1. 大纲阶段锁定领导要回答的问题、禁用暗示及承担义务的对象、数据和条件。任何无法定位的关键事实记为待确认。
2. 先按 A 档确定页面任务，再按 B 档与关系候选检索图表构图。对比至少两种表达，硬匹配失败时返回原因。经过模式后再走正式原生检索。
3. 输出可见部件和图层的配置意图，每条真实边由证据约束。密度预算是试制上限的候选值，遇长中文、图例、定量轴冲突时先做重排或拆分。
4. 保留设计引证、业务证据、原生对象三条来源链。独立审稿把语义状态、视觉状态、来源认证和可编辑性分开签审。

## 示例

A-005 可追到 B-005，与 CT-05 的空间归属、共享和局部交接相关。若工厂信息只提供设备名和功能类别，没有地理、设施和共享覆盖，则不选择连续剖面，比较简单可核对的分类与交接表。若提供同一产线的真实地标、共用中枢覆盖及局部依赖，则可迁移地平面、就地标注、横带与旁证的结构。原城市标签和城市指标均以企业新输入替换。

B-035 的 CT-24 校验比较对象、同一分母、共同尺度和近似标记。P03 两波的较小企业口径为约值，削去参照或填成两个精确 22% 都不能通过。图面原型另做出处和数据验证。
