# 网页版运行说明

网页对话中的附件路径由运行环境分配。将下列命令里的 S 替换成实际技能目录，将示例文件名替换成工具能读到的路径。建议每次生成使用新的输出目录。

## 普通生成

```sh
python3 -X utf8 "S/scripts/ppt.py" plan deck.json
python3 -X utf8 "S/scripts/ppt.py" make deck.json run1 --pptx --lite
```

从 run1 交付 deck.pptx。可选的 SVG、预览网页、布局检查同在输出目录中。精简模式使用估算字形。若有渲染工具，应检查文字换行、图形与边界。使用 Word 或 PDF 附件时，可用会话已有的文档读取工具提取事实和页码，再写入业务 JSON。

## 复用 ICT 原生图形

```sh
python3 -X utf8 "S/scripts/ppt.py" ict --find "案例 时间轴"
python3 -X utf8 "S/scripts/ppt.py" ict --spec deck.json --template "PPT模板-浅色版16-9.pptx" --reference "Huawei-ICT-2025-Native.pptx" -o ict-result.pptx
```

原生复用依赖 python-pptx 1.0.2、指定浅色底板和 ICT 2025 原稿。分别上传两份 PPTX 附件并传入其实际路径。网页版压缩包提供设计索引、规则与示例。按关键词查询可得到页码与标签。预览字段为空时，可以在会话所附原稿中打开对应页。缺附件或依赖时，可用标准入口生成相同业务关系的图形，并向用户说明该次交付采用的版式。
