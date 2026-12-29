import pandas as pd
import streamlit as st

from labs.lab5_heat_exchanger import HeatExchangerFinalReport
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


_LAB5_TABLE_SPECS = {
    "trans": {
        "label": "Μεταβατική κατάσταση",
        "columns": ["Χρόνος (min)", "T1 (°C)", "T2 (°C)", "T3 (°C)", "T4 (°C)"],
    },
    "steady": {
        "label": "Μόνιμη κατάσταση",
        "columns": [
            "Thot,in (°C)",
            "Thot,out (°C)",
            "Tcold,in (°C)",
            "Tcold,out (°C)",
            "Qhot (L/hr)",
            "Qcold (L/hr)",
            "ΔPt,exp (bar)",
            "ΔPs,exp (bar)",
            "W (kW)",
            "FG_manual",
            "jHt_manual",
            "jHs_manual",
            "ft_manual",
            "fs_manual",
        ],
    },
}


def _zero_trans_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"Χρόνος (min)": i, "T1 (°C)": 0.0, "T2 (°C)": 0.0, "T3 (°C)": 0.0, "T4 (°C)": 0.0}
            for i in range(5)
        ]
    )


def _zero_steady_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Thot,in (°C)": 0.0, "Thot,out (°C)": 0.0,
                "Tcold,in (°C)": 0.0, "Tcold,out (°C)": 0.0,
                "Qhot (L/hr)": 0.0, "Qcold (L/hr)": 0.0,
                "ΔPt,exp (bar)": 0.0, "ΔPs,exp (bar)": 0.0, "W (kW)": 0.0,
                "FG_manual": 0.0, "jHt_manual": 0.0, "jHs_manual": 0.0,
                "ft_manual": 0.0, "fs_manual": 0.0,
            }
        ]
    )


def _sample_trans_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"Χρόνος (min)": 0,  "T1 (°C)": 17.2, "T2 (°C)": 17.4, "T3 (°C)": 17.3, "T4 (°C)": 17.4},
            {"Χρόνος (min)": 1,  "T1 (°C)": 17.2, "T2 (°C)": 17.6, "T3 (°C)": 42.2, "T4 (°C)": 21.3},
            {"Χρόνος (min)": 2,  "T1 (°C)": 17.2, "T2 (°C)": 19.0, "T3 (°C)": 43.3, "T4 (°C)": 28.0},
            {"Χρόνος (min)": 3,  "T1 (°C)": 17.2, "T2 (°C)": 20.7, "T3 (°C)": 43.8, "T4 (°C)": 31.1},
            {"Χρόνος (min)": 4,  "T1 (°C)": 17.2, "T2 (°C)": 21.4, "T3 (°C)": 44.5, "T4 (°C)": 32.4},
            {"Χρόνος (min)": 5,  "T1 (°C)": 17.2, "T2 (°C)": 21.8, "T3 (°C)": 44.7, "T4 (°C)": 33.3},
            {"Χρόνος (min)": 6,  "T1 (°C)": 17.2, "T2 (°C)": 22.2, "T3 (°C)": 45.6, "T4 (°C)": 33.8},
            {"Χρόνος (min)": 7,  "T1 (°C)": 17.2, "T2 (°C)": 22.2, "T3 (°C)": 45.2, "T4 (°C)": 34.1},
            {"Χρόνος (min)": 8,  "T1 (°C)": 17.2, "T2 (°C)": 22.7, "T3 (°C)": 44.9, "T4 (°C)": 34.2},
            {"Χρόνος (min)": 9,  "T1 (°C)": 17.2, "T2 (°C)": 22.4, "T3 (°C)": 44.9, "T4 (°C)": 34.2},
            {"Χρόνος (min)": 10, "T1 (°C)": 17.2, "T2 (°C)": 22.4, "T3 (°C)": 44.9, "T4 (°C)": 34.2},
            {"Χρόνος (min)": 11, "T1 (°C)": 17.1, "T2 (°C)": 22.3, "T3 (°C)": 45.6, "T4 (°C)": 34.2},
            {"Χρόνος (min)": 12, "T1 (°C)": 17.1, "T2 (°C)": 22.3, "T3 (°C)": 45.8, "T4 (°C)": 34.3},
            {"Χρόνος (min)": 13, "T1 (°C)": 17.1, "T2 (°C)": 22.4, "T3 (°C)": 45.8, "T4 (°C)": 34.5},
        ]
    )


def _sample_steady_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Thot,in (°C)": 45.8, "Thot,out (°C)": 34.5,
                "Tcold,in (°C)": 17.1, "Tcold,out (°C)": 22.4,
                "Qhot (L/hr)": 300.0, "Qcold (L/hr)": 600.0,
                "ΔPt,exp (bar)": 1.93, "ΔPs,exp (bar)": 0.56, "W (kW)": 7.2,
                "FG_manual": 0.0, "jHt_manual": 0.0, "jHs_manual": 0.0,
                "ft_manual": 0.0, "fs_manual": 0.0,
            }
        ]
    )


