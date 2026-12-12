#!/usr/bin/env python3
"""自检这个 skill 自身：

1. 正文里引用的 references/、subagent/ 文件是否都在；
2. 主文件 §五 与 references/existing-skills-map.md 点名的 skill 集合是否完全一致；
3. 这些 skill 本机是否真的装得上（并单独报"装了但 Codex 通路调不到"）；
4. **用户方向把控的新条款是否还在**（防止改造被后续编辑悄悄改掉——量具不许恒真）；
5. **通用性**：这个 skill 是给第三方用的方法论，文件里不许含具体项目信息
   （M1 引用可解析／M2 无提交号／M3 无外部仓库地址）。

用法：python3 check_selfcheck.py [skill 根目录]
默认根目录＝本脚本所在目录的上一级。
"""
import glob
import os
import re
import sys

root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), ".."))


def read(rel):
    path = os.path.join(root, rel)
    if not os.path.exists(path):
        return None
    return open(path, encoding="utf-8").read()


sk = read("SKILL.md")
table = read("references/existing-skills-map.md")
bad = 0


def check(label, ok, detail=""):
    global bad
    print("  [%s] %s%s" % ("OK" if ok else "!!", label, ("  → " + detail) if detail and not ok else ""))
    if not ok:
        bad += 1


print("== 1. 正文引用的文件 ==")
refs = sorted(set(re.findall(r"`((?:references|subagent)/[^`]+)`", sk)))
missing = [r for r in refs if not os.path.exists(os.path.join(root, r))]
print("引用文件 %d 个；缺失：%s" % (len(refs), missing or "无"))
bad += len(missing)

print("== 2. 两张调用表一致性 ==")


def names(text):
    out = set()
    for line in text.splitlines():
        if line.startswith("|"):
            for tok in re.findall(r"`([^`]+)`", line):
                if "/" in tok:
                    continue          # 路径不是 skill 名
                for s in re.split(r"[\s、,]+", tok):
                    if re.fullmatch(r"[a-z0-9][a-z0-9-]*", s):
                        out.add(s)
    return out


a = names(sk[sk.index("## 五、"):sk.index("## 七、")])
b = names(table)
only_a, only_b = sorted(a - b), sorted(b - a)
print("主文件 §五：%d 个；参考表：%d 个；只在主文件：%s；只在参考表：%s"
      % (len(a), len(b), only_a or "无", only_b or "无"))
bad += len(only_a) + len(only_b)

print("== 3. 点名的 skill 本机装没装 ==")
codex_path = {os.path.basename(p) for p in
              glob.glob(os.path.expanduser("~/.codex/skills/*"))
              + glob.glob(os.path.expanduser("~/.agents/skills/*"))}
any_path = codex_path | {os.path.basename(p) for p in
                         glob.glob(os.path.expanduser("~/.claude/skills/*"))}
absent = sorted(s for s in (a | b) if s not in any_path)
claude_only = sorted(s for s in (a | b) if s in any_path and s not in codex_path)
print("本机没有的：%s" % (absent or "无"))
print("只装在 Claude 通路（Codex 调不到）：%s" % (claude_only or "无"))
bad += len(absent)

print("== 3.5 机器状态漂移检查（正文不许说用过时的通路结论） ==")
# 正文若声称某 skill "只装在 Claude 通路 / Codex 调不到"，而它其实已装在 codex 通路 ⇒ 报错
_rx = re.compile(
    r"`([a-z0-9][a-z0-9-]*)`[^\n]{0,60}?(只装在 Claude 通路|只在 Claude 通路|Codex 通路不接|Codex 调不到)")
claims_claude_only = [m.group(1) for m in _rx.finditer(sk)]   # 只取 skill 名（group 1）
stale = sorted({s for s in claims_claude_only if s in codex_path})
print("正文声称「只有 Claude 通路」但本机已装在 codex 通路的：%s" % (stale or "无"))
bad += len(stale)

