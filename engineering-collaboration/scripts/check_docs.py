#!/usr/bin/env python3
"""文档工作纪律检查器：查三类文档的更新时机有没有被漏掉。

规则表在文件末尾的 RULES 里（每条一个函数），便于做敏感度自检
（去掉一条规则 ⇒ 对应错误必须消失）。

  W1 工作条目必须引用已决策条目 D-xx，且 D-xx 真实存在（悬空引用 = 错误）
  W2 工作文档里不许留着"已完成"的条目（完成即删）
  W3 已决策条目若没被任何工作引用、也没有保留理由 ⇒ 垃圾条目
  P1 等待决策的卡必须齐：问题/背景/选项/推荐/默认/怎么回复；一轮 ≤5 张
  P2 决策被"复制"而不是"移动"（已决策引用了仍在等待的 Q；或同 ID 出现在两份）
  D1 已决策条目必须带 决定/依据/时间
  S1 设计文档不许含历史痕迹（已被取代/旧版/历史版本/以前是…）
  S2 三类文档的抬头必须写明 目的/消费者/更新时机（警告级）
  S3 模块级设计文档（docs/design/modules/*.md）不许有历史痕迹、抬头要齐
  T1 五份文档不许残留模板占位符 {{...}}（手抄模板忘了替换）
  N1 §3.3 九项里落在工作文档的那几项（本轮小结／skill 留痕／下一步）必须真在

用法：python3 check_docs.py [项目根] [--strict]
退出码：0 通过；1 有错误（或 --strict 且有警告）
"""
import argparse
import pathlib
import re
import sys

PATHS = {
    "work": "docs/work/WORK.md",
    "pending": "docs/decisions/USER-DECISIONS-PENDING.md",
    "agent": "docs/decisions/AGENT-DECISIONS.md",
    "decided": "docs/decisions/USER-DECISIONS-DECIDED.md",
    "design": "docs/design/DESIGN.md",
}
MODULES_DIR = "docs/design/modules"

RE_W = re.compile(r"^###\s+(W-\d+)\s*(.*)$", re.M)
RE_Q = re.compile(r"^##\s+(Q-\d+)\s*(.*)$", re.M)
RE_D = re.compile(r"^###\s+((?:D|Q)-\d+)\s*(.*)$", re.M)
RE_A = re.compile(r"^###\s+(A-\d+)\s*(.*)$", re.M)
RE_HISTORY = re.compile(r"(已被取代|取代了谁|历史版本|旧版|迭代记录|以前是|曾经用|版本历史)")
RE_DONE = re.compile(r"(已完成|已完结|✅|\bdone\b)", re.I)


def sections(text, rx):
    out = []
    for m in rx.finditer(text):
        start = m.end()
        nxt = rx.search(text, start)
        end = nxt.start() if nxt else len(text)
        out.append((m.group(1), m.group(2), text[start:end]))
    return out


def has(body, *keys):
    return any(k in body for k in keys)


def read_doc(path):
    """读文档；**非 UTF-8 不许炸**——返回 (文本, 错误说明)。

    检查器崩在一个二进制/乱码文件上，用户看到的是 traceback 而不是问题本身，
    ⇒ 崩了比报错更没用。这里把"读不了"变成一条可读的检查结果。
    """
    try:
        return path.read_text(encoding="utf-8"), None
    except UnicodeDecodeError:
        return None, "不是 UTF-8 文本（可能是二进制或编码不对）"
    except OSError as exc:
        return None, "读不了：%s" % exc


class Ctx(dict):
    pass


def r_w1(c):
    errs = []
    for wid, title, body in c["work_s"]:
        m = re.search(r"依据决策[:：]\s*(D-\d+)", body)
        if not m:
            errs.append("%s 缺「依据决策: D-xx」（方向没确认就不该派活）" % wid)
        elif m.group(1) not in c["decided_ids"]:
            errs.append("%s 引用的 %s 在已决策文档里不存在（悬空引用）" % (wid, m.group(1)))
    ids = [i for i, _, _ in c["work_s"]]
    for i in set(ids):
        if ids.count(i) > 1:
            errs.append("工作条目编号 %s 重复" % i)
    return errs


