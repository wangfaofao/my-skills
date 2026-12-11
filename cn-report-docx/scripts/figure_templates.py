#!/usr/bin/env python3
"""Five reusable matplotlib figure templates for illustrated Chinese reports.

All templates: 11-12 in wide, dpi=200, white background, rounded boxes,
theme colors matching docx_style (navy 1F4E79 / green 2E7D32 / brown 8E5A00 / purple 6A1B9A).

Call `setup_cjk()` first (it extracts the CJK face and registers it).
"""
import os, subprocess, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from matplotlib import font_manager as fm

HERE = os.path.dirname(os.path.abspath(__file__))
_FONT_DIR = os.environ.get("CN_REPORT_FONT_DIR") or os.path.join(os.getcwd(), "fonts")
_FAMILY = None


def setup_cjk(font_dir=None, refresh=False):
    """Extract a CJK .ttf (matplotlib cannot pick the SC face out of a .ttc)."""
    global _FAMILY
    font_dir = font_dir or _FONT_DIR
    os.makedirs(font_dir, exist_ok=True)
    reg = os.path.join(font_dir, "NotoSansSC-Regular.ttf")
    bold = os.path.join(font_dir, "NotoSansSC-Bold.ttf")
    if refresh or not (os.path.exists(reg) and os.path.exists(bold)):
        subprocess.run([sys.executable, os.path.join(HERE, "cjk_font.py"), "--out", font_dir], check=True)
    for f in (reg, bold):
        fm.fontManager.addfont(f)
    names = {x.name for x in fm.fontManager.ttflist}
    _FAMILY = "Noto Sans CJK SC" if "Noto Sans CJK SC" in names else sorted(names)[0]
    plt.rcParams["font.family"] = _FAMILY
    plt.rcParams["axes.unicode_minus"] = False
    return _FAMILY


def _box(ax, x, y, w, h, text, fc, ec, fs=9, tc="white", bold=True, lw=1.6):
    ax.add_patch(FancyBboxPatch((x, y), w, h,
                                boxstyle="round,pad=0.004,rounding_size=0.6",
                                fc=fc, ec=ec, lw=lw, zorder=2))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            color=tc, zorder=3, linespacing=1.5, fontweight="bold" if bold else "normal")


def _arrow(ax, p1, p2, color="#444444", lw=1.8, ms=12):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=ms,
                                 color=color, lw=lw, zorder=1, shrinkA=2, shrinkB=2))


def _c(hexstr):
    """Accept 'RRGGBB' or '#RRGGBB'."""
    return hexstr if hexstr.startswith("#") else "#" + hexstr


