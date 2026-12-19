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
# Display equations become "EQNUMn $$...$$" paragraphs; step 3 turns each into a borderless
# table row: [spacer | centred display equation | (n) at the right margin].
# Default: native, editable Word equations (for desktop Word; a Word-exported PDF goes with it).
# python3 build.py --image-equations writes a viewer-proof copy instead: inline math as plain
# formatted text and numbered equations as 600-dpi LaTeX images (not editable), saved as
# MJST_Manuscript_TinyML_Smart_Plug_image-equations.docx.
import sys
EDITABLE = "--image-equations" not in sys.argv
if EDITABLE:
    src = re.sub(r"\$\$(.*?)\s*\\tag\{(\d+)\}\s*\$\$", lambda m: "EQNUM" + m.group(2) + "EQEND $$" + m.group(1).strip() + "$$", src, flags=re.S)
else:
    from mathtext import inline_to_markdown, render_display
    def disp(m):
        png, w, h = render_display(m.group(1).strip(), here / "eqimg")
        return "EQNUM%sEQEND ![](eqimg/%s){width=%.3fin height=%.3fin}" % (m.group(2), png.name, w, h)
    src = re.sub(r"\$\$(.*?)\s*\\tag\{(\d+)\}\s*\$\$", disp, src, flags=re.S)
    src = re.sub(r"(?<![\\$])\$([^$\n]+?)\$", lambda m: inline_to_markdown(m.group(1)), src)
tmp = here / "_build.md"; tmp.write_text(src, encoding="utf-8")
out = here / ("MJST_Manuscript_TinyML_Smart_Plug.docx" if EDITABLE else "MJST_Manuscript_TinyML_Smart_Plug_image-equations.docx")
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
# fit every data table to the text width: fixed layout, columns weighted by content length
TWX = int(round((15.24 - 2.54 - 1.78) / 2.54 * 1440))
for t in d.tables:
    rows = [[c.text for c in r.cells] for r in t.rows]
    ncol = len(rows[0])
    wts = []
    for j in range(ncol):
        col = [r[j] for r in rows if j < len(r)]
        longest_word = max(len(w) for c in col for w in (c.split() or [""]))
        wts.append(max(1.3 * longest_word + 3, 7, 1.0 * min(max(len(c) for c in col), 14)))
    widths = [int(TWX * w / sum(wts)) for w in wts]
    widths[-1] += TWX - sum(widths)
    tblPr = t._tbl.tblPr
    for tag in ("w:tblW", "w:tblLayout", "w:jc"):
        for e in tblPr.findall(qn(tag)): tblPr.remove(e)
    tw = tblPr.makeelement(qn("w:tblW"), {qn("w:w"): str(TWX), qn("w:type"): "dxa"})
    style = tblPr.find(qn("w:tblStyle"))
    (style.addnext(tw) if style is not None else tblPr.insert(0, tw))
    tw.addnext(tblPr.makeelement(qn("w:jc"), {qn("w:val"): "center"}))
    lay = tblPr.makeelement(qn("w:tblLayout"), {qn("w:type"): "fixed"})
    bord = tblPr.find(qn("w:tblBorders"))
    (bord.addnext(lay) if bord is not None else tblPr.append(lay))
    look = tblPr.find(qn("w:tblLook"))
    if look is not None: tblPr.remove(look); tblPr.append(look)
    grid = t._tbl.find(qn("w:tblGrid"))
    for gc, wv in zip(grid.findall(qn("w:gridCol")), widths): gc.set(qn("w:w"), str(wv))
    for r in t.rows:
        for j, cell in enumerate(r.cells):
            tcPr = cell._tc.get_or_add_tcPr()
            for e in tcPr.findall(qn("w:tcW")): tcPr.remove(e)
            tcPr.insert(0, tcPr.makeelement(qn("w:tcW"), {qn("w:w"): str(widths[j]), qn("w:type"): "dxa"}))
    # header row repeats and rows do not split across pages
    for k, r in enumerate(t.rows):
        trPr = r._tr.get_or_add_trPr()
        trPr.append(trPr.makeelement(qn("w:cantSplit"), {}))
        if k == 0: trPr.append(trPr.makeelement(qn("w:tblHeader"), {}))
for p in d.paragraphs:   # keep every picture with its caption
    if p._p.find(".//" + qn("w:drawing")) is not None:
        p.paragraph_format.keep_with_next = True
for t in d.tables:   # breathing room after each data table
    nxt = t._tbl.getnext()
    if nxt is not None and nxt.tag == qn("w:p"):
        from docx.text.paragraph import Paragraph
        Paragraph(nxt, None).paragraph_format.space_before = Pt(8)
for p in d.paragraphs:
    if re.match(r"Table \d+\.", p.text):
        for r in p.runs: r.font.size = Pt(9)
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_before = Pt(6)

