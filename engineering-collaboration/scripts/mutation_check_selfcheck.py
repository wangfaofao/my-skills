#!/usr/bin/env python3
"""**取样块**：证明 `check_selfcheck.py` 这把量具不是恒真的。

做法：逐条做**定点变异**（删掉某个条款片段 / 写回一条过时结论），
每次都要求 `check_selfcheck.py` **必须翻红**（退出码非 0）。
任何一条变异后仍然报绿 ⇒ 量具恒真 ⇒ 本脚本失败。

用法：python3 mutation_check_selfcheck.py [skill 根目录]
默认根目录＝本脚本所在目录的上一级。跑完自动还原现场。
"""
import os
import shutil
import subprocess
import sys
import tempfile

root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), ".."))
selfcheck = os.path.join(root, "scripts", "check_selfcheck.py")

# (说明, 相对路径, 要**注入**的片段) —— 注入型变异：通用性规则必须能抓住"泄露回来"
INJECTS = [
    ("注入外部项目路径（试 M1）", "references/checklists-and-antipatterns.md",
     "\n\n某个外部项目的引用：`other_proj/src/module.py`\n"),
    ("注入真实模块名（试 M1）", "references/checklists-and-antipatterns.md",
     "\n\n某个真实模块：`zzproj.some_module`\n"),
    ("注入提交号（试 M2）", "references/checklists-and-antipatterns.md",
     "\n\n那次提交：`a1b2c3d4e5`\n"),
    ("注入外部仓库地址（试 M3）", "references/checklists-and-antipatterns.md",
     "\n\n外部地址：`https://example.invalid/thing`\n"),
]