print("== 4. 用户方向把控条款是否还在 ==")
# 注意：锚点必须是**结构化短语/条款片段**，不能是单个关键词——
# 单关键词的检查是恒真的（删了条款、词还在别处，照样报绿）。
CHECKS = [
    ("SKILL.md", sk, [
        ("方向确认门条款标题", "### 6.3 方向确认门（硬规则）"),
        ("默认停的硬规则表述", "没收到回复前，不执行受该卡影响的实现与派活"),
        ("默认停 ≠ 默认推", "默认停，不是默认推"),
        ("决策卡文件路径", "USER-DECISIONS-PENDING.md"),
        ("预授权区间", "预授权区间"),
        ("阶段闸门小节", "### 6.5 阶段闸门"),
        ("任务书·用户确认行", "用户确认：<卡片编号 Qn"),
        ("任务书·用到的 skill 行", "用到的 skill：<skill 名>"),
        ("§五 必做清单机制", "不是参考资料，是每轮的必做清单"),
        ("§五 读过≠用过", "读过\"不等于\"用过"),
    ]),
]
for fname, text, items in CHECKS:
    if text is None:
        for _, t, its in CHECKS:
            pass
        print("  [!!] %s 不存在" % fname)
        bad += 1
        continue
    for label, phrase in items:
        check("%s 含%s" % (fname, label), phrase in text)

card = read("references/user-direction-and-gates.md")
check("references/user-direction-and-gates.md 存在", card is not None)
if card:
    for label, phrase in [
        ("决策卡小节", "## 3. 决策卡：给用户看的说明性文件"),
        ("卡片·模板里的回复方式行", "**回复方式**：回 `Q3=B`"),
        ("卡片·纪律里的怎么回复行", "**写\"怎么回复\"**"),
        ("卡片·若你不选", "若你不选"),
        ("卡片·推荐", "**推荐**"),
        ("责任分层小节", "## 1. 责任分层"),
        ("重大决策小节", "## 2. 什么算"),
        ("阶段闸门小节", "## 5. 阶段闸门"),
        ("默认停表述", "默认停**（硬规则）"),
    ]:
        check("决策卡文件含%s" % label, phrase in card)

chk = read("references/checklists-and-antipatterns.md")
check("checklists 含反模式行「默认推」", chk is not None and "| **默认推**" in chk)
check("checklists 含反模式行「方向性决定伪装成技术决定」",
      chk is not None and "| **方向性决定伪装成技术决定**" in chk)
check("checklists 含反模式行「设计先行、用户后知」",
      chk is not None and "| **设计先行、用户后知**" in chk)
check("checklists 含「用户参与闸门」小节", chk is not None and "## 1.5 用户参与闸门" in chk)

dd = read("references/docs-and-decisions.md")
check("docs-and-decisions 含用户决策档小节", dd is not None and "## 3. 用户决策档" in dd)
check("docs-and-decisions 含决策卡生命周期", dd is not None and "卡片生命周期" in dd)

gw = read("references/guardrails-and-schedules.md")
check("护栏文件含「方向确认门」小节", gw is not None and "## 2.1 方向确认门" in gw)

dw = read("references/dispatch-and-worktrees.md")
check("派活文件含「用户确认」条款", dw is not None and "- **用户确认**：" in dw)
check("派活文件含「用到的 skill」条款", dw is not None and "- **用到的 skill**：" in dw)

sd = read("subagent/subagent-self-discipline.md")
check("子代理自守段含方向性分歧处理（0b 条）", sd is not None and "0b." in sd)
check("子代理自守段要求回报用到的 skill", sd is not None and "- **用到的 skill**" in sd)