def r_w2(c):
    errs, warns = [], []
    for wid, title, body in c["work_s"]:
        st = re.search(r"状态[:：]\s*(.+)", body)
        if not st:
            errs.append("%s 缺「状态」行" % wid)
        elif RE_DONE.search(st.group(1)):
            errs.append("%s 状态是「%s」——完成的条目要删，别留历史" % (wid, st.group(1).strip()))
        if RE_DONE.search(title):
            errs.append("%s 标题像已完成条目——完成的要删" % wid)
        if not has(body, "判据", "交付物"):
            warns.append("%s 建议补「判据」「交付物」" % wid)
    return errs, warns


def r_w3(c):
    errs = []
    for did, title, body in c["dec_s"]:
        if did not in c["referenced"] and not has(body, "保留理由"):
            errs.append("%s 没有工作引用它、也没有「保留理由」——落地了就该删" % did)
    return errs


def r_p1(c):
    errs = []
    if len(c["pend_s"]) > 5:
        errs.append("等待决策有 %d 张卡，超过 5 张（用户会放弃逐条读）" % len(c["pend_s"]))
    need = {
        "问题": ("一句话", "问题"),
        "背景": ("背景",),
        "选项": ("选项",),
        "推荐": ("推荐",),
        "默认": ("默认", "若你不选", "否则", "不选就"),
        "怎么回复": ("怎么回复", "回复方式", "回复模板", "回 `Q"),
    }
    for qid, title, body in c["pend_s"]:
        for label, keys in need.items():
            if not has(body, *keys):
                errs.append("%s 卡片缺「%s」" % (qid, label))
    return errs


def r_p2(c):
    errs = []
    pend_ids = {q for q, _, _ in c["pend_s"]}
    for did, title, body in c["dec_s"]:
        if did in pend_ids:
            errs.append("%s 同时出现在等待决策与已经决策——要「移动」，不是「复制」" % did)
        for q in re.findall(r"Q-\d+", body):
            if q in pend_ids:
                errs.append("%s 引用了仍在等待决策里的 %s——决策落地了要从等待决策里移走" % (did, q))
    return errs


def r_d1(c):
    errs = []
    for did, title, body in c["dec_s"]:
        for label, keys in {"决定": ("决定",), "依据": ("依据",), "时间": ("时间",)}.items():
            if not has(body, *keys):
                errs.append("%s 缺「%s」" % (did, label))
    return errs


def r_a1(c):
    errs = []
    for aid, title, body in c["agent_s"]:
        for label, keys in {"决定": ("决定",), "来龙去脉": ("来龙去脉", "背景"),
                            "理由": ("理由",), "时间": ("时间",)}.items():
            if not has(body, *keys):
                errs.append("%s 缺「%s」——代理自己做的决策必须写清来龙去脉与理由" % (aid, label))
    return errs


def r_a2(c):
    errs = []
    agent_ids = {a for a, _, _ in c["agent_s"]}
    for did, title, body in c["dec_s"]:
        for a in re.findall(r"A-\d+", body):
            if a in agent_ids:
                errs.append("%s 引用了 %s，而它还在「智能体决策」里——用户已看过就该移走" % (did, a))
    return errs


def r_a3(c):
    errs = []
    for did, title, body in c["dec_s"]:
        if not has(body, "用户同意", "用户回复", "用户改为", "用户拍板", "用户确认"):
            errs.append("%s 没记用户的参与（同意／改为／回复）——已决策文档要能看出是谁定的" % did)
    return errs


def r_s1(c):
    errs = []
    design = c["docs"].get("design")
    if design:
        for m in RE_HISTORY.finditer(design):
            line = design[:m.start()].count("\n") + 1
            errs.append("设计文档第 %d 行含历史痕迹「%s」——只写现状，历史在 git" % (line, m.group(0)))
    return errs


def r_s3(c):
    """模块级设计文档（docs/design/modules/*.md）同样受设计文档纪律约束。"""
    errs, warns = [], []
    root = c.get("root")
    if not root:
        return [], []
    mdir = root / MODULES_DIR
    if not mdir.is_dir():
        return [], []
    for f in sorted(mdir.glob("*.md")):
        text, err = read_doc(f)
        if err:
            c["unreadable"].append("%s/%s：%s" % (MODULES_DIR, f.name, err))
            continue
        for m in RE_HISTORY.finditer(text):
            line = text[:m.start()].count("\n") + 1
            errs.append("模块文档 %s 第 %d 行含历史痕迹「%s」——只写现状，历史在 git"
                        % (f.name, line, m.group(0)))
        head = text[:1200]
        for need in ("目的", "消费者", "更新时机"):
            if need not in head:
                warns.append("模块文档 %s 抬头缺「%s」" % (f.name, need))
    return errs, warns


