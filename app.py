import streamlit as st
import pandas as pd
from labs.lab2_boiling_condensation import BoilingCondensationLab
from labs.lab3_fluidized_bed import FluidizedBedFinalReport
from labs.lab5_heat_exchanger import HeatExchangerFinalReport
from labs.lab7_heat_transfer import HeatTransferFinalReport
from utils.ai_reviewer import review_lab_results

st.set_page_config(page_title="ChemEng Labs", page_icon="⚗️", layout="wide")

st.markdown("""
    <style>
    .main-title { font-size: 2.3rem; color: #1E1E1E; font-weight: 800; text-align: center; margin-bottom: 0px; }
    .sub-title { font-size: 1.05rem; color: #666666; text-align: center; margin-bottom: 35px; }
    </style>
""", unsafe_allow_html=True)

for key, default in [
    ("current_page", "home"),
    ("selected_lab", None),
    ("lab2_out", None),
    ("lab3_out", None),
    ("lab5_out", None),
    ("lab7_out", None),
    ("lab2_ai_review", None),
    ("lab3_ai_review", None),
    ("lab5_ai_review", None),
    ("lab7_ai_review", None),
]:
    if key not in st.session_state:
        st.session_state[key] = default


def navigate_to(page: str, lab_id: str | None = None):
    st.session_state.current_page = page
    if lab_id is not None:
        st.session_state.selected_lab = lab_id
    st.rerun()


def _render_ai_review_section(lab_key: str, lab_title: str, summary: dict):
    st.divider()
    if st.button("🤖 Τεχνικός Σχολιασμός Αποτελεσμάτων", key=f"{lab_key}_ai_btn", use_container_width=True):
        with st.spinner("Ανάλυση αποτελεσμάτων από Gemini..."):
            st.session_state[f"{lab_key}_ai_review"] = review_lab_results(lab_title, summary)

    review_state = st.session_state.get(f"{lab_key}_ai_review")
    if review_state is not None:
        ok, msg = review_state
        if ok:
            st.info(msg)
        else:
            st.warning(msg)


# --- ΟΘΟΝΗ 1: ΑΡΧΙΚΗ ---
if st.session_state.current_page == "home":
    st.markdown('<p class="main-title">Εργαστήρια Χημικής Μηχανικής Ι</p>', unsafe_allow_html=True)
    st.markdown('<p class="sub-title">Υπολογισμοί, Διαγράμματα & Εξαγωγή Αναφορών</p>', unsafe_allow_html=True)

    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("🧪 Άσκηση 3: Ρευστοστερεά Κλίνη", use_container_width=True):
            navigate_to("workspace", "lab3")
    with col2:
        if st.button("⚙️ Άσκηση 5: Εναλλάκτης Θερμότητας", use_container_width=True):
            navigate_to("workspace", "lab5")
    with col3:
        if st.button("🔥 Άσκηση 7: Συντελεστής Μεταφοράς Θερμότητας", use_container_width=True):
            navigate_to("workspace", "lab7")

    _, col4, col5, _ = st.columns([1, 2, 2, 1])
    with col4:
        if st.button("🔥 Άσκηση 2: Βρασμός & Συμπύκνωση", use_container_width=True):
            navigate_to("workspace", "lab2")
    with col5:
        st.button("🚧 Άσκηση Y: Υπό Κατασκευή", use_container_width=True, disabled=True)


