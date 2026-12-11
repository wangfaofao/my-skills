# 完整配方与踩坑清单

## 0. 依赖

```bash
python3 -c "import docx, matplotlib, fontTools"   # 缺什么装什么
which soffice pdftoppm                             # 校验工具
```
`soffice` 缺失时：无法转 PDF → 无法自检 → **不要交付**，先装 LibreOffice。

## 1. 中文图形字体（最容易踩的坑）

matplotlib 的 `font_manager.addfont("*.ttc")` 只会注册**第一个**字面。
NotoSansCJK-Regular.ttc 的第一个字面是 **Ethiopic** → 中文全是豆腐块，且不报错。

```bash
python3 scripts/cjk_font.py --out fonts/     # 抽出 NotoSansSC-{Regular,Bold}.ttf
```
或在绘图脚本里 `figure_templates.setup_cjk()`（自动抽取 + 注册 + 设 rcParams）。

画布里用 `plt.rcParams['font.family'] = 'Noto Sans CJK SC'`；
负号乱码 → `plt.rcParams['axes.unicode_minus'] = False`。

## 2. 出图规范

- 尺寸 11–12 in 宽，插入 Word 时 16–16.6 cm（正文宽约 16.6 cm）。
- `dpi=200, facecolor='white'`，`bbox_inches='tight'`。
- 画布坐标用 0–100 归一化，`ax.axis('off')`，自己画 box/arrow。
- 字号：图题 14–16，框标题 9–10，框内 8–9。**正文 10.5pt 与图中 8pt 视觉等大**，别再小。
- 文字太多就换行（`\n`），不要靠缩小字号硬塞。
- 配色与 Word 主题一致：navy `1F4E79` / green `2E7D32` / brown `8E5A00` / purple `6A1B9A`，
  浅色底 `#E8F0F8` `#E9F5EA` `#FDF3E0` `#F3EAFB`，中性 `#F2F2F2`/`#F7F7F7`。

### 常见溢出与修法

| 症状 | 原因 | 修法 |
|---|---|---|
| 框内文字压边 | 文本行数 > 框高可容纳 | 加高框 `h` 或 `\n` 手动换行，**不要**降字号 |
| 上下框重叠 | y 坐标步进 < 框高+间距 | 步进 = 框高 + 1.4 左右 |
| 标题被框盖住 | 标题 y 与框 y 区间重叠 | 标题放 y≥94，框顶 ≤ 92 |
| 底部注释条盖住最后一列 | 底部条 y+高度 与末行框 y 相撞 | 末行框底 ≥ 注释条顶 + 2 |
| 长句横向出框 | 单行字符过多 | 手动断行，框宽 ≥ 44 时每行约 ≤ 22 个汉字 |

## 3. Word 排版

全部用 `scripts/docx_style.py` 的 `Report` 类，别从零手搓 python-docx。

必须知道的三个 XML 细节：
1. **中文字体**：只设 `run.font.name` 对中文无效，必须写 `w:rFonts/@w:eastAsia`（`setfont()` 已做）。
2. **单元格底纹**：`w:shd` 挂在 `w:tcPr` 上，`w:fill` 是无 `#` 的十六进制。
3. **页码域**：`w:fldSimple w:instr="PAGE"` 追加到页脚段落；Word 首开需手动更新域（Ctrl+A → F9）。

段落设置：A4、上下 2.2cm / 左右 2.2cm、正文 10.5pt、行距 1.35、段后 4pt。

## 4. 自检闭环（不可省）

```bash
bash scripts/build_and_check.sh out.docx preview
# → preview/out.pdf + preview/p-*.png（每页一张）
```
然后**逐页打开 PNG 目视**：文字压边？表格断行难看？图被切一半？页尾孤行？图注与图分离？
每轮修改后重跑。python-docx 不会告诉你哪里坏了。

## 5. 迭代节奏

1. 先定**图的骨架**（数据 + 模板），出图 → 目视 → 定稿。
2. 再写正文脚本（内容用 Python 数据结构，便于增删）。
3. 转 PDF 逐页看 → 修版式 → 再转。
4. 通常 2–3 轮。

## 5.1 交付前最后一步（别漏）

```bash
cp out.docx "信号级仿真模型-需求澄清决策树与沟通策略手册.docx"
cp preview/out.pdf "信号级仿真模型-需求澄清决策树与沟通策略手册-预览版.pdf"
```
- **主交付是 docx**，必须与 PDF 并列放在工作目录根下；不要让用户自己去 `preview/` 里翻。
- PDF 一律带 `-预览版` 后缀，并在话术里说明它是 docx 的渲染快照。
- 交付前用 `python3 -c "from docx import Document; d=Document('*.docx'); print(len(d.inline_shapes), len(d.tables))"` 确认图片与表格都在。

## 6. 内容脚本的组织

内容与版式分离：正文脚本只写 `rep.h1(...) / rep.para(...) / rep.table(...)`，
所有样式常量在 `docx_style.py`。章节多时把数据放在 `sections = [...]` 列表里循环渲染。