# 约定：**裸写的** {{...}} 是没替换的占位符；**反引号包着的** `{{...}}` 是在引用占位符的名字（合法）。
RE_PLACEHOLDER = re.compile(r"\{\{[^\n]{0,40}\}\}")
RE_CODE_SPAN = re.compile(r"`[^`\n]*`")


def r_t1(c):
    """手抄模板忘了替换占位符 ⇒ 文档里留下裸 {{...}}（D-05 承诺的提醒，这里做成可查的）。

    只查"该填的文档"：工作、等待决策、设计 ＋ 模块文档；
    已经决策／智能体决策允许**引用**占位符的名字（如记录替换口径），故不查。
    """
    errs = []
    targets = [(k, PATHS[k]) for k in ("work", "pending", "design")]
    root = c.get("root")
    if root:
        mdir = root / MODULES_DIR
        if mdir.is_dir():
            targets += [(None, "%s/%s" % (MODULES_DIR, f.name))
                        for f in sorted(mdir.glob("*.md"))]
    for key, rel in targets:
        text = c["docs"].get(key) if key else None
        if text is None and root:
            fp = root / rel
            if fp.is_file():
                text, err = read_doc(fp)
                if err:
                    c["unreadable"].append("%s：%s" % (rel, err))
                    continue
            else:
                text = None
        if not text:
            continue
        # 去掉反引号包裹的片段后再找裸占位符
        stripped = RE_CODE_SPAN.sub(lambda m: " " * len(m.group(0)), text)
        for m in RE_PLACEHOLDER.finditer(stripped):
            line = stripped[:m.start()].count("\n") + 1
            errs.append("%s 第 %d 行残留模板占位符「%s」——手抄模板后要自己替换"
                        % (rel, line, m.group(0)))
    return errs


def r_n1(c):
    """§3.3 九项里**落在工作文档里**的那几项：必须真的在（形态条款要可机械检查）。

    查四项：①「本轮小结」段（含 结论／依据／下一步）② skill 留痕表（三列表头）
    ③「没用上的 skill 与原因」不许省 ④「下一步」接手指引。
    （第 8 项「证据」在提交说明里、不在工作文档 ⇒ 这里查不了。）
    """
    errs = []
    work = c["docs"].get("work")
    if not work:
        return errs
    # ── 第 1 项：本轮小结三句话 ──
    if "本轮小结" not in work:
        errs.append("工作文档缺「本轮小结」段——§3.3 第 1 项（结论／依据／下一步）没落地")
    else:
        seg = work[work.index("本轮小结"):][:400]
        for need in ("结论", "依据", "下一步"):
            if need not in seg:
                errs.append("「本轮小结」缺「%s」" % need)
        # 区分两种空：**整体没写**（新项目的模板骨架 ⇒ 正常）与**写了但某项空**（漏写）。
        # 只看**同一行**：\s 会吃掉换行、串到下一项去（实测踩过）。
        vals = {}
        for need in ("结论", "依据", "下一步"):
            m = re.search(r"^[^\n]*" + need + r"[：:][ \t]*(.*)$", seg, re.M)
            vals[need] = m.group(1).strip().lstrip("-*|").strip() if m else ""
        if any(vals.values()):
            for need, v in vals.items():
                if not v:
                    errs.append("「本轮小结」的「%s」是空的——三项要么都写，要么都还没写" % need)
    # ── 第 7 项：skill 留痕表 ──
    if "skill" not in work.lower() or "留痕" not in work:
        errs.append("工作文档缺 skill 留痕表——§3.3 第 7 项没落地")
    else:
        if "没用上的 skill" not in work:
            errs.append("skill 留痕表缺「没用上的 skill 与原因」——空着也要写（它是'有没有漏用'的唯一证据位）")
        else:
            m = re.search(r"^[^\n]*没用上的 skill[^\n]*[：:][ \t]*(.*)$", work, re.M)
            unused = m.group(1).strip() if m else ""
            # 表里**填了 skill** ⇒ 这一轮真的用了 skill ⇒ "没用上的"必须交代。
            # 表还整个是空的（新项目）⇒ 还没开始用，不报。
            used = [ln for ln in work.split("\n")
                    if ln.strip().startswith("|") and "---" not in ln
                    and "skill" not in ln.lower()
                    and any(c.strip() for c in ln.strip().strip("|").split("|"))]
            if used and not unused:
                errs.append("「没用上的 skill 与原因」是空的——用了 skill 就必须交代没用的（空着也要写「本轮全部用上了」）")
    # ── 第 9 项：下一步与接手指引 ──
    if "下一步" not in work:
        errs.append("工作文档缺「下一步」——§3.3 第 9 项（接手指引）没落地")
    return errs