def _save(fig, out):
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    fig.savefig(out, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("wrote", out)


# ---------------------------------------------------------------- 1. decision tree
def decision_tree(out, stages, title=None, footer=None, figsize=(12, 7.4)):
    """stages: list of (key, title, subtitle, color, light_color, [items])"""
    fig, ax = plt.subplots(figsize=figsize); ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")
    if title:
        ax.text(50, 96.5, title, ha="center", fontsize=16, fontweight="bold")
    n = len(stages); w = (96 - 2 * (n - 1)) / n
    for i, (key, st, sub, c, lc, items) in enumerate(stages):
        x = 2 + i * (w + 2)
        _box(ax, x, 79, w, 13, f"{key}  {st}\n{sub}", c, c, fs=9.6)
        _arrow(ax, (x + w / 2, 79), (x + w / 2, 74.5), color=c, lw=1.6, ms=11)
        y = 74.5
        for it in items:
            _box(ax, x, y - 6.6, w, 5.8, it, lc, c, fs=8.4, tc="#1a1a1a", bold=False, lw=1.1)
            _arrow(ax, (x + w / 2, y), (x + w / 2, y - 0.7), color=c, lw=1.1, ms=8)
            y -= 7.2
        if i < n - 1:
            _arrow(ax, (x + w + 0.2, 85.5), (x + w + 1.8, 85.5), lw=2.6, ms=17, color="#888888")
    if footer:
        _box(ax, 2, 9, 96, 11, footer, "#F2F2F2", "#8C8C8C", fs=9.6, tc="#222222", bold=False, lw=1.3)
    _save(fig, out)


# ---------------------------------------------------------------- 2. layered bands
def layered_bands(out, title, bands, notes=None, footer=None, figsize=(11.5, 6.0)):
    """bands: list of (name, description, color, light_color) drawn bottom->top (coarse first)."""
    fig, ax = plt.subplots(figsize=figsize); ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")
    ax.text(50, 95, title, ha="center", fontsize=14.5, fontweight="bold")
    widths = [84, 72, 60][: len(bands)][::-1] if len(bands) <= 3 else [70] * len(bands)
    y = 10
    for i, (name, desc, c, lc) in enumerate(bands):
        w = widths[i]
        x = 50 - w / 2
        ax.add_patch(FancyBboxPatch((x, y), w, 16, boxstyle="round,pad=0.004,rounding_size=0.6",
                                    fc=lc, ec=c, lw=1.8, zorder=2))
        ax.text(50, y + 11, name, ha="center", fontsize=12, fontweight="bold", color=c, zorder=3)
        ax.text(50, y + 5.2, desc, ha="center", fontsize=8.8, color="#333333", zorder=3, linespacing=1.4)
        y += 18
    _arrow(ax, (94, 18), (94, 18 + 18 * len(bands) - 6), color="#777777", lw=2.2, ms=16)
    ax.text(96, 18 + 9 * len(bands), "粒度更细", fontsize=9, color="#666666", ha="center", va="center", rotation=90)
    ax.text(6, 18 + 9 * len(bands), "工作量 ↑\n可解释性 ↑", fontsize=9, color="#666666", ha="center", va="center")
    note_tc = {"navy": "#12395c", "green": "#1c5222", "brown": "#5C3A00", "purple": "#3B1053",
               "#1F4E79": "#12395c", "#2E7D32": "#1c5222", "#8E5A00": "#5C3A00", "#6A1B9A": "#3B1053"}
    for i, (txt, c, lc) in enumerate(notes or []):
        _box(ax, 2 + i * 52, 64, 44, 7, txt, lc, c, fs=9.3, tc=note_tc.get(c, "#333333"))
    if footer:
        _box(ax, 2, 1, 96, 6, footer, "#F7F7F7", "#999999", fs=9, tc="#333333", bold=False, lw=1.2)
    _save(fig, out)


# ---------------------------------------------------------------- 3. branch tree
def branch_tree(out, title, root, branches, footer=None, figsize=(11.5, 5.8)):
    """branches: list of (name, desc, questions, outcome, color) — up to 2 sides."""
    fig, ax = plt.subplots(figsize=figsize); ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")
    ax.text(50, 96, title, ha="center", fontsize=14.5, fontweight="bold")
    _box(ax, 35, 84, 30, 8, root, "#1F4E79", "#1F4E79", fs=10.5)
    L = {"navy": ("#E8F0F8", "#1F4E79", "#12395c"), "green": ("#E9F5EA", "#2E7D32", "#1c5222"),
         "brown": ("#FDF3E0", "#8E5A00", "#5C3A00"), "purple": ("#F3EAFB", "#6A1B9A", "#3B1053")}
    xs = [3, 53] if len(branches) == 2 else [3, 53, 103]
    for i, (name, desc, qs, outc, color) in enumerate(branches):
        lc, ec, tc = L[color]
        cx = xs[i] + 22
        _arrow(ax, (50 if len(branches) == 2 else 50, 84), (cx, 77.5))
        _box(ax, xs[i], 64, 44, 13.5, f"{name}\n{desc}", lc, ec, fs=9.5, tc=tc)
        _arrow(ax, (cx, 64), (cx, 58))
        _box(ax, xs[i], 40, 44, 18, qs, lc, ec, fs=9, tc=tc)
        _arrow(ax, (cx, 40), (cx, 33))
        _box(ax, xs[i], 16, 44, 17, outc, lc, ec, fs=9, tc=tc)
    if footer:
        _box(ax, 2, 2, 96, 8, footer, "#F7F7F7", "#999999", fs=9, tc="#333333", bold=False, lw=1.2)
    _save(fig, out)


# ---------------------------------------------------------------- 4. matrix ladder
def matrix_ladder(out, title, headers, rows, footer=None, figsize=(11.5, 5.8),
                  first_col_fill="FBF0DC", first_col_edge="B08A3E"):
    """rows: list of (label, cell, cell, cell) — cells may contain \n."""
    fig, ax = plt.subplots(figsize=figsize); ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")
    ax.text(50, 95, title, ha="center", fontsize=14.5, fontweight="bold")
    n = len(headers); x0 = [2 + i * (96 / n) for i in range(n)]; w = 96 / n
    for j, htext in enumerate(headers):
        _box(ax, x0[j], 85, w, 7, htext, "#1F4E79", "#1F4E79", fs=9.5)
    y = 79.5
    for r in rows:
        for j, v in enumerate(r):
            fc = _c(first_col_fill) if j == 0 else "#FDF8EC"
            ec = _c(first_col_edge) if j == 0 else "#E0D3B4"
            _box(ax, x0[j], y - 10, w, 9, v, fc, ec, fs=8.4, tc="#3b2a05", bold=(j == 0), lw=1.1)
        y -= 10.4
    if footer:
        _box(ax, 2, max(3, y - 6), 96, 10, footer, "#F7F7F7", "#999999", fs=9, tc="#333333", bold=False, lw=1.2)
    _save(fig, out)


# ---------------------------------------------------------------- 5. timeline
def timeline(out, title, slots, footer=None, figsize=(11.5, 4.6)):
    """slots: list of (time, title, note)."""
    fig, ax = plt.subplots(figsize=figsize); ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")
    ax.text(50, 95, title, ha="center", fontsize=13.5, fontweight="bold")
    n = len(slots); w = (96 - 2 * (n - 1)) / n
    for i, (t, tt, note) in enumerate(slots):
        x = 2 + i * (w + 2)
        _box(ax, x, 58, w, 17, f"{t}\n{tt}\n（{note}）", "#E8F0F8", "#1F4E79", fs=9, tc="#12395c")
        _arrow(ax, (x + w / 2, 58), (x + w / 2, 49), color="#1F4E79", lw=1.5, ms=12)
    if footer:
        _box(ax, 2, 12, 96, 32, footer, "#F5F5F5", "#999999", fs=9.2, tc="#333333", bold=False, lw=1.3)
    _save(fig, out)
