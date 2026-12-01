---
name: chemeng-lab
description: Build or update Chemical Engineering laboratory modules, calculations, matplotlib plots, and Word (.docx) reports following course standards.
---

# Chemical Engineering Lab Module & Report Standard

1. **Architecture:**
   - Calculation & report logic in `labs/lab<N>_<slug>.py` as a self-contained class.
   - Streamlit UI inputs, tables, and charts in `views/lab<N>_ui.py`.
   - Expose `validate_physical_bounds() -> list[str]`, `get_summary_for_ai() -> dict`, and `generate_docx() -> io.BytesIO`.
   - Initialize all lab UIs with zero experimental values (`0.0`, keeping only device geometry/environment constants and row/sieve labels) and provide a discreet `st.expander("Δοκιμή με ενδεικτικά δεδομένα")` loader.
   - Guard all calculation classes against zero/empty inputs (no `ZeroDivisionError`, `ValueError`, or `RuntimeWarning`), and disable `.docx` / AI review until valid measurements are entered.
   - Always call `plt.close(fig)` immediately after every `st.pyplot(fig)` (via `_render_fig`) and after saving a figure to `BytesIO`.
   - Return a plain Python `dict` (not `json.dumps()`) in `"summary"` for the AI reviewer.
   - Preserve the Legal Framework / Terms of Use & GDPR disclaimer on the home page of `app.py`.
   - Use clean Unicode subscripts/superscripts in all UI labels (`st.number_input`, headers, `column_config`), keeping internal DataFrame column keys compatible with `labs/`.
   - Synchronize repeated input fields within the same lab via `st.session_state` (`on_change` callbacks) as a single source of truth.

2. **Word Report (`.docx`) Rules:**
   - Use `create_lab_document()`, `add_styled_table()`, `add_formatted_paragraph()`, and `add_formatted_heading()` from `utils/docx_helpers.py` so all units, exponents, and subscripts render as real Word subscript/superscript runs (no raw `_` or `^`).
   - Strictly exclude theoretical background introductions, student names, and AI-generated commentary from `.docx`.
   - Main body: raw data tables, 1 full representative calculation per section (`Formula = Numerical Substitution = Result` with units), summary result tables, and high-DPI (`180 dpi`) plots with visible experimental data points.
   - Appendix (`Παράρτημα`): full step-by-step calculations (`Formula = Substitution = Result`) for all remaining measurements.