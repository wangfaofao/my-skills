# 中文需求 → 英文检索关键词

skills.sh 是 **Algolia 英文全文索引**，字段是 skill 的英文 name + description。中文查询几乎必然落空（实测中文最高命中 201 安装，英文能命中 100 万+）。

用法：把用户的中文需求拆成 **2–4 个英文关键词**一起搜（脚本按 AND 匹配）。

## 一、文档与办公

| 中文需求 | 关键词 | 备注 |
|---|---|---|
| 做 PPT / 幻灯片 | `pptx` `slide` `presentation` | **`ppt` 搜不到**，官方 skill 叫 `pptx` |
| 做 Word 文档 | `docx` `word` | `document` 太泛，会撞一堆文档解析类 |
| 做 Excel / 表格 | `xlsx` `spreadsheet` | |
| 做 PDF | `pdf` `form fill` | PDF 表单填写是独立能力 |
| 中文图文报告 | `report` `chinese` `figure diagram` | |
| 写技术文档 | `docs` `documentation` `readme` | |
| 写 changelog | `changelog` `release notes` | |
| 内测公告 / 内部沟通 | `internal comms` `announcement` | |
| 画架构图 / 流程图 | `diagram` `mermaid` `architecture` | |
| 生成配图 / 海报 | `image` `poster` `illustration` `canvas` | |
| 品牌视觉规范 | `brand guidelines` `theme` | |
| 网页作品集 | `web artifact` `landing page` | |

## 二、编码与质量

| 中文需求 | 关键词 |
|---|---|
| 写代码 / 实现功能 | `implement` `feature` `coding` |
| 代码审查 | `code review` **`code examine` 是错的** |
| 重构 / 改架构 | `refactor` `architecture` `modular` |
| 排查 bug | `debug` `diagnose` `troubleshoot` |
| 写测试 | `tdd` `unit test` `jest` `pytest` `testing` |
| E2E / 浏览器测试 | `e2e` `playwright` `cypress` `browser testing` |
| 探索式 QA | `dogfood` `qa` `exploratory test` |
| 写 CLAUDE.md / agent 指令 | `agent instructions` `claude md` `writing for agents` |
| 造新 skill | `skill creator` `new skill` |
| 挖需求 / 拆票 | `spec` `tickets` `research` `discovery` |
| Git / 提交规范 | `git` `commit` `pull request` `pr` |

## 三、工程与运维

| 中文需求 | 关键词 |
|---|---|
| 部署 | `deploy` **`+ ` `kubernetes` `ci cd` `release`** —— 单搜 `deploy` 太泛 |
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

1. **一次给 2–4 个词**，脚本按 AND 匹配，词越准越相关。
2. **太泛的词先躲开**：`document` `test` `design` `code` `ai` 会淹没结果。
3. **命中太多时加限定词**：`review` → `code review` → `security review`。
4. **命中太少时拆词**：`unit testing` 没结果就试 `tdd`、`jest`、`pytest` 分开搜。
5. **搜不到先看官方源**：`anthropics/skills`（文档/设计）、`vercel-labs/skills`（前端）、`mattpocock/skills`（TypeScript 工程流）、`ComposioHQ/awesome-claude-skills`（聚合）。
6. **层 1 命中就别往下搜** —— 本地已装的就是最省事的那一个。