# 4) equations. Word needs a math font in settings (Cambria Math); without it, inline math
# overlaps the surrounding text and display equations show as "[Equation]". Compatibility
# mode 15 keeps Word from opening the file in Compatibility Mode.
import copy
from lxml import etree
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
def el(tag, **attrs):
    ns, name = tag.split(":")
    e = etree.Element("{%s}%s" % (W if ns == "w" else M, name))
    for k, v in attrs.items():
        kns, kname = k.split("_", 1)
        e.set("{%s}%s" % (W if kns == "w" else M, kname), v)
    return e
st = d.settings.element
for tag in ("w:compat", "m:mathPr"):
    for old in st.findall(qn(tag)): st.remove(old)
compat = el("w:compat")
for name, val in (("compatibilityMode", "15"), ("overrideTableStyleFontSizeAndJustification", "1"),
                  ("enableOpenTypeFeatures", "1"), ("doNotFlipMirrorIndents", "1"),
                  ("differentiateMultirowTableHeaders", "1"), ("useWord2013TrackBottomHyphenation", "1")):
    compat.append(el("w:compatSetting", w_name=name, w_uri="http://schemas.microsoft.com/office/word", w_val=val))
mathPr = el("m:mathPr")
for tag, val in (("m:mathFont", "Cambria Math"), ("m:brkBin", "before"), ("m:brkBinSub", "--"), ("m:smallFrac", "0")):
    mathPr.append(el(tag, m_val=val))
mathPr.append(el("m:dispDef"))
for tag, val in (("m:lMargin", "0"), ("m:rMargin", "0"), ("m:defJc", "centerGroup")):
    mathPr.append(el(tag, m_val=val))
mathPr.append(el("m:wrapIndent", m_val="1440"))
for tag, val in (("m:intLim", "subSup"), ("m:naryLim", "undOvr")):
    mathPr.append(el(tag, m_val=val))
rsids = st.find(qn("w:rsids"))
anchor = rsids if rsids is not None else st.find(qn("w:themeFontLang"))
if rsids is not None:
    rsids.addprevious(compat); rsids.addnext(mathPr)
else:
    anchor.addprevious(compat); anchor.addprevious(mathPr)
# write OMML the way desktop Word does; Word for the web shows "[Equation]" or overlapping
# math for pandoc's bare OMML (no m:ctrlPr, empty m:sepChr, m:plcHide "on", split m:mc).
body = d.element.body
PR = {"sSub": "sSubPr", "sSup": "sSupPr", "sSubSup": "sSubSupPr", "sPre": "sPrePr", "f": "fPr",
      "d": "dPr", "nary": "naryPr", "rad": "radPr", "acc": "accPr", "m": "mPr", "func": "funcPr",
      "limLow": "limLowPr", "limUpp": "limUppPr", "bar": "barPr", "groupChr": "groupChrPr",
      "eqArr": "eqArrPr", "box": "boxPr", "borderBox": "borderBoxPr", "phant": "phantPr"}
def ctrlPr():
    c = el("m:ctrlPr"); r = el("w:rPr"); c.append(r)
    r.append(el("w:rFonts", w_ascii="Cambria Math", w_hAnsi="Cambria Math")); return c
for name, prname in PR.items():
    for node in list(body.iter(qn("m:" + name))):
        pr = node.find(qn("m:" + prname))
        if pr is None:
            pr = el("m:" + prname); node.insert(0, pr)
        if name == "d":
            for tag in ("m:sepChr", "m:grow"):
                for e in pr.findall(qn(tag)): pr.remove(e)
            beg, end = pr.find(qn("m:begChr")), pr.find(qn("m:endChr"))
            if beg is not None and end is not None and beg.get(qn("m:val")) == "(" and end.get(qn("m:val")) == ")":
                pr.remove(beg); pr.remove(end)
        if name == "m":
            for e in pr.findall(qn("m:baseJc")): pr.remove(e)
            for e in pr.findall(qn("m:plcHide")): e.set(qn("m:val"), "1")
            mcs = pr.find(qn("m:mcs"))
            if mcs is not None:
                merged = []
                for mc in mcs.findall(qn("m:mc")):
                    mcPr = mc.find(qn("m:mcPr"))
                    jc = mcPr.find(qn("m:mcJc")); cnt = mcPr.find(qn("m:count"))
                    jv = jc.get(qn("m:val")) if jc is not None else "center"
                    cv = int(cnt.get(qn("m:val"))) if cnt is not None else 1
                    if merged and merged[-1][0] == jv: merged[-1][1] += cv
                    else: merged.append([jv, cv])
                    mcs.remove(mc)
                for jv, cv in merged:
                    mc = el("m:mc"); mcPr = el("m:mcPr"); mc.append(mcPr)
                    mcPr.append(el("m:count", m_val=str(cv))); mcPr.append(el("m:mcJc", m_val=jv))
                    mcs.append(mc)
        for e in pr.findall(qn("m:ctrlPr")): pr.remove(e)
        pr.append(ctrlPr())
for mrpr in body.iter(qn("m:rPr")):   # Word drops sty=p on normal-text runs
    if mrpr.find(qn("m:nor")) is not None:
        for e in mrpr.findall(qn("m:sty")): mrpr.remove(e)
