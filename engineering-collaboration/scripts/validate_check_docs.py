#!/usr/bin/env python3
"""check_docs.py 的取样块：证明它能抓错、且每条规则都敏感。

1. 区分度：合规项目 0 错误；违规项目被抓出。
2. 规则覆盖：违规项目里逐条植入 8 类错误，每条规则都至少报一次。
3. 敏感度：把某条规则从 RULES 里去掉 ⇒ 对应错误必须消失（否则该规则恒真）。

用法：python3 validate_check_docs.py
"""
import importlib.util
import pathlib
import shutil
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("cd", HERE / "check_docs.py")
CD = importlib.util.module_from_spec(spec)
spec.loader.exec_module(CD)

GOOD = {
    "docs/work/WORK.md": """# 工作文档

> 目的：现在的工作安排与进展 ｜ 书写者：主代理 ｜ 消费者：主代理＋子代理
> 更新时机：派活时加条目，工作完成时删条目

## 本轮小结

- 结论：这一轮把日志压缩的红判据写出来了
- 依据：pytest tests/test_compress.py -q 全绿（12 passed）
- 下一步：交给实现子代理

## skill 留痕表

| skill | 用来做什么 | 产物里的痕迹 |
|---|---|---|
| tdd | 判据先行 | tests/test_compress.py |

**没用上的 skill 与原因**：本轮全部用上了。

## 下一步与接手指引

- 谁接手：实现子代理
- 第一步做什么：让判据变红
- 环境/命令：pytest tests/test_compress.py -q
- 已知坑：夹具依赖真实日志文件

## 现在的工作

### W-01 把日志压缩的红判据写出来
状态：进行中
依据决策：D-01
判据：pytest tests/test_compress.py -q 全绿
交付物：tests/test_compress.py
""",
    "docs/decisions/USER-DECISIONS-PENDING.md": """# 用户沟通文档 · 等待决策

> 你只需要看这一份；每张卡都能只回「按推荐」；你不回就停在那里等。
> 目的：告诉用户需要拍板的重大决策 ｜ 消费者：主代理＋用户 ｜ 更新时机：用户回复后移走

## 待你拍板

## Q-05 摘要字段要不要保留原始 message 样本
**一句话**：摘要里要不要留原始日志样本
**背景**：体积与可回溯的取舍（来源：docs/records/FACTS.md §2）
**选项**
| | 方案 | 代价 | 影响 |
|---|---|---|---|
| A | 只留计数 | 丢样本 | 体积小 |
| B | 留首行样本 | 体积略大 | 可回溯 |
**推荐**：A
**若你不选**：默认按 **B**
**影响面**：输出 schema
**怎么回复**：回 `Q-05=A`
""",
    "docs/decisions/USER-DECISIONS-DECIDED.md": """# 用户沟通文档 · 已经决策

> 目的：告诉用户已经定过什么 ｜ 消费者：主代理＋用户 ｜ 更新时机：工作完成后删条目

## 已决策

### D-01 日志压缩的窗口口径
决定：固定 60 秒窗口
依据：用户回复「Q-01=A」
时间：2026-12-11

### D-02 模板占位符怎么处理
决定：`{{PROJECT_NAME}}` 由脚本自动替换，手抄的须自己替换
依据：用户确认「Q-02=A」
时间：2026-12-11
保留理由：常驻约束
""",
    "docs/design/DESIGN.md": """# 设计文档

> 目的：这个系统现在是什么样 ｜ 书写者：主代理 ｜ 消费者：用户＋主代理 ｜ 更新时机：设计一变立即改

## 1. 分层与依赖方向
core ← waveform ← radar ← seeker ← guidance

## 2. 模块索引
> 模板里用 `{{MODULE_INDEX}}` 占位；本项目暂无模块。
""",
    "docs/decisions/AGENT-DECISIONS.md": """# 用户沟通文档 · 智能体决策

> 目的：告诉用户**我替你做了什么决定、为什么** ｜ 消费者：用户＋主代理 ｜ 更新时机：用户审阅后移走

## 我自己拿的主意

### A-01 日志压缩的窗口口径由谁定
决定：固定 60 秒窗口
来龙去脉：日志量未实测，两种切法都能过样例
理由：固定窗口实现简单、边界可约定
时间：2026-12-11
""",
}