print("== 5. 双子代理 TDD 条款是否还在（实现活必须走红→绿分离）==")
TDD_CHECKS = [
    ("SKILL.md", sk, [
        ("§3.1 小节标题", "### 3.1 双子代理 TDD"),
        ("两个角色名", "测试子代理"),
        ("实现角色名", "实现子代理"),
        ("红阶段提交", "红阶段提交"),
        ("验收五条清单", "红得对"),
        ("三种合法红", "三种合法红"),
        ("阶段闸门降级说明", "只固定写法，不替模型下判断"),
        ("≤5 张卡可检查项", "≤5 张（可检查项"),
        ("试验分支清理条款", "试验产物不许留在业务项目仓库里"),
        ("决策卡必须落文件并给路径", "不许只在对话里抛问题"),
        ("文档分工小节", "### 3.4 文档：各自给谁看、什么时候更新"),
        ("智能体决策机制", "为什么\"智能体决策\"是机制而不是判定"),
        ("文档纪律巡检护栏", "文档纪律巡检"),
        ("收尾·文档更新时机", "这几类文档按更新时机更新了吗"),
        ("收尾·智能体决策落档", "我（代理）这轮自拿的主意，落进「智能体决策」文档了吗"),
        ("收尾·工作完成三件事", "顺手删它引用的已决策条目"),
        ("一轮结束九项小节", "### 3.3 一轮结束：**九项必齐**"),
        ("骨架·skill 留痕表", "表头固定三列：skill／用来做什么／产物里的痕迹"),
        ("骨架·收尾核对项", "一轮结束的九项齐了吗"),
        ("写集硬边界·T 不写 src", "不得写 src/ 下任何文件"),
        ("三类各占一个目录", "三类各占一个目录"),
        ("目录布局表·工作文档", "docs/work/"),
        ("目录布局表·用户沟通", "docs/decisions/"),
        ("目录布局表·设计文档", "docs/design/"),
        ("骨架只建最基础的", "骨架**只建最基础的**"),
        ("init_docs 指针", "scripts/init_docs.py"),
        ("init_docs 判据指针", "scripts/validate_init_docs.py"),
        ("写集硬边界·I 不写 tests", "不得写 tests/ 下任何文件"),
        ("I 不读 tests（只读边界）", "不得读 tests/ 下任何文件"),
        ("契约唯一真相源", "契约才是规格"),
        ("契约·不可遗漏项", "不可遗漏项"),
        ("契约·禁止凑合", "禁止凑合"),
        ("目标句禁判据", "目标句里不许出现判据"),
        ("失败信息三档隔离", "失败信息的隔离强度"),
        ("契约缺口唯一出口", "契约缺口的唯一出口"),
        ("派活闸门条目", "双子代理 TDD 门"),
        ("豁免条款", "免 TDD：<理由>"),
    ]),
    ("references/dispatch-and-worktrees.md", read("references/dispatch-and-worktrees.md"), [
        ("派活·不许委派方向责任", "不许把方向责任委派出去"),
        ("派活·三种正确写法", "任务书里的正确写法"),
        ("派活顺序小节", "## 4.2 双子代理 TDD 的派活顺序与写集互斥"),
        ("契约优先", "契约是唯一真相源"),
        ("硬凑通过防线表", "怎么防"),
        ("写集互斥", "写集互斥"),
        ("红得对不对", "红得对不对"),
    ]),
    ("references/docs-and-decisions.md", read("references/docs-and-decisions.md"), [
        ("一轮结束九项小节", "## 4. 一轮结束的九项"),
        ("骨架·九项表", "没用上的 skill 与原因"),
        ("骨架·证据段", "可复算的命令与数字"),
    ]),
    ("references/user-direction-and-gates.md", read("references/user-direction-and-gates.md"), [
        ("卡片纪律·落文件给路径", "不许只在对话里问"),
    ]),
    ("references/document-discipline.md", read("references/document-discipline.md"), [
        ("文档纪律规范小节", "## 0. 为什么必须把文档分开"),
        ("智能体决策小节", "### 2.2b 智能体决策"),
        ("流转链", "## 1. 流转链"),
        ("五条硬规则", "**五条硬规则**"),
        ("写作提示词", "## 3. 提示词"),
        ("检查表", "## 4. 自动检查"),
        ("N1 规则条目", "| N1 |"),
        ("本轮小结三句话", "本轮小结三句话"),
        ("S3 规则条目", "| S3 |"),
        ("模块文档形态", "docs/design/modules/<模块>.md"),
    ]),
    ("references/gauges-and-verification.md", read("references/gauges-and-verification.md"), [
        ("红阶段判据小节", "## 3. 红阶段判据"),
        ("装载失败不算红", "被测对象缺失"),
    ]),
    ("references/checklists-and-antipatterns.md", read("references/checklists-and-antipatterns.md"), [
        ("反模式·实现者自己写测试", "| **实现者自己写测试**"),
        ("反模式·面向测试开发", "| **面向测试开发**"),
        ("反模式·硬凑通过", "| **硬凑通过**"),
        ("反模式·只满足测试点漏掉不可自动测项", "| **只满足测试点、漏掉不可自动测的要求**"),
        ("反模式·契约缺口却改判据", "| **契约有缺口却去改判据**"),
        ("反模式·目标句写成让测试通过", "| **目标句写成\"让测试通过\"**"),
        ("反模式·拿装载失败当红", "| **拿装载失败当红**"),
        ("反模式·实现子代理改测试凑绿", "| **实现子代理改测试凑绿**"),
        ("清单·双子代理 TDD 门", "双子代理 TDD 门"),
    ]),
    ("subagent/subagent-self-discipline.md", read("subagent/subagent-self-discipline.md"), [
        ("角色识别条", "0a. **先看你是什么角色**"),
        ("方向委派自查条", "0d. **任务书说"),
        ("I 不读 tests 条", "**不读 `tests/`**"),
        ("不许硬凑条", "**不许硬凑**"),
        ("写集硬边界条", "7a. **写集与只读都是硬边界**"),
        ("T 角色的红判据", "11a. **T 角色**"),
    ]),
]
for fname, text, items in TDD_CHECKS:
    if text is None:
        print("  [!!] %s 不存在" % fname)
        bad += 1
        continue
    for label, phrase in items:
        check("%s 含%s" % (fname, label), phrase in text)

