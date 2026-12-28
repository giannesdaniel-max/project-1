import pandas as pd
import streamlit as st

from labs.lab3_fluidized_bed import FluidizedBedFinalReport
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


_LAB3_TABLE_SPECS = {
    "sieve": {
        "label": "Ανάλυση κοσκίνισης",
        "columns": ["Άνοιγμα Κοσκίνου (mm)", "Μάζα Συγκρατηθέντος (g)"],
    },
    "meas": {
        "label": "Πειραματικές μετρήσεις ρευστοποίησης",
        "columns": ["Παροχή Q (L/h)", "h1 (mm)", "h2 (mm)", "Ύψος Κλίνης L (cm)"],
    },
}


def _zero_sieve_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"Άνοιγμα Κοσκίνου (mm)": 1.00, "Μάζα Συγκρατηθέντος (g)": 0.0},
            {"Άνοιγμα Κοσκίνου (mm)": 0.71, "Μάζα Συγκρατηθέντος (g)": 0.0},
            {"Άνοιγμα Κοσκίνου (mm)": 0.50, "Μάζα Συγκρατηθέντος (g)": 0.0},
            {"Άνοιγμα Κοσκίνου (mm)": 0.355, "Μάζα Συγκρατηθέντος (g)": 0.0},
            {"Άνοιγμα Κοσκίνου (mm)": 0.25, "Μάζα Συγκρατηθέντος (g)": 0.0},
        ]
    )


def _zero_meas_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"Παροχή Q (L/h)": 0.0, "h1 (mm)": 0.0, "h2 (mm)": 0.0, "Ύψος Κλίνης L (cm)": 0.0}
            for _ in range(6)
        ]
    )


def _sample_sieve_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"Άνοιγμα Κοσκίνου (mm)": 1.00, "Μάζα Συγκρατηθέντος (g)": 15.0},
            {"Άνοιγμα Κοσκίνου (mm)": 0.71, "Μάζα Συγκρατηθέντος (g)": 120.0},
            {"Άνοιγμα Κοσκίνου (mm)": 0.50, "Μάζα Συγκρατηθέντος (g)": 195.0},
            {"Άνοιγμα Κοσκίνου (mm)": 0.355, "Μάζα Συγκρατηθέντος (g)": 55.0},
            {"Άνοιγμα Κοσκίνου (mm)": 0.25, "Μάζα Συγκρατηθέντος (g)": 15.0},
        ]
    )


def _sample_meas_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"Παροχή Q (L/h)": 20.0, "h1 (mm)": 152.0, "h2 (mm)": 148.0, "Ύψος Κλίνης L (cm)": 12.5},
            {"Παροχή Q (L/h)": 40.0, "h1 (mm)": 155.0, "h2 (mm)": 145.0, "Ύψος Κλίνης L (cm)": 12.5},
            {"Παροχή Q (L/h)": 60.0, "h1 (mm)": 158.0, "h2 (mm)": 142.0, "Ύψος Κλίνης L (cm)": 12.5},
            {"Παροχή Q (L/h)": 80.0, "h1 (mm)": 161.0, "h2 (mm)": 139.0, "Ύψος Κλίνης L (cm)": 12.6},
            {"Παροχή Q (L/h)": 110.0, "h1 (mm)": 162.0, "h2 (mm)": 138.0, "Ύψος Κλίνης L (cm)": 13.4},
            {"Παροχή Q (L/h)": 150.0, "h1 (mm)": 162.0, "h2 (mm)": 138.0, "Ύψος Κλίνης L (cm)": 14.8},
            {"Παροχή Q (L/h)": 200.0, "h1 (mm)": 163.0, "h2 (mm)": 137.0, "Ύψος Κλίνης L (cm)": 16.5},
            {"Παροχή Q (L/h)": 260.0, "h1 (mm)": 163.0, "h2 (mm)": 137.0, "Ύψος Κλίνης L (cm)": 18.7},
        ]
    )