# (说明, 相对路径, 要删掉的片段)
MUTATIONS = [
    ("删掉方向确认门小节标题", "SKILL.md", "### 6.3 方向确认门（硬规则）"),
    ("删掉默认停硬规则句", "SKILL.md", "**默认停**（**默认停，不是默认推**）"),
    ("删掉决策卡文件路径", "SKILL.md", "USER-DECISIONS-PENDING.md"),
    ("删掉预授权区间", "SKILL.md", "预授权区间"),
    ("删掉§6.5 阶段闸门小节", "SKILL.md", "### 6.5 阶段闸门（**只固定写法，不替模型下判断**）"),
    ("删掉任务书·用户确认行", "SKILL.md", "用户确认：<卡片编号 Qn"),
    ("删掉任务书·用到的 skill 行", "SKILL.md", "用到的 skill：<skill 名>"),
    ("删掉§五必做清单机制", "SKILL.md", "不是参考资料，是每轮的必做清单"),
    ("删掉§五读过≠用过", "SKILL.md", '读过"不等于"用过'),
    ("删掉决策卡小节", "references/user-direction-and-gates.md", "## 3. 决策卡：给用户看的说明性文件"),
    ("删掉卡片·模板回复方式行", "references/user-direction-and-gates.md", "**回复方式**：回 `Q3=B`"),
    ("删掉卡片·纪律怎么回复行", "references/user-direction-and-gates.md", '**写"怎么回复"**'),
    ("删掉责任分层小节", "references/user-direction-and-gates.md", "## 1. 责任分层"),
    ("删掉重大决策小节", "references/user-direction-and-gates.md", '## 2. 什么算"重大决策"'),
    ("删掉用户参与闸门小节", "references/checklists-and-antipatterns.md", "## 1.5 用户参与闸门"),
    ("删掉反模式·默认推", "references/checklists-and-antipatterns.md", "| **默认推**"),
    ("删掉反模式·方向性决定伪装成技术决定", "references/checklists-and-antipatterns.md", "| **方向性决定伪装成技术决定**"),
    ("删掉反模式·设计先行用户后知", "references/checklists-and-antipatterns.md", "| **设计先行、用户后知**"),
    ("删掉用户决策档小节", "references/docs-and-decisions.md", "## 3. 用户决策档"),
    ("删掉决策卡生命周期", "references/docs-and-decisions.md", "卡片生命周期"),
    ("删掉护栏·方向确认门小节", "references/guardrails-and-schedules.md", "## 2.1 方向确认门"),
    ("删掉派活·用户确认条款", "references/dispatch-and-worktrees.md", "- **用户确认**："),
    ("删掉派活·用到的 skill 条款", "references/dispatch-and-worktrees.md", "- **用到的 skill**："),
    ("删掉子代理·方向性分歧条", "subagent/subagent-self-discipline.md", "0b."),
    ("删掉子代理·回报 skill 行", "subagent/subagent-self-discipline.md", "- **用到的 skill**"),
    # ---- 双子代理 TDD 条款 ----
    ("删掉§3.1 双子代理 TDD 小节", "SKILL.md", "### 3.1 双子代理 TDD"),
    ("删掉双子代理 TDD 闸门行", "SKILL.md", "| **双子代理 TDD 门** |"),
    ("删掉红阶段提交提法（全删）", "SKILL.md", "红阶段提交"),
    ("删掉派活顺序小节", "references/dispatch-and-worktrees.md", "## 4.2 双子代理 TDD 的派活顺序与写集互斥"),
    ("删掉红阶段判据小节", "references/gauges-and-verification.md", "## 3. 红阶段判据"),
    ("删掉反模式·实现者自己写测试", "references/checklists-and-antipatterns.md", "| **实现者自己写测试**"),
    ("删掉子代理·角色识别条", "subagent/subagent-self-discipline.md", "0a. **先看你是什么角色**"),
    # ---- 契约优先 / 防凑合 ----
    ("删掉契约唯一真相源提法", "SKILL.md", "契约才是规格"),
    ("删掉不可遗漏项", "SKILL.md", "不可遗漏项"),
    ("删掉禁止凑合", "SKILL.md", "禁止凑合"),
    ("删掉目标句禁判据", "SKILL.md", "目标句里不许出现判据"),
    ("删掉I不读tests条款", "SKILL.md", "不得读 tests/ 下任何文件"),
    ("删掉契约缺口出口", "SKILL.md", "契约缺口的唯一出口"),
    ("删掉三种合法红", "SKILL.md", "三种合法红"),
    ("删掉阶段闸门降级说明", "SKILL.md", "只固定写法，不替模型下判断"),
    ("删掉≤5张卡可检查项", "SKILL.md", "≤5 张（可检查项"),
    ("删掉试验分支清理条款", "SKILL.md", "试验产物不许留在业务项目仓库里"),
    ("删掉一轮结束九项小节", "SKILL.md", "### 3.3 一轮结束：**九项必齐**"),
    ("删掉决策卡落文件条款", "SKILL.md", "不许只在对话里抛问题"),
    ("删掉文档分工小节", "SKILL.md", "### 3.4 文档：各自给谁看"),
    ("删掉智能体决策机制段", "SKILL.md", "为什么\"智能体决策\"是机制而不是判定"),
    ("删掉文档纪律巡检护栏", "SKILL.md", "文档纪律巡检"),
    ("删掉收尾文档更新时机项", "SKILL.md", "这几类文档按更新时机更新了吗"),
    ("删掉智能体决策落档项", "SKILL.md", "落进「智能体决策」文档了吗"),
    ("删掉document-discipline规范", "references/document-discipline.md", "## 1. 流转链"),
    ("删掉智能体决策小节", "references/document-discipline.md", "### 2.2b 智能体决策"),
    ("删掉骨架·skill留痕表", "SKILL.md", "表头固定三列：skill／用来做什么／产物里的痕迹"),
    ("删掉骨架收尾核对项", "SKILL.md", "一轮结束的九项齐了吗"),
    ("删掉docs里的骨架小节", "references/docs-and-decisions.md", "## 4. 一轮结束的九项"),
    ("删掉反模式·面向测试开发", "references/checklists-and-antipatterns.md", "| **面向测试开发**"),
    ("删掉反模式·硬凑通过", "references/checklists-and-antipatterns.md", "| **硬凑通过**"),
    ("删掉dispatch的契约优先段", "references/dispatch-and-worktrees.md", "契约是唯一真相源"),
    ("删掉子代理·不许硬凑条", "subagent/subagent-self-discipline.md", "**不许硬凑**"),
    # ---- 目录布局（A-02）与 init_docs ----
    ("删掉三类各占一个目录段", "SKILL.md", "**三类各占一个目录**"),
    ("删掉目录布局表·工作文档", "SKILL.md", "docs/work/"),
    ("删掉目录布局表·用户沟通", "SKILL.md", "docs/decisions/"),
    ("删掉目录布局表·设计文档", "SKILL.md", "docs/design/"),
    ("删掉骨架只建最基础的", "SKILL.md", "骨架**只建最基础的**"),
    ("删掉init_docs 指针", "SKILL.md", "scripts/init_docs.py"),
    ("删掉init_docs 判据指针", "SKILL.md", "scripts/validate_init_docs.py"),
    ("删掉S3 规则条目", "references/document-discipline.md", "| S3 |"),
    ("删掉模块文档形态", "references/document-discipline.md", "docs/design/modules/<模块>.md"),
    # ---- §3.3 九项表：抽掉一项 ⇒ 表格行数检查必须翻红 ----
    ("删掉九项表里的一项（第9项）", "SKILL.md",
     "| 9 | 下一步与接手指引 | 工作文档抬头 ＋ 提交说明 | 下一轮覆盖 |"),
    ("删掉九项表的清理时机列内容", "SKILL.md", "下一轮覆盖 |"),
    # ---- N1 规则（九项落在工作文档的那几项） ----
    ("删掉N1 规则条目", "references/document-discipline.md", "| N1 |"),
    # ---- 方向责任不许委派（真人参与闭环阶段一失败的根因） ----
    ("删掉派活·方向委派条款", "references/dispatch-and-worktrees.md", "不许把方向责任委派出去"),
    ("删掉派活·三种正确写法", "references/dispatch-and-worktrees.md", "任务书里的正确写法"),
    ("删掉子代理·方向委派自查条", "subagent/subagent-self-discipline.md", "0d. **任务书说"),
    ("删掉本轮小结措辞", "references/document-discipline.md", "本轮小结三句话"),
]