BROKEN = {
    "docs/work/WORK.md": """# 工作文档

> 目的：现在的工作 ｜ 消费者：主代理

## 本轮小结

- 结论：这轮把判据写出来了
- 依据：
- 下一步：

## skill 留痕表

| skill | 用来做什么 | 产物里的痕迹 |
|---|---|---|
| tdd | 判据先行 | x.py |

**没用上的 skill 与原因**：

## 下一步与接手指引

- 谁接手：

### W-01 悬空引用
状态：进行中
依据决策：D-99

### W-02 已完成却留着
状态：已完成
依据决策：D-01
""",
    # 九项里落在工作文档的那几项**在但内容全空** ⇒ N1（写了标题不算写了内容）
    "docs/decisions/USER-DECISIONS-PENDING.md": """# 用户沟通文档 · 等待决策

## Q-01 缺要素的卡
**一句话**：缺少推荐、默认、怎么回复

## Q-02 重复条目
**一句话**：另一张卡
""",
    "docs/decisions/USER-DECISIONS-DECIDED.md": """# 用户沟通文档 · 已经决策

### D-01 引用了还在等待的 Q-02
决定：x
依据：用户回复「Q-02=A」
时间：2026-12-11

### D-02 缺字段
决定：y

### D-03 没人引用也没保留理由
决定：z
依据：w
时间：2026-12-11

### D-04 引用了还在智能体决策里的 A-02
决定：q
依据：用户同意 A-02
时间：2026-12-11

### D-05 没记用户参与
决定：r
依据：某处定的
时间：2026-12-11

### Q-01 被复制过来的同一张卡
决定：q
依据：r
时间：2026-12-11
""",
    "docs/design/DESIGN.md": """# 设计文档

> 目的：现状 ｜ 消费者：用户

这一段以前是用 X，后来改成 Y，属于历史版本。

> 项目：{{PROJECT_NAME}}
""",
    "docs/design/modules/core.md": """# 模块设计：core

> 目的：这个模块现在是什么样 ｜ 消费者：用户

这一段以前是用 X，后来改成 Y，属于历史版本。
""",
    "docs/decisions/AGENT-DECISIONS.md": """# 用户沟通文档 · 智能体决策

> 目的：我替你做了什么决定 ｜ 消费者：用户＋主代理

### A-01 缺来龙去脉与理由的决定
决定：x
时间：2026-12-11

### A-02 用户已看过却还留着的条目
决定：y
来龙去脉：z
理由：w
时间：2026-12-11
""",
}


def check_readonly_robustness():
    """**读不了的文件不许让检查器崩**：非 UTF-8 的文档要变成一条可读的错误，不是 traceback。

    检查器崩在用户的文件上，用户看到的是一堆栈、看不到"是哪个文件有问题"——
    ⇒ 崩了比报错更没用。
    """
    import subprocess
    import sys
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="readcheck-"))
    try:
        root = tmp / "proj"
        (root / "docs/work").mkdir(parents=True)
        (root / "docs/work/WORK.md").write_bytes(b"\xff\xfe\x00binary garbage\x00")
        proc = subprocess.run([sys.executable, str(HERE / "check_docs.py"), str(root)],
                              capture_output=True, text=True, timeout=120)
        out = proc.stdout + proc.stderr
        crashed = "Traceback" in out
        reported = "不是 UTF-8" in out
        return crashed, reported, out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def build(tmp, docs):
    for rel, text in docs.items():
        p = tmp / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")


def main():
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="checkdocs-"))
    ok = True
    try:
        good = tmp / "good"
        build(good, GOOD)
        errs, warns, _ = CD.check(good)
        print("== 1. 区分度 ==")
        print("  合规项目：错误 %d（应 0）%s" % (len(errs), "✔" if not errs else "✘"))
        if errs:
            ok = False
            for r in errs:
                print("     ", r)

        bad = tmp / "bad"
        build(bad, BROKEN)
        errs, warns, _ = CD.check(bad)
        ids = {r[0] for r in errs}
        expect = {"W1", "W2", "W3", "P1", "P2", "D1", "A1", "A2", "A3", "S1", "S3", "T1", "N1"}
        print("== 1b. 鲁棒性：非 UTF-8 文档不许让检查器崩 ==")
        crashed, reported, out = check_readonly_robustness()
        print("  崩溃=%s（应 False）  报了可读错误=%s（应 True）" % (crashed, reported))
        if crashed or not reported:
            ok = False
            print("     ", out.strip()[-300:])

        print("== 2. 规则覆盖 == 违规项目报出 %d 个错误，覆盖规则 %s" % (len(errs), sorted(ids)))
        missing = expect - ids
        if missing:
            print("  ✘ 有规则没被触发：%s" % sorted(missing))
            ok = False
        else:
            print("  ✔ %d 类规则全部触发" % len(expect))

        print("== 3. 敏感度（去掉一条规则 ⇒ 对应错误必须消失）==")
        saved_rules = dict(CD.RULES)
        for rule in sorted(expect):
            CD.RULES = {k: v for k, v in saved_rules.items() if k != rule}
            e2, _, _ = CD.check(bad)
            ids2 = {r[0] for r in e2}
            gone = rule not in ids2
            print("  %s 去掉后不再报该规则：%s" % (rule, "✔" if gone else "✘（恒真规则）"))
            if not gone:
                ok = False
        CD.RULES = saved_rules
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("结果：%s" % ("通过" if ok else "不通过"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
