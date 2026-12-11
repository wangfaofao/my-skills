#!/usr/bin/env python3
"""Layout primitives for illustrated A4 Word reports (python-docx).

Everything here is presentation-only: content lives in the caller's script.
Import and use:

    from docx_style import Report
    rep = Report(doc_title="...")
    rep.h1("1  Section")
    rep.para("text")
    rep.table(["A","B"], [["1","2"]], widths=[3,13])
    rep.img("assets/fig.png", "图 1  caption", width=16.4)
    rep.save("out.docx")

Primitives: h1/h2/h3, para, bullet, callout, table, qa_block (问法/为什么问/回答指向),
img+caption, cover, toc, footer_page_numbers, page_break, spacer.
"""
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

CN = "微软雅黑"
ASCII_FONT = "Microsoft YaHei"
NAVY = RGBColor(0x1F, 0x4E, 0x79)
GREEN = RGBColor(0x2E, 0x7D, 0x32)
BROWN = RGBColor(0x8E, 0x5A, 0x00)
PURPLE = RGBColor(0x6A, 0x1B, 0x9A)
GREY = RGBColor(0x44, 0x44, 0x44)

HEX = {  # theme color name -> (fill, border, text rgb)
    "navy":   ("1F4E79", "1F4E79", NAVY),
    "green":  ("2E7D32", "2E7D32", GREEN),
    "brown":  ("8E5A00", "8E5A00", BROWN),
    "purple": ("6A1B9A", "6A1B9A", PURPLE),
}


def setfont(run, size=10.5, bold=False, color=None, italic=False,
            cn=CN, ascii_font=ASCII_FONT):
    run.font.size = Pt(size); run.bold = bold; run.italic = italic
    run.font.name = ascii_font
    if color is not None:
        run.font.color.rgb = color
    rPr = run._element.get_or_add_rPr()
    rf = rPr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts"); rPr.append(rf)
    rf.set(qn("w:eastAsia"), cn); rf.set(qn("w:ascii"), ascii_font); rf.set(qn("w:hAnsi"), ascii_font)


def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear"); sh.set(qn("w:fill"), hexcolor)
    tcPr.append(sh)


def set_borders(table, color="BFBFBF", sz=6):
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:val"), "single"); e.set(qn("w:sz"), str(sz))
        e.set(qn("w:space"), "0"); e.set(qn("w:color"), color)
        borders.append(e)
    table._tbl.tblPr.append(borders)


