import pandas as pd
import streamlit as st

from labs.lab3_fluidized_bed import FluidizedBedFinalReport


def render():
    st.header("Άσκηση 3: Ρευστοστερεά Κλίνη")

    with st.expander("1. Σταθερές Συσκευής, Στερεών & Ρευστού", expanded=True):
        c1, c2, c3, c4 = st.columns(4)
        D_cm = c1.number_input("Διάμετρος στήλης D (cm)", value=5.0, min_value=0.1, step=0.1)
        L0_cm = c2.number_input("Αρχικό ύψος κλίνης L₀ (cm)", value=12.5, min_value=0.1, step=0.1)
        m_s_g = c3.number_input("Μάζα στερεών m_s (g)", value=400.0, min_value=1.0, step=10.0)
        rho_s = c4.number_input("Πυκνότητα στερεών ρ_s (kg/m³)", value=2500.0, min_value=100.0, step=50.0)

        c5, c6, c7, c8 = st.columns(4)
        phi_s = c5.number_input("Σφαιρικότητα φ_s (-)", value=1.0, min_value=0.1, max_value=1.0, step=0.05)
        rho_f = c6.number_input("Πυκνότητα ρευστού ρ_f (kg/m³)", value=998.2, min_value=0.1, step=1.0)
        mu_f_mPas = c7.number_input("Ιξώδες ρευστού μ_f (mPa·s)", value=1.002, min_value=0.001, step=0.05, format="%.3f")
        rho_man = c8.number_input("Πυκνότητα μανομέτρου ρ_man (kg/m³)", value=13600.0, min_value=100.0, step=100.0)

        c9, c10 = st.columns([2, 2])
        submerged_man = c9.checkbox("Υποβρύχιο διαφορικό μανόμετρο (χρήση ρ_man - ρ_f)", value=True)
        dp_override_mm = c10.number_input(
            "Απευθείας d_pm (mm) [0 = υπολογισμός από κοσκίνιση]",
            value=0.0, min_value=0.0, step=0.05, format="%.3f",
        )

    col_sieve, col_meas = st.columns([1, 2])
    with col_sieve:
        st.subheader("2Α. Ανάλυση Κοσκίνισης")
        default_sieve = pd.DataFrame([
            {"Άνοιγμα Κοσκίνου (mm)": 1.00, "Μάζα Συγκρατηθέντος (g)": 15.0},
            {"Άνοιγμα Κοσκίνου (mm)": 0.71, "Μάζα Συγκρατηθέντος (g)": 120.0},
            {"Άνοιγμα Κοσκίνου (mm)": 0.50, "Μάζα Συγκρατηθέντος (g)": 195.0},
            {"Άνοιγμα Κοσκίνου (mm)": 0.355, "Μάζα Συγκρατηθέντος (g)": 55.0},
            {"Άνοιγμα Κοσκίνου (mm)": 0.25, "Μάζα Συγκρατηθέντος (g)": 15.0},
        ])
        edited_sieve = st.data_editor(default_sieve, num_rows="dynamic", use_container_width=True, key="sieve_ed")

    with col_meas:
        st.subheader("2Β. Πειραματικές Μετρήσεις Ρευστοποίησης")
        default_meas = pd.DataFrame([
            {"Παροχή Q (L/h)": 20.0,  "h1 (mm)": 152.0, "h2 (mm)": 148.0, "Ύψος Κλίνης L (cm)": 12.5},
            {"Παροχή Q (L/h)": 40.0,  "h1 (mm)": 155.0, "h2 (mm)": 145.0, "Ύψος Κλίνης L (cm)": 12.5},
            {"Παροχή Q (L/h)": 60.0,  "h1 (mm)": 158.0, "h2 (mm)": 142.0, "Ύψος Κλίνης L (cm)": 12.5},
            {"Παροχή Q (L/h)": 80.0,  "h1 (mm)": 161.0, "h2 (mm)": 139.0, "Ύψος Κλίνης L (cm)": 12.6},
            {"Παροχή Q (L/h)": 110.0, "h1 (mm)": 162.0, "h2 (mm)": 138.0, "Ύψος Κλίνης L (cm)": 13.4},
            {"Παροχή Q (L/h)": 150.0, "h1 (mm)": 162.0, "h2 (mm)": 138.0, "Ύψος Κλίνης L (cm)": 14.8},
            {"Παροχή Q (L/h)": 200.0, "h1 (mm)": 163.0, "h2 (mm)": 137.0, "Ύψος Κλίνης L (cm)": 16.5},
            {"Παροχή Q (L/h)": 260.0, "h1 (mm)": 163.0, "h2 (mm)": 137.0, "Ύψος Κλίνης L (cm)": 18.7},
        ])
        edited_meas = st.data_editor(default_meas, num_rows="dynamic", use_container_width=True, key="meas_ed")

    if st.button("🚀 Εκτέλεση Υπολογισμών (Άσκηση 3)", type="primary", use_container_width=True):
        st.session_state.lab3_ai_review = None
        constants = {
            "D_cm": D_cm, "L0_cm": L0_cm, "m_s_g": m_s_g, "rho_s": rho_s,
            "phi_s": phi_s, "rho_f": rho_f, "mu_f_mPas": mu_f_mPas,
            "rho_man": rho_man, "submerged_man": submerged_man,
            "dp_override_mm": dp_override_mm, "g": 9.81,
        }
        report = FluidizedBedFinalReport(constants, edited_sieve, edited_meas)
        res_df = report.calculate()
        if res_df.empty:
            st.warning("Συμπλήρωσε τουλάχιστον μία έγκυρη γραμμή μετρήσεων.")
            st.session_state.lab3_out = None
        else:
            fig_main, fig_sieve = report.generate_plots()
            st.session_state.lab3_out = {
                "res_df": res_df, "sieve_df": report.sieve_df, "summary": report.summary,
                "fig_main": fig_main, "fig_sieve": fig_sieve, "docx_bytes": report.generate_docx().getvalue(),
            }

    if st.session_state.lab3_out is not None:
        out = st.session_state.lab3_out
        s = out["summary"]
        st.divider()
        st.subheader("3. Αποτελέσματα & Αναφορά")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("U_mf Πειραματικό", f"{s['U_mf_exp']:.5f} m/s")
        m2.metric("U_mf Ergun (Θεωρ.)", f"{s['U_mf_ergun']:.5f} m/s", f"{s['Umf_err_ergun_pct']:.1f}% απόκλιση")
        m3.metric("ΔP Πλατό (Πειρ. / Θεωρ.)", f"{s['dP_plateau_exp']:.1f} Pa", f"Θεωρ: {s['dP_th']:.1f} Pa")
        m4.metric("d_pm / ε₀", f"{s['d_pm_mm']:.3f} mm", f"ε₀ = {s['eps0']:.4f}")

        t1, t2, t3, t4 = st.tabs(["📝 Κρίσιμα Μεγέθη", "📊 Διαγράμματα", "📑 Παράρτημα", "🔍 Κοσκίνιση"])
        with t1:
            st.latex(r"\varepsilon_0 = " + f"{s['eps0']:.4f}, \\quad \\Delta P_{{th}} = {s['dP_th']:.2f}\\text{{ Pa}}, \\quad Ar = {s['Ar']:.2f}")
            st.latex(r"U_{mf,\text{exp}} = " + f"{s['U_mf_exp']:.6f}\\text{{ m/s}}, \\quad U_{{mf,\\text{{Ergun}}}} = {s['U_mf_ergun']:.6f}\\text{{ m/s}}, \\quad U_{{mf,\\text{{Wen-Yu}}}} = {s['U_mf_wy']:.6f}\\text{{ m/s}}")
            st.info(f"**Κριτήριο Romero & Johanson:** $K_{{RJ}} = {s['K_rj']:.3f}$ → **{s['fluid_type']}**")
        with t2:
            if out["fig_main"] is not None:
                st.pyplot(out["fig_main"])
            if out["fig_sieve"] is not None:
                st.pyplot(out["fig_sieve"])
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
            "summary": s,
        }
    return None