def render():
    lab_header("5", "Εναλλάκτης θερμότητας", "Κέλυφος-αυλοί 1-2, μεταβατική και μόνιμη κατάσταση.")

    if "lab5_trans_df" not in st.session_state:
        st.session_state["lab5_trans_df"] = _zero_trans_df()
    if "lab5_steady_df" not in st.session_state:
        st.session_state["lab5_steady_df"] = _zero_steady_df()

    if sample_data_bar("l5_load_sample"):
            st.session_state["lab5_trans_df"] = _sample_trans_df()
            st.session_state["lab5_steady_df"] = _sample_steady_df()
            st.session_state.pop(editor_widget_key("lab5", "lab5_trans_ed"), None)
            st.session_state.pop(editor_widget_key("lab5", "lab5_steady_ed"), None)
            bump_editor_nonce("lab5")
            st.session_state.lab5_out = None
            st.session_state.lab5_ai_review = None
            st.session_state["lab5_calc_error"] = None
            st.rerun()

    with st.expander("1. Γεωμετρικές Σταθερές Εναλλάκτη", expanded=True):
        c1, c2, c3, c4 = st.columns(4)
        Ds_cm = c1.number_input("Εσωτερική διάμετρος κελύφους Dₛ (cm)", value=15.4, min_value=1.0, max_value=10000.0, step=0.1)
        B_cm = c2.number_input("Απόσταση ανακλαστήρων B (cm)", value=16.5, min_value=1.0, max_value=10000.0, step=0.1)
        n_baffle_spaces = c3.number_input("Διαστήματα ανακλαστήρων (N + 1)", value=6, min_value=1, max_value=10000, step=1)
        PT_cm = c4.number_input("Βήμα αυλών Pₜ (cm)", value=1.847, min_value=0.1, max_value=1000.0, step=0.01, format="%.3f")

        c5, c6, c7, c8 = st.columns(4)
        dti_cm = c5.number_input("Εσωτ. διάμετρος αυλών dₜ,ᵢ (cm)", value=1.02, min_value=0.1, max_value=1000.0, step=0.01)
        dto_cm = c6.number_input("Εξωτ. διάμετρος αυλών dₜ,ₒ (cm)", value=1.27, min_value=0.1, max_value=1000.0, step=0.01)
        k_wall_imp = c7.number_input("Αγωγιμότητα αυλών k (Btu/ft·hr·°F)", value=15.0, min_value=0.1, max_value=10000.0, step=0.5)
        pitch_type = c8.selectbox("Διάταξη αυλών", ["Τριγωνική (Triangular)", "Τετραγωνική (Square)"])

        c9, c10, c11, c12 = st.columns(4)
        n1 = c9.number_input("Πλήθος αυλών #1", value=4, min_value=0, max_value=10000, step=1)
        L1_cm = c10.number_input("Μήκος #1 (cm)", value=193.0, min_value=1.0, max_value=100000.0, step=1.0)
        n2 = c11.number_input("Πλήθος αυλών #2", value=5, min_value=0, max_value=10000, step=1)
        L2_cm = c12.number_input("Μήκος #2 (cm)", value=184.0, min_value=1.0, max_value=100000.0, step=1.0)
        c13, c14 = st.columns(2)
        n3 = c13.number_input("Πλήθος αυλών #3", value=6, min_value=0, max_value=10000, step=1)
        L3_cm = c14.number_input("Μήκος #3 (cm)", value=177.0, min_value=1.0, max_value=100000.0, step=1.0)

    col_tr, col_st = st.columns([1.1, 1.4])

    with col_tr:
        section_title("2Α. Μεταβατική κατάσταση")
        edited_trans = st.data_editor(
            st.session_state["lab5_trans_df"],
            num_rows="dynamic",
            use_container_width=True,
            column_config={
                "T1 (°C)": st.column_config.NumberColumn("T₁ (°C)", format="%.1f"),
                "T2 (°C)": st.column_config.NumberColumn("T₂ (°C)", format="%.1f"),
                "T3 (°C)": st.column_config.NumberColumn("T₃ (°C)", format="%.1f"),
                "T4 (°C)": st.column_config.NumberColumn("T₄ (°C)", format="%.1f"),
            },
            key=editor_widget_key("lab5", "lab5_trans_ed"),
        )

    with col_st:
        section_title("2Β. Μόνιμη κατάσταση")
        st.caption("Οι στήλες F_G, j_Ht, j_Hs, f_t, f_s είναι προαιρετικές (0.0 = αυτόματο Kern).")
        edited_steady = st.data_editor(
            st.session_state["lab5_steady_df"],
            num_rows="dynamic",
            use_container_width=True,
            column_config={
                "Thot,in (°C)": st.column_config.NumberColumn("Tₕₒₜ,ᵢₙ (°C)", format="%.1f"),
                "Thot,out (°C)": st.column_config.NumberColumn("Tₕₒₜ,ₒᵤₜ (°C)", format="%.1f"),
                "Tcold,in (°C)": st.column_config.NumberColumn("T𝒸ₒₗd,ᵢₙ (°C)", format="%.1f"),
                "Tcold,out (°C)": st.column_config.NumberColumn("T𝒸ₒₗd,ₒᵤₜ (°C)", format="%.1f"),
                "Qhot (L/hr)": st.column_config.NumberColumn("Q̇ₕₒₜ (L/hr)", format="%.1f"),
                "Qcold (L/hr)": st.column_config.NumberColumn("Q̇𝒸ₒₗd (L/hr)", format="%.1f"),
                "ΔPt,exp (bar)": st.column_config.NumberColumn("ΔPₜ,ₑₓₚ (bar)", format="%.2f"),
                "ΔPs,exp (bar)": st.column_config.NumberColumn("ΔPₛ,ₑₓₚ (bar)", format="%.2f"),
                "FG_manual": st.column_config.NumberColumn("F_G (προαιρ.)", format="%.3f"),
                "jHt_manual": st.column_config.NumberColumn("j_H,t (προαιρ.)", format="%.2f"),
                "jHs_manual": st.column_config.NumberColumn("j_H,s (προαιρ.)", format="%.2f"),
                "ft_manual": st.column_config.NumberColumn("fₜ (προαιρ.)", format="%.4f"),
                "fs_manual": st.column_config.NumberColumn("fₛ (προαιρ.)", format="%.4f"),
            },
            key=editor_widget_key("lab5", "lab5_steady_ed"),
        )

    loaded_tables = measurement_session_bar(
        lab_key="lab5",
        tables={"trans": edited_trans, "steady": edited_steady},
        specs=_LAB5_TABLE_SPECS,
    )
    if loaded_tables is not None:
        st.session_state["lab5_trans_df"] = loaded_tables["trans"]
        st.session_state["lab5_steady_df"] = loaded_tables["steady"]
        st.session_state.pop(editor_widget_key("lab5", "lab5_trans_ed"), None)
        st.session_state.pop(editor_widget_key("lab5", "lab5_steady_ed"), None)
        bump_editor_nonce("lab5")
        st.session_state.lab5_out = None
        st.session_state.lab5_ai_review = None
        st.session_state["lab5_calc_error"] = None
        st.rerun()

    if st.button("Εκτέλεση Υπολογισμών (Άσκηση 5)", type="primary", use_container_width=True):
        st.session_state.lab5_ai_review = None
        row_errors = dataframe_row_limit_errors(
            [
                (edited_trans, "Μεταβατική Κατάσταση"),
                (edited_steady, "Μόνιμη Κατάσταση"),
            ]
        )
        if row_errors:
            st.session_state.lab5_out = None
            st.session_state["lab5_calc_error"] = row_errors
        else:
            constants5 = {
                "Ds_cm": Ds_cm, "B_cm": B_cm, "n_baffle_spaces": n_baffle_spaces, "PT_cm": PT_cm,
                "dti_cm": dti_cm, "dto_cm": dto_cm, "k_wall_imp": k_wall_imp, "pitch_type": pitch_type,
                "n1": n1, "L1_cm": L1_cm, "n2": n2, "L2_cm": L2_cm, "n3": n3, "L3_cm": L3_cm,
                "rep_meas_num": 1,
            }
            try:
                rep5 = HeatExchangerFinalReport(constants5, edited_trans, edited_steady)
                res5_df = rep5.calculate()
                docx_bytes = None if res5_df.empty else rep5.generate_docx().getvalue()
            except (ValueError, KeyError, TypeError, ZeroDivisionError) as exc:
                st.session_state.lab5_out = None
                st.session_state["lab5_calc_error"] = (
                    f"Σφάλμα κατά την επεξεργασία των δεδομένων: {exc}"
                )
            else:
                st.session_state["lab5_calc_error"] = None
                if res5_df.empty:
                    st.session_state.lab5_out = None
                else:
                    st.session_state.lab5_out = {
                        "report": rep5,
                        "res_df": res5_df,
                        "summary": rep5.summary,
                        "docx_bytes": docx_bytes,
                    }

    calc_error = st.session_state.get("lab5_calc_error")
    if calc_error:
        for msg in calc_error if isinstance(calc_error, list) else [calc_error]:
            st.error(msg)
        return None

    if st.session_state.lab5_out is None:
        empty_state("Εισάγετε τις πειραματικές σας μετρήσεις για να εκτελεστούν οι υπολογισμοί.")
        return None

    out5 = st.session_state.lab5_out
    rep5 = out5["report"]
    s5 = out5["summary"]
    res5_df = out5["res_df"]

    warnings_block(rep5.validate_physical_bounds())

    section_title("Αποτελέσματα")
    kpi_row(
        [
            ("Utot,exp", f"{s5['Utot_exp']:.2f} W/m²·K", f"Θεωρ.: {s5['Utot_th']:.2f} W/m²·K"),
            ("Συντελεστής ρύπανσης", f"{s5['hdirt']:.1f} W/m²·K" if s5["hdirt"] < 1e9 else "∞"),
            ("Q̇h / Q̇c", f"{s5['Qh_W']:.0f} / {s5['Qc_W']:.0f} W", f"Απώλειες: {s5['Qloss_W']:.0f} W"),
            ("Χρόνος μόνιμης κατάστασης", f"{s5['t_ss']:.0f} min" if s5["t_ss"] is not None else "—", f"Ao = {s5['Ao_m2']:.4f} m²"),
        ]
    )

    tab1, tab2, tab3, tab4 = st.tabs(["Υπολογισμοί", "Διαγράμματα", "Πίνακες", "Παράρτημα"])

    with tab1:
        r0 = res5_df.iloc[0]
        st.latex(r"\text{i. } \dot{Q}_h = " + f"{r0['Qh (W)']:.2f}" + r"\text{ W}, \quad \dot{Q}_c = " + f"{r0['Qc (W)']:.2f}" + r"\text{ W}, \quad \dot{Q}_{loss} = " + f"{r0['Qloss (W)']:.2f}" + r"\text{ W}")
        st.latex(rf"\text{{ii. }} \Delta T_{{lm,CF}} = {r0['ΔTlm,CF (°C)']:.2f}\;^\circ\text{{C}}, \quad F_G = {r0['FG']:.3f} \Rightarrow U_{{tot,exp}} = {r0['Utot,exp (W/m²·K)']:.2f}\text{{ W/(m}}^2\cdot\text{{K)}}")
        st.latex(r"\text{iii. } h_i = " + f"{r0['hi (W/m²·K)']:.2f}" + r"\text{ W/(m}^2\cdot\text{K)}, \quad h_o = " + f"{r0['ho (W/m²·K)']:.2f}" + r"\text{ W/(m}^2\cdot\text{K)}")
        st.latex(r"\text{iv. } U_{tot,th} = " + f"{r0['Utot,th (W/m²·K)']:.2f}" + r"\text{ W/(m}^2\cdot\text{K)}")
        st.latex(r"\text{v. } \frac{1}{h_{dirt}} = " + f"{r0['1/hdirt (m²·K/W)']:.6f}" + r"\text{ m}^2\text{K/W} \Rightarrow h_{dirt} = " + f"{r0['hdirt (W/m²·K)']:.1f}" + r"\text{ W/(m}^2\cdot\text{K)}")
        st.latex(r"\text{vi. } \Delta P_{t,th} = " + f"{r0['ΔPt,th (Pa)']:.2f}" + r"\text{ Pa}, \quad \Delta P_{s,th} = " + f"{r0['ΔPs,th (Pa)']:.2f}" + r"\text{ Pa}")

    with tab2:
        render_fig(rep5.generate_plots())

    with tab3:
        cols_sum = ["Αριθμός πειράματος", "Qh (W)", "Qc (W)", "Qloss (W)", "Utot,exp (W/m²·K)", "Utot,th (W/m²·K)", "hdirt (W/m²·K)", "ΔPt,th (Pa)", "ΔPs,th (Pa)"]
        st.dataframe(res5_df[cols_sum], use_container_width=True, hide_index=True)

    with tab4:
        cols_app = ["Αριθμός πειράματος", "Re_t", "Pr_t", "jH,t", "hi (W/m²·K)", "Re_s", "Pr_s", "jH,s", "ho (W/m²·K)", "ft (ft²/in²)", "fs (ft²/in²)"]
        st.dataframe(res5_df[cols_app], use_container_width=True, hide_index=True)

    return {
        "lab_key": "lab5",
        "lab_title": "Άσκηση 5: Εναλλάκτης Θερμότητας (Κελύφους–Αυλών 1-2)",
        "file_name": "Askisi_5_Enallaktis_Thermotitas.docx",
        "docx_bytes": out5["docx_bytes"],
        "summary": rep5.get_summary_for_ai(),
    }