for mt in body.iter(qn("m:t")):
    if mt.text and "\u2212" in mt.text: mt.text = mt.text.replace("\u2212", "-")
# every math run in Cambria Math, 10 pt
body = d.element.body
for mr in body.iter(qn("m:r")):
    rpr = mr.find(qn("w:rPr"))
    if rpr is None:
        rpr = el("w:rPr")
        mrpr = mr.find(qn("m:rPr"))
        (mrpr.addnext(rpr) if mrpr is not None else mr.insert(0, rpr))
    for f in rpr.findall(qn("w:rFonts")): rpr.remove(f)
    rpr.insert(0, el("w:rFonts", w_ascii="Cambria Math", w_hAnsi="Cambria Math", w_cs="Cambria Math", w_eastAsia="Cambria Math"))
    for tag in ("w:sz", "w:szCs"):
        for e in rpr.findall(qn(tag)): rpr.remove(e)
    rpr.append(el("w:szCs", w_val="20"))
# numbered display equations -> borderless 3-column table
TW = int(round((15.24 - 2.54 - 1.78) / 2.54 * 1440))   # text width in twips
SIDE = 620
cols = (SIDE, TW - 2 * SIDE, SIDE)
def cell(width, content, jc):
    tc = el("w:tc"); tcPr = el("w:tcPr"); tc.append(tcPr)
    tcPr.append(el("w:tcW", w_w=str(width), w_type="dxa"))
    tcPr.append(el("w:vAlign", w_val="center"))
    pp = el("w:p"); ppr = el("w:pPr"); pp.append(ppr)
    ppr.append(el("w:spacing", w_before="40", w_after="40", w_line="240", w_lineRule="auto"))
    ppr.append(el("w:jc", w_val=jc))
    for c in content: pp.append(c)
    tc.append(pp); return tc
neq = 0
for p in list(body.iter(qn("w:p"))):
    txt = "".join(t.text or "" for t in p.iter(qn("w:t")))
    m = re.match(r"\s*EQNUM(\d+)EQEND", txt)
    if not m: continue
    omp = p.find(".//" + qn("m:oMathPara"))
    if omp is None and p.find(".//" + qn("w:drawing")) is not None:   # image equation
        content = [r for r in p.findall(qn("w:r")) if r.find(".//" + qn("w:drawing")) is not None]
    elif omp is None:   # pandoc puts display math in its own paragraph after the marker
        nxt = p.getnext()
        omp = nxt.find(".//" + qn("m:oMathPara")) if nxt is not None else None
        assert omp is not None, "equation %s lost its display math" % m.group(1)
        assert "".join(t.text or "" for t in nxt.iter(qn("w:t"))).strip() == "", "text beside equation " + m.group(1)
        nxt.getparent().remove(nxt)
    if omp is not None:
        ppr = omp.find(qn("m:oMathParaPr"))
        if ppr is None:
            ppr = el("m:oMathParaPr"); omp.insert(0, ppr)
        for j in ppr.findall(qn("m:jc")): ppr.remove(j)
        ppr.append(el("m:jc", m_val="center"))
        content = [omp]
    num = el("w:r"); rpr = el("w:rPr"); num.append(rpr)
    rpr.append(el("w:rFonts", w_ascii="Times New Roman", w_hAnsi="Times New Roman", w_cs="Times New Roman"))
    rpr.append(el("w:sz", w_val="20"))
    t = el("w:t"); t.text = "(%s)" % m.group(1); num.append(t)
    tbl = el("w:tbl"); tblPr = el("w:tblPr"); tbl.append(tblPr)
    tblPr.append(el("w:tblW", w_w=str(TW), w_type="dxa"))
    tblPr.append(el("w:jc", w_val="center"))
    b = el("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        b.append(el("w:" + edge, w_val="nil"))
    tblPr.append(b)
    tblPr.append(el("w:tblLayout", w_type="fixed"))
    mar = el("w:tblCellMar")
    for edge in ("left", "right"):
        mar.append(el("w:" + edge, w_w="0", w_type="dxa"))
    tblPr.append(mar)
    tblPr.append(el("w:tblLook", w_val="0000", w_firstRow="0", w_lastRow="0", w_firstColumn="0", w_lastColumn="0", w_noHBand="1", w_noVBand="1"))
    grid = el("w:tblGrid")
    for c in cols: grid.append(el("w:gridCol", w_w=str(c)))
    tbl.append(grid)
    tr = el("w:tr"); trPr = el("w:trPr"); tr.append(trPr)
    trPr.append(el("w:cantSplit"))
    tr.append(cell(cols[0], [], "left"))
    tr.append(cell(cols[1], content, "center"))
    tr.append(cell(cols[2], [num], "right"))
    tbl.append(tr)
    p.addprevious(tbl)
    nxt = p.getnext()
    p.getparent().remove(p)
    if nxt is not None and nxt.tag == qn("w:p"):   # a little air below each equation
        from docx.text.paragraph import Paragraph
        Paragraph(nxt, None).paragraph_format.space_before = Pt(6)
    neq += 1
print("equations laid out:", neq)
d.save(out)
print("wrote", out)
