---
name: engineering-collaboration
description: Use when running a long-lived engineering project with subagents, when a task needs several agents or a worktree, when the user must rule on scope or trade-offs, when a decision must be recorded and later superseded, when a probe or test must not be trivially true, or when subagents keep circling without landing work. Covers the main-agent/subagent split, goal-shaped task briefs, effort selection, worktree and git discipline, scheduled guardrails, and the design-document vs work-record-document split.
---

# 工程协作方法论（主 skill）

**定位**：给**主代理**用的协作方法论。它**不重复通用工程纪律**——那些由既有 skill 与项目规程承担
（见 §五 调用表）；这里只放**推不出来的四样**：分工的落法、任务书的形态、护栏的形态、文档与决策的形态。

**领域特有的纪律**（真值纪律、物理粒度、环境与策略边界）**不进这个 skill**，留在项目规程里（如 `AGENTS.md`）。

**四条核心**：**设计归主代理，实现归子代理；粒度先定，细节后置；决策要留痕且可取代；量具不许恒真。**

## 一、通用纪律去哪找（不要在这里重复）

| 纪律 | 归谁 |
|---|---|
| 结论先行、只答当前问题、业务逻辑说人话 | `writing-for-agents` ＋ 项目规程的表达纪律 |
| 量具不许恒真、红测要真红、证据先于断言 | `verification-before-completion`、`code-review`、`tdd` |
| 注释只写看不出来的信息、改行为与改注释分开提交 | 项目规程 |
| 一次做一件事、DRY、YAGNI | `writing-plans` |

**本 skill 只补这些没被覆盖的地方。**

**与项目规程的关系**：项目有规程就**两者同时在场**（规程管项目特有的纪律，本 skill 管协作形态）——
实测同时在场优于任一单独在场：多出来的产出是**可落地的迁移方案**，不是又一遍纪律。
没有规程的场合（例如换了一个项目），本 skill 自己就是规范来源。

## 二、分工落法（主代理）

| 层 | 谁做 | 产出 |
|---|---|---|
| 架构层 | **主代理** | 分层（基础算法／业务逻辑／接口层）、模块职责与边界、模块间接口、依赖方向、扩展点 |
| 模块设计 | **主代理** | 类、成员、方法、参数、返回、所有权、错误语义——**只到签名，不写实现体** |
| 模块实现 | **子代理** | 函数体、算法、边界处理、错误路径；不改接口、不改边界 |
| 研究 | **子代理**（只读） | **事实**（现在这样吗、实际多少）；**设计问题不许外派** |

**信息量分工**：主代理范围大、深度浅；子代理范围小、深度深。
任务书里若出现"这个边界归谁管""两个方案选哪个"⇒ 派错了：把答案定死写进任务书，或自己做。

**子代理不继承主代理的会话上下文**——凡是你"以为对方知道"的事，都必须写进任务书。

**子代理的模型与 effort**：**模型不指定**（继承主代理当前模型），**只给 effort**
（`medium`／`high`／`xhigh`；不用 `low`／`max`）。判据见 `references/dispatch-and-worktrees.md`。

## 三、任务书（`/goal` 形态）

每个子任务写成**一个可验收的目标**。七件套 ＋ 两条派活参数：

```
目标：<一句话，做完能拿什么证据说明它成了；把验收写进目标句本身>
范围：<读哪些文件；写哪些文件（写集）>
不做：<明确排除；不许顺手改的地方>
方案：<改哪里、怎么改；签名与口径已定死的地方直接写>
判据：<数字或命令；含"红测必须真红""与基线逐个对照"这类要求>
交付：<交哪个文件／什么产物；回报哪几项>
纪律：<禁止块，原样附上>
派活参数：effort=<档位>（选档理由一句）；模型不指定，继承主代理
子代理自守：<指向 subagent/subagent-self-discipline.md 的路径，并写明"开工前完整读一遍">
```

**只写"子代理不知道但必须知道"的东西**：文件、名字与签名、取值与口径、判据、不做的边界。
不写他们本来就会做的常规实现。

**粒度闸门**（派活前主代理自己过）：做哪些／不做哪些／怎么算做完；取舍要用户拍板；
用户没拍板过的粒度，子代理不得自行扩张。

**"逐条核实"类的活要额外写死节奏**：交付物是文件而不是数字的活（同步文档、清清单），
子代理容易一路核实到底、一行不落 ⇒ 任务书里写明"**改一处提交一次，核实与落盘交替**"，
并给交回时限。

