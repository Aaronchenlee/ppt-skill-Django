# Huawei PPT Skill 公开归档

[下载华为浅色 16∶9 原生模板](assets/huawei-light-16x9.pptx) · [技能说明](SKILL.md) · [调用配置](agents/openai.yaml)

模板来自本地 huawei-ppt 技能，与本地 ppt-skill-django 的浅色模板完全一致。保留 5 页示例、4 套母版和内嵌 Excel 工作簿。使用时复制底稿，正文沿用第三页版式。[华为官方模板页面](https://e.huawei.com/cn/documents/others/4f951fb72e1944288d3aa73bf40d8a8b)

文件大小 2,387,726 字节。SHA-256 为 `c6f6cc8245ebec463396f1b35fe2700c34dc85edfd2836509cdbdd7e23f00127`。

## ICT 2025 原生素材库

[62 页选版索引](references/ict-pages.md) · [素材库使用说明](references/ict-library.md)

下载完整目录，保留 assets 里的两个 .part 文件。使用 Python 3.10+，在本目录运行以下命令。第一条仅使用标准库。

```sh
python scripts/restore_ict.py
python -m pip install python-pptx==1.0.2 Pillow
python scripts/library.py assets/Huawei-ICT-2025-Native.pptx selected.pptx --pick 6
python scripts/library.py assets/Huawei-ICT-2025-Native.pptx ICT-Library --tags scripts/tags.txt
```

还原文件 `assets/Huawei-ICT-2025-Native.pptx` 共 19,379,659 字节。SHA-256 为 `08c41cc9fc9715872c308dd28c58dc832b32f51ef86b6fbc304969ea202a1ea8`。打开生成的 ICT-Library/index.html 可检索 62 页和 469 项媒体。原件保留分发标记，后续使用请核实适用权限。

## 已归档的扩展文件

| 本地路径 | 用途 |
| --- | --- |
| assets/huawei-reusable-layouts.pptx | 五类可编辑样页 |
| assets/huawei-decision-evidence-pages.pptx | 三类决策与证据样页 |
| scripts/check_pptx.py | 原版结构与渲染检查脚本 |
| assets/icon.svg | 技能图标 |

## 参考文档

- [从源素材到成稿](references/source-to-slide.md)
- [五种内容页的使用说明](references/reusable-pages.md)
- [决策与证据规则](references/decision-evidence.md)
- [华为浅色胶片版式参考](references/huawei-light-layouts.md)