print("== 5.5 §3.3 九项表的形态（每项四列齐、落点与清理时机非空） ==")
_m = re.search(r"### 3\.3 .*?\n(.*?)\n### 3\.4", sk or "", re.S)
if not _m:
    check("SKILL.md 含 §3.3 九项表", False, "没找到 §3.3 小节")
else:
    _rows = [l for l in _m.group(1).split("\n") if re.match(r"\|\s*\d+\s*\|", l.strip())]
    check("§3.3 九项表有 9 行", len(_rows) == 9, "实际 %d 行" % len(_rows))
    _bad = []
    for _l in _rows:
        _c = [x.strip() for x in _l.strip().strip("|").split("|")]
        if len(_c) != 4 or not _c[2] or not _c[3]:
            _bad.append(_l[:60])
    check("§3.3 每项四列齐且落点/清理时机非空", not _bad, _bad)

print("== 6. 本 skill 的关键文件在不在 ==")
for rel in ("scripts/init_docs.py", "scripts/validate_init_docs.py",
            "templates/work/WORK.md", "templates/decisions/USER-DECISIONS-PENDING.md",
            "templates/decisions/AGENT-DECISIONS.md",
            "templates/decisions/USER-DECISIONS-DECIDED.md",
            "templates/design/DESIGN.md", "templates/design/modules/MODULE.md"):
    check("%s 存在" % rel, os.path.exists(os.path.join(root, rel)))


print("== 7. 通用性：文件里不许含具体项目信息 ==")

