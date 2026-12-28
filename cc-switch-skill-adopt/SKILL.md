---
name: cc-switch-skill-adopt
description: Detect, convert, and clean up agent skills that were installed outside CC Switch (typically by `npx skills add` / npm), so every skill ends up under CC Switch management. Reads the npm agents lock file to recover each skill's upstream GitHub repo, reports which skills are unmanaged, guides the CC Switch import that re-attaches the upstream coordinates, then removes the leftover npm copies and lock entries. Use when the user asks to clean up / 收编 / 转为 cc-switch 安装 stray skills, when CC Switch shows a banner saying some skills are not managed by it, or when npm-installed skills appear in agent directories.
---

# 收编 npm 装的 skill

把 `npx skills add` 之类装进来的 skill 全部收进 CC Switch 纳管，然后清掉外部那份。

## 何时用

- 用户说「把 npm 装的 skill 转成 cc-switch 装」/「清理一下没纳管的 skill」
- CC Switch 顶部出现横幅「本机有 N 个 Skill 不在 CC Switch 管理中」
- 某个 agent 目录里出现了 CC Switch 不认识的 skill
- 找不到某个 skill 的「更新」按钮（说明它是本地来源或压根没纳管）

## 背景：CC Switch 已经能做 80%

CC Switch 的「导入本机已有」**不是单纯搬文件**。导入时它会读 npm 的 lock 文件
（`~/.agents/.skill-lock.json`），从里面恢复这个 skill 的 `owner/repo/branch`：

- 自动把该仓库登记进「管理技能仓库」（`skill_repos` 表，enabled=true）
- 给 DB 行填上 `repo_owner` / `repo_name` / `repo_branch` / `readme_url`

所以导入完它就是个**带上游坐标的 skill** —— 能点「更新」、能在其它机器重装，
而不是退化成「本地」来源。**这正是「转为 cc-switch 安装」的关键。**

所以本 skill 只负责 cc-switch 不管的两段：**检测**（哪些是外部的、来源是谁）和**清理**（删掉外部那份）。

## 三步流程

### 第 1 步：检测

```bash
python3 ~/.claude/skills/cc-switch-skill-adopt/scripts/adopt_skills.py scan
```

输出每个可疑 skill 的：类型（external / divergent）、纳管状态、来源仓库、仓库内路径、出现在哪些 agent 目录。

分类含义：

| 类型 | 含义 | 处理 |
|---|---|---|
| `external` | 目录里有、CC Switch 完全不认识 | 走第 2 步导入 |
| `divergent` | 同名，但内容与 CC Switch 主副本不同 | 多半是 npm 装的另一份；内容若被本地改过，先备份再定 |
| `owned` | CC Switch 纳管的（软链或内容一致的应用副本） | 不用管 |

### 第 2 步：在 CC Switch 里收编（要人点，agent 不代劳）

1. CC Switch → **Skills** → **「添加 Skill」→「导入本机已有」**
   （或直接点顶部横幅里的「查看并导入」）
2. 在弹窗里搜到第 1 步列出的名字 → 勾选 → 勾上要启用的应用 → **「导入 N 个」**

导入完回「管理技能仓库」看一眼：来源仓库应该已经自动登记在里面了。

> **同名冲突**：如果 CC Switch 已经从**另一个仓库**装了同名 skill，导入会报
> 「技能目录 'xxx' 已被 <某个仓库> 占用」 —— 先在「已安装」里卸载那个，再导入。
> 若两者其实是同一个 skill，直接卸载外部那份即可（见第 3 步）。

### 第 3 步：清理外部那份

```bash
python3 ~/.claude/skills/cc-switch-skill-adopt/scripts/adopt_skills.py cleanup          # 演练
python3 ~/.claude/skills/cc-switch-skill-adopt/scripts/adopt_skills.py cleanup --yes    # 真删
```

- **只删已被 CC Switch 纳管的**。未纳管的一律跳过并提示 —— 顺序不能反。
- 删之前自动备份到 `~/.skill-adopt-backups/<时间戳>/<名字>/`
- 顺带清掉 lock 文件里的对应条目（其它条目保留）
- **从不写 CC Switch 的 SQLite**，只读它来校验纳管状态

## 干完后的收尾

- npm 的 lock 文件（`~/.agents/.skill-lock.json`）如果已经空了，整个删掉
- 删掉空的 `~/.agents/skills/`
- 「管理技能仓库」里如果留有登记项，按需停用或删除

## 安全约束

- ❌ 不删 `~/.cc-switch/skills/` 里的任何东西（那是主副本）
- ❌ 不删未被 CC Switch 纳管的外部 skill（先导入再删）
- ✅ 删除前一定先备份
- ✅ 默认演练，`--yes` 才真删

## 已知情况

- **agy 的目录是实体副本**（`~/.gemini/config/skills/`），不是软链。检测脚本按「内容是否与主副本一致」来判定归属，所以不会误报。
- **项目级安装**（`<project>/.agents/skills/` + `<project>/skills-lock.json`）检测得到，但**只报告不建议删** —— 项目内的东西归项目管。
- `~/.codex/skills/.system` 是 codex 自带的，跳过。
