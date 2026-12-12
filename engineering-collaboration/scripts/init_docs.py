#!/usr/bin/env python3
"""init_docs.py —— 在目标项目里搭三类文档的骨架，并按需补全模块设计文档。

用法：
    python3 scripts/init_docs.py <project_root> [--name 名称] [--modules a,b]
                                    [--templates-dir 目录] [--dry-run]

契约要点：
  * 永远搭出 5 个骨架文件 ＋ 1 个目录 docs/design/modules/（空项目也建目录）。
  * 绝不覆盖：目标文件已存在就跳过，一个字不改。
  * 占位符（{{PROJECT_NAME}}／{{MODULE_NAME}}／{{MODULE_INDEX}}）替换后不留残余。
  * 退出码只有两个：0 成功（含"跳过"）、1 出错（argparse 也统一退 1）。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

try:  # Python ≥ 3.11 自带 tomllib
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - 老解释器走正则兜底
    tomllib = None

EXIT_OK = 0
EXIT_ERROR = 1

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_TEMPLATES_DIR = SCRIPT_DIR.parent / "templates"

# 模板相对 templates/ 的路径 → 目标项目里的相对路径
SKELETON_FILES = (
    ("work/WORK.md", "docs/work/WORK.md"),
    ("decisions/USER-DECISIONS-PENDING.md", "docs/decisions/USER-DECISIONS-PENDING.md"),
    ("decisions/AGENT-DECISIONS.md", "docs/decisions/AGENT-DECISIONS.md"),
    ("decisions/USER-DECISIONS-DECIDED.md", "docs/decisions/USER-DECISIONS-DECIDED.md"),
    ("design/DESIGN.md", "docs/design/DESIGN.md"),
)
MODULE_TEMPLATE = "design/modules/MODULE.md"
MODULES_DIR_REL = "docs/design/modules"

# 源码扩展名集合
SOURCE_EXTENSIONS = frozenset({
    ".py", ".pyi", ".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp",
    ".js", ".jsx", ".ts", ".tsx", ".go", ".rs", ".java", ".kt", ".kts",
    ".swift", ".cs", ".scala", ".rb", ".php", ".ml", ".mli", ".f90",
    ".cu", ".cuh", ".sh",
})

# 排除名单（任何层级）
EXCLUDED_DIR_NAMES = frozenset({
    "__pycache__", "node_modules", ".git", ".svn", ".hg", ".venv", "venv",
    "site-packages", ".mypy_cache", ".pytest_cache", ".tox", ".eggs",
    "htmlcov", ".idea", ".vscode", "build", "dist", "out",
    "tests", "test", "__tests__", "docs", "doc", "examples", "example",
})

# 源码根层额外排除（包内同名目录不算排除，例如 pkg/target 仍是模块）
SOURCE_ROOT_ONLY_EXCLUDED_DIR_NAMES = frozenset({
    "target", "assets", "static", "public", "benchmarks", "bench",
    "proto", "protos", "fixtures", "migrations", "scripts", "tools", "spec",
})

# 这些文件名不算"源码文件"，不据此认定模块（各层级一律适用）
EXCLUDED_ENTRY_FILENAMES = frozenset({
    "setup.py", "conftest.py", "noxfile.py", "manage.py", "fabfile.py",
    "__main__.py", "__init__.py",
})



class InitDocsError(Exception):
    """脚本自身的错误 ⇒ 退出码 1。"""


class _ArgumentParser(argparse.ArgumentParser):
    """argparse 出错时统一退 1（全脚本只有一个错误码）。"""

    def error(self, message):
        self.print_usage(sys.stderr)
        sys.stderr.write("%s：错误：%s\n" % (self.prog, message))
        raise SystemExit(EXIT_ERROR)


# ---------------------------------------------------------------- 项目名探测

def _read_text(path: Path):
    """读文本；读不到返回 None（由调用方决定下一条探测路径）。"""
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _toml_table_scalar(text: str, table: str, key: str):
    """从 TOML 文本的某个表里取一个标量；取不到返回 None。"""
    section = re.compile(r"^\[" + re.escape(table) + r"\]\s*$", re.M)
    m = section.search(text)
    if not m:
        return None
    rest = text[m.end():]
    nxt = re.search(r"^\s*\[", rest, re.M)
    body = rest[:nxt.start()] if nxt else rest
    km = re.search(r"^\s*" + re.escape(key) + r"\s*=\s*[\"']([^\"']+)[\"']", body, re.M)
    return km.group(1).strip() if km else None


def _toml_name(path: Path, table: str) -> str | None:
    """从 TOML 文件的指定表里取 name；tomllib 不可用或文件坏掉时走正则兜底。"""
    text = _read_text(path)
    if text is None:
        return None
    if tomllib is not None:
        try:
            data = tomllib.loads(text)
        except tomllib.TOMLDecodeError:
            data = None
        if isinstance(data, dict):
            section = data.get(table)
            if isinstance(section, dict):
                name = section.get("name")
                if isinstance(name, str) and name.strip():
                    return name.strip()
    value = _toml_table_scalar(text, table, "name")
    return value if value else None


def _name_from_pyproject(root: Path) -> str | None:
    return _toml_name(root / "pyproject.toml", "project")


def _name_from_cargo(root: Path) -> str | None:
    return _toml_name(root / "Cargo.toml", "package")


def _name_from_package_json(root: Path) -> str | None:
    path = root / "package.json"
    text = _read_text(path)
    if text is None:
        return None
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = None
    if isinstance(data, dict):
        name = data.get("name")
        if isinstance(name, str) and name.strip():
            return name.strip()
    m = re.search(r"\"name\"\s*:\s*\"(?P<value>[^\"]+)\"", text)
    return m.group("value").strip() if m else None


def _name_from_go_mod(root: Path) -> str | None:
    text = _read_text(root / "go.mod")
    if text is None:
        return None
    m = re.search(r"^\s*module\s+(?P<value>\S+)", text, re.M)
    if not m:
        return None
    return m.group("value").split("/")[-1].strip() or None


def detect_project_name(root: Path, explicit: str | None) -> str:
    """项目名探测顺序：--name > pyproject > package.json > Cargo > go.mod > 目录名。"""
    if explicit is not None:
        name = explicit.strip()
        if not name:
            raise InitDocsError("--name 不能为空")
        _reject_placeholder_chars(name, "--name")
        return name
    for probe in (_name_from_pyproject, _name_from_package_json,
                  _name_from_cargo, _name_from_go_mod):
        name = probe(root)
        if name:
            _reject_placeholder_chars(name, "探测到的项目名")
            return name
    name = root.name or "project"
    _reject_placeholder_chars(name, "探测到的项目名")
    return name


def _reject_placeholder_chars(value: str, what: str) -> None:
    if "{{" in value or "}}" in value:
        raise InitDocsError("%s含占位符样式的字符：%r" % (what, value))


# ---------------------------------------------------------------- 模块探测

def _is_source_file(path: Path) -> bool:
    """这个文件算不算"源码文件"（排除指定文件名，不看目录层级）。"""
    if path.name in EXCLUDED_ENTRY_FILENAMES:
        return False
    return path.suffix.lower() in SOURCE_EXTENSIONS


def _has_direct_source_file(directory: Path) -> bool:
    """目录里是否**直接**放着源码文件（不递归）。"""
    try:
        entries = list(directory.iterdir())
    except OSError:
        return False
    for entry in entries:
        if entry.is_file() and _is_source_file(entry):
            return True
    return False


def _excluded_at_source_root(name: str) -> bool:
    return name in EXCLUDED_DIR_NAMES or name in SOURCE_ROOT_ONLY_EXCLUDED_DIR_NAMES


def detect_modules(root: Path) -> list[str]:
    """探测模块清单（模块名用 . 连接，按字典序返回）。"""
    src_root = root / "src" if (root / "src").is_dir() else root
    modules = set()

    try:
        entries = sorted(src_root.iterdir(), key=lambda p: p.name)
    except OSError as exc:
        raise InitDocsError("读源码根目录失败：%s（%s）" % (src_root, exc))

    for entry in entries:
        if entry.is_file():
            # 源码根下直接放的源码文件 ⇒ 模块名 = 文件名去扩展名
            if _is_source_file(entry):
                modules.add(entry.stem)
            continue
        if not entry.is_dir():
            continue
        if _excluded_at_source_root(entry.name):
            continue
        # d 内直接含源码文件 ⇒ 模块名 = d
        if _has_direct_source_file(entry):
            modules.add(entry.name)
        # d 的直接子目录 e 内直接含源码文件 ⇒ 模块名 = d.e
        try:
            sub_entries = sorted(entry.iterdir(), key=lambda p: p.name)
        except OSError as exc:
            raise InitDocsError("读目录失败：%s（%s）" % (entry, exc))
        for sub in sub_entries:
            if not sub.is_dir():
                continue
            if sub.name in EXCLUDED_DIR_NAMES:
                continue
            if _has_direct_source_file(sub):
                modules.add("%s.%s" % (entry.name, sub.name))

    return sorted(modules)


def parse_module_list(raw: str) -> list[str]:
    """解析 --modules 的逗号分隔清单（显式给了就不做自动探测）。"""
    names = set()
    for part in raw.split(","):
        name = part.strip()
        if not name:
            continue
        if name in (".", "..") or "/" in name or "\\" in name or Path(name).name != name:
            raise InitDocsError("--modules 里的模块名非法：%r" % part)
        names.add(name)
    return sorted(names)


# ---------------------------------------------------------------- 渲染与写盘

def render(text: str, project_name: str, module_name: str | None = None,
           module_index: str | None = None) -> str:
    """替换占位符：项目名到处替；模块名只在模块文档替；模块索引只在 DESIGN.md 替。"""
    out = text.replace("{{PROJECT_NAME}}", project_name)
    if module_name is not None:
        out = out.replace("{{MODULE_NAME}}", module_name)
    if module_index is not None:
        out = out.replace("{{MODULE_INDEX}}", module_index)
    return out


def render_module_index(modules: list[str]) -> str:
    """模块索引区内容：有模块就一行一个链接；没有就给一句提到"模块"的占位说明。"""
    if not modules:
        return "（当前还没有模块：探测到源码模块后，此处列出模块名与对应文档链接。）"
    return "\n".join("- [%s](modules/%s.md)" % (name, name) for name in modules)


def load_templates(templates_dir: Path) -> dict:
    """读全部模板；缺任何一个都算"模板缺失" ⇒ 退出码 1。"""
    wanted = [rel for rel, _ in SKELETON_FILES] + [MODULE_TEMPLATE]
    texts = {}
    for rel in wanted:
        path = templates_dir / rel
        if not path.is_file():
            raise InitDocsError("模板缺失：%s" % path)
        text = _read_text(path)
        if text is None:
            raise InitDocsError("模板读不出来：%s" % path)
        texts[rel] = text
    return texts


def write_new_file(path: Path, content: str) -> bool:
    """写新文件；已存在就一个字节都不动。返回 True 表示写了。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(path, "x", encoding="utf-8") as handle:
            handle.write(content)
    except FileExistsError:
        return False
    return True


