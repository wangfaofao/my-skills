#!/usr/bin/env python3
"""Extract a Simplified-Chinese face from a .ttc into a .ttf matplotlib can load.

matplotlib's font_manager.addfont() on a .ttc registers only the FIRST face,
which on NotoSansCJK is Ethiopic -> tofu for Chinese. Extract the SC face.

Usage:  python3 cjk_font.py --out fonts/
Prints the paths of the written .ttf files.
"""
import argparse, glob, os, sys

TARGET_FAMILY = "Noto Sans CJK SC"
SEARCH = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
]

def find_ttc():
    hits = [p for p in SEARCH if os.path.exists(p)]
    if not hits:
        hits = sorted(glob.glob("/usr/share/fonts/**/*CJK*.ttc", recursive=True))
    return hits

def extract(src, dst):
    try:
        from fontTools.ttLib import TTCollection
    except ImportError:
        sys.exit("fontTools missing: pip install fonttools")
    for f in TTCollection(src).fonts:
        name = (f["name"].getDebugName(1) or "").strip()
        if name == TARGET_FAMILY:
            f.save(dst)
            return True
    return False

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="fonts")
    ap.add_argument("--family", default=TARGET_FAMILY)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    wrote = []
    for src in find_ttc():
        base = os.path.basename(src).replace("NotoSansCJK-", "NotoSansSC-").replace(".ttc", ".ttf")
        dst = os.path.join(a.out, base)
        if extract(src, dst):
            wrote.append(dst)
            print("wrote", dst)
    if not wrote:
        sys.exit("no CJK face found; install fonts-noto-cjk or edit SEARCH in this script")
    # sanity: matplotlib must see the family
    try:
        import matplotlib
        from matplotlib import font_manager as fm
        for w in wrote:
            fm.fontManager.addfont(w)
        names = {f.name for f in fm.fontManager.ttflist}
        if not any("CJK" in n or "YaHei" in n or "Hei" in n for n in names):
            print("warning: family not visible to matplotlib:", sorted(names)[:10])
    except ImportError:
        print("note: matplotlib not installed, skipping sanity check")
    print("done")

if __name__ == "__main__":
    main()
