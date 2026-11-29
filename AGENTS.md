# Project Rules — ChemEng Lab App

## Protected Modules (Do NOT alter formulas or constants unless requested)
- `labs/lab2_boiling_condensation.py`: NIST R-141b table, Rohsenow, CHF, U-coil, H655 limits (`T_s <= 160 °C`, `P_gauge <= 220 kPa`).
- `labs/lab3_*.py`, `labs/lab5_*.py`, `labs/lab7_*.py`: Verified thermodynamic/transport calculations.
- `utils/docx_helpers.py` & `utils/ai_reviewer.py`: Shared Word styling and Gemini API wrapper.

## Mandatory Engineering & Code Standards
- Always use SI units in calculations (`Pa`, `K`, `m`, `m³/s`, `W`) and convert explicitly from raw readings.
- Include `validate_physical_bounds()` in every lab class to catch sensor/unit inconsistencies before calculation.
- Always call `plt.close(fig)` immediately after saving a figure to `BytesIO` to prevent RAM leaks on Streamlit Cloud.
- Never hardcode API keys or read `.env` directly inside `labs/` or `views/`.
- Keep `app.py` minimal (<100 lines); place per-lab Streamlit UI inside `views/`.