## 四、护栏与闸门（写成日程，不是提醒）

护栏分两类，**不要混在一张表里**：**周期护栏**是定时跑的任务，**派活闸门**是每次派活前挡一次。
两类各自的行数都要少——行数越多，落地时被复现得越少（实测：七行混排时只复现 3～6 行，
按下面两组各 3～4 行排，复现率明显更高）。

### 4.1 周期护栏（定时跑，每条写清：频率 · 检查什么 · 判定 · 触发后做什么 · 谁负责）

| 护栏 | 频率 | 判定 | 触发后 |
|---|---|---|---|
| 子代理进度巡视 | 每 30 分钟 | 连续两个周期**没有新文件／新产物**（不看"是否还在跑"） | 介入：自己给明确方案，或请用户拍板 |
| 工作记录文档巡检 | 每小时或每轮结束 | 三类陈旧：做完却还留着／已拍板却还在拍板栏／已落地却还写着待修 | 就地改那一份文档并提交 |
| 数字与证据新鲜度 | 每次改实现或量具之后 | 验收报告覆盖的提交号落后于 HEAD，或文档里的数字不是实测值 | 重跑并重算，只改数字不改结论 |
| 决策一致性 | 每若干轮 | 同一件事两处口径矛盾 | **替换**旧条目并标注取代关系 |

### 4.2 派活闸门（每次派活前挡一次，不是定时任务）

| 闸门 | 判定 | 触发后 |
|---|---|---|
| 粒度闸门 | 任务书里"不做哪些"为空，或含开放设计题 | 补齐再派 |
| 依赖顺序 | 前置未合入主线 | 改派只读调研活，或等前置合入 |

### 4.3 护栏自身的纪律
- **要能处置，不能只报警**（只报不处置的护栏等于没有）；
- **判定不许恒真**：基于新产物，不基于"还在跑"；
- **每条护栏都要有取样块**：定期造一个能触发它的小样本，验证判定链路真的会触发；
  连续两次不触发就把它停用（不许让它继续报绿）；
- 产物要有痕；护栏之间别互相踩（写集互斥 ＋ 同拍固定执行顺序）。

## 五、现有 skill 的调用点（**按环节显式调用，不要另造轮子**）

