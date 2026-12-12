# 现有 skill 地图（按环节选用，不要另造轮子）

**原则**：通用能力优先用现成 skill；**项目特有**的纪律才写进项目规程；
方法论本身要落成 skill 时按 `writing-skills` 的规范写。

**表与主文件 §五 是同一张表**：skill 集合必须完全一致，只是这里多一列"本机路径"，
每行多写一句"怎么用"。

| 流程环节 | skill | 怎么用 | 本机路径 |
|---|---|---|---|
| 把口径问透、逼出取舍 | `grilling`（`grill-me` 是入口） | 决策画成设计树，一轮问一批、每问附建议答案 | `~/.codex/skills/grilling`、`~/.codex/skills/grill-me` |
| 动手前先问清到底要做什么 | `brainstorming` | 一次问清目的、约束与不做的事，避免按错误理解开工 | `~/.codex/skills/brainstorming` |
| 拷问并同时留痕 | `grill-with-docs` | 拷问＋产出 ADR 与术语表 | `~/.codex/skills/grill-with-docs` |
| 术语与架构决策记录 | `domain-modeling` | 术语表＋ADR；多上下文用 `GLOSSARY-MAP.md` | `~/.codex/skills/domain-modeling` |
| 对话→规格 | `to-spec` | 不追问，直接综合 | `~/.codex/skills/to-spec` |
| 规格→带阻塞边的票据 | `to-tickets` | 阻塞边＝写集互斥与依赖顺序 | `~/.codex/skills/to-tickets` |
| 按规格实现 | `implement` / `implement-spec` | 子代理执行入口 | `~/.codex/skills/implement`、`~/.codex/skills/implement-spec` |
| 逐条派实现子代理＋每条复核 | `subagent-driven-development` | 一条任务派一个全新实现子代理，交回后复核（规格符合度＋代码质量），全部做完再整体复核一次 | `~/.codex/skills/subagent-driven-development`（Claude 侧同名软链） |
| 大体量路线 | `wayfinder` | 画成决策票据地图，一次解决一个决策 | `~/.codex/skills/wayfinder` |
| 待办分类与任务书 | `triage` | 分类→验证→拷问→agent-ready brief | `~/.codex/skills/triage` |
| 长期统筹与日程 | `chief-of-staff` | 管子代理与日程（护栏执行者） | `~/.codex/skills/chief-of-staff` |
| 设计护栏/工作流 | `loop-me` | 拷问式产出 workflow specs | `~/.codex/skills/loop-me` |
| 复盘回写 | `retro` | 改进建议回写进本 skill | `~/.codex/skills/retro` |
| 与用户一起写文档 | `doc-coauthoring` | 结构化写文档流程 | `~/.codex/skills/doc-coauthoring` |
| 用户没听懂 | `wait-what` | 重新表述，用项目统一词汇 | `~/.codex/skills/wait-what` |
| 架构深化 | `codebase-design` ＋ `improve-codebase-architecture` | 模块/接口/深度词汇；先扫再拷问 | `~/.codex/skills/codebase-design`、`~/.codex/skills/improve-codebase-architecture` |
| 写计划 | `writing-plans` | 落 `docs/plans/YYYY-MM-DD-<name>.md` | `~/.codex/skills/writing-plans` |
| 逐条执行计划 | `executing-plans` | 照做并留痕 | `~/.codex/skills/executing-plans` |
| 并行派活 | `dispatching-parallel-agents` | 一域一代理；不要继承会话上下文 | `~/.codex/skills/dispatching-parallel-agents` |
| 收尾前的证据 | `verification-before-completion` | 没跑过的别写成"已通过" | `~/.codex/skills/verification-before-completion` |
| 改完自审 | `code-review` | 评审改动（标准与规格两条轴并行复核） | `~/.codex/skills/code-review` |
| 主动发出评审请求 | `requesting-code-review` | 派一个评审子代理并给足上下文，合并前先过一轮 | `~/.codex/skills/requesting-code-review`（Claude 侧同名软链） |
| 接评审意见 | `receiving-code-review` | 逐条核实意见再改，不确定就问，不照单全收 | `~/.codex/skills/receiving-code-review`（Claude 侧同名软链） |
| 测试先行 | `tdd` | 判据先写 | `~/.codex/skills/tdd` |
| 难定位的缺陷诊断 | `diagnosing-bugs` | 按诊断回路逐步定位，先形成假设再验证 | `~/.codex/skills/diagnosing-bugs` |
| 用一次性原型回答设计问题 | `prototype` | 写个可丢弃的原型把问题问实，验完就丢 | `~/.codex/skills/prototype` |
| 调研并落成仓库里的文档 | `research` | 派后台代理查公开资料，结论写进仓库 Markdown | `~/.codex/skills/research` |
| 工作树隔离 | `using-git-worktrees` | 建/清理工作树 | `~/.codex/skills/using-git-worktrees` |
| 分支收尾 | `finishing-a-development-branch` | 验完再合、给选项 | `~/.codex/skills/finishing-a-development-branch` |
| 提交前的机械护栏 | `setup-pre-commit` | 提交时自动跑格式化、类型检查与测试 | `~/.codex/skills/setup-pre-commit` |
| 写 skill | `writing-skills` | 规范与验证 | `~/.codex/skills/writing-skills` |
| 需要新能力 | `find-skills` | 先找现成的 | `~/.codex/skills/find-skills` |
| 上下文与人类负担 | `writing-for-agents` | context load vs cognitive load；人类是索引 | `~/.codex/skills/writing-for-agents` |
| 会话交接 | `handoff` | 压成交接文档 | `~/.codex/skills/handoff` |
| 给用户看的决策卡与状态说明 | `internal-comms` | 决策卡、阶段小结、待办清单：结论先行、只答当前问题 | `~/.codex/skills/internal-comms` |

