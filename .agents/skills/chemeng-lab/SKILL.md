---
name: chemeng-lab
description: Build or update Chemical Engineering laboratory modules, calculations, matplotlib plots, and Word (.docx) reports following course standards.
---

# Chemical Engineering Lab Module & Report Standard

1. **Architecture:**
   - Calculation & report logic in `labs/lab<N>_<slug>.py` as a self-contained class.
   - Streamlit UI inputs, tables, and charts in `views/lab<N>_ui.py`.
   - Expose `validate_physical_bounds() -> list[str]`, `get_summary_for_ai() -> dict`, and `generate_docx() -> io.BytesIO`.

2. **Word Report (`.docx`) Rules:**
   - Use `create_lab_document()` and `add_styled_table()` from `utils/docx_helpers.py`.
   - Strictly exclude theoretical background introductions, student names, and AI-generated commentary from `.docx`.
   - Main body: raw data tables, 1 full representative calculation per section (`Formula = Numerical Substitution = Result` with units), summary result tables, and high-DPI (`180 dpi`) plots with visible experimental data points.
   - Appendix (`Παράρτημα`): full step-by-step calculations (`Formula = Substitution = Result`) for all remaining measurements.