| 环节 | 调用哪个 skill | 怎么用 |
|---|---|---|
| 把口径问透、逼出取舍 | **`grilling`**（`grill-me` 是它的入口） | 决策画成设计树，一轮问一批、每问附建议答案；用来做"做哪些／不做哪些" |
| 动手前先问清到底要做什么 | **`brainstorming`** | 一次问清目的、约束与不做的事，避免按错误理解开工 |
| 拷问的同时留下决策与术语 | **`grill-with-docs`** | 拷问 ＋ 同时产出 ADR 与术语表 |
| 术语表、架构决策记录 | **`domain-modeling`** | 术语表＋ADR；多上下文用 `GLOSSARY-MAP.md` 指向 |
| 把对话综合成规格 | **`to-spec`** | 不追问，直接综合已有对话与代码认知 |
| 把规格拆成带阻塞边的票据 | **`to-tickets`** | "一枪一个"票据＋**阻塞边**＝写集互斥与依赖顺序 |
| 按规格/票据实现 | **`implement`** / **`implement-spec`** | 子代理执行的入口 |
| 逐条派实现子代理 ＋ 每条复核 | **`subagent-driven-development`**（只在 Claude 通路） | 一条任务派一个全新实现子代理，交回后复核（规格符合度 ＋ 代码质量），全部做完再整体复核一次；**Codex 通路不接这个 skill**，改用本 skill §三 的任务书形态 ＋ `code-review` 顶上 |
| 体量很大的路线 | **`wayfinder`** | 画成"决策票据地图"，一次解决一个决策 |
| 待办分类与产出任务书 | **`triage`** | 分类→验证→必要时拷问→产出 agent-ready brief |
| 长期统筹与日程 | **`chief-of-staff`** | 长期目标＋协调子代理与**日程**（护栏的长期执行者） |
| 设计护栏／工作流本身 | **`loop-me`** | 用拷问式产出 workflow specs |
| 会话复盘、把坑回写进 skill | **`retro`** | 复盘产出改进建议 ⇒ 回写本 skill |
| 与用户一起写文档 | **`doc-coauthoring`** | 结构化写文档流程 |
| 用户没听懂你的表述 | **`wait-what`** | 重新表述，用项目术语表的统一词汇 |
| 模块/接口/深度词汇与深化 | **`codebase-design`** ＋ **`improve-codebase-architecture`** | 先扫出改进点，再拷问 |
| 写实施计划 | **`writing-plans`** | 计划落 `docs/plans/YYYY-MM-DD-<name>.md` |
| 逐条执行计划（主代理自己上手） | **`executing-plans`** | 计划已想清楚，照做并留痕 |
| 并行派活 | **`dispatching-parallel-agents`** | 一域一代理；**不要让子代理继承会话上下文** |
| 收尾前的证据 | **`verification-before-completion`** | 没跑过的别写成"已通过" |
| 改完自审 | **`code-review`** | 评审改动 |
| 主动发出评审请求 | **`requesting-code-review`**（只在 Claude 通路） | 派一个评审子代理，给足上下文，合并前先过一轮；Codex 通路用 `code-review` |
| 接评审意见 | **`receiving-code-review`**（只在 Claude 通路） | 逐条核实意见再改，不确定就问，不照单全收；Codex 通路靠 §三 验收前的抽查清单顶上 |
| 测试先行 | **`tdd`** | 判据先写 |
| 难定位的缺陷诊断 | **`diagnosing-bugs`** | 按诊断回路逐步定位，先形成假设再验证 |
| 用一次性原型回答设计问题 | **`prototype`** | 写个可丢弃的原型把问题问实，验完就丢 |
| 调研并落成仓库里的文档 | **`research`** | 派后台代理查公开资料，结论写进仓库 Markdown |
| 工作树隔离 | **`using-git-worktrees`** | 建/清理工作树 |
| 分支收尾 | **`finishing-a-development-branch`** | 验完再合、给选项 |
| 提交前的机械护栏 | **`setup-pre-commit`** | 提交时自动跑格式化、类型检查与测试 |
| 写／改 skill 本身 | **`writing-skills`** | 写 skill 的规范与验证 |
| 需要新能力时 | **`find-skills`** | 先找现成的，别自己造 |
| 上下文负担与人类负担 | **`writing-for-agents`** | context load vs cognitive load；**人类是索引** |
| 会话交接 | **`handoff`** | 把当前会话压成交接文档 |

**怎么查本机装了哪些 skill**（表里点名的每个都要能给出路径）：
`ls -d ~/.codex/skills/*/ ~/.agents/skills/*/ ~/.claude/skills/*/`——同名 skill 装在多个 root 下只算一个；
`subagent-driven-development`、`requesting-code-review`、`receiving-code-review` 三个只装在
`~/.claude/skills/`（Claude Code 通路），**Codex 通路不接**（软链已按要求撤掉）⇒
Claude 里照常调用；Codex 里用本 skill §三 的任务书形态 ＋ `code-review` ＋ `verification-before-completion` 顶上。

## 六、指针（按需读，不要一次全塞进上下文）

- `references/dispatch-and-worktrees.md` —— 任务书模板细节、effort 判据、工作树与 git 职责
- `references/guardrails-and-schedules.md` —— 护栏怎么写、介入流程、巡查判定
- `references/docs-and-decisions.md` —— 设计文档 vs 工作记录文档、待拍板/待实现分档、决策增删改查
- `references/gauges-and-verification.md` —— 我们特有的量具口径（前提式判据必须另有取样块）
- `references/checklists-and-antipatterns.md` —— 检查清单、反模式、**本 skill 的验证记录与借口清单**
- `references/existing-skills-map.md` —— §五 的完整版与选用细节
- `subagent/subagent-self-discipline.md` —— **给子代理**：开工前、只读边界、改动、量具、git、汇报格式、可调 skill
- `scripts/check_selfcheck.py` —— **自检这个 skill 自身**：指针文件在不在、两张调用表一不一致、表里点名的 skill 本机装没装（改完 §五 跑一遍）

## 七、每次开工的自检

1. 这是事实、实现还是设计？设计我自己定了吗？
2. 粒度闸门过了吗（做哪些／不做哪些／怎么算做完）？
3. 任务书七件套 ＋ 两条派活参数 ＋ 自守段引用，齐了吗？
4. 该调哪个现有 skill（见 §五）？
5. 需要用户拍板的部分有哪些？现在一次问清。
