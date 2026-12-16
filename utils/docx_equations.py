"""Native Microsoft Word (OMML) equation utilities from LaTeX strings."""

from __future__ import annotations

import latex2mathml.converter
import mathml2omml
from docx.oxml import parse_xml
from lxml import etree

from utils.docx_helpers import format_docx_runs

_OMML_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
_WML_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def latex_to_omml(latex_str: str) -> str:
    """Convert a LaTeX math string into an OMML `<m:oMath>` XML string."""
    mathml_str = latex2mathml.converter.convert(latex_str.strip())
    return mathml2omml.convert(mathml_str)


def add_word_equation(doc_or_para, latex_str: str, inline: bool = False):
    """Insert a native Word OMML equation (`<m:oMathPara>` or `<m:oMath>`) from LaTeX.

    Args:
        doc_or_para: A `python-docx` `Document` (creates a new paragraph) or `Paragraph`.
        latex_str: LaTeX formula string (without surrounding `$` delimiters).
        inline: If `True`, appends `<m:oMath>` inline; if `False`, wraps in `<m:oMathPara>`.

    Returns:
        The target `Paragraph` containing the equation.
    """
    para = doc_or_para if hasattr(doc_or_para, "_p") else doc_or_para.add_paragraph()

    cleaned = (latex_str or "").strip()
    if not cleaned:
        return para

    try:
        omml_fragment = latex_to_omml(cleaned)
        if inline:
            xml_str = (
                f'<m:oMath xmlns:m="{_OMML_NS}" xmlns:w="{_WML_NS}">'
                f"{_strip_outer_omath(omml_fragment)}"
                "</m:oMath>"
            )
        else:
            xml_str = (
                f'<m:oMathPara xmlns:m="{_OMML_NS}" xmlns:w="{_WML_NS}">'
                '<m:oMathParaPr><m:jc m:val="center"/></m:oMathParaPr>'
                f"{omml_fragment}"
                "</m:oMathPara>"
            )

        omml_element = parse_xml(xml_str)
        # Validate XML structure via lxml round-trip before attaching to paragraph
        etree.fromstring(etree.tostring(omml_element))
        para._p.append(omml_element)
    except Exception:
        # Fallback to formatted text runs if an unsupported LaTeX construct appears
        format_docx_runs(para, cleaned)
    return para


def add_3stage_equation(
    doc,
    label: str,
    sym_latex: str,
    sub_latex: str,
    res_latex: str,
) -> None:
    """Add a label paragraph followed by 3 consecutive OMML equations (formula, substitution, result)."""
    p = doc.add_paragraph()
    format_docx_runs(p, label)
    add_word_equation(doc, sym_latex)
    add_word_equation(doc, sub_latex)
    add_word_equation(doc, res_latex)


def _strip_outer_omath(omml_fragment: str) -> str:
    """Strip outer `<m:oMath>...</m:oMath>` tags when building an inline `<m:oMath>`."""
    stripped = omml_fragment.strip()
    if stripped.startswith("<m:oMath>") and stripped.endswith("</m:oMath>"):
        return stripped[len("<m:oMath>") : -len("</m:oMath>")]
    return stripped
