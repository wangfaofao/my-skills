---
name: cn-report-docx
description: Build illustrated Chinese/English A4 Word reports (需求手册、方案说明、技术报告、评审材料) with hand-drawn matplotlib diagrams and a fixed formal layout — CJK font extraction, python-docx layout primitives, decision-tree/branch/layer/matrix/timeline figure templates, and a build→PDF→PNG self-check loop. Use when the deliverable must be a .docx with figures, tables, captions, page numbers and print-ready A4 pagination. Not for plain Markdown→Word text conversion, PPT, or brand/illustration-heavy design.
---

# 中文图文报告（Word）生成

把结构化内容 + 图形需求，产出**图文并茂的 A4 Word 文档**，并自带版式自检闭环。

## 何时用 / 何时不用

用：交付型中文文档，需要手绘流程图/决策树/分层图，需要页码、页脚、表格底纹、图注，要迭代 3 轮以上。
不用：纯文本搬运（用 `md-to-docx`）、PPT/Excel/PDF 表单（用 `pptx`/`xlsx`/`pdf`）、大字号品牌化视觉（用 `frontend-design`/`canvas-design`）。

## 固定流程

1. **装依赖**：`python-docx`、`matplotlib`、`fontTools`；校验工具 `soffice`、`pdftoppm`。
2. **抽中文字体**：`python3 scripts/cjk_font.py --out fonts/` → 得到 `NotoSansSC-{Regular,Bold}.ttf`。
   matplotlib 直接读 `.ttc` 会取到错误的字面（如 Ethiopic），**必须先抽取**。
3. **画图**：从 `scripts/figure_templates.py` 取模板（决策树主图 / 分层带 / 左右分岔树 / 矩阵阶梯 / 时间线），只换数据不改骨架。
   统一 `dpi=200, facecolor='white'`，每图控制在 11–12 in 宽，插入 Word 时 16 cm 左右。
4. **排版**：用 `scripts/docx_style.py` 的原语写内容脚本，不要从零手搓 python-docx 细节。
5. **自检**：`bash scripts/build_and_check.sh out.docx` → 生成 `preview/*.pdf` 与逐页 PNG，**逐页目视**后修版式再交付。

## 不可省的四条约束

- **CJK 字体必须嵌入图片**：matplotlib 出图时已把字形烧进 PNG；Word 正文另设 `w:eastAsia` 字体，两者是两件事。
- **先出图、后排版**：图的宽高比决定它在 Word 里的占页高度，图没定型不要先排文字。
- **必做自检**：python-docx 不会告诉你哪里溢出。每轮改完必须重新转 PDF 看图。
- **交付物是 .docx**。PDF 只是校验副产物，命名必须带 `-预览版` 后缀，避免用户以为拿到的是 PDF。
  交付清单写法固定为：`<名>.docx`（主交付）+ `<名>-预览版.pdf`（副产物），两者并列放在工作目录根下，不要把主交付藏进 `preview/` 这类构建目录里。

## 交付清单（每次都按这个交）

1. `<名>.docx` —— **主交付**，可编辑的 Word 文件，含全部图表与版式。
2. `<名>-预览版.pdf` —— 由上面的 docx 用 LibreOffice 渲染，仅供免装 Word 时快速查看 / 排版留证。
3. 交付话术里**先说 docx**，并说明 PDF 是它的渲染快照；不要只给 PDF 链接。

## 版式默认（公文风、克制）

A4 / 上下 2.2cm 左右 2.2cm；正文 10.5pt、行距 1.35；标题 H1 16pt 带主题色下边框，H2 13.5pt；
四段主题色：A 深蓝 `1F4E79`、B 绿 `2E7D32`、C 棕 `8E5A00`、D 紫 `6A1B9A`；
表格深蓝表头 + 隔行 `F5F7FA` 底纹；页脚居中"第 N 页 | 文档名"。

## 深入资料

- `references/workflow.md` — 每步的完整配方、常见溢出与踩坑清单、图模板参数说明
- `references/content_schema.md` — 内容脚本的数据形状（章节、问答块、表格、附录清单）
- `scripts/docx_style.py` — 排版原语，直接 import 使用
- `scripts/figure_templates.py` — 五个图模板
