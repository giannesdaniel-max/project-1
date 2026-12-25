import pandas as pd
import streamlit as st

from labs.lab7_heat_transfer import HeatTransferFinalReport
from views.ui_common import (
    empty_state,
    kpi_row,
    lab_header,
    measurement_session_bar,
    render_fig,
    sample_data_bar,
    section_title,
    warnings_block,
)


_LAB7_TABLE_SPECS = {
    "meas": {
        "label": "Πειραματικές μετρήσεις",
        "columns": [
            "Σειρά Πειράματος",
            "V (Volt)",
            "ΔP (mmH2O)",
            "Ta (°C)",
            "Ts (°C)",
            "ν (10⁻⁶ m²/s)",
            "k (W/m·K)",
            "N_Pr",
        ],
        "text_columns": ["Σειρά Πειράματος"],
    },
}


def _zero_lab7_df() -> pd.DataFrame:
    s_re = HeatTransferFinalReport.SERIES_CONST_RE
    s_v = HeatTransferFinalReport.SERIES_CONST_V
    return pd.DataFrame(
        [
            {"Σειρά Πειράματος": s_re, "V (Volt)": 0.0, "ΔP (mmH2O)": 0.0, "Ta (°C)": 0.0, "Ts (°C)": 0.0, "ν (10⁻⁶ m²/s)": 0.0, "k (W/m·K)": 0.0, "N_Pr": 0.0}
            for _ in range(4)
        ]
        + [
            {"Σειρά Πειράματος": s_v, "V (Volt)": 0.0, "ΔP (mmH2O)": 0.0, "Ta (°C)": 0.0, "Ts (°C)": 0.0, "ν (10⁻⁶ m²/s)": 0.0, "k (W/m·K)": 0.0, "N_Pr": 0.0}
            for _ in range(4)
        ]
    )


def _sample_lab7_df() -> pd.DataFrame:
    s_re = HeatTransferFinalReport.SERIES_CONST_RE
    s_v = HeatTransferFinalReport.SERIES_CONST_V
    return pd.DataFrame(
        [
            {"Σειρά Πειράματος": s_re, "V (Volt)": 10.0, "ΔP (mmH2O)": 3.0, "Ta (°C)": 24.2, "Ts (°C)": 28.6, "ν (10⁻⁶ m²/s)": 0.0, "k (W/m·K)": 0.0, "N_Pr": 0.0},
            {"Σειρά Πειράματος": s_re, "V (Volt)": 20.0, "ΔP (mmH2O)": 3.0, "Ta (°C)": 24.7, "Ts (°C)": 44.3, "ν (10⁻⁶ m²/s)": 0.0, "k (W/m·K)": 0.0, "N_Pr": 0.0},
            {"Σειρά Πειράματος": s_re, "V (Volt)": 30.0, "ΔP (mmH2O)": 3.0, "Ta (°C)": 25.7, "Ts (°C)": 71.7, "ν (10⁻⁶ m²/s)": 0.0, "k (W/m·K)": 0.0, "N_Pr": 0.0},
            {"Σειρά Πειράματος": s_re, "V (Volt)": 40.0, "ΔP (mmH2O)": 3.0, "Ta (°C)": 26.0, "Ts (°C)": 97.9, "ν (10⁻⁶ m²/s)": 0.0, "k (W/m·K)": 0.0, "N_Pr": 0.0},
            {"Σειρά Πειράματος": s_v,  "V (Volt)": 30.0, "ΔP (mmH2O)": 3.0, "Ta (°C)": 25.7, "Ts (°C)": 71.7, "ν (10⁻⁶ m²/s)": 0.0, "k (W/m·K)": 0.0, "N_Pr": 0.0},
            {"Σειρά Πειράματος": s_v,  "V (Volt)": 30.0, "ΔP (mmH2O)": 5.0, "Ta (°C)": 26.6, "Ts (°C)": 68.7, "ν (10⁻⁶ m²/s)": 0.0, "k (W/m·K)": 0.0, "N_Pr": 0.0},
            {"Σειρά Πειράματος": s_v,  "V (Volt)": 30.0, "ΔP (mmH2O)": 7.0, "Ta (°C)": 26.7, "Ts (°C)": 65.8, "ν (10⁻⁶ m²/s)": 0.0, "k (W/m·K)": 0.0, "N_Pr": 0.0},
            {"Σειρά Πειράματος": s_v,  "V (Volt)": 30.0, "ΔP (mmH2O)": 7.5, "Ta (°C)": 26.8, "Ts (°C)": 66.1, "ν (10⁻⁶ m²/s)": 0.0, "k (W/m·K)": 0.0, "N_Pr": 0.0},
        ]
    )


