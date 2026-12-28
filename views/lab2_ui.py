import pandas as pd
import streamlit as st

from labs.lab2_boiling_condensation import BoilingCondensationLab
from utils.security import dataframe_row_limit_errors
from views.ui_common import (
    empty_state,
    kpi_row,
    lab_header,
    bump_editor_nonce,
    editor_widget_key,
    measurement_session_bar,
    render_fig,
    sample_data_bar,
    section_title,
    warnings_block,
)


_LAB2_TABLE_SPECS = {
    "boil": {
        "label": "Καμπύλη βρασμού",
        "columns": ["Q_W", "T_liquid_C", "T_s_C"],
    },
    "sat": {
        "label": "Καμπύλη κορεσμού",
        "columns": ["P_gauge_kPa", "T_liquid_C"],
    },
}


def _zero_boil_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Q_W": [0.0] * 5,
            "T_liquid_C": [0.0] * 5,
            "T_s_C": [0.0] * 5,
        }
    )


def _zero_sat_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "P_gauge_kPa": [0.0] * 5,
            "T_liquid_C": [0.0] * 5,
        }
    )


def _sample_boil_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Q_W": [105.0, 134.0, 169.0, 207.0, 240.0, 282.0, 300.0],
            "T_liquid_C": [39.0] * 7,
            "T_s_C": [55.0, 56.1, 57.8, 59.0, 61.5, 66.9, 67.8],
        }
    )


def _sample_sat_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "P_gauge_kPa": [30.0, -15.0, -5.0, 10.0, 22.0],
            "T_liquid_C": [39.0, 25.0, 29.0, 34.0, 37.0],
        }
    )


def _has_valid_data(
    boil_df: pd.DataFrame,
    sat_df: pd.DataFrame,
    q_crit_watt: float,
    cond_q_watt: float,
    cond_m_w: float,
) -> bool:
    boil_num = boil_df.apply(pd.to_numeric, errors="coerce").fillna(0.0)
    sat_num = sat_df.apply(pd.to_numeric, errors="coerce").fillna(0.0)
    has_boil = not boil_num.empty and ((boil_num["Q_W"] > 0).any() or (boil_num["T_s_C"] != 0).any())
    has_sat = not sat_num.empty and ((sat_num["P_gauge_kPa"] != 0).any() or (sat_num["T_liquid_C"] != 0).any())
    has_cond = cond_q_watt > 0 or cond_m_w > 0
    return bool(has_boil or has_sat or has_cond or q_crit_watt > 0)


def _parse_chf_pressures(text: str) -> tuple[list[float], list[str]]:
    """Split the comma-separated CHF field into numeric pressures and skipped tokens."""
    pressures: list[float] = []
    skipped: list[str] = []
    for tok in str(text).split(","):
        tok = tok.strip()
        if not tok:
            continue
        try:
            pressures.append(float(tok))
        except ValueError:
            skipped.append(tok)
    return pressures, skipped


def _sync_l2_p_gauge() -> None:
    """Συγχρονίζει την Pₘₐₙ της Ενότητας 1 με την Pₘₐₙ της Ενότητας 4."""
    st.session_state["l2_cp"] = st.session_state["l2_eq_p"]


