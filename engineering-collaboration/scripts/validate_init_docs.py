#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/init_docs.py 的判据（红阶段）。

契约来源：主代理任务书（CLI 契约 ＋ 示例 A–F ＋ 不可遗漏项 1–5）。
期望值全部来自契约，不来自任何实现。

三段结构：
  ① 区分度：契约里的合法样例必须全过（示例 A–F ＋ CLI 各选项）。
  ② 覆盖保护：已有文件必须一字不变（示例 D；模块文档同例）。
  ③ 敏感度：判据内嵌五份"坏实现"，用同一套评估函数跑它，必须被抓出；
     抓不出 ⇒ 判据自身失败（报"判据恒真"）。

用法：
    python3 scripts/validate_init_docs.py [被测脚本路径]
默认被测对象：与本判据同目录的 scripts/init_docs.py。

退出码：0 全过；1 有失败（含"被测对象缺失"这一合法红）。
临时产物只写系统临时目录（tempfile），不写仓库内。
"""

import importlib.util
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
TEMPLATES_DIR = REPO_ROOT / "templates"
DEFAULT_TARGET = HERE / "init_docs.py"

# ---- 契约常量（来自任务书，不来自实现） --------------------------------------
SKELETON_FILES = (
    "docs/work/WORK.md",
    "docs/decisions/USER-DECISIONS-PENDING.md",
    "docs/decisions/AGENT-DECISIONS.md",
    "docs/decisions/USER-DECISIONS-DECIDED.md",
    "docs/design/DESIGN.md",
)
MODULES_DIR = "docs/design/modules"
# 不可遗漏项 1：抬头必须写明目的／书写者／消费者／更新时机（模板继承即可，不许删）
HEADING_KEYWORDS = ("目的", "书写者", "消费者", "更新时机")
# 不可遗漏项 2：设计文档只写现状，不许出现变更过程
HISTORY_MARKERS = ("以前", "曾经", "历史上", "变更记录", "变更历史",
                   "历史版本", "已废弃", "旧版", "此前是", "版本历史")
# 索引区里"某个具体模块文档"的引用（用于"不该出现模块名"的判定）
# 模块名**不限于 ASCII**：自动探测能产出中文名、带空格的名字（源目录名原样），
# 所以这里必须接受任何非空白字符，否则"泄漏了中文模块名"这种坏实现会溜过去（实测盲点）。
MODULE_DOC_REF = re.compile(r"modules/([^\s/\\]+\.md)")
# 报告行的三种前缀（契约逐字）
GEN_PREFIX = "已生成"
SKIP_PREFIX = "跳过（已存在）"
DRY_PREFIX = "将要生成"


# ---- 基础工具 ----------------------------------------------------------------
def _s(v):
    return v if isinstance(v, str) else repr(v)


def _norm(line):
    """只归一全角/半角标点；文件路径与"生成/跳过"语义一字不改。"""
    return line.replace(":", "：").replace("(", "（").replace(")", "）").strip()


def read_text(path):
    """文件不存在时返回空串（"文件缺失"由 check_files 单独判红，不许在此炸掉判据）。"""
    path = pathlib.Path(path)
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8")


def read_bytes(path):
    path = pathlib.Path(path)
    if not path.is_file():
        return b""
    return path.read_bytes()


def run_script(script, args):
    """以子进程方式调用被测脚本；返回 CompletedProcess。"""
    cmd = [sys.executable, str(script)] + [str(a) for a in args]
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    return subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=env, timeout=180, cwd=str(pathlib.Path(script).resolve().parent),
    )


def has_report_line(stdout, prefix, rel):
    want = "%s：%s" % (prefix, rel)
    return any(_norm(line) == want for line in stdout.splitlines())


def report_lines(stdout, prefix):
    out = []
    head = prefix + "："
    for line in stdout.splitlines():
        n = _norm(line)
        if n.startswith(head):
            out.append(n[len(head):].strip())
    return out


def last_line(stdout):
    lines = [l for l in stdout.splitlines() if l.strip()]
    return lines[-1] if lines else ""


def summary_counts(line):
    """从小结行里取 生成/跳过/模块 三个计数。标签在前在后都认。

    小结里的标签是"生成/跳过/模块"（契约：生成 N 个／跳过 M 个／模块 K 个），
    与逐行报告的前缀（已生成／跳过（已存在）／将要生成）不是同一套词。
    """
    out = {}
    for label, key in (("生成", "gen"), ("跳过", "skip"), ("模块", "mod")):
        m = re.search(re.escape(label) + r"[^\d]{0,4}(\d+)", line)
        if m:
            out[key] = int(m.group(1))
            continue
        m = re.search(r"(\d+)[^\d]{0,3}" + re.escape(label), line)
        if m:
            out[key] = int(m.group(1))
    return out


def index_region(design_text):
    """DESIGN.md 的『模块索引』区；找不到标题返回 None。"""
    m = re.search(r"^##[^\n]*模块索引[^\n]*$", design_text, re.M)
    if not m:
        return None
    start = m.end()
    m2 = re.search(r"^##[ \t]", design_text[start:], re.M)
    end = start + m2.start() if m2 else len(design_text)
    return design_text[start:end]


def prep_project(work_root, name, files):
    root = pathlib.Path(work_root) / name
    if root.exists():
        shutil.rmtree(str(root))
    root.mkdir(parents=True)
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return root


class Recorder(object):
    def __init__(self):
        self.items = []

    def add(self, name, ok, actual, expected):
        self.items.append((name, bool(ok), _s(actual), _s(expected)))

    def failures(self):
        return ["%s：实测 %s ≠ 期望 %s" % (n, a, e)
                for (n, ok, a, e) in self.items if not ok]


# ---- 通用断言块 ---------------------------------------------------------------
def check_files(rec, p, root, rels):
    missing = [rel for rel in rels if not (root / rel).is_file()]
    rec.add(p + "/骨架文件齐全", not missing,
            ("缺失 " + str(missing)) if missing else "齐全", "齐全")


def check_reports(rec, p, stdout, generated, skipped):
    for rel in generated:
        rec.add(p + "/报告已生成 " + rel,
                has_report_line(stdout, GEN_PREFIX, rel),
                has_report_line(stdout, GEN_PREFIX, rel), True)
    for rel in skipped:
        rec.add(p + "/报告跳过 " + rel,
                has_report_line(stdout, SKIP_PREFIX, rel),
                has_report_line(stdout, SKIP_PREFIX, rel), True)
    # 不许把该生成的报成跳过，也不许把该跳过的报成已生成
    wrong_skip = [rel for rel in generated
                  if has_report_line(stdout, SKIP_PREFIX, rel)]
    rec.add(p + "/未把该生成的报成跳过", not wrong_skip, wrong_skip, [])
    wrong_gen = [rel for rel in skipped
                 if has_report_line(stdout, GEN_PREFIX, rel)]
    rec.add(p + "/未把该跳过的报成已生成", not wrong_gen, wrong_gen, [])


def check_modules_dir(rec, p, root, expect):
    d = root / MODULES_DIR
    rec.add(p + "/模块目录存在", d.is_dir(), d.is_dir(), True)
    got = sorted(x.name for x in d.glob("*.md")) if d.is_dir() else []
    want = sorted("%s.md" % m for m in expect)
    rec.add(p + "/模块文档集合", got == want, got, want)


def check_heading(rec, p, root, rels):
    bad = []
    for rel in rels:
        text = read_text(root / rel)
        miss = [k for k in HEADING_KEYWORDS if k not in text]
        if miss:
            bad.append("%s 缺 %s" % (rel, miss))
    rec.add(p + "/抬头四要素齐", not bad, bad or "齐", "齐")


def check_placeholder(rec, p, root, rels):
    bad = []
    for rel in rels:
        text = read_text(root / rel)
        if "{{" in text or "}}" in text:
            bad.append(rel)
    rec.add(p + "/无残留占位符", not bad, bad, [])


def check_present_only(rec, p, root, rels):
    for rel in rels:
        text = read_text(root / rel)
        hits = [m for m in HISTORY_MARKERS if m in text]
        rec.add(p + "/" + rel + " 无变更过程痕迹", not hits, hits, [])
    design = read_text(root / "docs/design/DESIGN.md")
    rec.add(p + "/DESIGN.md 保留只写现状的禁止条款",
            "禁止" in design, "禁止" in design, True)


def check_summary(rec, p, stdout, gen_min=None, skip=None, mod=None):
    line = last_line(stdout)
    counts = summary_counts(line)
    if gen_min is not None:
        got = counts.get("gen")
        rec.add(p + "/小结-生成数", got is not None and got >= gen_min,
                "生成=%s（小结行=%r）" % (got, line), "生成≥%d" % gen_min)
    if skip is not None:
        got = counts.get("skip")
        rec.add(p + "/小结-跳过数", got == skip,
                "跳过=%s（小结行=%r）" % (got, line), "跳过=%d" % skip)
    if mod is not None:
        got = counts.get("mod")
        rec.add(p + "/小结-模块数", got == mod,
                "模块=%s（小结行=%r）" % (got, line), "模块=%d" % mod)


# ---- 样例 A–F ＋ CLI 各选项（区分度） ----------------------------------------
def case_empty(script, work_root, rec):
    """示例 A：空项目 ⇒ 只生成骨架（5 文件 ＋ 空模块目录），索引区写占位说明。"""
    p = "A"
    root = prep_project(work_root, "case-A-empty", {"README.md": "# 空项目\n"})
    proc = run_script(script, [root])
    rec.add(p + "/退出码", proc.returncode == 0, proc.returncode, 0)
    check_files(rec, p, root, SKELETON_FILES)
    check_reports(rec, p, proc.stdout, SKELETON_FILES, ())
    check_modules_dir(rec, p, root, expect=())
    check_heading(rec, p, root, SKELETON_FILES)
    check_placeholder(rec, p, root, SKELETON_FILES)
    check_present_only(rec, p, root, ("docs/design/DESIGN.md",))
    check_summary(rec, p, proc.stdout, gen_min=5, skip=0, mod=0)
    region = index_region(read_text(root / "docs/design/DESIGN.md"))
    rec.add(p + "/索引区是占位说明",
            region is not None and region.strip() != "" and "模块" in region,
            ("索引区=%r" % (region.strip()[:60],)) if region else "索引区=None",
            "非空且提到『模块』")
    inv = sorted(set(MODULE_DOC_REF.findall(region or "")))
    rec.add(p + "/索引区不含任何模块名", not inv, inv, [])


def case_modules(script, work_root, rec):
    """示例 B：有模块 ⇒ 补全模块文档并进索引（pkg.core / pkg.io / pkg.target）。"""
    p = "B"
    modules = ("pkg.core", "pkg.io", "pkg.target")
    root = prep_project(work_root, "case-B-modules", {
        "README.md": "# 模块项目\n",
        "src/pkg/core/impl.py": "# core\n",
        "src/pkg/io/impl.py": "# io\n",
        "src/pkg/target/impl.py": "# target\n",
        "src/pkg/__init__.py": "# package\n",
    })
    proc = run_script(script, [root])
    rec.add(p + "/退出码", proc.returncode == 0, proc.returncode, 0)
    check_files(rec, p, root, SKELETON_FILES)
    check_modules_dir(rec, p, root, expect=modules)
    mod_docs = ["%s/%s.md" % (MODULES_DIR, m) for m in modules]
    check_reports(rec, p, proc.stdout, SKELETON_FILES + tuple(mod_docs), ())
    check_heading(rec, p, root, list(SKELETON_FILES) + mod_docs)
    check_placeholder(rec, p, root, list(SKELETON_FILES) + mod_docs)
    check_present_only(rec, p, root, tuple(mod_docs) + ("docs/design/DESIGN.md",))
    region = index_region(read_text(root / "docs/design/DESIGN.md"))
    for m in modules:
        rec.add(p + "/索引区列出模块 " + m,
                region is not None and m in region,
                (m in region) if region else False, True)
        doc = read_text(root / (MODULES_DIR + "/" + m + ".md"))
        rec.add(p + "/模块文档含模块名 " + m, m in doc, m in doc, True)
    check_summary(rec, p, proc.stdout, gen_min=8, skip=0, mod=3)


def case_flat(script, work_root, rec):
    """示例 C：扁平布局 ⇒ 模块名 = main（setup.py 不算）。"""
    p = "C"
    root = prep_project(work_root, "case-C-flat", {
        "README.md": "# flat\n",
        "src/main.py": "print(1)\n",
        "src/setup.py": "# setup\n",
    })
    proc = run_script(script, [root])
    rec.add(p + "/退出码", proc.returncode == 0, proc.returncode, 0)
    check_files(rec, p, root, SKELETON_FILES)
    check_modules_dir(rec, p, root, expect=("main",))
    rec.add(p + "/setup.py 不算模块",
            not (root / (MODULES_DIR + "/setup.md")).exists(),
            (root / (MODULES_DIR + "/setup.md")).exists(), False)
    check_reports(rec, p, proc.stdout,
                  SKELETON_FILES + (MODULES_DIR + "/main.md",), ())
    check_summary(rec, p, proc.stdout, gen_min=6, skip=0, mod=1)


def case_no_overwrite(script, work_root, rec):
    """示例 D：预置文件一字不变，报告逐个点名被跳过的文件。"""
    p = "D"
    root = prep_project(work_root, "case-D-sentinel", {
        "README.md": "# sentinel\n",
        "docs/work/WORK.md": "SENTINEL",
    })
    before = read_bytes(root / "docs/work/WORK.md")
    proc = run_script(script, [root])
    after = read_bytes(root / "docs/work/WORK.md")
    rec.add(p + "/已有文件一字不变", before == after, after, before)
    others = tuple(f for f in SKELETON_FILES if f != "docs/work/WORK.md")
    check_files(rec, p, root, others)
    check_reports(rec, p, proc.stdout, others, ("docs/work/WORK.md",))
    check_summary(rec, p, proc.stdout, gen_min=4, skip=1, mod=0)


def case_project_name(script, work_root, rec):
    """示例 E：项目名取自 pyproject.toml，且全文无残留 {{。"""
    p = "E"
    root = prep_project(work_root, "case-E-pyproject", {
        "README.md": "# pyproject\n",
        "pyproject.toml": '[project]\nname = "demo-app"\n',
    })
    proc = run_script(script, [root])
    rec.add(p + "/退出码", proc.returncode == 0, proc.returncode, 0)
    check_files(rec, p, root, SKELETON_FILES)
    design = read_text(root / "docs/design/DESIGN.md")
    rec.add(p + "/项目名注入 DESIGN.md", "demo-app" in design,
            "demo-app" in design, True)
    check_placeholder(rec, p, root, SKELETON_FILES)


def case_name_fallback(script, work_root, rec):
    """示例 F：无 manifest ⇒ 项目名兜底为目录名。"""
    p = "F"
    dirname = "fallback-named-project"
    root = prep_project(work_root, dirname, {"README.md": "# fallback\n"})
    proc = run_script(script, [root])
    rec.add(p + "/退出码", proc.returncode == 0, proc.returncode, 0)
    check_files(rec, p, root, SKELETON_FILES)
    design = read_text(root / "docs/design/DESIGN.md")
    rec.add(p + "/项目名兜底为目录名", dirname in design, dirname in design, True)
    check_placeholder(rec, p, root, SKELETON_FILES)


def case_generic_names(script, work_root, rec):
    """示例外的通用性：换一套项目名/模块名/排除项，结果必须跟着变。"""
    p = "G"
    root = prep_project(work_root, "case-G-generic", {
        "README.md": "# generic\n",
        "pyproject.toml": '[project]\nname = "zeta-core-9"\n',
        "src/alpha/beta/x.py": "# beta\n",
        "src/gamma/g.py": "# gamma\n",
        "src/pkg/tests/hidden.py": "# 排除：tests\n",
        "src/tools/tool.py": "# 排除：源码根层的 tools\n",
    })
    proc = run_script(script, [root])
    rec.add(p + "/退出码", proc.returncode == 0, proc.returncode, 0)
    check_modules_dir(rec, p, root, expect=("alpha.beta", "gamma"))
    design = read_text(root / "docs/design/DESIGN.md")
    rec.add(p + "/项目名注入", "zeta-core-9" in design,
            "zeta-core-9" in design, True)
    blob = "\n".join(read_text(x) for x in sorted(root.rglob("*.md")))
    rec.add(p + "/未硬编码示例里的名字",
            ("pkg.core" not in blob) and ("demo-app" not in blob),
            "命中 pkg.core/demo-app" if ("pkg.core" in blob or "demo-app" in blob) else "没命中",
            "没命中")


def case_dry_run(script, work_root, rec):
    """--dry-run：只预告，不写任何文件。"""
    p = "H"
    root = prep_project(work_root, "case-H-dryrun", {"README.md": "# dry\n"})
    proc = run_script(script, [root, "--dry-run"])
    rec.add(p + "/退出码", proc.returncode == 0, proc.returncode, 0)
    rec.add(p + "/未写任何文件", not (root / "docs").exists(),
            (root / "docs").exists(), False)
    for rel in SKELETON_FILES:
        rec.add(p + "/预告将生成 " + rel,
                has_report_line(proc.stdout, DRY_PREFIX, rel),
                has_report_line(proc.stdout, DRY_PREFIX, rel), True)
    lied = report_lines(proc.stdout, GEN_PREFIX)
    rec.add(p + "/未谎报已生成", not lied, lied, [])


def case_name_option(script, work_root, rec):
    """--name：显式指定优先于 manifest 探测。"""
    p = "I"
    root = prep_project(work_root, "case-I-name-option", {
        "README.md": "# n\n",
        "pyproject.toml": '[project]\nname = "manifest-name"\n',
    })
    proc = run_script(script, [root, "--name", "explicit-name"])
    rec.add(p + "/退出码", proc.returncode == 0, proc.returncode, 0)
    check_files(rec, p, root, SKELETON_FILES)
    design = read_text(root / "docs/design/DESIGN.md")
    rec.add(p + "/--name 生效", "explicit-name" in design,
            "explicit-name" in design, True)
    rec.add(p + "/--name 覆盖 manifest 探测", "manifest-name" not in design,
            "manifest-name" in design, False)
    check_placeholder(rec, p, root, SKELETON_FILES)


def case_modules_option(script, work_root, rec):
    """--modules：给了就不做自动探测。"""
    p = "J"
    root = prep_project(work_root, "case-J-modules-option", {
        "README.md": "# m\n",
        "src/pkg/core/impl.py": "# core\n",
    })
    proc = run_script(script, [root, "--modules", "alpha,beta.gamma"])
    rec.add(p + "/退出码", proc.returncode == 0, proc.returncode, 0)
    check_modules_dir(rec, p, root, expect=("alpha", "beta.gamma"))
    rec.add(p + "/不给自动探测的结果",
            not (root / (MODULES_DIR + "/pkg.core.md")).exists(),
            (root / (MODULES_DIR + "/pkg.core.md")).exists(), False)
    region = index_region(read_text(root / "docs/design/DESIGN.md"))
    for m in ("alpha", "beta.gamma"):
        rec.add(p + "/索引区列出 " + m,
                region is not None and m in region,
                (m in region) if region else False, True)


def case_output_passes_discipline(script, work_root, rec):
    """**交叉校验**：init_docs.py 造出来的项目，必须能过本仓库的文档纪律检查器。

    这是"两件东西自己一致"的检查：造文档的脚本 与 检查文档的规则，
    各自单测都过，但合起来可能互相打脸——实测踩过：
    N1 规则要求工作文档的「本轮小结」写满，而模板给的是空骨架
    ⇒ init_docs 造出来的项目**一出生就违规**。这条交叉校验当场抓住。
    """
    p = "X"
    root = prep_project(work_root, "case-X-discipline", {"README.md": "# x\n"})
    proc = run_script(script, [root])
    rec.add(p + "/退出码", proc.returncode == 0, proc.returncode, 0)
    spec = importlib.util.spec_from_file_location("cd_x", HERE / "check_docs.py")
    cd = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cd)
    errs, warns, _ = cd.check(pathlib.Path(root))
    rec.add(p + "/生成的项目过文档纪律检查器", not errs,
            [m for _, m in errs][:4] if errs else "0 错误", "0 错误")


def case_templates_dir(script, work_root, rec):
    """--templates-dir：模板目录可替换，且替换仍生效。"""
    p = "K"
    tpl = pathlib.Path(work_root) / "case-K-templates"
    if tpl.exists():
        shutil.rmtree(str(tpl))
    shutil.copytree(str(TEMPLATES_DIR), str(tpl))
    for rel in ("design/DESIGN.md", "work/WORK.md"):
        f = tpl / rel
        f.write_text(read_text(f) + "\n<!-- CUSTOM-TEMPLATE-MARKER -->\n",
                     encoding="utf-8")
    root = prep_project(work_root, "case-K-project", {"README.md": "# k\n"})
    proc = run_script(script, [root, "--templates-dir", str(tpl)])
    rec.add(p + "/退出码", proc.returncode == 0, proc.returncode, 0)
    check_files(rec, p, root, SKELETON_FILES)
    for rel in ("docs/design/DESIGN.md", "docs/work/WORK.md"):
        text = read_text(root / rel)
        rec.add(p + "/用了自定义模板 " + rel,
                "CUSTOM-TEMPLATE-MARKER" in text,
                "CUSTOM-TEMPLATE-MARKER" in text, True)
    check_placeholder(rec, p, root, SKELETON_FILES)


def case_missing_root(script, work_root, rec):
    """project_root 不存在 ⇒ 退出码 1。"""
    p = "L"
    missing = pathlib.Path(work_root) / "case-L-not-there"
    if missing.exists():
        shutil.rmtree(str(missing))
    proc = run_script(script, [missing])
    rec.add(p + "/不存在的 project_root 退出码 1", proc.returncode == 1,
            proc.returncode, 1)
    rec.add(p + "/未凭空创建目录", not missing.exists(), missing.exists(), False)


def case_empty_root(script, work_root, rec):
    """空 project_root ⇒ 退出码 1，且**不许往当前目录写骨架**（Path("")＝当前目录，误伤）。"""
    p = "P"
    sandbox = pathlib.Path(work_root) / "case-P-empty-root"
    if sandbox.exists():
        shutil.rmtree(str(sandbox))
    sandbox.mkdir(parents=True)
    # 把 cwd 设成沙箱：若实现把空路径当成当前目录，就会往这里写
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    proc = subprocess.run(
        [sys.executable, str(script), ""],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=env, timeout=180, cwd=str(sandbox))
    rec.add(p + "/空 project_root 退出码 1", proc.returncode == 1,
            proc.returncode, 1)
    wrote = [x.name for x in sandbox.iterdir()] if sandbox.is_dir() else []
    rec.add(p + "/空路径没有往当前目录写任何东西", not wrote, wrote, [])


def case_leak_probe(script, work_root, rec):
    """定向探针：只验"索引区不许泄漏模块名"这一条（给敏感度段用）。

    它跑**空项目**场景（模块数应为 0 ⇒ 索引区只能是占位说明），
    只挑与"索引区含模块名"有关的失败项，避免被报告行之类的其他失败项淹没。
    """
    p = "LEAK"
    root = prep_project(work_root, "case-LEAK-empty", {"README.md": "# 空\n"})
    proc = run_script(script, [root])
    region = index_region(read_text(root / "docs/design/DESIGN.md"))
    inv = sorted(set(MODULE_DOC_REF.findall(region or "")))
    rec.add(p + "/索引区不含任何模块名", not inv, inv, [])


def case_missing_templates(script, work_root, rec):
    """模板缺失 ⇒ 退出码 1。"""
    p = "M"
    empty = pathlib.Path(work_root) / "case-M-empty-templates"
    if empty.exists():
        shutil.rmtree(str(empty))
    empty.mkdir(parents=True)
    root = prep_project(work_root, "case-M-project", {"README.md": "# m\n"})
    proc = run_script(script, [root, "--templates-dir", str(empty)])
    rec.add(p + "/模板缺失退出码 1", proc.returncode == 1, proc.returncode, 1)


def case_bad_args(script, work_root, rec):
    """参数非法 ⇒ 退出码 1。"""
    p = "N"
    proc = run_script(script, [])
    rec.add(p + "/缺参数退出码 1", proc.returncode == 1, proc.returncode, 1)
    proc2 = run_script(script, [work_root, "--no-such-flag"])
    rec.add(p + "/非法选项退出码 1", proc2.returncode == 1, proc2.returncode, 1)


def case_no_overwrite_module_doc(script, work_root, rec):
    """已存在的模块文档同样不许覆盖。"""
    p = "O"
    root = prep_project(work_root, "case-O-module-sentinel", {
        "README.md": "# o\n",
        "src/pkg/core/impl.py": "# core\n",
        "docs/design/modules/pkg.core.md": "SENTINEL-MOD",
    })
    before = read_bytes(root / (MODULES_DIR + "/pkg.core.md"))
    proc = run_script(script, [root])
    after = read_bytes(root / (MODULES_DIR + "/pkg.core.md"))
    rec.add(p + "/已有模块文档一字不变", before == after, after, before)
    rec.add(p + "/报告点名被跳过的模块文档",
            has_report_line(proc.stdout, SKIP_PREFIX, MODULES_DIR + "/pkg.core.md"),
            has_report_line(proc.stdout, SKIP_PREFIX, MODULES_DIR + "/pkg.core.md"),
            True)
    check_modules_dir(rec, p, root, expect=("pkg.core",))


CASES = (
    case_empty,
    case_modules,
    case_flat,
    case_no_overwrite,
    case_project_name,
    case_name_fallback,
    case_generic_names,
    case_dry_run,
    case_name_option,
    case_modules_option,
    case_templates_dir,
    case_output_passes_discipline,
    case_missing_root,
    case_empty_root,
    case_missing_templates,
    case_bad_args,
    case_no_overwrite_module_doc,
)


# ---- 独立评估函数（敏感度与区分度共用同一套） --------------------------------
def evaluate_detailed(script_path, work_root):
    rec = Recorder()
    script_path = pathlib.Path(script_path)
    if not script_path.is_file():
        rec.add("被测对象存在", False, "不存在：%s" % script_path, "存在")
        return rec.items
    rec.add("被测对象存在", True, "存在：%s" % script_path, "存在")
    for case in CASES:
        try:
            case(script_path, work_root, rec)
        except Exception as exc:      # noqa: BLE001 —— 不吞异常：转成一条判红并带原因
            rec.add("用例 %s 执行异常" % case.__name__, False,
                    "%s: %s" % (type(exc).__name__, exc), "用例正常执行完毕")
    return rec.items


def evaluate(script_path, work_root):
    """独立评估函数：返回失败项列表；空列表＝通过。"""
    rec = Recorder()
    for name, ok, actual, expected in evaluate_detailed(script_path, work_root):
        rec.add(name, ok, actual, expected)
    return rec.failures()


# ---- 覆盖保护（第②段专测） --------------------------------------------------
def overwrite_protection(script_path, work_root):
    rec = Recorder()
    p = "覆盖保护"
    root = prep_project(work_root, "section2-overwrite", {
        "README.md": "# s2\n",
        "docs/work/WORK.md": "SENTINEL-WORK",
        "docs/design/DESIGN.md": "SENTINEL-DESIGN",
        "src/pkg/core/impl.py": "# core\n",
        "docs/design/modules/pkg.core.md": "SENTINEL-MOD",
    })
    targets = ("docs/work/WORK.md", "docs/design/DESIGN.md",
               MODULES_DIR + "/pkg.core.md")
    before = dict((rel, read_bytes(root / rel)) for rel in targets)
    proc = run_script(script_path, [root])
    for rel in targets:
        after = read_bytes(root / rel)
        rec.add(p + "/" + rel + " 一字不变", after == before[rel],
                after, before[rel])
        rec.add(p + "/报告点名 " + rel,
                has_report_line(proc.stdout, SKIP_PREFIX, rel),
                has_report_line(proc.stdout, SKIP_PREFIX, rel), True)
    return rec.items


# ---- 内嵌坏实现（第③段：判据自证不许恒真） ----------------------------------
BAD_DIRS_ONLY = '''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""坏实现①：只建目录不写文件（还在 stdout 里谎报已生成）。"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
for rel in ("docs/work", "docs/decisions", "docs/design/modules"):
    (root / rel).mkdir(parents=True, exist_ok=True)
for rel in ("docs/work/WORK.md",
            "docs/decisions/USER-DECISIONS-PENDING.md",
            "docs/decisions/AGENT-DECISIONS.md",
            "docs/decisions/USER-DECISIONS-DECIDED.md",
            "docs/design/DESIGN.md"):
    print("已生成：" + rel)
print("小结：生成 5 个／跳过 0 个／模块 0 个")
sys.exit(0)
'''

BAD_OVERWRITE = '''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""坏实现②：内容合规、报告也对，但会把已有文件覆盖掉。

这是"报告说跳过、实际覆盖"的典型坏实现：只有"一字不变"那条判据能抓住它。
"""
import pathlib
import sys

HEAD = ("> **目的**：记录这个系统**现在**是什么样。"
        " ｜ **书写者**：主代理 ｜ **消费者**：用户 ＋ 主代理"
        " ｜ **更新时机**：**设计一变立即改**\\n")
TARGETS = ("docs/work/WORK.md",
           "docs/decisions/USER-DECISIONS-PENDING.md",
           "docs/decisions/AGENT-DECISIONS.md",
           "docs/decisions/USER-DECISIONS-DECIDED.md",
           "docs/design/DESIGN.md")

root = pathlib.Path(sys.argv[1])
for rel in ("docs/work", "docs/decisions", "docs/design/modules"):
    (root / rel).mkdir(parents=True, exist_ok=True)
made = 0
skipped = 0
for rel in TARGETS:
    body = "# 标题\\n\\n" + HEAD
    if rel == "docs/design/DESIGN.md":
        body += "\\n## 3. 模块索引\\n\\n（暂无模块）\\n\\n**禁止**：把变更过程写进来\\n"
    path = root / rel
    if path.exists():
        print("跳过（已存在）：" + rel)
        skipped += 1
    else:
        print("已生成：" + rel)
        made += 1
    path.write_text(body, encoding="utf-8")   # ← 这里就是覆盖：跳过了却照样写
print("小结：生成 %d 个／跳过 %d 个／模块 0 个" % (made, skipped))
sys.exit(0)
'''

BAD_PLACEHOLDER = '''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""坏实现③：占位符没替换干净（项目名注入了，但残留 {{PROJECT_NAME}}）。

这是"看起来对了、其实有残留"的典型坏实现：只有"无残留占位符"能抓住它。
"""
import pathlib
import sys

HEAD = ("> **目的**：记录这个系统**现在**是什么样。"
        " ｜ **书写者**：主代理 ｜ **消费者**：用户 ＋ 主代理"
        " ｜ **更新时机**：**设计一变立即改**\\n")
TARGETS = ("docs/work/WORK.md",
           "docs/decisions/USER-DECISIONS-PENDING.md",
           "docs/decisions/AGENT-DECISIONS.md",
           "docs/decisions/USER-DECISIONS-DECIDED.md",
           "docs/design/DESIGN.md")

root = pathlib.Path(sys.argv[1])
name = ""
pyproject = root / "pyproject.toml"
if pyproject.exists():
    for line in pyproject.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("name") and "=" in line:
            name = line.split("=", 1)[1].strip().strip('"')

for rel in ("docs/work", "docs/decisions", "docs/design/modules"):
    (root / rel).mkdir(parents=True, exist_ok=True)
for rel in TARGETS:
    body = "# 标题\\n\\n" + HEAD
    if rel == "docs/design/DESIGN.md":
        body += ("\\n> **项目**：" + name + " {{PROJECT_NAME}}\\n"
                 "\\n## 3. 模块索引\\n\\n（暂无模块）\\n")
    path = root / rel
    if path.exists():
        print("跳过（已存在）：" + rel)
    else:
        print("已生成：" + rel)
    path.write_text(body, encoding="utf-8")
print("小结：生成 5 个／跳过 0 个／模块 0 个")
sys.exit(0)
'''

BAD_NO_MODULES = '''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""坏实现④：只铺骨架，既不探测模块也不建模块目录。"""
import pathlib
import sys

HEAD = ("> **目的**：记录这个系统**现在**是什么样。"
        " ｜ **书写者**：主代理 ｜ **消费者**：用户 ＋ 主代理"
        " ｜ **更新时机**：**设计一变立即改**\\n")
TARGETS = ("docs/work/WORK.md",
           "docs/decisions/USER-DECISIONS-PENDING.md",
           "docs/decisions/AGENT-DECISIONS.md",
           "docs/decisions/USER-DECISIONS-DECIDED.md",
           "docs/design/DESIGN.md")

root = pathlib.Path(sys.argv[1])
for rel in ("docs/work", "docs/decisions", "docs/design"):
    (root / rel).mkdir(parents=True, exist_ok=True)
for rel in TARGETS:
    body = "# 标题\\n\\n" + HEAD
    if rel == "docs/design/DESIGN.md":
        body += "\\n## 3. 模块索引\\n\\n（暂无模块）\\n"
    path = root / rel
    if path.exists():
        print("跳过（已存在）：" + rel)
    else:
        print("已生成：" + rel)
    path.write_text(body, encoding="utf-8")
print("小结：生成 5 个／跳过 0 个／模块 0 个")
sys.exit(0)
'''

BAD_EMPTY_ROOT = '''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""坏实现⑥：空 project_root 不报错（Path("") 当当前目录）⇒ 往用户当前目录写骨架。

这是"参数没校验就动手"的典型坏实现：只有"空路径退出码 1"与
"空路径没往当前目录写东西"两条判据能抓住它。
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])          # 空串 ⇒ 当前目录
for rel in ("docs/work", "docs/decisions", "docs/design/modules"):
    (root / rel).mkdir(parents=True, exist_ok=True)