# 扫描范围：全部对外发布的 markdown（README 也算）
_md_files = []
for _pat in ("SKILL.md", "README.md", "references/*.md", "subagent/*.md",
             "templates/**/*.md", "docs/**/*.md"):
    _md_files += glob.glob(os.path.join(root, _pat), recursive=True)

# 允许出现的命名：① 本 skill 的规范布局（读者能自己画出来）② 通用示例路径
# 用正则而不是前缀——前缀会把 docs/records/ 这类**不在规范布局内**的路径也放过去。
PATH_OK = [
    r"^/goal$",                                   # 任务书表单名
    r"^docs/$",                                   # 文档根
    r"^docs/(work|decisions|design|research|plans)/",   # 规范布局（含别的 skill 约定的文档位）
    r"^(work|decisions|design|modules)/",         # 布局片段
    r"^modules/<[^>]+>$",
    r"^(src|tests|core|examples|scripts|references|subagent|templates)/",
    r"^(main\.py|pyproject\.toml|setup\.py|requirements\.txt|README\.md|Makefile"
    r"|AGENTS\.md|CLAUDE\.md|pytest\.ini|tox\.ini)$",
    r"^~/\.(codex|agents|claude|cc-switch)/skills/",   # 通用安装根（带 ~ ⇒ 与机器无关）
    r"^/tmp$", r"^tmp/$",                              # 通用临时目录
    r"^pkg\.[\w.]+/",                                # 占位风格的模块路径
]

# 点分"模块名"：**形状上分不出占位与真实命名** ⇒ 只能靠"占位风格"这条约定。
# 通用 skill 里的例子一律用占位名（`pkg.core`、`d.e`）；真实命名（`某某项目的.模块`）一律不许出现。
PLACEHOLDER_PREFIX = ("pkg", "d", "a", "b", "c", "x", "y", "foo", "bar", "baz",
                      "qux", "my", "some", "test", "demo")
KNOWN_EXT = ("md", "py", "txt", "yml", "yaml", "json", "sh", "toml", "cfg", "ini",
             "rst", "log", "html", "csv")

m1, m2, m3 = [], [], []
for _f in _md_files:
    _rel = os.path.relpath(_f, root)
    _text = open(_f, encoding="utf-8").read()
    # M1：反引号里的路径／模块名必须读者能解析
    for _tok in sorted(set(re.findall(r"`([^`\n]+)`", _text))):
        if not _tok or " " in _tok:
            continue
        if "/" in _tok:
            if not any(re.match(_p, _tok) for _p in PATH_OK):
                m1.append("%s: 路径 `%s`" % (_rel, _tok))
        elif re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*\.[A-Za-z_][A-Za-z0-9_]*", _tok):
            if _tok.rsplit(".", 1)[1] not in KNOWN_EXT:
                _pre = _tok.split(".")[0].lower()
                if _pre not in PLACEHOLDER_PREFIX and len(_pre) > 2:
                    m1.append("%s: 模块名 `%s`（不是占位风格）" % (_rel, _tok))
    # M2：提交号（至少含一个数字，排除纯字母的英文单词）
    for _h in set(re.findall(r"(?<![0-9a-zA-Z_])([0-9a-f]{7,40})(?![0-9a-zA-Z_])", _text)):
        if any(c.isdigit() for c in _h):
            m2.append("%s: 提交号 `%s`" % (_rel, _h))
    # M3：外部仓库地址
    for _u in set(re.findall(r"(?:https?://|git@)[^\s`)]+", _text)):
        m3.append("%s: 外部地址 `%s`" % (_rel, _u))

check("M1 引用可解析（无读者解析不了的外部命名）", not m1, "；".join(m1[:6]))
check("M2 无提交号", not m2, "；".join(m2[:6]))
check("M3 无外部仓库地址", not m3, "；".join(m3[:6]))

print("自检结果：%s" % ("通过" if bad == 0 else "有 %d 处问题" % bad))
sys.exit(0 if bad == 0 else 1)