# ---------------------------------------------------------------- 主流程

def build_parser() -> _ArgumentParser:
    parser = _ArgumentParser(
        prog="init_docs.py",
        description="在目标项目里搭三类文档的骨架，并按需补全模块设计文档。")
    parser.add_argument("project_root", help="目标项目根目录")
    parser.add_argument("--name", default=None, help="显式指定项目名（优先于自动探测）")
    parser.add_argument("--modules", default=None,
                        help="显式指定模块清单（逗号分隔）；给了就不做自动探测")
    parser.add_argument("--templates-dir", default=None,
                        help="模板目录（默认：脚本同级的 ../templates）")
    parser.add_argument("--dry-run", action="store_true",
                        help="只打印将要做什么，不写任何文件（连目录都不建）")
    return parser


def run(args) -> int:
    raw_root = (args.project_root or "").strip()
    if not raw_root:
        # 空路径会被 Path("") 解析成当前目录 ⇒ 静默往用户当前目录写骨架（误伤）。
        raise InitDocsError("项目根目录不能为空（给一个实际的目录路径）")
    root = Path(raw_root).expanduser()
    if not root.exists():
        raise InitDocsError("项目根目录不存在：%s" % root)
    if not root.is_dir():
        raise InitDocsError("项目根路径不是目录：%s" % root)
    root = root.resolve()

    if args.templates_dir:
        templates_dir = Path(args.templates_dir).expanduser()
        if not templates_dir.is_dir():
            raise InitDocsError("模板目录不存在：%s" % templates_dir)
    else:
        templates_dir = DEFAULT_TEMPLATES_DIR
        if not templates_dir.is_dir():
            raise InitDocsError("模板目录不存在：%s" % templates_dir)
    templates_dir = templates_dir.resolve()

    project_name = detect_project_name(root, args.name)

    if args.modules is None:
        modules = detect_modules(root)
    else:
        modules = parse_module_list(args.modules)

    templates = load_templates(templates_dir)
    module_index = render_module_index(modules)

    # 先把全部内容渲染好并校验，再落盘（避免写一半失败留下半成品）
    planned = []
    for tpl_rel, out_rel in SKELETON_FILES:
        content = render(
            templates[tpl_rel],
            project_name=project_name,
            module_index=module_index if out_rel == "docs/design/DESIGN.md" else None,
        )
        planned.append((out_rel, content))
    for module in modules:
        content = render(templates[MODULE_TEMPLATE],
                         project_name=project_name, module_name=module)
        planned.append(("%s/%s.md" % (MODULES_DIR_REL, module), content))

    for rel, content in planned:
        if "{{" in content or "}}" in content:
            raise InitDocsError("渲染后仍有占位符残余：%s" % rel)

    generated = 0
    skipped = 0
    lines = []

    if not args.dry_run:
        (root / MODULES_DIR_REL).mkdir(parents=True, exist_ok=True)

    for rel, content in planned:
        target = root / rel
        if target.exists():
            skipped += 1
            lines.append("跳过（已存在）：%s" % rel)
            continue
        if args.dry_run:
            lines.append("将要生成：%s" % rel)
            continue
        if write_new_file(target, content):
            generated += 1
            lines.append("已生成：%s" % rel)
        else:
            skipped += 1
            lines.append("跳过（已存在）：%s" % rel)

    for line in lines:
        print(line)
    print("生成 %d 个／跳过 %d 个／模块 %d 个" % (generated, skipped, len(modules)))
    return EXIT_OK


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return run(args)
    except InitDocsError as exc:
        sys.stderr.write("init_docs.py：错误：%s\n" % exc)
        return EXIT_ERROR
    except OSError as exc:
        sys.stderr.write("init_docs.py：错误：%s\n" % exc)
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