def render():
    lab_header(
        "2",
        "Βρασμός και συμπύκνωση",
        "R-141b στη συσκευή H655: καμπύλη βρασμού, κρίσιμη ροή και συμπύκνωση.",
    )

    defaults_num = {
        "l2_eq_p": 0.0,
        "l2_eq_tl": 0.0,
        "l2_eq_tv": 0.0,
        "l2_eq_pb": 1013.25,
        "l2_p1_g": 0.0,
        "l2_q_crit": 0.0,
        "l2_q_fb": 0.0,
        "l2_q_film": 0.0,
        "l2_chf_p": "",
        "l2_cp": 0.0,
        "l2_cq": 0.0,
        "l2_cti": 0.0,
        "l2_cto": 0.0,
        "l2_ctv": 0.0,
        "l2_ctl": 0.0,
        "l2_cmw": 0.0,
    }
    for k, v in defaults_num.items():
        if k not in st.session_state:
            st.session_state[k] = v

    if "lab2_boil_df" not in st.session_state:
        st.session_state["lab2_boil_df"] = _zero_boil_df()
    if "lab2_sat_df" not in st.session_state:
        st.session_state["lab2_sat_df"] = _zero_sat_df()

    if sample_data_bar("l2_load_sample"):
            sample_vals = {
                "l2_eq_p": -15.0,
                "l2_eq_tl": 23.0,
                "l2_eq_tv": 23.0,
                "l2_eq_pb": 1022.0,
                "l2_p1_g": 30.0,
                "l2_q_crit": 300.0,
                "l2_q_fb": 31.0,
                "l2_q_film": 301.0,
                "l2_chf_p": "60.0, 100.0, 140.0, 180.0, 240.0, 300.0",
                "l2_cp": 19.0,
                "l2_cq": 250.0,
                "l2_cti": 17.0,
                "l2_cto": 31.0,
                "l2_ctv": 36.0,
                "l2_ctl": 36.0,
                "l2_cmw": 4.0,
            }
            for k, v in sample_vals.items():
                st.session_state[k] = v
            st.session_state["lab2_boil_df"] = _sample_boil_df()
            st.session_state["lab2_sat_df"] = _sample_sat_df()
            st.session_state.pop(editor_widget_key("lab2", "lab2_boil_ed"), None)
            st.session_state.pop(editor_widget_key("lab2", "lab2_sat_ed"), None)
            bump_editor_nonce("lab2")
            st.session_state.lab2_out = None
            st.session_state.lab2_ai_review = None
            st.session_state["lab2_calc_error"] = None
            st.session_state["l2_chf_skipped"] = []
            st.rerun()

    with st.expander("1. Αρχική Κατάσταση Ισορροπίας & Πιέσεις CHF", expanded=True):
        c1, c2, c3, c4 = st.columns(4)
        eq_p_gauge = c1.number_input("Πίεση μαν. ισορροπίας Pₘₐₙ (kPa)", step=0.5, max_value=5000.0, key="l2_eq_p", on_change=_sync_l2_p_gauge)
        eq_t_liq = c2.number_input("Θερμ. υγρού Tᵤᵧᵣ (°C)", step=0.5, max_value=2000.0, key="l2_eq_tl")
        eq_t_vap = c3.number_input("Θερμ. ατμού Tₐₜₘ (°C)", step=0.5, max_value=2000.0, key="l2_eq_tv")
        eq_p_barom = c4.number_input("Βαρομετρική πίεση Pₐₜₘ (hPa)", min_value=500.0, max_value=2000.0, step=1.0, key="l2_eq_pb")

        c5, c6, c7, c8 = st.columns(4)
        p1_gauge_kpa = c5.number_input("Πίεση βρασμού P₁,ₘₐₙ (kPa)", step=1.0, max_value=5000.0, key="l2_p1_g")
        q_crit_watt = c6.number_input("Κρίσιμη ισχύς Q̇𝒸ᵣᵢₜ (W)", min_value=0.0, max_value=1_000_000.0, step=5.0, key="l2_q_crit")
        q_first_bubble_w = c7.number_input("Ισχύς 1ης φυσαλίδας (W)", min_value=0.0, max_value=1_000_000.0, step=1.0, key="l2_q_fb")
        q_film_boiling_w = c8.number_input("Ισχύς μετάβασης σε βρασμό υμένα (W)", min_value=0.0, max_value=1_000_000.0, step=1.0, key="l2_q_film")
        chf_p_str = st.text_input(
            "Πιέσεις κορεσμού για q̇ₘₐₓ (kPa, διαχωρισμένες με κόμμα)",
            key="l2_chf_p",
        )

    col_boil, col_sat = st.columns([1.25, 1.0])
    with col_boil:
        section_title("2. Μετρήσεις καμπύλης βρασμού")
        edited_boil = st.data_editor(
            st.session_state["lab2_boil_df"],
            num_rows="dynamic",
            use_container_width=True,
            column_config={
                "Q_W": st.column_config.NumberColumn("Q̇ (W)", format="%.1f"),
                "T_liquid_C": st.column_config.NumberColumn("Tᵤᵧᵣ (°C)", format="%.1f"),
                "T_s_C": st.column_config.NumberColumn("Tₛ (°C)", format="%.1f"),
            },
            key=editor_widget_key("lab2", "lab2_boil_ed"),
        )

    with col_sat:
        section_title("3. Μετρήσεις καμπύλης κορεσμού")
        edited_sat = st.data_editor(
            st.session_state["lab2_sat_df"],
            num_rows="dynamic",
            use_container_width=True,
            column_config={
                "P_gauge_kPa": st.column_config.NumberColumn("Pₘₐₙ (kPa)", format="%.1f"),
                "T_liquid_C": st.column_config.NumberColumn("Tᵤᵧᵣ (°C)", format="%.1f"),
            },
            key=editor_widget_key("lab2", "lab2_sat_ed"),
        )

    with st.expander("4. Μετρήσεις Συμπύκνωσης", expanded=True):
        sc1, sc2, sc3, sc4 = st.columns(4)
        cond_p_gauge = sc1.number_input("Pₘₐₙ (kPa)", step=0.5, max_value=5000.0, key="l2_cp")
        cond_q_watt = sc2.number_input("Q̇ₑ (W)", min_value=0.0, max_value=1_000_000.0, step=5.0, key="l2_cq")
        cond_t_in = sc3.number_input("tᵢₙ,w (°C)", step=0.5, max_value=2000.0, key="l2_cti")
        cond_t_out = sc4.number_input("tₒᵤₜ,w (°C)", step=0.5, max_value=2000.0, key="l2_cto")
        sc5, sc6, sc7 = st.columns(3)
        cond_t_vap = sc5.number_input("Tₐₜₘ (°C)", step=0.5, max_value=2000.0, key="l2_ctv")
        cond_t_liq = sc6.number_input("Tᵤᵧᵣ (°C)", step=0.5, max_value=2000.0, key="l2_ctl")
        cond_m_w = sc7.number_input("ṁw (g/s)", min_value=0.0, max_value=100_000.0, step=0.1, key="l2_cmw")

    loaded_tables = measurement_session_bar(
        lab_key="lab2",
        tables={"boil": edited_boil, "sat": edited_sat},
        specs=_LAB2_TABLE_SPECS,
    )
    if loaded_tables is not None:
        st.session_state["lab2_boil_df"] = loaded_tables["boil"]
        st.session_state["lab2_sat_df"] = loaded_tables["sat"]
        st.session_state.pop(editor_widget_key("lab2", "lab2_boil_ed"), None)
        st.session_state.pop(editor_widget_key("lab2", "lab2_sat_ed"), None)
        bump_editor_nonce("lab2")
        st.session_state.lab2_out = None
        st.session_state.lab2_ai_review = None
        st.session_state["lab2_calc_error"] = None
        st.rerun()

    if st.button("Εκτέλεση Υπολογισμών (Άσκηση 2)", type="primary", use_container_width=True):
        st.session_state.lab2_ai_review = None
        chf_pressures, skipped_chf = _parse_chf_pressures(chf_p_str)
        st.session_state["l2_chf_skipped"] = skipped_chf
        row_errors = dataframe_row_limit_errors(
            [
                (edited_boil, "Πίνακας Βρασμού"),
                (edited_sat, "Πίνακας Κορεσμού"),
            ]
        )
        if row_errors:
            st.session_state.lab2_out = None
            st.session_state["lab2_calc_error"] = row_errors
        elif not _has_valid_data(edited_boil, edited_sat, q_crit_watt, cond_q_watt, cond_m_w):
            st.session_state.lab2_out = None
            st.session_state["lab2_calc_error"] = None
        else:
            eq_data = {
                "p_gauge_kpa": eq_p_gauge,
                "t_liquid_c": eq_t_liq,
                "t_vapor_c": eq_t_vap,
                "p_barom_hpa": eq_p_barom,
                "q_first_bubble_w": q_first_bubble_w,
                "q_film_boiling_w": q_film_boiling_w,
            }
            cond_data = {
                "p_gauge_kpa": cond_p_gauge,
                "q_watt": cond_q_watt,
                "t_in_w": cond_t_in,
                "t_out_w": cond_t_out,
                "t_vapor": cond_t_vap,
                "t_liquid": cond_t_liq,
                "m_w_gs": cond_m_w,
            }
            try:
                lab2 = BoilingCondensationLab(
                    eq_data=eq_data,
                    boiling_df=edited_boil,
                    p1_gauge_kpa=p1_gauge_kpa,
                    q_crit_watt=q_crit_watt,
                    sat_df=edited_sat,
                    cond_data=cond_data,
                    chf_pressures_kpa=chf_pressures,
                )
                docx_bytes = lab2.generate_docx().getvalue()
            except (ValueError, KeyError, TypeError, ZeroDivisionError) as exc:
                st.session_state.lab2_out = None
                st.session_state["lab2_calc_error"] = (
                    f"Σφάλμα κατά την επεξεργασία των δεδομένων: {exc}"
                )
            else:
                st.session_state["lab2_calc_error"] = None
                st.session_state.lab2_out = {
                    "lab": lab2,
                    "docx_bytes": docx_bytes,
                }

    skipped_chf = st.session_state.get("l2_chf_skipped") or []
    if skipped_chf:
        st.warning(
            "Παραλείφθηκαν μη έγκυρες τιμές στο πεδίο πιέσεων κορεσμού για q̇ₘₐₓ: "
            + ", ".join(skipped_chf)
            + ". Εισάγετε μόνο αριθμούς διαχωρισμένους με κόμμα (π.χ. 60, 100, 140)."
        )

    calc_error = st.session_state.get("lab2_calc_error")
    if calc_error:
        for msg in calc_error if isinstance(calc_error, list) else [calc_error]:
            st.error(msg)
        return None

    if st.session_state.lab2_out is None:
        empty_state("Εισάγετε τις πειραματικές σας μετρήσεις για να εκτελεστούν οι υπολογισμοί.")
        return None

    out2 = st.session_state.lab2_out
    lab2 = out2["lab"]

    warnings_block(lab2.validate_physical_bounds())

    section_title("Αποτελέσματα")
    kpi_row(
        [
            ("Pₐᵦₛ ισορροπίας", f"{lab2.eq_res['p_abs']:.2f} kPa", f"{lab2.eq_res['err_pct']:.2f}% έναντι NIST"),
            ("CHF q̇ₘₐₓ (πειρ.)", f"{lab2.chf_res['q_crit_exp_kW_m2']:.2f} kW/m²", f"Θεωρ.: {lab2.chf_res['q_crit_th_kW_m2']:.2f} kW/m²"),
            ("Συμπύκνωση U", f"{lab2.cond_res['u_overall']:.2f} W/m²·K", f"ΔTₗₘ = {lab2.cond_res['dt_lm']:.2f} K"),
            ("Ισχύς νερού Q̇w", f"{lab2.cond_res['q_w']:.1f} W", f"Απώλειες: {lab2.cond_res['q_l']:.1f} W"),
        ]
    )

    t_plots, t_tables, t_cond_eq = st.tabs(["Διαγράμματα", "Πίνακες", "Ισορροπία και συμπύκνωση"])
    with t_plots:
        cp1, cp2 = st.columns(2)
        with cp1:
            render_fig(lab2.plot_boiling_curve)
        with cp2:
            render_fig(lab2.plot_htc_curve)
        cp3, cp4 = st.columns(2)
        with cp3:
            render_fig(lab2.plot_chf_vs_pressure)
        with cp4:
            render_fig(lab2.plot_saturation_curve)

    with t_tables:
        st.write("**Καμπύλη Βρασμού**")
        st.dataframe(lab2.boiling_res_df, use_container_width=True, hide_index=True)
        st.write("**Επίδραση Πίεσης στην Κρίσιμη Θερμική Ροή (CHF)**")
        st.dataframe(lab2.chf_vs_p_df, use_container_width=True, hide_index=True)
        st.write("**Καμπύλη Κορεσμού (Πειραματική vs NIST)**")
        st.dataframe(lab2.sat_res_df, use_container_width=True, hide_index=True)

    with t_cond_eq:
        st.write("**Αρχική Κατάσταση Ισορροπίας**")
        st.dataframe(pd.DataFrame([lab2.eq_res]), use_container_width=True, hide_index=True)
        st.write("**Συμπύκνωση & Ολικός Συντελεστής U**")
        st.dataframe(pd.DataFrame([lab2.cond_res]), use_container_width=True, hide_index=True)

    return {
        "lab_key": "lab2",
        "lab_title": "Άσκηση 2: Βρασμός & Συμπύκνωση",
        "file_name": "Askisi_2_Vrasmos_Sympyknosi.docx",
        "docx_bytes": out2["docx_bytes"],
        "summary": lab2.get_summary_for_ai(),
    }
