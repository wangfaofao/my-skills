# 内容数据形状

## 章节结构

```python
sections = [
    dict(id="1", title="1  A 段：接口与前期工作约束", color="navy",
         intro="一段导语…",
         nodes=[
             dict(code="A1", title="前期工作的仿真系统 / 框架具体是什么？",
                  question="“我们这两个模型需要接入的仿真环境……”",
                  why="HLA 和 DIS 对“信号级”的承载方式完全不同……",
                  answer="若甲方答“HLA” → 追问 A2a：……\n若甲方答“DIS” → 追问 A2b：……",
                  figure=None),
         ]),
]
```
`color` 取 `navy` / `green` / `brown` / `purple`，同时决定标题色与该段图的主色。

## 三段式问答块

`rep.qa_block(question, why, answer)` —— 问法（蓝底）/ 为什么问（米底）/ 回答指向（绿底）。
`answer` 用 `\n` 分行表示不同的回答指向分支。

## 表格

```python
rep.table(
    ["编号", "节点", "待明确事项", "候选选项（勾选 / 排序）", "影响"],
    rows,                                   # list[list[str]]，单元内 \n 换行
    widths=[1.3, 1.4, 4.0, 5.6, 4.1],       # cm，总和 ≈ 16.4
    fs=8.6,                                 # 附录类长表可用 8.6
    label="表 6-1  甲方待明确项清单",
)
```
宽度总和控制在 16.4 cm 内，超出会被 Word 压缩或溢出页面。

## 图

```python
import figure_templates as ft
ft.setup_cjk()
ft.decision_tree("assets/fig1.png", stages=[
    ("A", "接口与前期工作约束", "能不能接上（先锁死）", "#1F4E79", "#E8F0F8",
     ["A1 仿真系统 / 框架", "A2 接口标准与数据字典", "A3 联邦成员 还是 被调库"]),
])
rep.img("assets/fig1.png", "图 1  需求澄清决策树总览", width=16.6)
```

其余模板签名：

| 模板 | 关键参数 | 用在 |
|---|---|---|
| `decision_tree` | `stages=[(key,title,subtitle,color,light,[items])]` | 多层多分支的总览 |
| `layered_bands` | `bands=[(name,desc,color,light)]`（粗→细自下而上）、`notes`、`footer` | 抽象层次/深度分级 |
| `branch_tree` | `root`, `branches=[(name,desc,questions,outcome,color)]` | 两个对立选项的分岔与后果 |
| `matrix_ladder` | `headers`, `rows=[(label,c1,c2,c3)]` | 多特性 × 多档位对照 |
| `timeline` | `slots=[(time,title,note)]`, `footer` | 会议议程 / 推进节奏 |

## 提示框

```python
rep.callout("甲方说不清的节点一律登记为待明确项。", theme="brown", label="边界纪律：")
```
`theme` 决定边框与标签颜色，`fill` 可覆盖底色。