# --- ΟΘΟΝΗ 2: WORKSPACE ---
elif st.session_state.current_page == "workspace":
    st.button("⬅ Επιστροφή στην Αρχική", on_click=navigate_to, args=("home",))

    # =========================================================================
    # ΑΣΚΗΣΗ 3: ΡΕΥΣΤΟΣΤΕΡΕΑ ΚΛΙΝΗ
    # =========================================================================
    if st.session_state.selected_lab == "lab3":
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
            h_col, dl_col = st.columns([3, 1])
            h_col.subheader("3. Αποτελέσματα & Αναφορά")
            dl_col.download_button(
                label="📥 Λήψη Word (.docx)",
                data=out["docx_bytes"],
                file_name="Askisi_3_Reystosterea_Klini.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                type="primary",
                use_container_width=True,
            )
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

            _render_ai_review_section("lab3", "Άσκηση 3: Ρευστοστερεά Κλίνη", s)

    # =========================================================================
    # ΑΣΚΗΣΗ 7: ΣΥΝΤΕΛΕΣΤΗΣ ΜΕΤΑΦΟΡΑΣ ΘΕΡΜΟΤΗΤΑΣ
    # =========================================================================
    elif st.session_state.selected_lab == "lab7":
        st.header("Άσκηση 7: Συντελεστής Μεταφοράς Θερμότητας")

        with st.expander("1. Σταθερές Διάταξης", expanded=True):
            c1, c2, c3, c4, c5 = st.columns(5)
            D_mm = c1.number_input("Διάμετρος κυλίνδρου D (mm)", value=15.8, min_value=0.1, step=0.1)
            L_mm = c2.number_input("Μήκος κυλίνδρου L (mm)", value=62.5, min_value=0.1, step=0.1)
            R_ohm = c3.number_input("Αντίσταση R (Ω)", value=66.0, min_value=0.1, step=0.5)
            p_amb = c4.number_input("Πίεση περιβάλλοντος p (Pa)", value=101325.0, min_value=50000.0, step=100.0)
            rep_meas_num = c5.number_input("Αντιπροσωπευτικό πείραμα (#)", value=1, min_value=1, step=1)

        st.subheader("2. Πειραματικές Μετρήσεις")
        st.caption(
            "Συμπλήρωσε τα 4 μετρούμενα μεγέθη (V, ΔP, Ta, Ts) και όρισε τη σειρά πειράματος. "
            "Οι στήλες ν, k και N_Pr είναι προαιρετικές (0.0 = αυτόματος υπολογισμός σε 1 atm)."
        )

        s_re = HeatTransferFinalReport.SERIES_CONST_RE
        s_v = HeatTransferFinalReport.SERIES_CONST_V

        default_lab7 = pd.DataFrame([
            {"Σειρά Πειράματος": s_re, "V (Volt)": 10.0, "ΔP (mmH2O)": 3.0, "Ta (°C)": 24.2, "Ts (°C)": 28.6, "ν (10⁻⁶ m²/s)": 0.0, "k (W/m·K)": 0.0, "N_Pr": 0.0},
            {"Σειρά Πειράματος": s_re, "V (Volt)": 20.0, "ΔP (mmH2O)": 3.0, "Ta (°C)": 24.7, "Ts (°C)": 44.3, "ν (10⁻⁶ m²/s)": 0.0, "k (W/m·K)": 0.0, "N_Pr": 0.0},
            {"Σειρά Πειράματος": s_re, "V (Volt)": 30.0, "ΔP (mmH2O)": 3.0, "Ta (°C)": 25.7, "Ts (°C)": 71.7, "ν (10⁻⁶ m²/s)": 0.0, "k (W/m·K)": 0.0, "N_Pr": 0.0},
            {"Σειρά Πειράματος": s_re, "V (Volt)": 40.0, "ΔP (mmH2O)": 3.0, "Ta (°C)": 26.0, "Ts (°C)": 97.9, "ν (10⁻⁶ m²/s)": 0.0, "k (W/m·K)": 0.0, "N_Pr": 0.0},
            {"Σειρά Πειράματος": s_v,  "V (Volt)": 30.0, "ΔP (mmH2O)": 3.0, "Ta (°C)": 25.7, "Ts (°C)": 71.7, "ν (10⁻⁶ m²/s)": 0.0, "k (W/m·K)": 0.0, "N_Pr": 0.0},
            {"Σειρά Πειράματος": s_v,  "V (Volt)": 30.0, "ΔP (mmH2O)": 5.0, "Ta (°C)": 26.6, "Ts (°C)": 68.7, "ν (10⁻⁶ m²/s)": 0.0, "k (W/m·K)": 0.0, "N_Pr": 0.0},
            {"Σειρά Πειράματος": s_v,  "V (Volt)": 30.0, "ΔP (mmH2O)": 7.0, "Ta (°C)": 26.7, "Ts (°C)": 65.8, "ν (10⁻⁶ m²/s)": 0.0, "k (W/m·K)": 0.0, "N_Pr": 0.0},
            {"Σειρά Πειράματος": s_v,  "V (Volt)": 30.0, "ΔP (mmH2O)": 7.5, "Ta (°C)": 26.8, "Ts (°C)": 66.1, "ν (10⁻⁶ m²/s)": 0.0, "k (W/m·K)": 0.0, "N_Pr": 0.0},
        ])

        edited_lab7 = st.data_editor(
            default_lab7,
            num_rows="dynamic",
            use_container_width=True,
            column_config={
                "Σειρά Πειράματος": st.column_config.SelectboxColumn(
                    "Σειρά Πειράματος",
                    options=[s_re, s_v],
                    required=True,
                ),
            },
            key="lab7_meas_ed",
        )

        if st.button("🚀 Εκτέλεση Υπολογισμών (Άσκηση 7)", type="primary", use_container_width=True):
            st.session_state.lab7_ai_review = None
            constants7 = {
                "D_mm": D_mm, "L_mm": L_mm, "R_ohm": R_ohm,
                "p_amb": p_amb, "rep_meas_num": rep_meas_num,
            }
            rep7 = HeatTransferFinalReport(constants7, edited_lab7)
            res7_df = rep7.calculate()

            if res7_df.empty:
                st.warning("Συμπλήρωσε τουλάχιστον μία έγκυρη γραμμή μετρήσεων.")
                st.session_state.lab7_out = None
            else:
                bad_dt7 = res7_df[res7_df["Ts - Ta (°C)"] <= 0]
                if not bad_dt7.empty:
                    st.warning(f"⚠️ {len(bad_dt7)} μέτρηση(-εις) με Ts ≤ Ta — ο πειραματικός h_πειρ ορίστηκε σε 0 για αυτές.")
                fig1, fig2 = rep7.generate_plots()
                st.session_state.lab7_out = {
                    "report": rep7,
                    "res_df": res7_df,
                    "summary": rep7.summary,
                    "fig1": fig1,
                    "fig2": fig2,
                    "docx_bytes": rep7.generate_docx().getvalue(),
                }

        if st.session_state.lab7_out is not None:
            out7 = st.session_state.lab7_out
            s7 = out7["summary"]
            res7_df = out7["res_df"]
            rep7 = out7["report"]

            if s7["Ts_max"] >= 100.0:
                st.error(f"⚠️ Η μέγιστη θερμοκρασία επιφάνειας ({s7['Ts_max']:.1f} °C) υπερβαίνει το όριο των 100 °C!")

            st.divider()
            h_col, dl_col = st.columns([3, 1])
            h_col.subheader("3. Αποτελέσματα & Εξαγωγή Αναφοράς")
            dl_col.download_button(
                label="📥 Λήψη Word (.docx)",
                data=out7["docx_bytes"],
                file_name="Askisi_7_Syntelestis_Metaforas_Thermotitas.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                type="primary",
                use_container_width=True,
            )

            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Μέσος h_πειρ", f"{s7['h_exp_mean']:.2f} W/m²·°C")
            k2.metric("Μέσος h_θεωρ", f"{s7['h_th_mean']:.2f} W/m²·°C", f"{s7['err_mean_pct']:.2f}% μέση απόκλιση")
            k3.metric("Επιφάνεια A", f"{s7['A_m2']:.6f} m²")
            k4.metric("Εύρος N_Re", f"{s7['Re_min']:.0f} – {s7['Re_max']:.0f}")

            tab1, tab2, tab3, tab4 = st.tabs([
                "📝 Υπολογισμοί (i–vii)",
                "📊 Διαγράμματα (viii–ix)",
                "📋 Πίνακας Αποτελεσμάτων",
                "📑 Παράρτημα (Όλες οι Πράξεις)",
            ])

            with tab1:
                r_rep = res7_df[res7_df["Αριθμός πειράματος"] == rep7.rep_idx].iloc[0]
                st.write(f"#### Αντιπροσωπευτικό Πείραμα #{rep7.rep_idx} ({r_rep['Σειρά Πειράματος']})")
                st.latex(r"\text{i. } \dot{Q} = \frac{V^2}{R} = " + f"{r_rep['Q (W)']:.3f}" + r"\text{ W}")
                st.latex(r"\text{ii. } \Phi = \frac{\dot{Q}}{A} = " + f"{r_rep['Φ (W/m²)']:.3f}" + r"\text{ W/m}^2 \quad (A = " + f"{rep7.A:.6f}" + r"\text{ m}^2)")
                st.latex(r"\text{iii. } T_s - T_a = " + f"{r_rep['Ts - Ta (°C)']:.1f}" + r"\;^\circ\text{C}")
                st.latex(r"\text{iv. } u = 74.294\sqrt{\frac{(T_a + 273.15)\Delta P}{p}} = " + f"{r_rep['U (m/s)']:.3f}" + r"\text{ m/s}")
                st.latex(r"\text{v. } N_{Re} = \frac{u D}{\nu} = " + f"{r_rep['N_Re']:.0f}")
                st.latex(r"\text{vi. } h_{\pi\epsilon\iota\rho} = \frac{\dot{Q}}{A(T_s - T_a)} = " + f"{r_rep['h_πειρ (W/m² °C)']:.3f}" + r"\text{ W/(m}^2\cdot^\circ\text{C)}")
                st.latex(r"\text{vii. } h_{\theta\epsilon\omega\rho} = \frac{N_{Nu} k}{D} = " + f"{r_rep['h_θεωρ (W/m² °C)']:.3f}" + r"\text{ W/(m}^2\cdot^\circ\text{C)} \quad (N_{Nu} = " + f"{r_rep['N_Nu']:.3f})")

            with tab2:
                c_p1, c_p2 = st.columns(2)
                with c_p1:
                    if out7["fig1"] is not None:
                        st.pyplot(out7["fig1"])
                with c_p2:
                    if out7["fig2"] is not None:
                        st.pyplot(out7["fig2"])

            with tab3:
                cols_res = ["Αριθμός πειράματος", "Q (W)", "Φ (W/m²)", "Ts - Ta (°C)", "U (m/s)", "N_Re", "h_πειρ (W/m² °C)", "h_θεωρ (W/m² °C)"]
                st.dataframe(res7_df[cols_res], use_container_width=True, hide_index=True)

            with tab4:
                for _, r in res7_df[res7_df["Αριθμός πειράματος"] != rep7.rep_idx].iterrows():
                    with st.expander(f"Πείραμα #{int(r['Αριθμός πειράματος'])} ({r['Σειρά Πειράματος']})"):
                        st.code(rep7._format_measurement_steps(r), language="text")

            _render_ai_review_section("lab7", "Άσκηση 7: Συντελεστής Μεταφοράς Θερμότητας", s7)

    # =========================================================================
    # ΑΣΚΗΣΗ 5: ΕΝΑΛΛΑΚΤΗΣ ΘΕΡΜΟΤΗΤΑΣ
    # =========================================================================
    elif st.session_state.selected_lab == "lab5":
        st.header("Άσκηση 5: Εναλλάκτης Θερμότητας (Κελύφους–Αυλών 1-2)")

        with st.expander("1. Γεωμετρικές Σταθερές Εναλλάκτη", expanded=True):
            c1, c2, c3, c4 = st.columns(4)
            Ds_cm = c1.number_input("Εσωτερική διάμετρος κελύφους Ds (cm)", value=15.4, min_value=1.0, step=0.1)
            B_cm = c2.number_input("Απόσταση ανακλαστήρων B (cm)", value=16.5, min_value=1.0, step=0.1)
            n_baffle_spaces = c3.number_input("Διαστήματα ανακλαστήρων (N + 1)", value=6, min_value=1, step=1)
            PT_cm = c4.number_input("Βήμα αυλών PT (cm)", value=1.847, min_value=0.1, step=0.01, format="%.3f")

            c5, c6, c7, c8 = st.columns(4)
            dti_cm = c5.number_input("Εσωτ. διάμετρος αυλών dt,i (cm)", value=1.02, min_value=0.1, step=0.01)
            dto_cm = c6.number_input("Εξωτ. διάμετρος αυλών dt,o (cm)", value=1.27, min_value=0.1, step=0.01)
            k_wall_imp = c7.number_input("Αγωγιμότητα αυλών k (Btu/ft·hr·°F)", value=15.0, min_value=0.1, step=0.5)
            pitch_type = c8.selectbox("Διάταξη αυλών", ["Τριγωνική (Triangular)", "Τετραγωνική (Square)"])

            c9, c10, c11, c12, c13, c14 = st.columns(6)
            n1 = c9.number_input("Πλήθος αυλών #1", value=4, min_value=0, step=1)
            L1_cm = c10.number_input("Μήκος #1 (cm)", value=193.0, min_value=1.0, step=1.0)
            n2 = c11.number_input("Πλήθος αυλών #2", value=5, min_value=0, step=1)
            L2_cm = c12.number_input("Μήκος #2 (cm)", value=184.0, min_value=1.0, step=1.0)
            n3 = c13.number_input("Πλήθος αυλών #3", value=6, min_value=0, step=1)
            L3_cm = c14.number_input("Μήκος #3 (cm)", value=177.0, min_value=1.0, step=1.0)

        col_tr, col_st = st.columns([1.1, 1.4])

        with col_tr:
            st.subheader("2Α. Μεταβατική Κατάσταση")
            default_trans = pd.DataFrame([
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
            ])
            edited_trans = st.data_editor(default_trans, num_rows="dynamic", use_container_width=True, key="lab5_trans_ed")

        with col_st:
            st.subheader("2Β. Μόνιμη Κατάσταση")
            st.caption("Οι στήλες FG_manual, jHt_manual, jHs_manual, ft_manual, fs_manual είναι προαιρετικές (0.0 = αυτόματο Kern).")
            default_steady = pd.DataFrame([
                {
                    "Thot,in (°C)": 45.8, "Thot,out (°C)": 34.5,
                    "Tcold,in (°C)": 17.1, "Tcold,out (°C)": 22.4,
                    "Qhot (L/hr)": 300.0, "Qcold (L/hr)": 600.0,
                    "ΔPt,exp (bar)": 1.93, "ΔPs,exp (bar)": 0.56, "W (kW)": 7.2,
                    "FG_manual": 0.0, "jHt_manual": 0.0, "jHs_manual": 0.0,
                    "ft_manual": 0.0, "fs_manual": 0.0,
                }
            ])
            edited_steady = st.data_editor(default_steady, num_rows="dynamic", use_container_width=True, key="lab5_steady_ed")

        if st.button("🚀 Εκτέλεση Υπολογισμών (Άσκηση 5)", type="primary", use_container_width=True):
            st.session_state.lab5_ai_review = None
            constants5 = {
                "Ds_cm": Ds_cm, "B_cm": B_cm, "n_baffle_spaces": n_baffle_spaces, "PT_cm": PT_cm,
                "dti_cm": dti_cm, "dto_cm": dto_cm, "k_wall_imp": k_wall_imp, "pitch_type": pitch_type,
                "n1": n1, "L1_cm": L1_cm, "n2": n2, "L2_cm": L2_cm, "n3": n3, "L3_cm": L3_cm,
                "rep_meas_num": 1,
            }
            rep5 = HeatExchangerFinalReport(constants5, edited_trans, edited_steady)
            res5_df = rep5.calculate()

            if res5_df.empty:
                st.warning("Συμπλήρωσε τουλάχιστον μία έγκυρη γραμμή μόνιμης κατάστασης.")
                st.session_state.lab5_out = None
            else:
                bad_dt5 = res5_df[(res5_df["ΔT1 (°C)"] <= 0) | (res5_df["ΔT2 (°C)"] <= 0)]
                if not bad_dt5.empty:
                    st.warning(f"⚠️ {len(bad_dt5)} μέτρηση(-εις) με αρνητική/μηδενική ΔΤ — ελέγξτε τις θερμοκρασίες εισόδου/εξόδου.")
                fig_trans = rep5.generate_plots()
                st.session_state.lab5_out = {
                    "report": rep5,
                    "res_df": res5_df,
                    "summary": rep5.summary,
                    "fig_trans": fig_trans,
                    "docx_bytes": rep5.generate_docx().getvalue(),
                }

        if st.session_state.lab5_out is not None:
            out5 = st.session_state.lab5_out
            s5 = out5["summary"]
            res5_df = out5["res_df"]

            st.divider()
            h_col, dl_col = st.columns([3, 1])
            h_col.subheader("3. Αποτελέσματα & Εξαγωγή Αναφοράς")
            dl_col.download_button(
                label="📥 Λήψη Word (.docx)",
                data=out5["docx_bytes"],
                file_name="Askisi_5_Enallaktis_Thermotitas.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                type="primary",
                use_container_width=True,
            )

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Utot,exp / Utot,th", f"{s5['Utot_exp']:.2f} W/m²·K", f"Θεωρ: {s5['Utot_th']:.2f} W/m²·K")
            m2.metric("Συντελεστής hdirt", f"{s5['hdirt']:.1f} W/m²·K" if s5["hdirt"] < 1e9 else "∞")
            m3.metric("Q̇h / Q̇c (Q̇loss)", f"{s5['Qh_W']:.0f} / {s5['Qc_W']:.0f} W", f"Απώλειες: {s5['Qloss_W']:.0f} W")
            m4.metric("Χρόνος Μόνιμης Κατ.", f"{s5['t_ss']:.0f} min" if s5["t_ss"] is not None else "—", f"Ao = {s5['Ao_m2']:.4f} m²")

            tab1, tab2, tab3, tab4 = st.tabs([
                "📝 Υπολογισμοί (i–vi)",
                "📊 Διάγραμμα Μεταβατικής",
                "📋 Συγκεντρωτικός Πίνακας",
                "📑 Παράρτημα (Αδιάστατοι & Ιδιότητες)",
            ])

            with tab1:
                r0 = res5_df.iloc[0]
                st.latex(r"\text{i. } \dot{Q}_h = " + f"{r0['Qh (W)']:.2f}" + r"\text{ W}, \quad \dot{Q}_c = " + f"{r0['Qc (W)']:.2f}" + r"\text{ W}, \quad \dot{Q}_{loss} = " + f"{r0['Qloss (W)']:.2f}" + r"\text{ W}")
                st.latex(rf"\text{{ii. }} \Delta T_{{lm,CF}} = {r0['ΔTlm,CF (°C)']:.2f}\;^\circ\text{{C}}, \quad F_G = {r0['FG']:.3f} \Rightarrow U_{{tot,exp}} = {r0['Utot,exp (W/m²·K)']:.2f}\text{{ W/(m}}^2\cdot\text{{K)}}")
                st.latex(r"\text{iii. } h_i = " + f"{r0['hi (W/m²·K)']:.2f}" + r"\text{ W/(m}^2\cdot\text{K)}, \quad h_o = " + f"{r0['ho (W/m²·K)']:.2f}" + r"\text{ W/(m}^2\cdot\text{K)}")
                st.latex(r"\text{iv. } U_{tot,th} = " + f"{r0['Utot,th (W/m²·K)']:.2f}" + r"\text{ W/(m}^2\cdot\text{K)}")
                st.latex(r"\text{v. } \frac{1}{h_{dirt}} = " + f"{r0['1/hdirt (m²·K/W)']:.6f}" + r"\text{ m}^2\text{K/W} \Rightarrow h_{dirt} = " + f"{r0['hdirt (W/m²·K)']:.1f}" + r"\text{ W/(m}^2\cdot\text{K)}")
                st.latex(r"\text{vi. } \Delta P_{t,th} = " + f"{r0['ΔPt,th (Pa)']:.2f}" + r"\text{ Pa}, \quad \Delta P_{s,th} = " + f"{r0['ΔPs,th (Pa)']:.2f}" + r"\text{ Pa}")

            with tab2:
                if out5["fig_trans"] is not None:
                    st.pyplot(out5["fig_trans"])

            with tab3:
                cols_sum = ["Αριθμός πειράματος", "Qh (W)", "Qc (W)", "Qloss (W)", "Utot,exp (W/m²·K)", "Utot,th (W/m²·K)", "hdirt (W/m²·K)", "ΔPt,th (Pa)", "ΔPs,th (Pa)"]
                st.dataframe(res5_df[cols_sum], use_container_width=True, hide_index=True)

            with tab4:
                cols_app = ["Αριθμός πειράματος", "Re_t", "Pr_t", "jH,t", "hi (W/m²·K)", "Re_s", "Pr_s", "jH,s", "ho (W/m²·K)", "ft (ft²/in²)", "fs (ft²/in²)"]
                st.dataframe(res5_df[cols_app], use_container_width=True, hide_index=True)

            _render_ai_review_section("lab5", "Άσκηση 5: Εναλλάκτης Θερμότητας (Κελύφους–Αυλών 1-2)", s5)

    # =========================================================================
    # ΑΣΚΗΣΗ 2: ΒΡΑΣΜΟΣ ΚΑΙ ΣΥΜΠΥΚΝΩΣΗ
    # =========================================================================
    elif st.session_state.selected_lab == "lab2":
        st.header("Άσκηση 2: Βρασμός και Συμπύκνωση (R-141b, H655)")

        with st.expander("1. Αρχική Κατάσταση Ισορροπίας & Πιέσεις CHF", expanded=True):
            c1, c2, c3, c4 = st.columns(4)
            eq_p_gauge = c1.number_input("Πίεση μαν. ισορροπίας P_gauge (kPa)", value=-15.0, step=0.5)
            eq_t_liq = c2.number_input("Θερμ. υγρού T_liquid (°C)", value=23.0, step=0.5)
            eq_t_vap = c3.number_input("Θερμ. ατμού T_vapor (°C)", value=23.0, step=0.5)
            eq_p_barom = c4.number_input("Βαρομετρική πίεση P_barom (hPa)", value=1022.0, min_value=500.0, step=1.0)

            c5, c6, c7, c8, c9 = st.columns([1, 1, 1, 1, 2])
            p1_gauge_kpa = c5.number_input("Πίεση βρασμού P₁_gauge (kPa)", value=30.0, step=1.0)
            q_crit_watt = c6.number_input("Κρίσιμη ισχύς Q̇_crit (W)", value=300.0, min_value=1.0, step=5.0)
            q_first_bubble_w = c7.number_input("Ισχύς 1ης φυσαλίδας [W]", value=31.0, min_value=0.0, step=1.0)
            q_film_boiling_w = c8.number_input("Ισχύς μετάβασης σε βρασμό υμένα [W]", value=301.0, min_value=0.0, step=1.0)
            chf_p_str = c9.text_input(
                "Πιέσεις κορεσμού για q̇_max (kPa, διαχωρισμένες με κόμμα)",
                value="60.0, 100.0, 140.0, 180.0, 240.0, 300.0",
            )

        col_boil, col_sat = st.columns([1.25, 1.0])
        with col_boil:
            st.subheader("2. Μετρήσεις Καμπύλης Βρασμού")
            default_boil = pd.DataFrame({
                "Q_W": [105.0, 134.0, 169.0, 207.0, 240.0, 282.0, 300.0],
                "T_liquid_C": [39.0] * 7,
                "T_s_C": [55.0, 56.1, 57.8, 59.0, 61.5, 66.9, 67.8],
            })
            edited_boil = st.data_editor(default_boil, num_rows="dynamic", use_container_width=True, key="lab2_boil_ed")

        with col_sat:
            st.subheader("3. Μετρήσεις Καμπύλης Κορεσμού")
            default_sat = pd.DataFrame({
                "P_gauge_kPa": [30.0, -15.0, -5.0, 10.0, 22.0],
                "T_liquid_C": [39.0, 25.0, 29.0, 34.0, 37.0],
            })
            edited_sat = st.data_editor(default_sat, num_rows="dynamic", use_container_width=True, key="lab2_sat_ed")

        with st.expander("4. Μετρήσεις Συμπύκνωσης", expanded=True):
            sc1, sc2, sc3, sc4, sc5, sc6, sc7 = st.columns(7)
            cond_p_gauge = sc1.number_input("P_gauge (kPa)", value=19.0, step=0.5, key="l2_cp")
            cond_q_watt = sc2.number_input("Q̇_e (W)", value=250.0, min_value=0.0, step=5.0, key="l2_cq")
            cond_t_in = sc3.number_input("t_in,w (°C)", value=17.0, step=0.5, key="l2_cti")
            cond_t_out = sc4.number_input("t_out,w (°C)", value=31.0, step=0.5, key="l2_cto")
            cond_t_vap = sc5.number_input("T_vapor (°C)", value=36.0, step=0.5, key="l2_ctv")
            cond_t_liq = sc6.number_input("T_liquid (°C)", value=36.0, step=0.5, key="l2_ctl")
            cond_m_w = sc7.number_input("ṁ_w (g/s)", value=4.0, min_value=0.01, step=0.1, key="l2_cmw")

        if st.button("🚀 Εκτέλεση Υπολογισμών (Άσκηση 2)", type="primary", use_container_width=True):
            st.session_state.lab2_ai_review = None
            chf_pressures = []
            for tok in chf_p_str.split(","):
                tok = tok.strip()
                if tok:
                    try:
                        chf_pressures.append(float(tok))
                    except ValueError:
                        pass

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
            lab2 = BoilingCondensationLab(
                eq_data=eq_data,
                boiling_df=edited_boil,
                p1_gauge_kpa=p1_gauge_kpa,
                q_crit_watt=q_crit_watt,
                sat_df=edited_sat,
                cond_data=cond_data,
                chf_pressures_kpa=chf_pressures,
            )
            st.session_state.lab2_out = {
                "lab": lab2,
                "fig_boil": lab2.plot_boiling_curve(),
                "fig_htc": lab2.plot_htc_curve(),
                "fig_chf": lab2.plot_chf_vs_pressure(),
                "fig_sat": lab2.plot_saturation_curve(),
                "docx_bytes": lab2.generate_docx().getvalue(),
            }

        if st.session_state.lab2_out is not None:
            out2 = st.session_state.lab2_out
            lab2 = out2["lab"]

            for w_msg in lab2.validate_physical_bounds():
                st.warning(f"⚠️ {w_msg}")

            st.divider()
            h_col, dl_col = st.columns([3, 1])
            h_col.subheader("5. Αποτελέσματα & Εξαγωγή Αναφοράς")
            dl_col.download_button(
                label="📥 Λήψη Word (.docx)",
                data=out2["docx_bytes"],
                file_name="Askisi_2_Vrasmos_Sympyknosi.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                type="primary",
                use_container_width=True,
            )

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("P_abs Ισορροπίας", f"{lab2.eq_res['p_abs']:.2f} kPa", f"{lab2.eq_res['err_pct']:.2f}% vs NIST")
            m2.metric("CHF q̇_max (Πειρ.)", f"{lab2.chf_res['q_crit_exp_kW_m2']:.2f} kW/m²", f"Θεωρ: {lab2.chf_res['q_crit_th_kW_m2']:.2f} kW/m²")
            m3.metric("Συμπύκνωση U", f"{lab2.cond_res['u_overall']:.2f} W/m²·K", f"ΔT_lm = {lab2.cond_res['dt_lm']:.2f} K")
            m4.metric("Ισχύς Νερού Q̇_w", f"{lab2.cond_res['q_w']:.1f} W", f"Απώλειες: {lab2.cond_res['q_l']:.1f} W")

            t_plots, t_tables, t_cond_eq = st.tabs(["📊 Διαγράμματα (4)", "📋 Πίνακες Αποτελεσμάτων", "🧪 Ισορροπία & Συμπύκνωση"])
            with t_plots:
                cp1, cp2 = st.columns(2)
                cp1.pyplot(out2["fig_boil"])
                cp2.pyplot(out2["fig_htc"])
                cp3, cp4 = st.columns(2)
                cp3.pyplot(out2["fig_chf"])
                cp4.pyplot(out2["fig_sat"])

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

            _render_ai_review_section("lab2", "Άσκηση 2: Βρασμός & Συμπύκνωση", lab2.get_summary_for_ai())