**用法要点**
- `grilling` 家族最值得常用：它把"丢给用户一串选项"变成**有结构的拷问**，
  天然产出"选项与取舍＋建议"。
- `to-tickets` 的**阻塞边**与"依赖顺序即合并顺序"是同一件事的两种说法。
- `chief-of-staff` 明确管日程 ⇒ 定时护栏可以整体交给它跑。
- `subagent-driven-development` ＝ 本 skill "逐条派实现子代理＋逐条复核"的现成实现，
  与主文件 §二"设计归主代理、实现归子代理"是同一件事的两种粒度，**不要两套并行**。
- `code-review` 是**自己去评审**，`requesting-code-review` 是**派人来评审**，
  `receiving-code-review` 是**拿到意见后怎么办**，三者分工不同。
- `internal-comms` 负责**给用户看的那一份**：决策卡、阶段小结、待办清单——
  与 `user-direction-and-gates.md` 的卡片形态配套（结论先行、一屏一卡、含"怎么回复"）。
- **主代理自己也要用 skill**，不许把使用全部外包给子代理；每个阶段至少亲自用一次。

**怎么查本机装了哪些 skill**（改动这张表前先跑一次，缺什么再补）：

```
ls -d ~/.codex/skills/*/ ~/.agents/skills/*/ ~/.claude/skills/*/
```

同名 skill 装在多个 root 下只算一个；本表每个 skill 都必须能在这条命令的输出里找到路径。

**通路注（状态会漂移，当场查）**：本表第一列的每个 skill 都可能只在某一条通路上装得上。
`scripts/check_selfcheck.py` 会把"本机没有的"与"**只装在 Claude 通路（Codex 调不到）**"分开列出——
**以它的当场输出为准**，不要照抄这里的旧结论。
（2026-12-11 实测：`subagent-driven-development`、`requesting-code-review`、`receiving-code-review`
已在 `~/.codex/skills/` 装上，两条通路都能调；此前"Codex 通路不接"的说法已作废。
若某个 skill 真的只装在 Claude 通路，Codex 侧的等价做法是：`code-review` 替 `requesting-code-review`，
§三的任务书形态替 `subagent-driven-development`，`verification-before-completion` 顶收尾证据。）
