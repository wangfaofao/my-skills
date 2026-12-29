# 中文需求 → 英文检索关键词

skills.sh 是 **Algolia 英文全文索引**，字段是 skill 的英文 name + description。中文查询几乎必然落空（实测中文最高命中 201 安装，英文能命中 100 万+）。

用法：把用户的中文需求拆成 **2–4 个完整英文词**一起搜（层 3 会自动同时跑 fuzzy + semantic 两种匹配）。

## ⚠️ 选词的三个硬规则（实测）

1. **用完整的英文词，不要截断。** `duplication` ✅ 精准命中；`duplicat` ❌ fuzzy 降级成
   噪音。同理 `refactoring` ✅ 而 `refactor` ⚠️（后者噪音更多）。
2. **单词查最准。** 单词走 fuzzy（按 skill **名字**匹配）；多词会切到 semantic
   （按**描述**向量匹配），噪音大且**词序敏感**。
3. **多词按「修饰词 + 名词」的英文习惯顺序**：`code duplication` ✅、
   `test driven development` ✅、`unit test` ✅；`duplicate code` / `code duplicate` ❌。

## 一、文档与办公

| 中文需求 | 关键词 | 备注 |
|---|---|---|
| 做 PPT / 幻灯片 | `pptx` `slide` `presentation` | **`ppt` 搜不到**，官方 skill 叫 `pptx` |
| 做 Word 文档 | `docx` `word document` | `document` 太泛，会撞一堆文档解析类 |
| 做 Excel / 表格 | `xlsx` `spreadsheet` | |
| 做 PDF | `pdf` `form filling` | PDF 表单填写是独立能力 |
| 中文图文报告 | `chinese report` `figure diagram` | |
| 写技术文档 | `documentation` `readme` `technical writing` | |
| 写 changelog | `changelog` `release notes` | |
| 内测公告 / 内部沟通 | `internal comms` `announcement` | |
| 画架构图 / 流程图 | `diagram` `mermaid` `architecture` | |
| 生成配图 / 海报 | `image` `poster` `illustration` `canvas` | |
| 品牌视觉规范 | `brand guidelines` `theme` | |
| 网页作品集 | `web artifact` `landing page` | |

## 二、编码与质量

| 中文需求 | 关键词 |
|---|---|
| 写代码 / 实现功能 | `implement` `feature development` `coding` |
| 代码审查 | `code review` **`code examine` 是错的** |
| 重构 / 改架构 | `refactoring` `architecture` `modularization` |
| 减少重复代码 | `code duplication` `deduplication` `refactoring` `code clone` |
| 排查 bug | `debugging` `diagnose` `troubleshoot` |
| 写测试 | `tdd` `unit test` `jest` `pytest` `testing` |
| E2E / 浏览器测试 | `e2e` `playwright` `cypress` `browser testing` |
| 探索式 QA | `dogfood` `exploratory testing` `qa` |
| 写 CLAUDE.md / agent 指令 | `agent instructions` `writing for agents` `claude md` |
| 造新 skill | `skill creator` `new skill` |
| 挖需求 / 拆票 | `spec` `tickets` `research` `discovery` |
| Git / 提交规范 | `git` `commit` `pull request` |

## 三、工程与运维

| 中文需求 | 关键词 |
|---|---|
| 部署 | `deployment` `kubernetes` `ci cd` `release` —— 单搜 `deploy` 太泛 |
| 发布上线 | `shipping` `launch` `release` |
| CI / 流水线 | `ci` `pipeline` `github actions` |
| 容器 / 编排 | `docker` `kubernetes` `container` |
| 监控告警 | `observability` `monitoring` `logging` |
| 数据库 | `database` `sql` `postgres` `migration` |

## 四、Web 与前端

| 中文需求 | 关键词 |
|---|---|
| 前端设计 | `ui ux` `design system` `web design` `frontend design` |
| 界面好不好看 | `visual design` `styling` `layout` |
| 网页现代化 | `modern web` `baseline` `css` |
| 浏览器自动化 | `browser automation` `playwright` `scraping` `puppeteer` |
| 无头浏览器截图 | `screenshot` `headless` |
| 爬数据 | `scraping` `crawler` `web extract` |
| 动画 | `animation` `motion` `p5` |

## 五、流程与协作

| 中文需求 | 关键词 |
|---|---|
| 头脑风暴 / 拷问想法 | `grill` `stress test` `brainstorm` |
| 多 agent 并行 | `subagent` `parallel` `orchestration` |
| 长期项目跟进 | `project management` `work log` `decisions` |
| 访谈 / 问卷 | `interview` `questionnaire` `survey` |
| 教学 | `teach` `tutorial` `guide` |

## 六、检索技巧

1. **一次给 2–4 个完整词**，层 3 自动跑 fuzzy + semantic，结果标 `[名字命中]` / `[描述命中]`。
2. **优先信 `[名字命中]`**（精准）；`[描述命中]` 要再用 `verify_skill.py` 核一遍。
3. **太泛的词先躲开**：`document` `test` `design` `code` `ai` 会淹没结果。
4. **命中太多时加限定词**：`review` → `code review` → `security review`。
5. **命中太少时换同义词重搜**：`unit testing` 没结果就试 `tdd`、`jest`、`pytest` 分开搜。
6. **搜不到先看官方源**：`anthropics/skills`（文档/设计）、`vercel-labs/skills`（前端）、`mattpocock/skills`（TypeScript 工程流）、`ComposioHQ/awesome-claude-skills`（聚合）。
7. **层 1 命中就别往下搜** —— 本地已装的就是最省事的那一个。