class Report:
    def __init__(self, doc_title="", margins=(2.2, 2.2, 2.2, 2.0), base_size=10.5):
        self.doc = Document()
        self.title = doc_title
        s = self.doc.sections[0]
        s.page_width, s.page_height = Cm(21), Cm(29.7)
        s.top_margin, s.bottom_margin = Cm(margins[2]), Cm(margins[3])
        s.left_margin, s.right_margin = Cm(margins[0]), Cm(margins[1])
        st = self.doc.styles["Normal"]
        st.font.name = ASCII_FONT; st.font.size = Pt(base_size)
        st.element.rPr.rFonts.set(qn("w:eastAsia"), CN)
        st.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
        st.paragraph_format.line_spacing = 1.35
        st.paragraph_format.space_after = Pt(4)

    # ---------- text ----------
    def h(self, level, text, color=NAVY, size=None, before=10, after=5, rule=True):
        sizes = {1: 16, 2: 13.5, 3: 11.5, 4: 10.5}
        p = self.doc.add_paragraph()
        p.paragraph_format.space_before = Pt(before)
        p.paragraph_format.space_after = Pt(after)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(text); setfont(r, size or sizes.get(level, 10.5), True, color)
        if rule and level <= 2:
            pPr = p._p.get_or_add_pPr(); pbdr = OxmlElement("w:pBdr"); bo = OxmlElement("w:bottom")
            bo.set(qn("w:val"), "single"); bo.set(qn("w:sz"), "8")
            bo.set(qn("w:space"), "4"); bo.set(qn("w:color"), str(color))
            pbdr.append(bo); pPr.append(pbdr)
        return p

    def h1(self, t, color=NAVY, **kw): return self.h(1, t, color, **kw)
    def h2(self, t, color=NAVY, **kw): return self.h(2, t, color, **kw)
    def h3(self, t, color=GREY, **kw): return self.h(3, t, color, **kw)

    def para(self, text, size=10.5, bold=False, color=None, align=None,
             space_after=4, indent=None, italic=False):
        p = self.doc.add_paragraph()
        p.paragraph_format.space_after = Pt(space_after)
        if align: p.alignment = align
        if indent is not None: p.paragraph_format.left_indent = Cm(indent)
        r = p.add_run(text); setfont(r, size, bold, color, italic=italic)
        return p

    def bullet(self, text, size=10.5, level=0, color=None, prefix=None):
        p = self.doc.add_paragraph(style="List Bullet")
        p.paragraph_format.left_indent = Cm(0.75 + 0.6 * level)
        p.paragraph_format.space_after = Pt(2.5); p.paragraph_format.line_spacing = 1.3
        if prefix:
            r = p.add_run(prefix); setfont(r, size, True, color)
        r = p.add_run(text); setfont(r, size, False, color)
        return p

    def callout(self, text, theme="navy", fill=None, size=10, label=None):
        tc, bc, label_color = HEX.get(theme, HEX["navy"])
        t = self.doc.add_table(rows=1, cols=1); t.alignment = WD_TABLE_ALIGNMENT.CENTER
        c = t.cell(0, 0); shade(c, fill or "F2F6FA"); set_borders(t, bc, 8)
        p = c.paragraphs[0]; p.text = ""
        p.paragraph_format.space_before = Pt(4); p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.3
        if label:
            r = p.add_run(label); setfont(r, size, True, label_color)
        r = p.add_run(text); setfont(r, size, False, RGBColor(0x22, 0x22, 0x22))
        self.spacer(2)
        return t

    # ---------- tables ----------
    def table(self, headers, rows, widths=None, header_fill="1F4E79", fs=9.5, label=None):
        if label:
            p = self.doc.add_paragraph()
            p.paragraph_format.space_before = Pt(4); p.paragraph_format.space_after = Pt(3)
            r = p.add_run(label); setfont(r, 10, True, GREY)
        t = self.doc.add_table(rows=1, cols=len(headers))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER; set_borders(t)
        for i, htext in enumerate(headers):
            cell = t.rows[0].cells[i]; shade(cell, header_fill)
            p = cell.paragraphs[0]; p.text = ""
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(2); p.paragraph_format.space_after = Pt(2)
            r = p.add_run(htext); setfont(r, fs, True, RGBColor(0xFF, 0xFF, 0xFF))
        for ri, row in enumerate(rows):
            cells = t.add_row().cells
            for i, val in enumerate(row):
                if ri % 2 == 1: shade(cells[i], "F5F7FA")
                p = cells[i].paragraphs[0]; p.text = ""
                p.paragraph_format.space_before = Pt(2); p.paragraph_format.space_after = Pt(2)
                p.paragraph_format.line_spacing = 1.25
                for k, line in enumerate(str(val).split("\n")):
                    if k: p.add_run().add_break()
                    r = p.add_run(line); setfont(r, fs, i == 0)
        if widths:
            for row in t.rows:
                for i, w in enumerate(widths):
                    row.cells[i].width = Cm(w)
        self.spacer(2)
        return t

    def qa_block(self, question, why, answer, fs=9.5):
        """Three-row block: 问法 / 为什么问 / 回答指向 (colors: blue / tan / green)."""
        fills = {"问法": "EAF1F8", "为什么问": "FBF3E4", "回答指向": "EDF6ED"}
        t = self.doc.add_table(rows=0, cols=2)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER; set_borders(t)
        for label, txt in (("问法", question), ("为什么问", why), ("回答指向", answer)):
            cells = t.add_row().cells
            shade(cells[0], fills[label])
            p0 = cells[0].paragraphs[0]; p0.text = ""
            p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p0.paragraph_format.space_before = Pt(3); p0.paragraph_format.space_after = Pt(3)
            r = p0.add_run(label); setfont(r, fs, True, RGBColor(0x33, 0x33, 0x33))
            p = cells[1].paragraphs[0]; p.text = ""
            p.paragraph_format.space_before = Pt(3); p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.line_spacing = 1.3
            for i, line in enumerate(txt.split("\n")):
                if i: p.add_run().add_break()
                r = p.add_run(line); setfont(r, fs)
            cells[0].width = Cm(2.4); cells[1].width = Cm(13.6)
        self.spacer(2)
        return t

    # ---------- media & structure ----------
    def img(self, path, caption=None, width=16.4, align=WD_ALIGN_PARAGRAPH.CENTER, italic_caption=True):
        p = self.doc.add_paragraph(); p.alignment = align
        p.paragraph_format.space_before = Pt(4); p.paragraph_format.space_after = Pt(2)
        p.add_run().add_picture(path, width=Cm(width))
        if caption:
            cp = self.doc.add_paragraph(); cp.alignment = align
            cp.paragraph_format.space_after = Pt(8)
            r = cp.add_run(caption)
            setfont(r, 9, False, RGBColor(0x60, 0x60, 0x60), italic=italic_caption)
        return p

    def cover(self, title, subtitle=None, tagline=None, blanks=3, img_path=None,
              img_caption=None, info_rows=None):
        for _ in range(blanks): self.doc.add_paragraph()
        p = self.doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        setfont(p.add_run(title), 26, True, NAVY)
        if subtitle:
            p = self.doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(4)
            setfont(p.add_run(subtitle), 16, True, RGBColor(0x33, 0x33, 0x33))
        if tagline:
            p = self.doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            setfont(p.add_run(tagline), 11.5, False, RGBColor(0x66, 0x66, 0x66))
        if img_path: self.img(img_path, img_caption, width=16.6)
        if info_rows:
            self.table(["项目", "内容"], info_rows, widths=[3.2, 13.2], fs=9.5)
        return self

    def toc(self, entries):
        for no, t in entries:
            p = self.doc.add_paragraph()
            p.paragraph_format.space_after = Pt(3); p.paragraph_format.left_indent = Cm(0.4)
            setfont(p.add_run(f"{no}    "), 11, True, NAVY)
            setfont(p.add_run(t), 11, False, RGBColor(0x33, 0x33, 0x33))
        return self

    def spacer(self, pt=4):
        p = self.doc.add_paragraph(); p.paragraph_format.space_after = Pt(pt)
        return p

    def page_break(self):
        self.doc.add_page_break(); return self

    def footer_page_numbers(self):
        p = self.doc.sections[0].footer.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        setfont(p.add_run("第 "), 9, False, RGBColor(0x80, 0x80, 0x80))
        fld = OxmlElement("w:fldSimple"); fld.set(qn("w:instr"), "PAGE")
        p._p.append(fld)
        setfont(p.add_run(f" 页  |  {self.title}"), 9, False, RGBColor(0x80, 0x80, 0x80))
        return self

    def save(self, path):
        self.doc.save(path); return path
