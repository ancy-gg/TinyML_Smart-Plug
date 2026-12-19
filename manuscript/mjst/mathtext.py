"""Equation helpers for build.py.

inline_to_markdown(): turns the small LaTeX subset used for inline math in manuscript.md
into plain pandoc-markdown text (italic variables, real sub/superscripts, Unicode symbols),
so inline symbols are ordinary Word text that every viewer, Word for the web included, lays
out correctly.

render_display(): renders a display equation to a 600-dpi PNG with LaTeX (Times via mathptmx,
10 pt to match the body text) and returns its width and height in inches.
"""
import re, subprocess, tempfile, pathlib, hashlib

NB = "\u00a0"          # non-breaking space around binary operators
THIN = "\u2009"
SYMBOLS = {r"\ge": "≥", r"\le": "≤", r"\times": "×", r"\cdot": "·", r"\Delta": "Δ",
           r"\max": "max", r"\min": "min", r"\exp": "exp"}
GREEK_ITALIC = {r"\beta": "β", r"\tau": "τ", r"\alpha": "α", r"\gamma": "γ", r"\mu": "μ", r"\sigma": "σ"}
BINOPS = {"=": "=", "+": "+", "-": "−", "<": "<", ">": ">", "≥": "≥", "≤": "≤", "×": "×"}


class _P:
    def __init__(self, s): self.s, self.i = s, 0
    def peek(self): return self.s[self.i] if self.i < len(self.s) else ""
    def group(self):
        """Return the raw text of a {...} group or of the next single token."""
        if self.peek() == "{":
            depth, j = 0, self.i
            while j < len(self.s):
                depth += {"{": 1, "}": -1}.get(self.s[j], 0)
                if depth == 0: break
                j += 1
            raw = self.s[self.i + 1:j]; self.i = j + 1; return raw
        if self.peek() == "\\":
            m = re.match(r"\\[A-Za-z]+", self.s[self.i:]); self.i += len(m.group(0)); cmd = m.group(0)
            if cmd in (r"\text", r"\mathrm", r"\mathbf", r"\hat") and self.peek() == "{":
                return cmd + "{" + self.group() + "}"
            return cmd
        c = self.peek(); self.i += 1; return c


def _conv(s, script=False):
    """Convert LaTeX math to a list of (text, kind) pieces; kind in it, rm, bf, sub, sup, op."""
    p, out = _P(s), []
    while p.i < len(s):
        c = p.peek()
        if c.isspace():
            p.i += 1; continue
        if c == "\\":
            m = re.match(r"\\([A-Za-z]+|.)", s[p.i:]); cmd = m.group(0); p.i += len(cmd)
            if cmd in (r"\text", r"\mathrm"):
                out.append((p.group(), "rm"))
            elif cmd == r"\mathbf":
                out.append((p.group(), "bf"))
            elif cmd == r"\hat":
                inner = p.group(); out.append((inner + "\u0302", "it"))
            elif cmd in (r"\left", r"\right"):
                out.append((p.group(), "rm"))
            elif cmd == r"\,":
                out.append((THIN, "rm"))
            elif cmd == r"\ ":
                if not (out and out[-1][0] == " "): out.append((" ", "rm"))
            elif cmd in GREEK_ITALIC:
                out.append((GREEK_ITALIC[cmd], "it"))
            elif cmd in (r"\ge", r"\le", r"\times"):
                out.append((SYMBOLS[cmd], "op"))
            elif cmd in (r"\max", r"\min", r"\exp"):
                if out and out[-1][1] not in ("op",) and out[-1][0] not in ("(", " ", THIN):
                    out.append((THIN, "rm"))
                out.append((SYMBOLS[cmd], "rm"))
            elif cmd in SYMBOLS:
                out.append((SYMBOLS[cmd], "rm"))
            else:
                raise ValueError("inline math command not handled: " + cmd + " in " + s)
        elif c in "_^":
            p.i += 1
            out.append((_conv(p.group(), True), "sub" if c == "_" else "sup"))
        elif c.isalpha():
            p.i += 1; out.append((c, "it"))
        elif c.isdigit() or c == ".":
            m = re.match(r"[0-9.]+", s[p.i:]); p.i += len(m.group(0)); out.append((m.group(0), "rm"))
        elif c in BINOPS:
            p.i += 1; out.append((BINOPS[c], "op"))
        elif c == ",":
            p.i += 1; out.append((",", "rm")); out.append((" ", "rm"))
        else:
            p.i += 1; out.append((c, "rm"))
    return out


def _esc(t):
    return re.sub(r"([\\*_~^\[\]`$<>#])", r"\\\1", t)


def _md(pieces, in_script=False):
    merged = []
    for t, k in pieces:   # adjacent italic letters form one italic run (avoids "**")
        if merged and k == "it" and merged[-1][1] == "it": merged[-1] = (merged[-1][0] + t, "it")
        else: merged.append((t, k))
    pieces = merged
    res, prev_op = [], True
    for text, kind in pieces:
        if kind in ("sub", "sup"):
            inner = _md(text, True).replace(" ", "\\ ").replace(NB, "\\ ")
            d = "~" if kind == "sub" else "^"
            res.append(d + inner + d); prev_op = False; continue
        if kind == "op":
            # unary minus (start or after another operator/bracket) gets no spacing
            unary = text == "−" and (not res or prev_op)
            res.append(text if (unary or in_script) else NB + text + NB); prev_op = True; continue
        t = _esc(text)
        if kind == "it": res.append("*" + t + "*")
        elif kind == "bf": res.append("**" + t + "**")
        else: res.append(t)
        prev_op = text in "([,"
    return "".join(res)


def inline_to_markdown(latex):
    return _md(_conv(latex))


def render_display(latex, outdir, dpi=600):
    """Render a display equation (LaTeX math, no \\tag) to PNG; return (path, width_in, height_in)."""
    outdir = pathlib.Path(outdir); outdir.mkdir(exist_ok=True)
    key = hashlib.sha1(latex.encode()).hexdigest()[:12]
    png = outdir / f"eq_{key}.png"
    doc = (r"\documentclass[10pt,border=1pt]{standalone}" "\n"
           r"\usepackage{amsmath}\usepackage{mathptmx}\usepackage[T1]{fontenc}" "\n"
           r"\begin{document}$\displaystyle " + latex + r"$\end{document}" "\n")
    with tempfile.TemporaryDirectory() as td:
        (pathlib.Path(td) / "eq.tex").write_text(doc, encoding="utf-8")
        r = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "eq.tex"],
                           cwd=td, capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError("LaTeX failed for: " + latex + "\n" + r.stdout[-1500:])
        subprocess.run(["pdftoppm", "-r", str(dpi), "-png", "-singlefile", "eq.pdf", "eq"], cwd=td, check=True)
        data = (pathlib.Path(td) / "eq.png").read_bytes()
    png.write_bytes(data)
    from PIL import Image
    w, h = Image.open(png).size
    return png, w / dpi, h / dpi
