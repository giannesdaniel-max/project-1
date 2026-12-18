"""Shared docx helper utilities for all lab report modules."""

import re

import pandas as pd
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

_UNICODE_SUP_MAP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿ", "0123456789+-n")
_UNICODE_SUB_MAP = str.maketrans(
    "₀₁₂₃₄₅₆₇₈₉₊₋ₐₑₒₓₕₖₗₘₙₚₛₜᵢᵣᵤᵥ",
    "0123456789+-aeoxhklmnpstiruv",
)

_TOKEN_RE = re.compile(
    r"(\^\{[^}]+\}"
    r"|\^(?:\([^)]+\)|-?\d+(?:\.\d+)?|[A-Za-zΑ-Ωα-ω])"
    r"|_\{[^}]+\}"
    r"|_[A-Za-zΑ-Ωα-ω0-9]+(?:,[A-Za-zΑ-Ωα-ω0-9]+)*(?:-\d+)?"
    r"|[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿ]+"
    r"|[₀₁₂₃₄₅₆₇₈₉₊₋ₐₑₒₓₕₖₗₘₙₚₛₜᵢᵣᵤᵥ]+"
    r"|H2O)"
)


def format_docx_runs(
    paragraph,
    text: str,
    *,
    bold: bool = False,
    font_size: int | None = None,
) -> None:
    """Populate a Word paragraph with real subscript/superscript runs."""
    def _emit(chunk: str, *, sub: bool = False, sup: bool = False) -> None:
        if not chunk:
            return
        run = paragraph.add_run(chunk)
        if bold:
            run.bold = True
        if font_size is not None:
            run.font.size = Pt(font_size)
        if sub:
            run.font.subscript = True
        if sup:
            run.font.superscript = True

    pos = 0
    for m in _TOKEN_RE.finditer(text):
        if m.start() > pos:
            _emit(text[pos : m.start()])
        tok = m.group(0)
        if tok == "H2O":
            _emit("H")
            _emit("2", sub=True)
            _emit("O")
        elif tok.startswith("^{"):
            _emit(tok[2:-1], sup=True)
        elif tok.startswith("^"):
            _emit(tok[1:], sup=True)
        elif tok.startswith("_{"):
            _emit(tok[2:-1], sub=True)
        elif tok.startswith("_"):
            _emit(tok[1:], sub=True)
        elif tok[0] in "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿ":
            _emit(tok.translate(_UNICODE_SUP_MAP), sup=True)
        else:
            _emit(tok.translate(_UNICODE_SUB_MAP), sub=True)
        pos = m.end()
    if pos < len(text):
        _emit(text[pos:])


def add_formatted_paragraph(
    doc: Document,
    text: str,
    *,
    bold: bool = False,
    font_size: int | None = None,
):
    """Add a paragraph to a Word document with real subscript/superscript runs."""
    p = doc.add_paragraph()
    format_docx_runs(p, text, bold=bold, font_size=font_size)
    return p


def add_formatted_heading(doc: Document, text: str, level: int = 1):
    """Add a heading to a Word document with real subscript/superscript runs."""
    h = doc.add_heading("", level=level)
    format_docx_runs(h, text)
    return h


def _table_cell_text(value) -> str:
    """Render missing or NaN table cells as an em dash. Other values stay unchanged."""
    if isinstance(value, str):
        return "—" if value.strip().lower() == "nan" else value
    try:
        if bool(pd.isna(value)):
            return "—"
    except (TypeError, ValueError):
        pass
    text = str(value)
    if text.strip().lower() == "nan":
        return "—"
    return text


def add_styled_table(doc: Document, df: pd.DataFrame, font_size: int = 8):
    """Add a formatted table with centered header (bold) and data cells to a Word document."""
    table = doc.add_table(rows=1, cols=len(df.columns))
    table.style = "Table Grid"
    hdr_cells = table.rows[0].cells
    for i, col_name in enumerate(df.columns):
        p = hdr_cells[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        format_docx_runs(p, str(col_name), bold=True, font_size=font_size)

    for _, row in df.iterrows():
        row_cells = table.add_row().cells
        for i, col_name in enumerate(df.columns):
            p = row_cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            format_docx_runs(p, _table_cell_text(row[col_name]), font_size=font_size)


def add_table_caption(doc: Document, text: str):
    """Bold caption placed immediately above a Word table."""
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(10)
    paragraph.paragraph_format.space_after = Pt(4)
    format_docx_runs(paragraph, text, bold=True, font_size=11)
    return paragraph


def add_figure_caption(doc: Document, text: str):
    """Centered caption placed immediately below a Word figure."""
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(4)
    paragraph.paragraph_format.space_after = Pt(12)
    format_docx_runs(paragraph, text, font_size=10)
    return paragraph


class ReportCaptions:
    """Sequential Πίνακας / Διάγραμμα numbering for one lab report."""

    def __init__(self) -> None:
        self.table_n = 0
        self.figure_n = 0

    def table(self, doc: Document, title: str):
        self.table_n += 1
        return add_table_caption(doc, f"Πίνακας {self.table_n}: {title}")

    def figure(self, doc: Document, title: str):
        self.figure_n += 1
        return add_figure_caption(doc, f"Διάγραμμα {self.figure_n}: {title}")


def create_lab_document(title: str) -> Document:
    """Create a new Word document with Calibri 11pt and a centered level-0 heading."""
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)
    h_main = doc.add_heading("", level=0)
    h_main.alignment = WD_ALIGN_PARAGRAPH.CENTER
    format_docx_runs(h_main, title)
    return doc
