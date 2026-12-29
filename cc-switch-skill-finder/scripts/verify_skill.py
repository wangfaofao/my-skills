#!/usr/bin/env python3
"""一次调用把一个 skill 仓库核验清楚。

CC Switch 的「质量核验」那一步要求：读 SKILL.md、看仓库结构、核安装量与 star。
agent 自己写探针脚本干这些事，一次测试里能写出几十次。这里一次调用全给齐：

  - 仓库档案：stars / watchers / forks / license / 默认分支 / 最后推送
  - 仓库里**所有** SKILL.md 的路径、name、description 首行
  - **同名 skill 出现在多个目录**的情况（`skills/x` 与 `.openclaw/skills/x`）
  - 每个 skill 正文里的**跨文件引用**，以及这些引用**在仓库里到底存不存在**
    （`../other/SKILL.md` 会断链吗？`/some-command` 真的存在吗？）
  - hooks / commands / plugin.json / marketplace.json 清单
    —— 这些**不会**被 CC Switch 装进来（它只取单个 skill 目录）

用法:
    python3 verify_skill.py <owner/repo> [选项]

选项:
    --dirs d1,d2     只深入这几个仓库内相对目录（默认：所有含 SKILL.md 的目录）
    --read N         每个 SKILL.md 读前 N 行正文（默认 0，只出 description；-1 = 全文）
    --grep PATTERN   只出正文里包含 PATTERN 的行（带行号），定位段落用
    --check p1,p2    查任意路径在仓库里存不存在（文件或目录），逗号分隔
    --no-body        不读正文，只出目录结构与档案
    --no-tree        不出目录树段落

例:
    python3 verify_skill.py alinaqi/maggy --read 40
    python3 verify_skill.py kucherenko/jscpd --dirs skills/jscpd,skills/dry-refactoring --read 60
    python3 verify_skill.py google-gemini/gemini-cli --check .gemini/skills,docs/broken.md
    python3 verify_skill.py obra/superpowers --grep "install"
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HOME = Path.home()
TOKEN_FILE = HOME / ".cc-switch" / "skill-repo-tokens.json"
API = "https://api.github.com"
RAW = "https://raw.githubusercontent.com"

# 最近一次 api_json 的 HTTP 状态（0 = 非 HTTP 错误，如网络故障）
LAST_HTTP = 0

# SKILL.md 正文里可能出现的引用形态
REF_SIBLING = re.compile(r"\.\./([A-Za-z0-9_.-]+)/SKILL\.md")
# 同目录下的相对路径引用（./scripts/x.sh、references/y.md、categories/*.json）。
# 这类引用不会出现在 SKILL.md 的 frontmatter 里，只能从正文正则捞。
# ★ 但要排除「运行时生成」的目录 —— 脚本自己会产出、仓库里本来就不该有。
REF_RELPATH = re.compile(r"(?<![\w/.])(\./[A-Za-z0-9_.-]+/[A-Za-z0-9_.*-]+)")
# 斜杠命令只认两种明确形态：反引号包住的，或动词后紧跟的。
# 这样就不会把 src/utils/dates.ts 这类路径当成命令。
REF_CMD_TICK = re.compile(r"`/([a-z][a-z0-9-]{2,})`")
REF_CMD_VERB = re.compile(
    r"(?:Run|run|Use|use|Type|type|Execute|execute|Invoke|invoke|运行|执行|调用)"
    r"\s+/([a-z][a-z0-9-]{2,})"
)
# 反引号里的 `/xxx` 也可能是**路径**（`/app` 容器路径、`/hooks` 配置目录），
# 不是斜杠命令。判据：斜杠命令前面得有动词，路径前面是介词/举例。
CMD_VERBS = r"(?:Run|run|Use|use|Type|type|Execute|execute|Invoke|invoke|运行|执行|调用|运行|执行)"
# 动词在反引号前后 24 字符内出现，才算命令
CMD_VERB_NEAR = re.compile(CMD_VERBS)
# 介词 / 举例语境 —— 后面跟的是路径不是命令
CMD_PATH_CTX = re.compile(
    r"(?:for example|e\.g\.|such as|in|at|under|for|from|into|to|of|by|with)\s*$"
)
# 目录里带斜杠的路径形态也要能查到（commands/x.toml 或 skills/x/）
CMD_PATHS = ("commands/", "skills/", ".claude-plugin/", ".openclaw/")
# 正文里点名的 sub-agent / 角色。
#
# 只认两种明确形态，否则误报率极高（实测 fallow 仓库里
# `code_execute` / `similar_code` 是 MCP 工具名、`counts` / `needs-human-review`
# 是字段值，都会被误判成 agent）：
#   1) 反引号 + 明确说「as your ... researcher / investigator」这类角色
#   2) 「Use the `X`」紧跟在 **... Agent:** 这样的角色标题之后
REF_AGENT = re.compile(
    r"`([a-z][a-z0-9_-]{3,})`\s+as\s+your\s+"
    r"(?:[a-z][a-z0-9 ]*?\s+)?(?:researcher|investigator|specialist|expert|reviewer)",
    re.I | re.S,
)
REF_AGENT_TITLE = re.compile(
    r"\*\*[^*]{0,40}\b(?:Agent|Investigator|Researcher|Specialist|Reviewer)\b[^*]*\*\*"
    r"\s*[^\n]{0,40}?`([a-z][a-z0-9_-]{3,})`",
    re.I | re.S,
)
# 常见的普通英文词，出现在 agent 候选里就排除掉
AGENT_STOPWORDS = {
    "this", "that", "these", "those", "existing", "established", "project",
    "code", "file", "files", "path", "paths", "tool", "tools", "test", "tests",
    "same", "other", "others", "each", "when", "then", "with", "from", "into",
    "user", "users", "make", "made", "more", "most", "some", "such", "only",
    "also", "been", "were", "will", "would", "should", "could", "does", "done",
    "help", "helps", "using", "used", "name", "names", "type", "types", "list",
    "note", "notes", "step", "steps", "item", "items", "case", "cases", "part",
    "parts", "line", "lines", "text", "data", "value", "values", "name",
}


def ref_commands(body: str) -> set[str]:
    """取出正文里当命令用的 `/xxx`。

    反引号形式要过两道关：
      - 附近（前后 24 字符）有动词（Run / Use / 执行…）才像命令
      - 紧邻的介词语境（in `/app`、for example `/hooks`）说明它是**路径**
    """
    found: set[str] = set()
    for m in REF_CMD_TICK.finditer(body):
        name = m.group(1)
        before = body[max(0, m.start() - 24): m.start()]
        after = body[m.end(): m.end() + 12]
        if CMD_PATH_CTX.search(before):
            continue
        if not CMD_VERB_NEAR.search(before) and not CMD_VERB_NEAR.search(after):
            continue
        found.add(name)
    found |= set(REF_CMD_VERB.findall(body))
    return found


def ref_agents(body: str) -> set[str]:
    """取出正文里点名的 agent，滤掉普通英文词。"""
    found: set[str] = set()
    for rx in (REF_AGENT, REF_AGENT_TITLE):
        for m in rx.finditer(body):
            for g in m.groups():
                if g:
                    found.add(g)
    return {a for a in found if a not in AGENT_STOPWORDS}

def token() -> str | None:
    try:
        data = json.loads(TOKEN_FILE.read_text(encoding="utf-8"))
        return (data.get("hosts", {}).get("github.com", {}) or {}).get("token") or None
    except (OSError, json.JSONDecodeError):
        return None


def api_json(url: str) -> dict | list | None:
    """取 JSON。失败时把 HTTP 状态记到 LAST_HTTP，供调用方区分 404 与网络故障。"""
    global LAST_HTTP
    LAST_HTTP = 0
    req = urllib.request.Request(url, headers={"User-Agent": "skill-finder/1.0"})
    tk = token()
    if tk:
        req.add_header("Authorization", f"Bearer {tk}")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        LAST_HTTP = exc.code
        print(f"[!] HTTP {exc.code}  {url}", file=sys.stderr)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        print(f"[!] 请求失败 {url}：{exc}", file=sys.stderr)
    return None


def raw_text(owner: str, repo: str, branch: str, path: str) -> str:
    url = f"{RAW}/{owner}/{repo}/{branch}/{path}"
    req = urllib.request.Request(url, headers={"User-Agent": "skill-finder/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError):
        return ""


def frontmatter(text: str) -> tuple[str, str]:
    m = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
    if not m:
        return "", ""
    fm = m.group(1)
    name, desc = "", ""
    lines = fm.splitlines()
    i = 0
    while i < len(lines):
        km = re.match(r"^name:\s*(.*)$", lines[i])
        if km and not name:
            name = km.group(1).strip().strip("\"'")
        dm = re.match(r"^description:\s*(.*)$", lines[i])
        if dm and not desc:
            raw = dm.group(1).strip()
            if raw in (">", "|", ">-", "|-"):
                parts = []
                i += 1
                while i < len(lines) and lines[i][:1] in (" ", "\t"):
                    parts.append(lines[i].strip())
                    i += 1
                desc = " ".join(p for p in parts if p)
                continue
            desc = raw.strip("\"'")
        i += 1
    return name, desc


def code_search(owner: str, repo: str, pattern: str, limit: int = 30) -> list[str]:
    """GitHub code search —— 找含关键词的文件路径，不下载正文。

    大仓库（几千个 SKILL.md）用本地遍历正文会超时；这个 API 一次就能定位。
    """
    q = f"{pattern} repo:{owner}/{repo} filename:SKILL.md"
    url = f"{API}/search/code?q={urllib.parse.quote(q)}&per_page={limit}"
    req = urllib.request.Request(url, headers={"User-Agent": "skill-finder/1.0",
                                               "Accept": "application/vnd.github+json"})
    tk = token()
    if tk:
        req.add_header("Authorization", f"Bearer {tk}")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        print(f"[!] code search HTTP {exc.code}", file=sys.stderr)
        return []
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        print(f"[!] code search 失败：{exc}", file=sys.stderr)
        return []
    return [it.get("path", "") for it in (data.get("items") or [])]


def verify_one(owner: str, repo: str, args) -> int:
    """核验一个仓库并打印。返回 0 成功 / 3 不存在 / 4 取不到。"""
    meta = api_json(f"{API}/repos/{owner}/{repo}")
    if not isinstance(meta, dict):
        # 仓库不存在 / 私有 / 改名了 —— 明确告诉调用方「排除，别推荐」
        if LAST_HTTP in (404, 403, 401):
            print(f"❌ 仓库 {owner}/{repo} 不存在或不可访问（HTTP {LAST_HTTP}）"
                  f" —— 排除，不要推荐。")
            return 3
        print(f"⚠️ 取不到仓库 {owner}/{repo}（网络或限流，不是仓库不存在）"
              f" —— 稍后重试，或换渠道确认。")
        return 4
    branch = meta.get("default_branch") or "main"
    lic = (meta.get("license") or {}).get("spdx_id")

    print(f"仓库   {owner}/{repo}   分支 {branch}")
    print(f"       stars {meta.get('stargazers_count')}  watchers {meta.get('subscribers_count')}"
          f"  forks {meta.get('forks_count')}  issues {meta.get('open_issues_count')}")
    print(f"       license {lic}  最后推送 {(meta.get('pushed_at') or '')[:10]}"
          f"  创建 {(meta.get('created_at') or '')[:10]}")
    print(f"       {meta.get('description') or ''}")
    print()

    tree = api_json(f"{API}/repos/{owner}/{repo}/git/trees/{branch}?recursive=1")
    paths = [t["path"] for t in (tree or {}).get("tree", []) if t.get("type") == "blob"] \
        if isinstance(tree, dict) else []
    if not paths:
        print(f"⚠️ 取不到 {owner}/{repo}@{branch} 的文件树 —— 换个分支或稍后重试。")
        return 4

    # ---- 任意路径存在性检查 ----
    if args.check:
        print("=== 路径存在性检查")
        all_dirs = set()
        for p in paths:
            parts = p.split("/")
            for i in range(1, len(parts)):
                all_dirs.add("/".join(parts[:i]))
        for raw_path in [x.strip() for x in args.check.split(",") if x.strip()]:
            p = raw_path.strip("/")
            if p in paths:
                kind = "文件"
            elif p in all_dirs:
                kind = "目录"
            else:
                kind = "缺失"
            mark = "✅" if kind != "缺失" else "❌"
            print(f"    {mark} {raw_path:<40} {kind}")
        print()

    skill_files = [p for p in paths if p.endswith("SKILL.md")]
    dirs = set()
    for p in skill_files:
        parts = p.split("/")
        if len(parts) >= 2:
            dirs.add("/".join(parts[:-1]))

    # ---- 目录树 ----
    if not args.no_tree:
        top: dict[str, list[str]] = {}
        for p in paths:
            head = p.split("/")[0]
            top.setdefault(head, []).append(p)
        print("=== 目录树（前两层，★ CC Switch 只装单个 skill 目录）")
        for head in sorted(top, key=lambda h: (h.startswith("."), h)):
            items = top[head]
            subdirs = sorted({p.split("/")[1] for p in items if "/" in p})
            label = f"{head}/" if len(items) != 1 or "/" in items[0] else head
            print(f"    {label:<28} {len(items)} 个文件"
                  + (f"   子目录: {', '.join(subdirs[:8])}"
                     + (" …" if len(subdirs) > 8 else "") if subdirs else ""))
        print()

    # 非 skill 附属物 —— CC Switch 只取单个 skill 目录，这些都不会跟进来
    extras = {
        "hooks/": [p for p in paths if p.startswith("hooks/")],
        "commands/": [p for p in paths if p.startswith("commands/")],
        "plugin 清单": [p for p in paths if p.endswith("plugin.json") or p.endswith("marketplace.json")],
    }
    print("=== 仓库附属物（★ CC Switch 只装单个 skill 目录，这些一概不会跟进来）")
    for label, items in extras.items():
        if items:
            sample = ", ".join(items[:4]) + (" …" if len(items) > 4 else "")
            print(f"    {label:<12} {len(items)} 个   {sample}")
    if not any(extras.values()):
        print("    无")
    print()

    print(f"=== 仓库里的 skill（{len(dirs)} 个目录）")
    by_name: dict[str, list[str]] = {}
    rows = []

    # 目录多的时候不逐个拉正文（一次 HTTP 一个文件，太慢），只列路径。
    want_dirs = [d.strip() for d in args.dirs.split(",") if d.strip()]
    deep = bool(want_dirs) or not args.no_body
    if deep and not want_dirs and len(dirs) > 25:
        # 大仓库不逐个拉正文（一次 HTTP 一个文件，10,793 个必然超时）。
        # --grep 走 code search 定位，不依赖 bodies。
        deep = False
        print(f"    （目录多于 25 个，共 {len(dirs)} 个，只列路径；"
              f"用 --dirs 指定要深入的几个，或 --grep 定位）")

    # 仓库规模预警 —— 在 CC Switch 界面里搜名字会撞车几十条同名副本。
    if len(dirs) > 100:
        print(f"    ⚠️ 仓库规模大：{len(dirs)} 个 skill 目录。"
              f"在 CC Switch 界面里搜名字极易撞车同名副本，装之前务必用 --check 确认路径。")
    if len(paths) > 5000:
        print(f"    ⚠️ 仓库共 {len(paths)} 个文件 —— 属于超大仓，通常是聚合仓库，"
              f"单个 skill 质量参差，优先找专精的小仓库。")

    targets_for_body = want_dirs or sorted(dirs)
    bodies: dict[str, str] = {}
    if deep:
        from concurrent.futures import ThreadPoolExecutor

        def fetch(d: str) -> tuple[str, str]:
            return d, raw_text(owner, repo, branch, f"{d}/SKILL.md")

        with ThreadPoolExecutor(max_workers=8) as pool:
            for d, txt in pool.map(fetch, targets_for_body):
                bodies[d] = txt

    for d in sorted(dirs):
        name, desc = ("", "")
        if deep and d in bodies and bodies[d]:
            name, desc = frontmatter(bodies[d])
        by_name.setdefault(name or d.split("/")[-1], []).append(d)
        rows.append((d, name, desc, f"{d}/SKILL.md"))
    # 大仓库的 skill 列表会爆炸（实测 10,793 个目录 → 10,842 行输出）。
    # 只列路径时也要限行，否则一次输出就把上下文撑满。
    MAX_LIST = 200
    listed = rows
    if len(rows) > MAX_LIST:
        listed = rows[:MAX_LIST]
        print(f"    ⚠️ 共 {len(rows)} 个目录，只列前 {MAX_LIST} 个。"
              f"用 --grep <词> 直接定位，或 --check <路径> 查特定目录。")

    for d, name, desc, sm in listed:
        dup = len(by_name.get(name or d.split("/")[-1], [])) > 1
        print(f"    {d}" + ("   ⚠️同名重复" if dup else ""))
        if name:
            print(f"        name={name}")
        if desc:
            print(f"        {desc[:150]}")
    print()

    # 只深入用户点名的目录
    targets = [r for r in rows if not want_dirs or r[0] in set(want_dirs)]
    if deep and targets:
        print("=== 正文引用检查（★ 跨文件引用会不会断链）")
        all_dirs = {d.split("/")[-1] for d in dirs}
        # commands/ 下的斜杠命令。★ 目录布局很分散（实测）：
        #     commands/          (maggy)
        #     .claude/commands/  (addyosmani)  ← Claude Code 标准位置
        #     .gemini/commands/  (gemini-cli)
        #     fallow/commands/   (fallow，在子目录下)
        #   所以扫全仓库任意 `**/commands/<name>.*`，不只认根下的 commands/。
        # ★ .md / .toml / .yaml 都算 —— maggy 25 个全是 .md，
        #   只认 .toml 会把一大半命令误报成「不存在」。
        real_cmds = set()
        for p in paths:
            parts = p.split("/")
            if len(parts) < 2 or parts[-2] != "commands":
                continue
            base = parts[-1]
            for suf in (".toml", ".md", ".yaml", ".yml"):
                if base.endswith(suf):
                    real_cmds.add(base[: -len(suf)])
                    break
        # agent 定义：agents/x.md、.gemini/agents/x.md、x.agent.md、agents/x.yaml …
        agent_names = set()
        for p in paths:
            base = p.rsplit("/", 1)[-1]
            for suf in (".md", ".yaml", ".yml", ".json"):
                if base.endswith(suf):
                    stem = base[: -len(suf)]
                    if stem.endswith(".agent"):
                        stem = stem[: -len(".agent")]
                    agent_names.add(stem)
        # skill 目录名本身也算「存在」—— 正文写 "use the `fallow`" 指的是
        # 那个 skill，不是某个不存在的 agent 定义。漏了会大面积误报。
        agent_names |= {d.split("/")[-1] for d in dirs}
        # 仓库根下常见的 agent 定义目录
        for p in paths:
            parts = p.split("/")
            if len(parts) >= 2 and parts[-2] in ("agents", "agent", "subagents"):
                agent_names.add(parts[-1].rsplit(".", 1)[0])
        for d, name, desc, sm in targets:
            txt = bodies.get(d) or raw_text(owner, repo, branch, sm)
            if not txt:
                continue
            body = "\n".join(txt.splitlines()[: max(args.read, 400)])
            sibs = set(REF_SIBLING.findall(body))
            cmds = ref_commands(body)
            agents = ref_agents(body)
            # 同目录下的相对路径引用（./scripts/x.sh、references/y.md …）
            rels = {m for m in REF_RELPATH.findall(body)}
            missing_sib = sorted(s for s in sibs if s not in all_dirs)
            missing_cmd = sorted(c for c in cmds if c not in real_cmds)
            missing_agent = sorted(a for a in agents if a not in agent_names)
            if not sibs and not cmds and not agents and not rels:
                continue
            print(f"    {d}")
            if sibs:
                ok = "✅ 都在" if not missing_sib else f"❌ 缺 {missing_sib}"
                print(f"        引用同级 skill: {sorted(sibs)}  {ok}")
            if agents:
                ok = "✅ 都在" if not missing_agent else f"❌ 缺 {missing_agent}"
                print(f"        引用 sub-agent: {sorted(agents)}  {ok}")
            if cmds:
                hit = sorted(c for c in cmds if c in real_cmds)
                miss = sorted(c for c in cmds if c not in real_cmds)
                # ★ 分两类报，性质完全不同：
                #   「仓库有但装不进来」—— commands/ 不跟 CC Switch 安装
                #   「仓库里根本没有」—— 真的断链
                # 混在一起报会导致报告写出事实错误（实测连错两轮）。
                if hit:
                    print(f"        引用斜杠命令: {hit}")
                    print(f"            ⚠️ 仓库里有，但 commands/ 不会跟 CC Switch 装进来 → 装了也用不了")
                if miss:
                    print(f"        ❌ 仓库里根本没有的斜杠命令: {miss}")
            if rels:
                # 相对路径：仓库里没有的才报。但要排除「运行时生成」的目录 ——
                # 正文里 "Save each output as ./duplicates/{}" 这种是产物目录，
                # 仓库里本来就不该有（脚本自己会建）。
                rel_dirs = {r.split("/")[1] for r in rels if "/" in r}
                generated = {g for g in rel_dirs
                             if re.search(rf"(?:save|write|create|output to|generat\w*)[^.\n]{{0,40}}{re.escape(g)}",
                                         body, re.I)}
                real_missing = sorted(r for r in rels
                                      if r.split("/")[1] not in generated
                                      and not any(p.endswith(r[2:]) for p in paths))
                if real_missing:
                    print(f"        ⚠️ 正文引用的相对路径在仓库里没有: {real_missing}")
        print()

    # ---- 按模式取正文段落 ----
    if args.grep:
        pat = re.compile(args.grep, re.I)
        print(f"=== 正文匹配 /{args.grep}/")
        hit_any = False

        # 大仓库：本地遍历正文会超时（实测 10,793 目录 → 180s 超时）。
        # 改用 GitHub code search 先定位文件，再只拉命中的那几份正文。
        if len(dirs) > 200 and not want_dirs:
            found = code_search(owner, repo, args.grep)
            print(f"    （仓库有 {len(dirs)} 个 skill 目录，走 code search 定位，"
                  f"命中 {len(found)} 个文件）")
            for p in found:
                d = p[:-len("/SKILL.md")] if p.endswith("/SKILL.md") else p
                txt = raw_text(owner, repo, branch, p)
                if not txt:
                    continue
                for i, line in enumerate(txt.splitlines(), 1):
                    if pat.search(line):
                        hit_any = True
                        print(f"    {d}:{i}   {line.strip()[:220]}")
            if not hit_any:
                print("    （没有匹配的正文行）")
            print()
        else:
            for d, name, desc, sm in targets:
                txt = bodies.get(d) or raw_text(owner, repo, branch, sm)
                if not txt:
                    continue
                for i, line in enumerate(txt.splitlines(), 1):
                    if pat.search(line):
                        hit_any = True
                        print(f"    {d}:{i}   {line.strip()[:220]}")
            if not hit_any:
                print("    （没有匹配的正文行）")
            print()

    # ---- 正文节选 ----
    if args.read:
        limit = None if args.read < 0 else args.read
        print("=== 正文" + ("（全文）" if limit is None else f"（前 {limit} 行）"))
        for d, name, desc, sm in targets:
            txt = bodies.get(d) or raw_text(owner, repo, branch, sm)
            if not txt:
                continue
            lines = txt.splitlines()
            print(f"--- {d}  （共 {len(lines)} 行）")
            for line in (lines if limit is None else lines[:limit]):
                print("   ", line)
            print()
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="一次核验一个或多个 skill 仓库")
    ap.add_argument("repo", nargs="+", help="owner/name，可给多个，一次全查")
    ap.add_argument("--dirs", default="", help="只深入这几个仓库内相对目录（逗号分隔）")
    ap.add_argument("--read", type=int, default=0, help="每个 SKILL.md 读前 N 行正文（-1 = 全文）")
    ap.add_argument("--grep", default="", help="只出正文里含此模式的行（带行号）")
    ap.add_argument("--check", default="", help="查任意路径存不存在（文件或目录，逗号分隔）")
    ap.add_argument("--no-body", action="store_true", help="不读正文")
    ap.add_argument("--no-tree", action="store_true", help="不出目录树段落")
    args = ap.parse_args()

    repos = [r.strip() for r in args.repo if "/" in r]
    if not repos:
        print("仓库要写成 owner/name", file=sys.stderr)
        return 2

    # 多个仓库一次调用查完 —— 每次工具调用 = 一次全量上下文重读，能一次拿全就别分多次。
    codes = []
    for i, spec in enumerate(repos):
        if i:
            print("\n" + "═" * 70 + "\n")
        owner, repo = spec.split("/", 1)
        codes.append(verify_one(owner, repo, args))
    return max(codes)


if __name__ == "__main__":
    sys.exit(main())
