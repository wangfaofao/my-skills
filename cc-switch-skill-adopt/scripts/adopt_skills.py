#!/usr/bin/env python3
"""检测 / 清理「由 npm(npx skills) 安装、CC Switch 未纳管」的 skill。

为什么需要它：
  `npx skills add` 把 skill 落到 `~/.agents/skills/`（或 agent 目录里的软链/副本），
  CC Switch 完全不认识 —— 界面里看不到、更新不了、卸载不掉。
  但 CC Switch 的「导入本机已有」能把它收编：导入时会读 `~/.agents/.skill-lock.json`
  恢复 owner/repo/branch，自动把仓库登记进 skill_repos，并给 DB 行填上上游坐标。
  本脚本负责 cc-switch 不管的那两段：**检测**（哪些是外部装的、来源是谁）
  和 **清理**（纳管后删掉 npm 那份 + 清 lock 条目）。

用法:
    python3 adopt_skills.py scan            # 只报告，不改任何东西
    python3 adopt_skills.py cleanup         # 演练：列出将要删的东西，不真删
    python3 adopt_skills.py cleanup --yes   # 真删（先自动备份）

本脚本**从不写 cc-switch 的 SQLite**，只读它来校验纳管状态。
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import sys
import time
from pathlib import Path

HOME = Path.home()
SSOT = HOME / ".cc-switch" / "skills"
DB_PATH = HOME / ".cc-switch" / "cc-switch.db"
AGENTS_LOCK = HOME / ".agents" / ".skill-lock.json"
BACKUP_ROOT = HOME / ".skill-adopt-backups"

# agent 目录 -> 展示名。顺序 = 展示顺序。
AGENT_DIRS = [
    ("claude", HOME / ".claude" / "skills"),
    ("codex", HOME / ".codex" / "skills"),
    ("opencode", HOME / ".config" / "opencode" / "skills"),
    ("agy", HOME / ".gemini" / "config" / "skills"),
    ("agents", HOME / ".agents" / "skills"),
]

# 这些是 cc-switch 认的「自己人」，不算外部安装
OWNED_PREFIXES = [SSOT]


def _under(path: Path, prefix: Path) -> bool:
    try:
        path.resolve().relative_to(prefix.resolve())
        return True
    except (ValueError, OSError):
        return False


def _same_skill(a: Path, b: Path) -> bool:
    """两个实体目录的 SKILL.md 内容是否一致（用于识别 cc-switch 的副本同步）。"""
    fa, fb = a / "SKILL.md", b / "SKILL.md"
    try:
        return fa.is_file() and fb.is_file() and fa.read_bytes() == fb.read_bytes()
    except OSError:
        return False


def classify(entry: Path, ssot_copy: Path | None) -> str:
    """判断某个 agent 目录里的条目是什么。

    owned      cc-switch 纳管的（软链指向主副本，或内容一致的应用副本）
    divergent  同名但内容与主副本不同 —— 多半是 npm 装的另一份，值被改过
    external   纯外部安装（npm / 手工放的），CC Switch 完全不认识
    """
    if entry.is_symlink():
        try:
            target = entry.resolve()
        except OSError:
            return "external"
        return "owned" if _under(target, SSOT) else "external"
    if ssot_copy and ssot_copy.is_dir():
        return "owned" if _same_skill(entry, ssot_copy) else "divergent"
    return "external"


def load_managed() -> tuple[dict[str, str], dict[str, tuple[str, str]]]:
    """返回 (目录名 -> skill id, 仓库坐标集合)。只读连接。"""
    managed: dict[str, str] = {}
    repos: dict[str, tuple[str, str]] = {}
    if not DB_PATH.is_file():
        return managed, repos
    try:
        con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, timeout=5)
    except sqlite3.Error:
        return managed, repos
    try:
        for name, sid in con.execute("SELECT directory, id FROM skills"):
            if name:
                managed[name] = sid
        for owner, repo in con.execute("SELECT owner, name FROM skill_repos"):
            repos[f"{owner}/{repo}"] = (owner, repo)
    except sqlite3.Error as exc:
        print(f"[!] 读 cc-switch 数据库失败：{exc}", file=sys.stderr)
    finally:
        con.close()
    return managed, repos


def load_lock() -> dict[str, dict]:
    """读 npm skills 的 lock 文件 -> {目录名: {source, skillPath, ...}}。

    两种格式都认：
      v3 全局  ~/.agents/.skill-lock.json
      v1 项目  <project>/skills-lock.json
    """
    out: dict[str, dict] = {}
    for lock_path in [AGENTS_LOCK, Path.cwd() / "skills-lock.json"]:
        if not lock_path.is_file():
            continue
        try:
            data = json.loads(lock_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"[!] 读 lock 失败 {lock_path}：{exc}", file=sys.stderr)
            continue
        for name, info in (data.get("skills") or {}).items():
            if isinstance(info, dict):
                info = dict(info)
                info["_lock_file"] = str(lock_path)
                out[name] = info
    return out


def scan() -> list[dict]:
    """找出所有「外部安装」的 skill 实体。"""
    managed, repos = load_managed()
    lock = load_lock()
    found: dict[str, dict] = {}

    for label, directory in AGENT_DIRS:
        if not directory.is_dir():
            continue
        for entry in sorted(directory.iterdir()):
            if entry.name.startswith("."):
                continue
            if not entry.is_dir() and not entry.is_symlink():
                continue

            ssot_copy = SSOT / entry.name
            kind = classify(entry, ssot_copy if ssot_copy.is_dir() else None)

            info = found.setdefault(
                entry.name,
                {
                    "name": entry.name,
                    "entity": None,
                    "locations": [],
                    "kind": kind,
                    "lock": lock.get(entry.name),
                    "managed_by_ccswitch": entry.name in managed and ssot_copy.is_dir(),
                    "skill_id": managed.get(entry.name),
                    "repo": None,
                },
            )
            # 一个 skill 可能同时有 owned 和 external 两份，以最"外来"的那份定性
            rank = {"owned": 0, "divergent": 1, "external": 2}
            if rank[kind] > rank[info["kind"]]:
                info["kind"] = kind
            info["locations"].append((label, entry, kind))
            if kind != "owned":
                if info["entity"] is None:
                    info["entity"] = str(entry.resolve() if entry.is_symlink() else entry)

    for info in found.values():
        lk = info["lock"]
        if lk:
            src = lk.get("source") or ""
            if "/" in src:
                info["repo"] = src
            else:
                url = lk.get("sourceUrl") or ""
                if "github.com/" in url:
                    info["repo"] = url.split("github.com/", 1)[1].removesuffix(".git")
    return list(found.values())


def report(items: list[dict], repos: dict[str, tuple[str, str]]) -> None:
    owned = [it for it in items if it["kind"] == "owned"]
    problems = [it for it in items if it["kind"] != "owned"]
    if not problems:
        print(f"✅ 没有发现 cc-switch 未纳管的外部 skill。")
        if owned:
            print(f"   （{len(owned)} 个 skill 全部由 cc-switch 纳管）")
        return

    print(f"⚠️  发现 {len(problems)} 个 cc-switch 未纳管 / 内容不一致的 skill：\n")
    for it in sorted(problems, key=lambda x: x["name"]):
        managed = "已纳管(同名)" if it["managed_by_ccswitch"] else "未纳管"
        repo = it["repo"] or "未知来源"
        repo_state = ""
        if it["repo"]:
            repo_state = "（仓库已登记 ✅）" if it["repo"] in repos else "（仓库未登记，导入时自动添加）"
        print(f"● {it['name']}   [{it['kind']} / {managed}]")
        print(f"    来源：{repo}{repo_state}")
        if it["lock"]:
            path = it["lock"].get("skillPath")
            if path:
                print(f"    仓库内路径：{path}")
        print(f"    实体：{it['entity']}")
        for label, path, kind in it["locations"]:
            if kind != "owned":
                print(f"    出现于：{label} → {path}")
        print()


def cleanup(items: list[dict], do_it: bool) -> int:
    """删除外部那份。只有已被 cc-switch 纳管的才允许删。"""
    deletable = [it for it in items if it["kind"] != "owned" and it["managed_by_ccswitch"]]
    hold = [it for it in items if it["kind"] != "owned" and not it["managed_by_ccswitch"]]

    if hold:
        print("⚠️  以下尚未被 CC Switch 纳管，**不会删除**"
              "（请先在 cc-switch「添加 Skill → 导入本机已有」里收编）：")
        for it in hold:
            print(f"    {it['name']}  来源 {it['repo'] or '未知'}")
        print()

    if not deletable:
        print("没有可清理的目标。")
        return 0

    print(f"将清理 {len(deletable)} 个（cc-switch 里已有同名主副本）：")
    for it in deletable:
        print(f"    {it['name']}  ({it['entity']})")

    if not do_it:
        print("\n（演练模式，未删除任何东西。加 --yes 执行）")
        return 0

    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup_dir = BACKUP_ROOT / stamp
    backup_dir.mkdir(parents=True, exist_ok=True)

    for it in deletable:
        entity = Path(it["entity"]) if it["entity"] else None
        if entity and entity.is_dir():
            dest = backup_dir / it["name"]
            try:
                shutil.copytree(entity, dest, symlinks=True)
                print(f"  备份 {it['name']} → {dest}")
            except (OSError, shutil.Error) as exc:
                print(f"  [!] 备份 {it['name']} 失败，跳过删除：{exc}")
                continue
        for label, path, kind in it["locations"]:
            if kind == "owned":
                continue
            try:
                if path.is_symlink() or path.is_file():
                    path.unlink()
                    print(f"  删链接 {path}")
                elif path.is_dir():
                    shutil.rmtree(path)
                    print(f"  删副本 {path}")
            except OSError as exc:
                print(f"  [!] 删 {path} 失败：{exc}")
        _remove_lock_entry(it)

    print(f"\n备份在 {backup_dir}")
    return 0


def _remove_lock_entry(it: dict) -> None:
    """从 lock 文件里删掉这个 skill 的条目（其它条目保留）。"""
    lk = it.get("lock") or {}
    lock_path = lk.get("_lock_file")
    if not lock_path:
        return
    p = Path(lock_path)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return
    skills = data.get("skills")
    if not isinstance(skills, dict) or it["name"] not in skills:
        return
    del skills[it["name"]]
    try:
        p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"  清 lock 条目 {it['name']} ({p})")
    except OSError as exc:
        print(f"  [!] 写 lock 失败 {p}：{exc}")


def main() -> int:
    ap = argparse.ArgumentParser(description="检测/清理 npm 装的 skill")
    ap.add_argument("mode", choices=["scan", "cleanup"], nargs="?", default="scan")
    ap.add_argument("--yes", action="store_true", help="cleanup 模式：真删（默认演练）")
    args = ap.parse_args()

    items = scan()
    _, repos = load_managed()

    if args.mode == "scan":
        report(items, repos)
        return 0
    return cleanup(items, args.yes)


if __name__ == "__main__":
    sys.exit(main())