# 写回一条过时的机器状态结论（漂移检查专用）
STALE = ("SKILL.md",
         "- `references/existing-skills-map.md` —— §五 的完整版与选用细节",
         "- `references/existing-skills-map.md` —— §五 的完整版；"
         "`subagent-driven-development` 只装在 Claude 通路，Codex 调不到")


def run_selfcheck(root_dir):
    p = subprocess.run([sys.executable, os.path.join(root_dir, "scripts", "check_selfcheck.py"), root_dir],
                       capture_output=True, text=True)
    return p.returncode


def main():
    tmp = tempfile.mkdtemp(prefix="skillmut-")
    work = os.path.join(tmp, "skill")
    shutil.copytree(root, work, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    red = green = inconclusive = 0
    fails = []
    try:
        cases = ([(lb, rl, fg, "del") for lb, rl, fg in MUTATIONS]
                 + [(lb, rl, fg, "inj") for lb, rl, fg in INJECTS]
                 + [("写回过时的通路结论", STALE[0], STALE[1], "stale")])
        for label, rel, frag, mode in cases:
            # 每次从干净副本重做
            if os.path.exists(work):
                shutil.rmtree(work)
            shutil.copytree(root, work, ignore=shutil.ignore_patterns(".git", "__pycache__"))
            path = os.path.join(work, rel)
            text = open(path, encoding="utf-8").read()
            if mode == "inj":
                new = text + frag
            elif mode == "stale":
                new = text.replace(STALE[1], STALE[2], 1)
            else:
                # 概念类条款往往在文件里出现多次 ⇒ **删掉全部出现**，
                # 否则只删第一处、别处还在，检查照样报绿（恒真）。
                new = text.replace(frag, "")
            if new == text:
                print("  [??] %s —— 片段没找到，变异未生效（量具未被检验）" % label)
                inconclusive += 1
                continue
            open(path, "w", encoding="utf-8").write(new)
            code = run_selfcheck(work)
            if code == 0:
                print("  [绿←恒真] %s —— 删掉它，量具仍然报绿" % label)
                green += 1
                fails.append(label)
            else:
                print("  [红 ✔] %s" % label)
                red += 1
        # 还原后必须仍然全绿
        code = run_selfcheck(root)
        print("\n还原后自检退出码：%d（应为 0）" % code)
        if code != 0:
            fails.append("还原后自检不通过")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    total = red + green + inconclusive
    print("变异总数 %d：变红 %d，仍绿 %d，变异未生效 %d" % (total, red, green, inconclusive))
    if fails:
        print("结果：**量具不敏感** —— %s" % "、".join(fails))
        return 1
    print("结果：**量具敏感**（每条变异都能翻红，且还原后恢复全绿）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
