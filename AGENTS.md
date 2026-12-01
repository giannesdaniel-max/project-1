# Project Rules — ChemEng Lab App

## Protected Modules (Do NOT alter formulas or constants unless requested)
- `labs/lab2_boiling_condensation.py`: NIST R-141b table, Rohsenow, CHF, U-coil, H655 limits (`T_s <= 160 °C`, `P_gauge <= 220 kPa`).
- `labs/lab3_*.py`, `labs/lab5_*.py`, `labs/lab7_*.py`: Verified thermodynamic/transport calculations.
- `utils/docx_helpers.py` & `utils/ai_reviewer.py`: Shared Word styling and Gemini API wrapper.

## Mandatory Engineering & Code Standards
- Always use SI units in calculations (`Pa`, `K`, `m`, `m³/s`, `W`) and convert explicitly from raw readings.
- Include `validate_physical_bounds()` in every lab class to catch sensor/unit inconsistencies before calculation.
- Always call `plt.close(fig)` immediately after saving a figure to `BytesIO` and after every `st.pyplot(fig)` call (via a `_render_fig` helper) to prevent RAM leaks on Streamlit Cloud.
- Never hardcode API keys or read `.env` directly inside `labs/` or `views/`.
- Keep `app.py` minimal (<100 lines); place per-lab Streamlit UI inside `views/` and preserve the Legal Framework / Terms of Use & GDPR disclaimer on the home page of `app.py`.
- Initialize all lab UIs (`views/lab*_ui.py`) with zero experimental values (`0.0`, keeping only geometry/environment constants and row/sieve labels) plus an optional `st.expander("Δοκιμή με ενδεικτικά δεδομένα")`, and guard all `labs/` calculation classes against zero/empty data without raising `ZeroDivisionError`, `ValueError`, or `RuntimeWarning`.
- Return a plain Python `dict` (never `json.dumps(...)`) in the `"summary"` field passed to `app.py` / `review_lab_results()`, so `sanitize_ai_payload()` does not filter it.
- Use clean Unicode subscripts/superscripts in all UI labels (`views/lab*_ui.py`) while keeping internal DataFrame keys compatible with `labs/`.
- Format all `.docx` reports using real Word subscript/superscript runs via `utils/docx_helpers.py` (`format_docx_runs`, `add_formatted_paragraph`, `add_formatted_heading`, `add_styled_table`) without raw `_` or `^` characters.
- Synchronize repeated input fields within a lab (such as `P_gauge` across sections in Lab 2) via `st.session_state` and `on_change` callbacks as a single source of truth.