#!/usr/bin/env python3
"""只读检索 skill 库。

层 3  全网            skills.sh 公共索引（https://skills.sh/api/search）  ← 主路径
层 1  本地已装        CC Switch SQLite（~/.cc-switch/cc-switch.db 的 skills 表）
层 2  已登记仓库      CC Switch 仓库 catalog（~/.cc-switch/skill-discovery-cache.json）

层 3 与 CC Switch 界面「skills.sh」页签是**同一个索引、同一份数据**；
只有层 3 有安装量，是判断质量的主要依据。

★ 层 3 的检索机制（2026-12-29 实测）：searchType 由**查询词数**决定，
   不是 Algolia 参数能控的（type=/mode=/searchType= 都无效）：
     单词 → fuzzy    → 按 skill **名字**匹配，精准
     多词 → semantic → 按 **描述向量**匹配，噪音大、且词序影响结果
   所以层 3 **两种都跑**（逐词 fuzzy + 整组 semantic），按命中词分组输出。
   词不能截断：`duplication` ✅ / `duplicat` ❌（fuzzy 降级成噪音）。

本脚本**只读**，不安装、不写任何文件。层 3 只发 GET 请求。

用法:
    python3 search_skills.py <kw1> [kw2 ...] [--limit N] [--layer 1|2|3] [--json]

例:
    python3 search_skills.py code duplication --limit 10
    python3 search_skills.py deploy kubernetes --layer 3 --json
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HOME = Path.home()
DB_PATH = HOME / ".cc-switch" / "cc-switch.db"
CACHE_PATH = HOME / ".cc-switch" / "skill-discovery-cache.json"
SKILLS_SH = "https://skills.sh/api/search"
TIMEOUT = 15


def _norm(text: str) -> str:
    return (text or "").lower()


# AND（默认，精确）还是 OR（--any，宽召回）。
# 默认 AND 适合查全网：多词交集才是精准结果。
# --any 适合扫本地：本地 skill 的描述用词千奇百怪，AND 匹配会漏掉同义的功能
# （例如搜 "test driven development" 匹配不到名为 "tdd" 的那个）。
ANY_MODE = False


def _hit(blob: str, keywords: list[str]) -> bool:
    """关键词命中判定。默认全部关键词都出现（AND）；--any 时任一出现即可。"""
    if ANY_MODE:
        return any(k in blob for k in keywords)
    return all(k in blob for k in keywords)


def _clip(text: str, width: int) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= width else text[: width - 1] + "…"


# --------------------------------------------------------------------------- 层 1


def search_installed(keywords: list[str]) -> list[dict]:
    """本地已装：CC Switch SQLite。只读连接。"""
    if not DB_PATH.is_file():
        return []
    out = []
    try:
        uri = f"file:{DB_PATH}?mode=ro"
        con = sqlite3.connect(uri, uri=True, timeout=5)
    except sqlite3.Error as exc:
        print(f"[层1] 打开数据库失败：{exc}", file=sys.stderr)
        return []
    try:
        rows = con.execute(
            "SELECT name, description, repo_owner, repo_name, id, enabled_claude "
            "FROM skills"
        ).fetchall()
    except sqlite3.Error as exc:
        print(f"[层1] 查询失败：{exc}", file=sys.stderr)
        return []
    finally:
        con.close()

    for name, desc, owner, repo, sid, enabled in rows:
        blob = _norm(f"{name} {desc}")
        if not _hit(blob, keywords):
            continue
        source = f"{owner}/{repo}" if owner and repo else "本地"
        apps = []
        if enabled:
            apps.append("claude")
        out.append(
            {
                "layer": 1,
                "name": name or sid,
                "source": source,
                "installs": None,
                "description": desc or "",
                "installed": True,
            }
        )
    return out


# --------------------------------------------------------------------------- 层 2


def search_repos(keywords: list[str]) -> list[dict]:
    """已登记仓库的 catalog：CC Switch 扫过的仓库，发现结果缓存在本地。"""
    if not CACHE_PATH.is_file():
        return []
    try:
        entries = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"[层2] 读取 catalog 缓存失败：{exc}", file=sys.stderr)
        return []

    out = []
    for entry in entries:
        owner = entry.get("owner", "?")
        repo = entry.get("name", "?")
        for sk in entry.get("skills", []) or []:
            name = sk.get("name", "")
            desc = sk.get("description", "")
            if not _hit(_norm(f"{name} {desc}"), keywords):
                continue
            out.append(
                {
                    "layer": 2,
                    "name": name,
                    "source": f"{owner}/{repo}",
                    "installs": None,
                    "description": desc,
                    "installed": False,
                }
            )
    return out


# --------------------------------------------------------------------------- 层 3


def _query_skills_sh(query: str, limit: int) -> tuple[list[dict], str]:
    """对 skills.sh 发一次 GET，返回 (条目, searchType)。

    ★ 实测（2026-12-29）：searchType 由查询词数决定，不是 Algolia 参数能控的：

        单词 → searchType=fuzzy    → 按 skill **名字** 匹配，精准
        多词 → searchType=semantic → 按 **描述向量** 匹配，噪音大、且**词序影响结果**

    两种各有用途，都跑，合并去重，标注来源。
    """
    params = urllib.parse.urlencode({"q": query, "limit": limit})
    url = f"{SKILLS_SH}?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "skill-finder/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        print(f"[层3] skills.sh 返回 {exc.code}", file=sys.stderr)
        return [], ""
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        print(f"[层3] 访问 skills.sh 失败：{exc}", file=sys.stderr)
        return [], ""
    return (data.get("skills", []) or []), (data.get("searchType") or "")


def _github_token() -> str | None:
    """CC Switch 里配的 GitHub 令牌（有就用，能提额度）。"""
    try:
        data = json.loads(
            (Path.home() / ".cc-switch" / "skill-repo-tokens.json").read_text(encoding="utf-8")
        )
        return (data.get("hosts", {}).get("github.com", {}) or {}).get("token") or None
    except (OSError, json.JSONDecodeError):
        return None


def resolve_branches(sources: list[str]) -> dict[str, str]:
    """查每个 owner/repo 的默认分支。skills.sh 的搜索结果不带分支，报告里要写。"""
    from concurrent.futures import ThreadPoolExecutor

    unique = sorted({s for s in sources if s.count("/") == 1})
    if not unique:
        return {}
    token = _github_token()
    headers = {"User-Agent": "skill-finder/1.0"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    def fetch(source: str) -> tuple[str, str]:
        url = f"https://api.github.com/repos/{source}"
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return source, data.get("default_branch") or "main"
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError):
            return source, "?"

    out: dict[str, str] = {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for source, branch in pool.map(fetch, unique):
            out[source] = branch
    return out


def search_skills_sh(keywords: list[str], limit: int) -> list[dict]:
    """全网：skills.sh 公共索引。只读 GET。

    ★ 实测（2026-12-29）：searchType 由**词数**决定，不是 Algolia 参数能控的。

        单词 → fuzzy    → 按 skill **名字** 匹配。精准，命中就是名字里有这个词。
        多词 → semantic → 按 **描述向量** 匹配。噪音大，且**词序影响结果**
               （"code duplication" ≠ "code duplicate" ≠ "duplicate code"）。

    所以这里**两种都跑**：
      - fuzzy：每个关键词单独查一次（单词 = fuzzy），合并
      - semantic：整组关键词拼一起查一次

    结果标注来源（`match`），让你一眼看出哪些是名字命中、哪些是描述命中。
    """
    raw: list[dict] = []
    seen: set[str] = set()

    def absorb(rows: list[dict], how: str) -> None:
        for sk in rows:
            sid = sk.get("id") or ""
            if sid in seen:
                continue
            seen.add(sid)
            raw.append({**sk, "_match": how})

    # 1) fuzzy：逐词查。单个词 = fuzzy = 按名字匹配，最精准。
    for kw in keywords:
        rows, st = _query_skills_sh(kw, limit)
        absorb(rows, f"fuzzy:{kw}" if st == "fuzzy" else st or "fuzzy")

    # 2) semantic：整组拼一起查一次，捞「名字里没这词、但描述对题」的。
    if len(keywords) > 1:
        rows, st = _query_skills_sh(" ".join(keywords), limit)
        absorb(rows, f"semantic:{' '.join(keywords)}" if st == "semantic" else st or "semantic")

    # 双模式 × 多词会让条数爆炸（实测 4 词 × limit 25 → 98 条）。
    # 不做全局截断（会砍掉精准结果），改成按命中词分组打印 —— 见 print_layer3_grouped。
    out = []
    for sk in raw:
        out.append(
            {
                "layer": 3,
                "name": sk.get("skillId") or sk.get("name", ""),
                "source": sk.get("source", ""),
                "installs": sk.get("installs"),
                "description": "",  # skills.sh 搜索结果不带描述
                "installed": False,
                "duplicate": bool(sk.get("isDuplicate")),
                "branch": None,
                "match": sk.get("_match", ""),
            }
        )
    return out


# --------------------------------------------------------------------------- 输出


LAYER_NAMES = {
    3: "全网 skills.sh（主路径 · 与 CC Switch「skills.sh」页签同一索引）",
    1: "本地已装（CC Switch 纳管中）",
    2: "已登记仓库（CC Switch「仓库」页签）",
}
# 展示顺序：全网在前，本地其次 —— 本地命中说明不用装
DISPLAY_ORDER = [3, 1, 2]


def print_table(results: list[dict], width: int = 90) -> None:
    by_layer: dict[int, list[dict]] = {}
    for r in results:
        by_layer.setdefault(r["layer"], []).append(r)

    for layer in DISPLAY_ORDER:
        rows = by_layer.get(layer)
        if not rows:
            continue
        print(f"\n=== {LAYER_NAMES[layer]}（{len(rows)} 条）")
        for r in rows:
            installs = f"{r['installs']:,}" if isinstance(r.get("installs"), int) else "-"
            branch = r.get("branch") or ""
            flag = " [已装]" if r.get("installed") else ""
            dup = " [同名fork]" if r.get("duplicate") else ""
            # 命中方式：fuzzy=名字命中（准），semantic=描述命中（要再核验）
            how = r.get("match") or ""
            tag = ""
            if how.startswith("fuzzy"):
                tag = " [名字命中]"
            elif how.startswith("semantic"):
                tag = " [描述命中]"
            print(f"  {r['name']:<28} {r['source']:<32} {branch:<8} {installs:>10}{flag}{dup}{tag}")
            if r.get("description"):
                print(f"      {_clip(r['description'], width)}")


def print_layer3_grouped(rows: list[dict], width: int = 90) -> None:
    """层 3 按「命中词」分组打印。

    双模式 × 多词会得到几十上百条。全平铺的话，泛词（code / test / design）命中的
    噪音会把精准结果淹掉。改成按命中词分组 —— 相当于一次调用并行跑了 N 个独立
    查询，agent 能直接看出哪个词召回了什么。
    """
    groups: dict[str, list[dict]] = {}
    for r in rows:
        how = r.get("match") or "?"
        # "fuzzy:duplication" → 组名 "duplication"；"semantic:a b c" → 组名 "a b c (描述)"
        if how.startswith("fuzzy:"):
            key = how[len("fuzzy:"):]
        elif how.startswith("semantic:"):
            key = how[len("semantic:"):] + "  [描述命中]"
        else:
            key = how
        groups.setdefault(key, []).append(r)

    print(f"\n=== {LAYER_NAMES[3]}（{len(rows)} 条，按命中词分组）")
    for key, items in groups.items():
        print(f"\n  ── 命中「{key}」（{len(items)} 条）")
        for r in items:
            installs = f"{r['installs']:,}" if isinstance(r.get("installs"), int) else "-"
            branch = r.get("branch") or ""
            flag = " [已装]" if r.get("installed") else ""
            dup = " [同名fork]" if r.get("duplicate") else ""
            print(f"    {r['name']:<30} {r['source']:<32} {branch:<8} {installs:>10}{flag}{dup}")


def main() -> int:
    ap = argparse.ArgumentParser(description="skill 只读检索：全网 skills.sh + 本地已装 + 已登记仓库")
    ap.add_argument("keywords", nargs="+", help="英文关键词（空格分隔视为一个组合查询）")
    ap.add_argument("--limit", type=int, default=20, help="层 3 返回条数（默认 20）")
    ap.add_argument("--layer", type=int, choices=[1, 2, 3], action="append",
                    help="只查指定层，可重复（默认全查）")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--any", action="store_true",
                    help="层 1/2 本地匹配用 OR（任一词命中即可）。"
                         "层 3 全网检索始终同时跑 fuzzy+semantic 两种模式，不受此开关影响")
    ap.add_argument("--no-branch", action="store_true",
                    help="层 3 不查默认分支（省 GitHub API 调用）")
    args = ap.parse_args()

    global ANY_MODE
    ANY_MODE = args.any

    keywords = [k.lower() for k in args.keywords if k.strip()]
    if not keywords:
        print("至少给一个关键词", file=sys.stderr)
        return 2

    layers = set(args.layer or [1, 2, 3])
    results: list[dict] = []
    if 1 in layers:
        results += search_installed(keywords)
    if 2 in layers:
        results += search_repos(keywords)
    if 3 in layers:
        results += search_skills_sh(keywords, max(1, min(args.limit, 200)))

    # 层 3 补两列：默认分支（skills.sh 不给）+ 本地是否已装
    layer3 = [r for r in results if r["layer"] == 3]
    if layer3:
        managed = set()
        if DB_PATH.is_file():
            try:
                con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, timeout=5)
                managed = {d for (d,) in con.execute("SELECT directory FROM skills")}
                con.close()
            except sqlite3.Error:
                managed = set()
        for r in layer3:
            r["installed"] = r["name"] in managed
        if not args.no_branch:
            branches = resolve_branches([r["source"] for r in layer3])
            for r in layer3:
                r["branch"] = branches.get(r["source"])

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        print(f"关键词：{' '.join(keywords)}")
        if not results:
            print("\n全网、本地都没有命中。换关键词再试（记得用英文）。")
        else:
            l3 = [r for r in results if r["layer"] == 3]
            rest = [r for r in results if r["layer"] != 3]
            if l3:
                print_layer3_grouped(l3)
            if rest:
                print_table(rest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