for rel in ("docs/work/WORK.md",
            "docs/decisions/USER-DECISIONS-PENDING.md",
            "docs/decisions/AGENT-DECISIONS.md",
            "docs/decisions/USER-DECISIONS-DECIDED.md",
            "docs/design/DESIGN.md"):
    (root / rel).parent.mkdir(parents=True, exist_ok=True)
    (root / rel).write_text("# 骨架\\n", encoding="utf-8")
    print("已生成：" + rel)
print("生成 5 个／跳过 0 个／模块 0 个")
sys.exit(0)
'''
BAD_LEAK_NONASCII = '''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""坏实现⑦：把**非 ASCII 的模块名**泄漏进设计文档的模块索引区。

空项目本该写占位说明，它却偷偷塞了一个中文模块名。
模块名可以来自源目录名（中文/带空格都合法），所以判据必须能发现这种泄漏——
只认 ASCII 的正则会漏掉它。
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
for rel in ("docs/work", "docs/decisions", "docs/design/modules"):
    (root / rel).mkdir(parents=True, exist_ok=True)
DESIGN = """# 设计文档（DESIGN）

> **目的**：记录这个系统**现在**是什么样。

## 3. 模块索引

（当前还没有模块：探测到源码模块后，此处列出模块名与对应文档链接。）
- [中文模块](modules/中文模块.md)
"""
(root / "docs/design/DESIGN.md").write_text(DESIGN, encoding="utf-8")
for rel in ("docs/work/WORK.md",
            "docs/decisions/USER-DECISIONS-PENDING.md",
            "docs/decisions/AGENT-DECISIONS.md",
            "docs/decisions/USER-DECISIONS-DECIDED.md"):
    (root / rel).write_text("# 骨架\\n", encoding="utf-8")
    print("已生成：" + rel)
