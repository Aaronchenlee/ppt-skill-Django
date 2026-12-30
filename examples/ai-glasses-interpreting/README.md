# AI 眼镜同传包值得试卖吗？

下周要跟运营商产品负责人讨论，AI 眼镜同传包值不值得试卖？请做三页可编辑 PPT。先讲用户在展会上会遇到什么，再设计一个能分清网络和模型影响的对照试验，最后算清楚每月收 19 元要卖多少份才能回本。成本用假设值，别把测算写成真实业绩。

## 试点建议

先做小范围付费试验。若保障组等待时间缩短、盲测偏好改善，再跟踪次月续费。所有价格和成本均为演示假设。

[可编辑 PPT](deck.pptx) · [离线预览（下载后打开）](preview.html) · [业务输入](deck.json)

![第1页](P01A.svg)

![第2页](P02A.svg)

![第3页](P03A.svg)

## 复现

使用 Python 3.11+，S 指向已安装的 ppt-skill-django-web V4 目录。在本示例目录运行以下命令。

```bash
python3 "$S/scripts/ppt.py" doctor
python3 "$S/scripts/ppt.py" plan deck.json
python3 "$S/scripts/ppt.py" make deck.json output --pptx --lite
```
