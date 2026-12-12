# engineering-collaboration

给**主代理**用的协作方法论：把"一个要长期推进的工程项目"拆成
**分工形态、任务书形态、护栏形态、文档形态、用户参与形态**五件事，
并配**可执行的量具**（自检 ＋ 变异取样块）保证这些形态不会腐化。

## 什么时候用

- 长期工程（多轮、多人／多代理、要交接）
- 需要拆成多个子代理并行推进
- 需要用户对**方向**拍板，而不是只看结果
- 实现要按 TDD 来，但**判据与实现必须由两个不同的代理写**
- 文档要能查"现在是什么状态"而不是"记了一堆流水账"

## 核心形态

| 形态 | 一句话 | 文件 |
|---|---|---|
| **分工** | 设计归主代理，实现归子代理，研究也归子代理（只读） | `SKILL.md` §二 |
| **任务书** | 一个可验收的目标 ＋ 七件套 ＋ effort 档位 | `SKILL.md` §三 |
| **双子代理 TDD** | 判据（红）与实现（绿）**必须两个不同的代理**，实现方**不许读判据** | `references/dispatch-and-worktrees.md` §4.2 |
| **护栏** | 写成日程与可检查项，不是提醒 | `references/guardrails-and-schedules.md` |
| **三类文档** | 工作（主+子）／用户沟通（主+用户）／设计（用户+主），各占一个目录 | `references/document-discipline.md` |
| **用户方向把控** | 方向确认门 ＋ 给用户看的决策卡 ＋ 「智能体决策」兜底 | `references/user-direction-and-gates.md` |

## 快速上手

```bash
# 1. 在新项目里造三类文档的骨架（空项目只铺骨架；中途加入已有项目会自动补模块设计文档）
python3 scripts/init_docs.py /path/to/project

# 2. 检查项目的文档纪律（工作条目的依据、决策是否"移动"而非"复制"、占位符残留、九项是否落地……）
python3 scripts/check_docs.py /path/to/project --strict
```

## 量具（这个 skill 的自检）

```bash
python3 scripts/check_selfcheck.py          # 自检：引用文件在不在、条款还在不在、机器状态有没有漂移
python3 scripts/mutation_check_selfcheck.py  # 变异取样块：逐条改坏条款，要求自检必须翻红
python3 scripts/validate_check_docs.py      # 文档纪律检查器的取样块：区分度／规则覆盖／敏感度
python3 scripts/validate_init_docs.py       # init_docs.py 的取样块：区分度／覆盖保护／敏感度
```

**"量具不许恒真"**：每把量具都有对应的变异取样块——改坏实现必须让判据翻红，
否则那条判据就是恒真的、不算数。

## 三条最容易踩的坑

1. **让实现方读到判据** ⇒ 产出只对样例成立。契约才是规格，判据只是它的投影。
2. **把方向责任委派给子代理**（任务书写"你自己定"）⇒ 子代理默默自己定了方向，用户全程不知情。
3. **决策只写在对话里** ⇒ 用户找不到、追不回，随分支消失。必须落文件并把路径给用户。

## 目录

```
SKILL.md          主文件（五条核心 ＋ 五个形态 ＋ 每轮必做清单）
references/       细则（派活／护栏／文档纪律／方向确认门／量具口径／反模式／验证记录）
scripts/          量具与脚手架
templates/        三类文档的模板（按目录分：work/ decisions/ design/）
subagent/         给子代理的自守段（开工前完整读一遍）
docs/             这个 skill 自己的三类文档（按它自己的纪律建）
```

## 验证记录

`references/checklists-and-antipatterns.md` §7～§15 记着历轮压测的数字、逐条归因与方法学教训。
结论落 master，**压测过程用完即删**（原始产物不构成证据，结论才是）。

## 许可

MIT
