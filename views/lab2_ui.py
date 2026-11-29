import pandas as pd
import streamlit as st

from labs.lab2_boiling_condensation import BoilingCondensationLab


def render():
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
        st.subheader("5. Αποτελέσματα & Εξαγωγή Αναφοράς")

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

        return {
            "lab_key": "lab2",
            "lab_title": "Άσκηση 2: Βρασμός & Συμπύκνωση",
            "file_name": "Askisi_2_Vrasmos_Sympyknosi.docx",
            "docx_bytes": out2["docx_bytes"],
            "summary": lab2.get_summary_for_ai(),
        }
    return None
