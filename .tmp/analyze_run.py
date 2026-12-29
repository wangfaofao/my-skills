#!/usr/bin/env python3
"""从 provider 事件日志里统计一次测试的工具调用构成。

日志行形如: [ts] NTIVE: {json}   —— 剥前缀后按 JSON 解析，递归找 "command" 字段。
codex 把同一次 bash 调用记成 W B W B 四条（wrapped/bare × 发出/回显），
所以按「归一化后去重」计数。

用法: analyze_run.py <events.log 文件> [更多文件...]
"""
import json
import re
import sys
from collections import Counter

PREFIX = re.compile(r"^\[[^\]]*\]\s*(?:[A-Z]+:\s*)?")
BASH_WRAP = "/bin/bash -lc "


def walk(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "command" and isinstance(v, str):
                yield v
            else:
                yield from walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from walk(v)


def inner_of(cmd: str) -> str:
    """把 '/bin/bash -lc "X"' 和裸的 'X' 归一化成同一个串。"""
    c = cmd.strip()
    if c.startswith(BASH_WRAP):
        c = c[len(BASH_WRAP):].strip()
    if len(c) >= 2 and c[0] in "'\"" and c[-1] == c[0]:
        c = c[1:-1]
    return c.strip()


def classify(cmd: str) -> str:
    c = cmd.lower()
    if "search_skills.py" in c:
        return "search_skills"
    if "verify_skill.py" in c:
        return "verify_skill"
    if "curl" in c:
        return "manual:curl"
    if "wget" in c:
        return "manual:wget"
    if re.search(r"(?:^|[;&|]\s*|\b)(ls|find|cat|head|tail|grep|wc|stat)\s", c):
        return "manual:fs"
    if "python3" in c or "python " in c:
        return "manual:py"
    return "manual:other"


def main() -> int:
    raws: list[str] = []
    for path in sys.argv[1:]:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                raw = PREFIX.sub("", line.strip())
                if not raw.startswith("{"):
                    continue
                try:
                    obj = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                raws.extend(walk(obj))

    distinct = Counter()
    for cmd in raws:
        c = inner_of(cmd)
        if c:
            distinct[c] += 1

    tools: Counter = Counter()
    manual: Counter = Counter()
    for cmd, mult in distinct.items():
        kind = classify(cmd)
        tools[kind] += 1
        if kind.startswith("manual"):
            manual[cmd[:170]] += 1

    print(f"总工具调用（去重后）: {sum(tools.values())}")
    for k, v in tools.most_common():
        print(f"  {k:<22} {v}")
    if manual:
        print("\n手写探针明细:")
        for cmd, mult in manual.most_common():
            print(f"  {cmd}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