def render():
    lab_header("3", "Ρευστοστερεά κλίνη", "Κοσκίνιση, ελάχιστη ρευστοποίηση και πτώση πίεσης.")

    if "lab3_sieve_df" not in st.session_state:
        st.session_state["lab3_sieve_df"] = _zero_sieve_df()
    if "lab3_meas_df" not in st.session_state:
        st.session_state["lab3_meas_df"] = _zero_meas_df()
    for k, v in (("l3_L0_cm", 0.0), ("l3_m_s_g", 0.0)):
        if k not in st.session_state:
            st.session_state[k] = v

    if sample_data_bar("l3_load_sample"):
            st.session_state["l3_L0_cm"] = 12.5
            st.session_state["l3_m_s_g"] = 400.0
            st.session_state["lab3_sieve_df"] = _sample_sieve_df()
            st.session_state["lab3_meas_df"] = _sample_meas_df()
            st.session_state.pop(editor_widget_key("lab3", "sieve_ed"), None)
            st.session_state.pop(editor_widget_key("lab3", "meas_ed"), None)
            bump_editor_nonce("lab3")
            st.session_state.lab3_out = None
            st.session_state.lab3_ai_review = None
            st.session_state["lab3_calc_error"] = None
            st.rerun()

    with st.expander("1. Σταθερές Συσκευής, Στερεών & Ρευστού", expanded=True):
        c1, c2, c3, c4 = st.columns(4)
        D_cm = c1.number_input("Διάμετρος στήλης D (cm)", value=5.0, min_value=0.1, max_value=1000.0, step=0.1)
        L0_cm = c2.number_input("Αρχικό ύψος κλίνης L₀ (cm)", min_value=0.0, max_value=1000.0, step=0.1, key="l3_L0_cm")
        m_s_g = c3.number_input("Μάζα στερεών mₛ (g)", min_value=0.0, max_value=1_000_000.0, step=10.0, key="l3_m_s_g")
        rho_s = c4.number_input("Πυκνότητα στερεών ρₛ (kg/m³)", value=2500.0, min_value=100.0, max_value=100_000.0, step=50.0)

        c5, c6, c7, c8 = st.columns(4)
        phi_s = c5.number_input("Σφαιρικότητα φₛ (-)", value=1.0, min_value=0.1, max_value=1.0, step=0.05)
        rho_f = c6.number_input("Πυκνότητα ρευστού ρf (kg/m³)", value=998.2, min_value=0.1, max_value=100_000.0, step=1.0)
        mu_f_mPas = c7.number_input("Ιξώδες ρευστού μf (mPa·s)", value=1.002, min_value=0.001, max_value=100_000.0, step=0.05, format="%.3f")
        rho_man = c8.number_input("Πυκνότητα μανομέτρου ρₘₐₙ (kg/m³)", value=13600.0, min_value=100.0, max_value=100_000.0, step=100.0)

        c9, c10 = st.columns([2, 2])
        submerged_man = c9.checkbox("Υποβρύχιο διαφορικό μανόμετρο (χρήση ρₘₐₙ - ρf)", value=True)
        dp_override_mm = c10.number_input(
            "Απευθείας dₚₘ (mm) [0 = υπολογισμός από κοσκίνιση]",
            value=0.0, min_value=0.0, max_value=1000.0, step=0.05, format="%.3f",
        )

    col_sieve, col_meas = st.columns([1, 2])
    with col_sieve:
        st.subheader("2Α. Ανάλυση Κοσκίνισης")
        edited_sieve = st.data_editor(
            st.session_state["lab3_sieve_df"],
            num_rows="dynamic",
            use_container_width=True,
            key=editor_widget_key("lab3", "sieve_ed"),
        )

    with col_meas:
        st.subheader("2Β. Πειραματικές Μετρήσεις Ρευστοποίησης")
        edited_meas = st.data_editor(
            st.session_state["lab3_meas_df"],
            num_rows="dynamic",
            use_container_width=True,
            column_config={
                "h1 (mm)": st.column_config.NumberColumn("h₁ (mm)", format="%.1f"),
                "h2 (mm)": st.column_config.NumberColumn("h₂ (mm)", format="%.1f"),
            },
            key=editor_widget_key("lab3", "meas_ed"),
        )

    loaded_tables = measurement_session_bar(
        lab_key="lab3",
        tables={"sieve": edited_sieve, "meas": edited_meas},
        specs=_LAB3_TABLE_SPECS,
    )
    if loaded_tables is not None:
        st.session_state["lab3_sieve_df"] = loaded_tables["sieve"]
        st.session_state["lab3_meas_df"] = loaded_tables["meas"]
        st.session_state.pop(editor_widget_key("lab3", "sieve_ed"), None)
        st.session_state.pop(editor_widget_key("lab3", "meas_ed"), None)
        bump_editor_nonce("lab3")
        st.session_state.lab3_out = None
        st.session_state.lab3_ai_review = None
        st.session_state["lab3_calc_error"] = None
        st.rerun()

    if st.button("Εκτέλεση Υπολογισμών (Άσκηση 3)", type="primary", use_container_width=True):
        st.session_state.lab3_ai_review = None
        row_errors = dataframe_row_limit_errors(
            [
                (edited_sieve, "Ανάλυση Κοσκίνισης"),
                (edited_meas, "Πειραματικές Μετρήσεις"),
            ]
        )
        if row_errors:
            st.session_state.lab3_out = None
            st.session_state["lab3_calc_error"] = row_errors
        else:
            constants = {
                "D_cm": D_cm, "L0_cm": L0_cm, "m_s_g": m_s_g, "rho_s": rho_s,
                "phi_s": phi_s, "rho_f": rho_f, "mu_f_mPas": mu_f_mPas,
                "rho_man": rho_man, "submerged_man": submerged_man,
                "dp_override_mm": dp_override_mm, "g": 9.81,
            }
            try:
                report = FluidizedBedFinalReport(constants, edited_sieve, edited_meas)
                res_df = report.calculate()
                docx_bytes = None if res_df.empty else report.generate_docx().getvalue()
            except (ValueError, KeyError, TypeError, ZeroDivisionError) as exc:
                st.session_state.lab3_out = None
                st.session_state["lab3_calc_error"] = (
                    f"Σφάλμα κατά την επεξεργασία των δεδομένων: {exc}"
                )
            else:
                st.session_state["lab3_calc_error"] = None
                if res_df.empty:
                    st.session_state.lab3_out = None
                else:
                    st.session_state.lab3_out = {
                        "report": report,
                        "res_df": res_df,
                        "sieve_df": report.sieve_df,
                        "summary": report.summary,
                        "docx_bytes": docx_bytes,
                    }

    calc_error = st.session_state.get("lab3_calc_error")
    if calc_error:
        for msg in calc_error if isinstance(calc_error, list) else [calc_error]:
            st.error(msg)
        return None

    if st.session_state.lab3_out is None:
        empty_state("Εισάγετε τις πειραματικές σας μετρήσεις για να εκτελεστούν οι υπολογισμοί.")
        return None

    out = st.session_state.lab3_out
    report = out["report"]
    s = out["summary"]

    warnings_block(report.validate_physical_bounds())

    section_title("Αποτελέσματα")
    kpi_row(
        [
            ("Uₘf πειραματικό", f"{s['U_mf_exp']:.5f} m/s"),
            ("Uₘf Ergun (θεωρ.)", f"{s['U_mf_ergun']:.5f} m/s", f"{s['Umf_err_ergun_pct']:.1f}% απόκλιση"),
            ("ΔP πλατό (πειρ.)", f"{s['dP_plateau_exp']:.1f} Pa", f"Θεωρ.: {s['dP_th']:.1f} Pa"),
            ("dₚₘ / ε₀", f"{s['d_pm_mm']:.3f} mm", f"ε₀ = {s['eps0']:.4f}"),
        ]
    )

    t1, t2, t3, t4 = st.tabs(["Κρίσιμα μεγέθη", "Διαγράμματα", "Παράρτημα", "Κοσκίνιση"])
    with t1:
        st.latex(r"\varepsilon_0 = " + f"{s['eps0']:.4f}, \\quad \\Delta P_{{th}} = {s['dP_th']:.2f}\\text{{ Pa}}, \\quad Ar = {s['Ar']:.2f}")
        st.latex(r"U_{mf,\text{exp}} = " + f"{s['U_mf_exp']:.6f}\\text{{ m/s}}, \\quad U_{{mf,\\text{{Ergun}}}} = {s['U_mf_ergun']:.6f}\\text{{ m/s}}, \\quad U_{{mf,\\text{{Wen-Yu}}}} = {s['U_mf_wy']:.6f}\\text{{ m/s}}")
        st.markdown(f"**Κριτήριο Romero & Johanson:** $K_{{RJ}} = {s['K_rj']:.3f}$, **{s['fluid_type']}**")
    with t2:
        fig_main, fig_sieve = report.generate_plots()
        render_fig(fig_main)
        render_fig(fig_sieve)
    with t3:
        st.dataframe(out["res_df"], use_container_width=True, hide_index=True)
    with t4:
        if not out["sieve_df"].empty:
            st.dataframe(out["sieve_df"], use_container_width=True, hide_index=True)

    return {
        "lab_key": "lab3",
        "lab_title": "Άσκηση 3: Ρευστοστερεά Κλίνη",
        "file_name": "Askisi_3_Reystosterea_Klini.docx",
        "docx_bytes": out["docx_bytes"],
        "summary": report.get_summary_for_ai(),
    }