def measurement_step_latex(rep: HeatTransferFinalReport, r: pd.Series) -> list[str]:
    """On-screen steps i–vii. The Word export keeps its own equation writer."""
    return [
        r"\text{i. } \dot{Q} = \frac{V^2}{R} = " + f"{r['Q (W)']:.3f}" + r"\text{ W}",
        r"\text{ii. } \Phi = \frac{\dot{Q}}{A} = " + f"{r['Φ (W/m²)']:.3f}" + r"\text{ W/m}^2 \quad (A = " + f"{rep.A:.6f}" + r"\text{ m}^2)",
        r"\text{iii. } T_s - T_a = " + f"{r['Ts - Ta (°C)']:.1f}" + r"\;^\circ\text{C}",
        r"\text{iv. } u = 74.294\sqrt{\frac{(T_a + 273.15)\Delta P}{p}} = " + f"{r['U (m/s)']:.3f}" + r"\text{ m/s}",
        r"\text{v. } N_{Re} = \frac{u D}{\nu} = " + f"{r['N_Re']:.0f}",
        r"\text{vi. } h_{\pi\epsilon\iota\rho} = \frac{\dot{Q}}{A(T_s - T_a)} = " + f"{r['h_πειρ (W/m² °C)']:.3f}" + r"\text{ W/(m}^2\cdot^\circ\text{C)}",
        r"\text{vii. } h_{\theta\epsilon\omega\rho} = \frac{N_{Nu} k}{D} = " + f"{r['h_θεωρ (W/m² °C)']:.3f}" + r"\text{ W/(m}^2\cdot^\circ\text{C)} \quad (N_{Nu} = " + f"{r['N_Nu']:.3f})",
    ]


def _show_measurement_steps(rep: HeatTransferFinalReport, r: pd.Series) -> None:
    for expr in measurement_step_latex(rep, r):
        st.latex(expr)


_CALC_ERRORS = (ValueError, KeyError, TypeError, ZeroDivisionError)