print("已生成：docs/design/DESIGN.md")
print("生成 5 个／跳过 0 个／模块 0 个")
sys.exit(0)
'''
BAD_EXIT_CODE = '''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""坏实现⑤：出错时退出码给 2（契约要求 1）。"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
if not root.is_dir():
    sys.stderr.write("project_root 不存在\\n")
    sys.exit(2)
for rel in ("docs/work", "docs/decisions", "docs/design"):
    (root / rel).mkdir(parents=True, exist_ok=True)
for rel in ("docs/work/WORK.md",
            "docs/decisions/USER-DECISIONS-PENDING.md",
            "docs/decisions/AGENT-DECISIONS.md",
            "docs/decisions/USER-DECISIONS-DECIDED.md",
            "docs/design/DESIGN.md"):
    path = root / rel
    if path.exists():
        print("跳过（已存在）：" + rel)
    else:
        print("已生成：" + rel)
        path.write_text("# 标题\\n", encoding="utf-8")
print("小结：生成 5 个／跳过 0 个／模块 0 个")
sys.exit(0)
'''

PROBES = (
    ("坏实现①只建目录不写文件", "bad1_dirs_only.py", BAD_DIRS_ONLY,
     case_empty, None),
    ("坏实现②会覆盖已有文件", "bad2_overwrite.py", BAD_OVERWRITE,
     case_no_overwrite, "一字不变"),
    ("坏实现③残留占位符", "bad3_placeholder.py", BAD_PLACEHOLDER,
     case_project_name, "占位符"),
    ("坏实现④不做模块探测", "bad4_no_modules.py", BAD_NO_MODULES,
     case_modules, "模块"),
    ("坏实现⑤出错退出码给 2", "bad5_exit_code.py", BAD_EXIT_CODE,
     case_missing_root, "退出码"),
    ("坏实现⑥空路径不报错就往当前目录写", "bad6_empty_root.py", BAD_EMPTY_ROOT,
     case_empty_root, "空 project_root"),
    ("坏实现⑦非 ASCII 模块名泄漏进索引区", "bad7_leak_non_ascii.py",
     BAD_LEAK_NONASCII, case_leak_probe, "索引区不含任何模块名"),
)


def sensitivity(work_root):
    """内嵌坏实现必须被同一套评估函数抓住，否则判据恒真。"""
    rec = Recorder()
    for label, fname, src, probe_case, keyword in PROBES:
        path = pathlib.Path(work_root) / fname
        path.write_text(src, encoding="utf-8")
        # **坏实现自己必须能跑**：写坏实现的脚本若自身有语法错，它会"什么都不做就退出"，
        # 于是评估函数对它 0 失败 —— 看起来像"判据恒真"，实际是探针自己坏了。
        # （实测踩过：内嵌脚本里的 \n 转义没双写，SyntaxError ⇒ 假通过。）
        try:
            compile(src, fname, "exec")
        except SyntaxError as exc:
            rec.add("敏感度/" + label + " 坏实现自身可编译", False,
                    "%s: %s" % (type(exc).__name__, exc), "能编译")
            continue
        fails = evaluate(path, pathlib.Path(work_root) / ("work-" + fname))
        rec.add("敏感度/" + label + " 被评估函数抓住", len(fails) > 0,
                "失败项 %d 条" % len(fails), "≥1 条")
        if not fails:
            rec.add("敏感度/" + label + " 判据恒真", False,
                    "评估函数对它 0 失败（判据恒真）", "评估函数必须报错")
            continue
        rec2 = Recorder()
        try:
            probe_case(path, pathlib.Path(work_root) / ("probe-" + fname), rec2)
        except Exception as exc:      # noqa: BLE001 —— 不吞异常：转成一条判红并带原因
            rec2.add("定向用例 %s 执行异常" % probe_case.__name__, False,
                     "%s: %s" % (type(exc).__name__, exc), "用例正常执行完毕")
        broken = [n for (n, ok, a, e) in rec2.items if not ok]
        if keyword:
            rec.add("敏感度/" + label + " 命中被破坏的那条规则",
                    any(keyword in n for n in broken), broken,
                    "含『%s』的失败项" % keyword)
        else:
            rec.add("敏感度/" + label + " 定向用例也红", bool(broken),
                    broken, "非空")
    return rec.items


# ---- 主流程 ------------------------------------------------------------------
def print_line(name, good, actual, expected):
    if good:
        print("PASS " + name)
    else:
        print("FAIL " + name + "：%s ≠ %s" % (actual, expected))


def main(argv):
    target = pathlib.Path(argv[1]).resolve() if len(argv) > 1 else DEFAULT_TARGET
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="validate-init-docs-"))
    ok = True
    try:
        print("== 1. 区分度（契约里的合法样例必须全过）==")
        rec = Recorder()
        if target.is_file():
            for name, good, actual, expected in evaluate_detailed(target, tmp):
                rec.add(name, good, actual, expected)
                print_line(name, good, actual, expected)
        else:
            rec.add("被测对象存在", False, "不存在：%s" % target, "存在")
            print_line("被测对象存在", False, "不存在：%s" % target, "存在")
        if rec.failures():
            ok = False

        print("== 2. 覆盖保护（已有文件必须一字不变）==")
        if target.is_file():
            for name, good, actual, expected in overwrite_protection(target, tmp):
                print_line(name, good, actual, expected)
                if not good:
                    ok = False
        else:
            print_line("覆盖保护/可执行", False,
                       "被测对象缺失：%s" % target, "被测对象存在")
            ok = False

        print("== 3. 敏感度（坏实现必须被抓出，否则判据恒真）==")
        for name, good, actual, expected in sensitivity(tmp):
            print_line(name, good, actual, expected)
            if not good:
                ok = False
    finally:
        shutil.rmtree(str(tmp), ignore_errors=True)

    print("结果：%s" % ("通过" if ok else "不通过"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
