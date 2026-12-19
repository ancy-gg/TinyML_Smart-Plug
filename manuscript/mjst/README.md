# MJST manuscript

Target: Mindanao Journal of Science and Technology (USTP), submission window September 2027.

- `manuscript.md` is the source. Edit this, not the .docx.
- `python3 build.py` rebuilds `MJST_Manuscript_TinyML_Smart_Plug.docx` (needs pandoc and python-docx).
  It applies MJST layout: 15.24 x 22.86 cm page, margins 2.03/1.78/2.54/1.78 cm, Times New Roman 10 pt,
  1.15 spacing, three-line tables, captions below, equations numbered at the right margin, APA author-year references.
- Yellow-shaded "AUTHOR NOTE" spans mark facts that must be confirmed or supplied before submission.
- Source of truth for numbers: the ADNU thesis in `../adnu/`.
- Equations are native Word equations, correct in desktop Word. Word for the web garbles them, so every
  build is paired with `MJST_Manuscript_TinyML_Smart_Plug.pdf`, exported from desktop Word (Word COM
  `ExportAsFixedFormat`) on the author's PC, so the PDF matches the .docx exactly.
- `python3 build.py --image-equations` writes a non-editable copy (equations as images) that displays
  correctly in any viewer.