def r_s2(c):
    warns = []
    for key, label in (("work", "工作文档"), ("pending", "等待决策"), ("decided", "已经决策"), ("design", "设计文档")):
        if c["docs"].get(key) is None:
            continue
        head = c["docs"][key][:1200]
        for need in ("目的", "消费者", "更新时机"):
            if need not in head:
                warns.append("%s 抬头缺「%s」" % (label, need))
    return [], warns


RULES = {"W1": r_w1, "W2": r_w2, "W3": r_w3, "P1": r_p1, "P2": r_p2,
         "D1": r_d1, "A1": r_a1, "A2": r_a2, "A3": r_a3, "S1": r_s1, "S2": r_s2,
         "S3": r_s3, "T1": r_t1, "N1": r_n1}


def check(root: pathlib.Path):
    docs = {}
    unreadable = []
    for k, rel in PATHS.items():
        p = root / rel
        if p.exists():
            text, err = read_doc(p)
            docs[k] = text
            if err:
                unreadable.append("%s：%s" % (rel, err))
        else:
            docs[k] = None
    work_s = sections(docs["work"] or "", RE_W)
    pend_s = sections(docs["pending"] or "", RE_Q)
    agent_s = sections(docs["agent"] or "", RE_A)
    dec_s = sections(docs["decided"] or "", RE_D)
    referenced = set()
    for _, _, body in work_s:
        referenced.update(re.findall(r"D-\d+", body))
    c = Ctx(docs=docs, work_s=work_s, pend_s=pend_s, agent_s=agent_s, dec_s=dec_s,
             decided_ids={i for i, _, _ in dec_s}, referenced=referenced, root=root,
             unreadable=[])
    c["unreadable"].extend(unreadable)
    errors, warns = [], []
    for rid, fn in RULES.items():
        out = fn(c)
        if isinstance(out, tuple):
            e, w = out
        else:
            e, w = out, []
        errors += [(rid, m) for m in e]
        warns += [(rid, m) for m in w]
    # "读不了"的条目在规则跑**之后**才收齐（有些规则自己会去读模块文档）⇒ 这里最后统一收
    seen_read = set()
    for m in c["unreadable"]:
        if m in seen_read:
            continue
        seen_read.add(m)
        errors.append(("READ", m))
    return errors, warns, {"work_entries": len(work_s), "pending_cards": len(pend_s),
                          "agent_decisions": len(agent_s), "decided_entries": len(dec_s)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args()
    root = pathlib.Path(a.root).resolve()
    errors, warns, stat = check(root)
    print("文档纪律检查：%s" % root)
    print("  工作条目 %d ｜ 等待决策卡 %d ｜ 智能体决策 %d ｜ 已决策条目 %d"
          % (stat["work_entries"], stat["pending_cards"], stat["agent_decisions"],
             stat["decided_entries"]))
    for rid, msg in errors:
        print("  [错误 %s] %s" % (rid, msg))
    for rid, msg in warns:
        print("  [警告 %s] %s" % (rid, msg))
    if not errors and not warns:
        print("  ✔ 全部通过")
    elif not errors:
        print("  ✔ 无错误（%d 条警告）" % len(warns))
    else:
        print("  ✘ %d 个错误、%d 条警告" % (len(errors), len(warns)))
    return 1 if (errors or (warns and a.strict)) else 0


if __name__ == "__main__":
    sys.exit(main())