def render():
    lab_header("7", "Συντελεστής μεταφοράς θερμότητας", "Κύλινδρος σε εγκάρσια ροή αέρα")

    if "lab7_meas_df" not in st.session_state:
        st.session_state["lab7_meas_df"] = _zero_lab7_df()

    if sample_data_bar("l7_load_sample"):
        st.session_state["lab7_meas_df"] = _sample_lab7_df()
        st.session_state.pop("lab7_meas_ed", None)
        st.session_state.lab7_out = None
        st.session_state.lab7_ai_review = None
        st.rerun()

    with st.expander("1. Σταθερές Διάταξης", expanded=True):
        c1, c2, c3, c4 = st.columns(4)
        D_mm = c1.number_input("Διάμετρος κυλίνδρου D (mm)", value=15.8, min_value=0.1, max_value=500.0, step=0.1)
        L_mm = c2.number_input("Μήκος κυλίνδρου L (mm)", value=62.5, min_value=0.1, max_value=2000.0, step=0.1)
        R_ohm = c3.number_input("Αντίσταση R (Ω)", value=66.0, min_value=0.1, max_value=100000.0, step=0.5)
        p_amb = c4.number_input("Πίεση περιβάλλοντος p (Pa)", value=101325.0, min_value=50000.0, max_value=500000.0, step=100.0)
        rep_meas_num = st.number_input("Αντιπροσωπευτικό πείραμα (#)", value=1, min_value=1, max_value=50, step=1)

    section_title("2. Πειραματικές μετρήσεις")
    st.caption(
        "Συμπλήρωσε τα 4 μετρούμενα μεγέθη (V, ΔP, Tₐ, Tₛ) και όρισε τη σειρά πειράματος. "
        "Οι στήλες ν, k και Nₚᵣ είναι προαιρετικές (0.0 = αυτόματος υπολογισμός σε 1 atm)."
    )

    s_re = HeatTransferFinalReport.SERIES_CONST_RE
    s_v = HeatTransferFinalReport.SERIES_CONST_V

    edited_lab7 = st.data_editor(
        st.session_state["lab7_meas_df"],
        num_rows="dynamic",
        use_container_width=True,
        column_config={
            "Σειρά Πειράματος": st.column_config.SelectboxColumn(
                "Σειρά Πειράματος",
                options=[s_re, s_v],
                required=True,
            ),
            "ΔP (mmH2O)": st.column_config.NumberColumn("ΔP (mmH₂O)", format="%.2f"),
            "Ta (°C)": st.column_config.NumberColumn("Tₐ (°C)", format="%.1f"),
            "Ts (°C)": st.column_config.NumberColumn("Tₛ (°C)", format="%.1f"),
            "N_Pr": st.column_config.NumberColumn("Nₚᵣ", format="%.3f"),
        },
        key="lab7_meas_ed",
    )

    loaded_tables = measurement_session_bar(
        lab_key="lab7",
        tables={"meas": edited_lab7},
        specs=_LAB7_TABLE_SPECS,
    )
    if loaded_tables is not None:
        st.session_state["lab7_meas_df"] = loaded_tables["meas"]
        st.session_state.pop("lab7_meas_ed", None)
        st.session_state.lab7_out = None
        st.session_state.lab7_ai_review = None
        st.rerun()

    if st.button("Εκτέλεση Υπολογισμών (Άσκηση 7)", type="primary", use_container_width=True):
        st.session_state.lab7_ai_review = None
        constants7 = {
            "D_mm": D_mm, "L_mm": L_mm, "R_ohm": R_ohm,
            "p_amb": p_amb, "rep_meas_num": rep_meas_num,
        }
        try:
            rep7 = HeatTransferFinalReport(constants7, edited_lab7)
            res7_df = rep7.calculate()
            if res7_df.empty:
                st.session_state.lab7_out = None
            else:
                st.session_state.lab7_out = {
                    "report": rep7,
                    "res_df": res7_df,
                    "summary": rep7.summary,
                    "docx_bytes": rep7.generate_docx().getvalue(),
                }
        except _CALC_ERRORS as exc:
            st.session_state.lab7_out = None
            st.error(f"Σφάλμα κατά την επεξεργασία των δεδομένων: {exc}")
            return None

    if st.session_state.lab7_out is None:
        empty_state("Εισάγετε τις πειραματικές σας μετρήσεις στους παραπάνω πίνακες για να εκτελεστούν οι υπολογισμοί.")
        return None

    out7 = st.session_state.lab7_out
    s7 = out7["summary"]
    res7_df = out7["res_df"]
    rep7 = out7["report"]

    warnings_block(rep7.validate_physical_bounds())

    st.divider()
    section_title("Αποτελέσματα")

    kpi_row([
        {"label": "Μέσος h πειρ.", "value": f"{s7['h_exp_mean']:.2f} W/m²·°C"},
        {"label": "Μέσος h θεωρ.", "value": f"{s7['h_th_mean']:.2f} W/m²·°C", "delta": f"{s7['err_mean_pct']:.2f}% μέση απόκλιση"},
        {"label": "Επιφάνεια A", "value": f"{s7['A_m2']:.6f} m²"},
        {"label": "Εύρος NRe", "value": f"{s7['Re_min']:.0f} – {s7['Re_max']:.0f}"},
    ])

    tab1, tab2, tab3, tab4 = st.tabs([
        "Υπολογισμοί",
        "Διαγράμματα",
        "Πίνακες αποτελεσμάτων",
        "Παράρτημα",
    ])

    with tab1:
        r_rep = res7_df[res7_df["Αριθμός πειράματος"] == rep7.rep_idx].iloc[0]
        st.write(f"#### Αντιπροσωπευτικό Πείραμα #{rep7.rep_idx} ({r_rep['Σειρά Πειράματος']})")
        _show_measurement_steps(rep7, r_rep)

    with tab2:
        fig1, fig2 = rep7.generate_plots()
        c_p1, c_p2 = st.columns(2)
        with c_p1:
            render_fig(fig1)
        with c_p2:
            render_fig(fig2)

    with tab3:
        cols_res = ["Αριθμός πειράματος", "Q (W)", "Φ (W/m²)", "Ts - Ta (°C)", "U (m/s)", "N_Re", "h_πειρ (W/m² °C)", "h_θεωρ (W/m² °C)"]
        st.dataframe(res7_df[cols_res], use_container_width=True, hide_index=True)

    with tab4:
        for _, r in res7_df[res7_df["Αριθμός πειράματος"] != rep7.rep_idx].iterrows():
            with st.expander(f"Πείραμα #{int(r['Αριθμός πειράματος'])} ({r['Σειρά Πειράματος']})"):
                _show_measurement_steps(rep7, r)

    return {
        "lab_key": "lab7",
        "lab_title": "Άσκηση 7: Συντελεστής Μεταφοράς Θερμότητας",
        "file_name": "Askisi_7_Syntelestis_Metaforas_Thermotitas.docx",
        "docx_bytes": out7["docx_bytes"],
        "summary": rep7.get_summary_for_ai(),
    }
