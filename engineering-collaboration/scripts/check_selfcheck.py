#!/usr/bin/env python3
"""自检这个 skill 自身：指针文件在不在、两张调用表一不一致、表里的 skill 本机有没有。

用法：python3 check_selfcheck.py [skill 根目录]
默认根目录＝本脚本所在目录的上一级。
"""
import glob
import os
import re
import sys

root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), ".."))
sk = open(os.path.join(root, "SKILL.md"), encoding="utf-8").read()
table = open(os.path.join(root, "references/existing-skills-map.md"), encoding="utf-8").read()

bad = 0

# 1. 正文里引用的 references/、subagent/ 文件必须存在
refs = sorted(set(re.findall(r"`((?:references|subagent)/[^`]+)`", sk)))
missing = [r for r in refs if not os.path.exists(os.path.join(root, r))]
print("引用的文件 %d 个；缺失：%s" % (len(refs), missing or "无"))
bad += len(missing)

# 2. 两张调用表点名的 skill 必须一致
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

a = names(sk[sk.index("## 五、"):sk.index("## 六、")])
b = names(table)
only_a, only_b = sorted(a - b), sorted(b - a)
print("主文件 §五：%d 个；参考表：%d 个；只在主文件：%s；只在参考表：%s"
      % (len(a), len(b), only_a or "无", only_b or "无"))
bad += len(only_a) + len(only_b)

# 3. 点名的 skill 本机必须真的装得上；并单独报出"装了但 Codex 通路调不到"的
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

print("自检结果：%s" % ("通过" if bad == 0 else "有 %d 处问题" % bad))
sys.exit(0 if bad == 0 else 1)
