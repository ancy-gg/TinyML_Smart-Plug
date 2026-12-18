"""Build the MJST Word manuscript: python3 build.py  (needs pandoc, python-docx)."""
import re, subprocess, pathlib
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_COLOR_INDEX, WD_ALIGN_PARAGRAPH
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml.ns import qn

here = pathlib.Path(__file__).parent
ref = here / "reference.docx"

# 1) reference.docx with MJST page and font setup
subprocess.run(["pandoc", "-o", str(ref), "--print-default-data-file", "reference.docx"], check=True)
d = Document(ref)
S = {st.name: st for st in d.styles}
for s in d.sections:
    s.page_width, s.page_height = Cm(15.24), Cm(22.86)
    s.top_margin, s.bottom_margin = Cm(2.03), Cm(1.78)
    s.left_margin, s.right_margin = Cm(2.54), Cm(1.78)
def font(style, size=10, bold=None, italic=None, color=True):
    style.font.name = "Times New Roman"
    rpr = style.element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = rpr.makeelement(qn("w:rFonts"), {}); rpr.append(rf)
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rf.set(qn(a), "Times New Roman")
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
        if rf.get(qn(a)) is not None: del rf.attrib[qn(a)]
    style.font.size = Pt(size)
    if bold is not None: style.font.bold = bold
    if italic is not None: style.font.italic = italic
    if color: style.font.color.rgb = RGBColor(0, 0, 0)
for st in d.styles:
    if st.type in (WD_STYLE_TYPE.PARAGRAPH, WD_STYLE_TYPE.CHARACTER):
        try: font(st)
        except Exception: pass
for name in ("Normal", "Body Text", "First Paragraph", "Compact", "Bibliography", "Abstract"):
    if name in [s.name for s in d.styles]:
        pf = S[name].paragraph_format
        pf.line_spacing = 1.15; pf.space_after = Pt(4); pf.space_before = Pt(0)
        pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
font(S["Title"], 12, bold=True)
S["Title"].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
font(S["Heading 1"], 10, bold=True, italic=False)
font(S["Heading 2"], 10, bold=True, italic=True)
for n in ("Heading 1", "Heading 2"):
    S[n].paragraph_format.space_before = Pt(8); S[n].paragraph_format.space_after = Pt(4)
for n in ("Image Caption", "Table Caption"):
    if n in [s.name for s in d.styles]:
        font(S[n], 9, italic=False)
for n, size in (("Author", 10), ("Affiliation", 9)):
    st = S.get(n) or d.styles.add_style(n, WD_STYLE_TYPE.PARAGRAPH); st.base_style = S["Normal"]
    font(st, size); st.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
cs = d.styles.add_style("AuthorNote", WD_STYLE_TYPE.CHARACTER); font(cs, 10, color=False)
hl = cs.element.get_or_add_rPr().makeelement(qn("w:shd"), {qn("w:val"): "clear", qn("w:color"): "auto", qn("w:fill"): "FFFF00"})
cs.element.get_or_add_rPr().append(hl)
d.save(ref)

# 2) mark author notes, run pandoc
src = (here / "manuscript.md").read_text(encoding="utf-8")
src = re.sub(r"\[\[AUTHOR:\s*(.*?)\]\]", lambda m: "[**AUTHOR NOTE:** " + m.group(1) + "]{custom-style=\"AuthorNote\"}", src, flags=re.S)
src = re.sub(r"\$\$(.*?)\s*\\tag\{(\d+)\}\s*\$\$", lambda m: "EQSTART $" + m.group(1).strip() + "$ EQNUM" + m.group(2) + "EQEND", src, flags=re.S)
tmp = here / "_build.md"; tmp.write_text(src, encoding="utf-8")
out = here / "MJST_Manuscript_TinyML_Smart_Plug.docx"
subprocess.run(["pandoc", str(tmp.name), "-o", str(out.name), "--citeproc", "--reference-doc", "reference.docx",
                "--resource-path", "."], check=True, cwd=here)
tmp.unlink()

# 3) post-process: three-line tables, figure/table caption sizes
d = Document(out)
for t in d.tables:
    tbl = t._tbl
    tblPr = tbl.tblPr
    for b in tblPr.findall(qn("w:tblBorders")): tblPr.remove(b)
    borders = tblPr.makeelement(qn("w:tblBorders"), {})
    for edge in ("top", "bottom"):
        borders.append(borders.makeelement(qn(f"w:{edge}"), {qn("w:val"): "single", qn("w:sz"): "8", qn("w:color"): "000000"}))
    for edge in ("left", "right", "insideH", "insideV"):
        borders.append(borders.makeelement(qn(f"w:{edge}"), {qn("w:val"): "nil"}))
    tblPr.append(borders)
    for cell in t.rows[0].cells:
        tcPr = cell._tc.get_or_add_tcPr()
        tb = tcPr.makeelement(qn("w:tcBorders"), {})
        tb.append(tb.makeelement(qn("w:bottom"), {qn("w:val"): "single", qn("w:sz"): "6", qn("w:color"): "000000"}))
        tcPr.append(tb)
    for row in t.rows:
        for cell in row.cells:
            for p in cell.paragraphs:
                p.paragraph_format.line_spacing = 1.0; p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
                for r in p.runs: r.font.size = Pt(8)
from docx.enum.text import WD_TAB_ALIGNMENT
textw = Cm(15.24 - 2.54 - 1.78)
for p in d.paragraphs:
    if "EQSTART" in p.text:
        ts = p._p.findall(".//" + qn("w:t"))
        for t in ts:
            if t.text and "EQSTART" in t.text:
                t.text = t.text.replace("EQSTART", "").lstrip()
                r = t.getparent(); tab = r.makeelement(qn("w:tab"), {}); r.insert(list(r).index(t), tab)
            if t.text and "EQNUM" in t.text:
                m = re.search(r"EQNUM(\d+)EQEND", t.text)
                t.text = "(" + m.group(1) + ")"
                r = t.getparent(); tab = r.makeelement(qn("w:tab"), {}); r.insert(list(r).index(t), tab)
        for t in ts:
            if t.text is not None and t.text.strip() == "" and t.getparent().find(qn("w:tab")) is None:
                t.text = ""
        pf = p.paragraph_format
        pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf.tab_stops.add_tab_stop(int(textw / 2), WD_TAB_ALIGNMENT.CENTER)
        pf.tab_stops.add_tab_stop(int(textw), WD_TAB_ALIGNMENT.RIGHT)
        pf.space_before = Pt(4); pf.space_after = Pt(4)
    if re.match(r"Table \d+\.", p.text):
        for r in p.runs: r.font.size = Pt(9)
d.save(out)
print("wrote", out)
