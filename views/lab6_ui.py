"""Streamlit UI view for Lab 6: Fluid Mechanics & Pumps."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import streamlit as st

from labs.lab6_fluid_pumps import Lab6FluidPumps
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


_LAB6_TABLE_SPECS = {
    "calib": {
        "label": "Βαθμονόμηση ροομέτρων",
        "columns": ["rotameter_E", "I_mA", "dP_34_mmWS", "V_lit", "t_sec"],
    },
    "losses": {
        "label": "Μετρήσεις απωλειών",
        "columns": [
            "valve_opening_pct",
            "dP_12_mmWS",
            "dP_34_mmWS",
            "dP_56_mmWS",
            "dP_78_mmWS",
            "dP_89_mmWS",
        ],
    },
    "pump1": {
        "label": "Αντλία 1",
        "columns": ["line", "Q1_ind", "P_in_bar", "P_in1_bar", "P_out1_bar", "P_out_bar"],
        "text_columns": ["line"],
    },
    "parallel": {
        "label": "Παράλληλη σύνδεση",
        "columns": [
            "line",
            "Q1_ind",
            "Q2_ind",
            "P_in_bar",
            "P_in1_bar",
            "P_out1_bar",
            "P_in2_bar",
            "P_out2_bar",
            "P_out_bar",
        ],
        "text_columns": ["line"],
    },
    "series": {
        "label": "Σύνδεση σε σειρά",
        "columns": [
            "line",
            "Q2_ind",
            "P_in_bar",
            "P_in1_bar",
            "P_out1_bar",
            "P_in2_bar",
            "P_out2_bar",
            "P_out_bar",
        ],
        "text_columns": ["line"],
    },
    "diaphragm": {
        "label": "Αντλία διαφράγματος",
        "columns": ["P_air_bar", "V1_lit", "t1_sec", "V2_lit", "t2_sec"],
    },
    "gear": {
        "label": "Γραναζωτή αντλία",
        "columns": ["outlet_line", "Q_ind", "P_in_bar", "P_out_bar", "N_rpm"],
    },
}


def _zero_datasets() -> dict[str, pd.DataFrame]:
    """Επιστρέφει μηδενικά πειραματικά δεδομένα (zero-state), διατηρώντας τις ετικέτες γραμμών."""
    return {
        "calib": pd.DataFrame(
            [
                {"rotameter_E": 0.0, "I_mA": 0.0, "dP_34_mmWS": 0.0, "V_lit": 0.0, "t_sec": 0.0}
                for _ in range(4)
            ]
        ),
        "losses": pd.DataFrame(
            [
                {
                    "valve_opening_pct": pct,
                    "dP_12_mmWS": 0.0,
                    "dP_34_mmWS": 0.0,
                    "dP_56_mmWS": 0.0,
                    "dP_78_mmWS": 0.0,
                    "dP_89_mmWS": 0.0,
                }
                for pct in (100.0, 70.0, 50.0)
            ]
        ),
        "pump1": pd.DataFrame(
            [
                {"line": lbl, "Q1_ind": 0.0, "P_in_bar": 0.0, "P_in1_bar": 0.0, "P_out1_bar": 0.0, "P_out_bar": 0.0}
                for lbl in ("3 mm + 10 mm", "3 mm", "10 mm", "Κλειστή κατάθλιψη")
            ]
        ),
        "parallel": pd.DataFrame(
            [
                {
                    "line": lbl,
                    "Q1_ind": 0.0,
                    "Q2_ind": 0.0,
                    "P_in_bar": 0.0,
                    "P_in1_bar": 0.0,
                    "P_out1_bar": 0.0,
                    "P_in2_bar": 0.0,
                    "P_out2_bar": 0.0,
                    "P_out_bar": 0.0,
                }
                for lbl in ("3 mm + 10 mm", "Κλειστή κατάθλιψη")
            ]
        ),
        "series": pd.DataFrame(
            [
                {
                    "line": lbl,
                    "Q2_ind": 0.0,
                    "P_in_bar": 0.0,
                    "P_in1_bar": 0.0,
                    "P_out1_bar": 0.0,
                    "P_in2_bar": 0.0,
                    "P_out2_bar": 0.0,
                    "P_out_bar": 0.0,
                }
                for lbl in ("10 mm", "Κλειστή κατάθλιψη")
            ]
        ),
        "diaphragm": pd.DataFrame(
            [
                {"P_air_bar": 0.0, "V1_lit": 0.0, "t1_sec": 0.0, "V2_lit": 0.0, "t2_sec": 0.0}
                for _ in range(3)
            ]
        ),
        "gear": pd.DataFrame(
            [
                {"outlet_line": ol, "Q_ind": 0.0, "P_in_bar": 0.0, "P_out_bar": 0.0, "N_rpm": 0.0}
                for ol in (1, 1, 1, 1, 2, 2, 2, 2)
            ]
        ),
    }


def _has_valid_lab6_data(
    calib_df: pd.DataFrame,
    losses_df: pd.DataFrame,
    pump1_df: pd.DataFrame,
    par_df: pd.DataFrame,
    ser_df: pd.DataFrame,
    dia_df: pd.DataFrame,
    gear_df: pd.DataFrame,
) -> bool:
    checks = [
        (calib_df, []),
        (losses_df, ["valve_opening_pct"]),
        (pump1_df, ["line"]),
        (par_df, ["line"]),
        (ser_df, ["line"]),
        (dia_df, []),
        (gear_df, ["outlet_line"]),
    ]
    for df, ignore_cols in checks:
        if df.empty:
            continue
        sub = df.drop(columns=ignore_cols, errors="ignore").apply(pd.to_numeric, errors="coerce").fillna(0.0)
        if (sub.to_numpy(dtype=float) != 0.0).any():
            return True
    return False


def _sample_datasets() -> dict[str, pd.DataFrame]:
    """Επιστρέφει τα ενδεικτικά πειραματικά δεδομένα."""
    return {
        "calib": pd.DataFrame(
            [
                {"rotameter_E": 16.0, "I_mA": 4.9, "dP_34_mmWS": 77.0, "V_lit": 10.0, "t_sec": 20.01},
                {"rotameter_E": 29.0, "I_mA": 8.3, "dP_34_mmWS": 155.0, "V_lit": 10.0, "t_sec": 7.95},
                {"rotameter_E": 34.0, "I_mA": 10.1, "dP_34_mmWS": 169.0, "V_lit": 20.0, "t_sec": 15.19},
                {"rotameter_E": np.nan, "I_mA": 11.2, "dP_34_mmWS": 218.0, "V_lit": 20.0, "t_sec": 19.18},
            ]
        ),
        "losses": pd.DataFrame(
            [
                {"valve_opening_pct": 100.0, "dP_12_mmWS": 5.0, "dP_34_mmWS": 193.0, "dP_56_mmWS": 5.0, "dP_78_mmWS": 3.0, "dP_89_mmWS": 10.0},
                {"valve_opening_pct": 70.0, "dP_12_mmWS": 28.0, "dP_34_mmWS": 192.0, "dP_56_mmWS": 5.0, "dP_78_mmWS": 2.0, "dP_89_mmWS": 10.0},
                {"valve_opening_pct": 50.0, "dP_12_mmWS": 64.0, "dP_34_mmWS": 188.0, "dP_56_mmWS": 5.0, "dP_78_mmWS": 1.5, "dP_89_mmWS": 10.0},
            ]
        ),
        "pump1": pd.DataFrame(
            [
                {"line": "3 mm + 10 mm", "Q1_ind": 90.0, "P_in_bar": -0.18, "P_in1_bar": -0.19, "P_out1_bar": 3.2, "P_out_bar": 2.85},
                {"line": "3 mm", "Q1_ind": 10.0, "P_in_bar": -0.01, "P_in1_bar": 0.0, "P_out1_bar": 3.6, "P_out_bar": 3.65},
                {"line": "10 mm", "Q1_ind": 89.0, "P_in_bar": -0.16, "P_in1_bar": -0.16, "P_out1_bar": 3.2, "P_out_bar": 3.00},
                {"line": "Κλειστή κατάθλιψη", "Q1_ind": 0.0, "P_in_bar": 0.0, "P_in1_bar": 0.0, "P_out1_bar": 3.7, "P_out_bar": 3.8},
            ]
        ),
        "parallel": pd.DataFrame(
            [
                {"line": "3 mm + 10 mm", "Q1_ind": 46.0, "Q2_ind": 99.0, "P_in_bar": -0.18, "P_in1_bar": -0.17, "P_out1_bar": 3.4, "P_in2_bar": np.nan, "P_out2_bar": 3.1, "P_out_bar": 3.2},
                {"line": "Κλειστή κατάθλιψη", "Q1_ind": 0.0, "Q2_ind": 0.0, "P_in_bar": 0.0, "P_in1_bar": 0.0, "P_out1_bar": 3.7, "P_in2_bar": np.nan, "P_out2_bar": 3.55, "P_out_bar": 3.8},
            ]
        ),
        "series": pd.DataFrame(
            [
                {"line": "10 mm", "Q2_ind": 150.0, "P_in_bar": -0.29, "P_in1_bar": -0.30, "P_out1_bar": 2.9, "P_in2_bar": 2.3, "P_out2_bar": 5.5, "P_out_bar": 4.5},
                {"line": "Κλειστή κατάθλιψη", "Q2_ind": 0.0, "P_in_bar": 0.0, "P_in1_bar": 0.0, "P_out1_bar": 3.5, "P_in2_bar": 2.8, "P_out2_bar": 7.0, "P_out_bar": 0.0},
            ]
        ),
        "diaphragm": pd.DataFrame(
            [
                {"P_air_bar": 1.2, "V1_lit": (math.pi * (0.22**2) / 4.0) * 0.28 * 1000.0, "t1_sec": 20.08, "V2_lit": np.nan, "t2_sec": np.nan},
                {"P_air_bar": 1.5, "V1_lit": (math.pi * (0.22**2) / 4.0) * 0.25 * 1000.0, "t1_sec": 16.90, "V2_lit": np.nan, "t2_sec": np.nan},
                {"P_air_bar": 2.0, "V1_lit": (math.pi * (0.22**2) / 4.0) * 0.22 * 1000.0, "t1_sec": 14.10, "V2_lit": np.nan, "t2_sec": np.nan},
            ]
        ),
        "gear": pd.DataFrame(
            [
                {"outlet_line": 1, "Q_ind": 67.0, "P_in_bar": -0.15, "P_out_bar": 1.90, "N_rpm": 146.3},
                {"outlet_line": 1, "Q_ind": 61.0, "P_in_bar": -0.14, "P_out_bar": 1.70, "N_rpm": 132.9},
                {"outlet_line": 1, "Q_ind": 56.0, "P_in_bar": -0.24, "P_out_bar": 1.55, "N_rpm": 122.9},
                {"outlet_line": 1, "Q_ind": 49.0, "P_in_bar": -0.19, "P_out_bar": 1.35, "N_rpm": 108.9},
                {"outlet_line": 2, "Q_ind": 74.0, "P_in_bar": -0.16, "P_out_bar": 0.80, "N_rpm": 146.3},
                {"outlet_line": 2, "Q_ind": 67.0, "P_in_bar": -0.15, "P_out_bar": 0.70, "N_rpm": 132.2},
                {"outlet_line": 2, "Q_ind": 62.0, "P_in_bar": -0.14, "P_out_bar": 0.65, "N_rpm": 122.9},
                {"outlet_line": 2, "Q_ind": 55.0, "P_in_bar": -0.13, "P_out_bar": 0.55, "N_rpm": 108.9},
            ]
        ),
    }


def render() -> dict | None:
    """Εμφανίζει το UI της Άσκησης 6 και επιστρέφει το αποτέλεσμα για Word & AI Review."""
    lab_header(
        "6",
        "Μηχανική ρευστών και αντλίες",
        "Σταθμός Α: βαθμονόμηση και απώλειες. Σταθμός Β: φυγοκεντρικές αντλίες. Σταθμός Γ: αντλίες θετικής εκτόπισης.",
    )

    if "lab6_data" not in st.session_state:
        st.session_state["lab6_data"] = _zero_datasets()
    for k, v in (("l6_rotref", 0.0), ("l6_iref", 0.0), ("l6_pcav", 0.0)):
        if k not in st.session_state:
            st.session_state[k] = v

    if sample_data_bar("l6_load_sample"):
        st.session_state["lab6_data"] = _sample_datasets()
        st.session_state["l6_rotref"] = 31.0
        st.session_state["l6_iref"] = 10.6
        st.session_state["l6_pcav"] = -0.80
        for ed_key in ("ed_l6_calib", "ed_l6_losses", "ed_l6_p1", "ed_l6_par", "ed_l6_ser", "ed_l6_dia", "ed_l6_gear"):
            st.session_state.pop(editor_widget_key("lab6", ed_key), None)
        bump_editor_nonce("lab6")
        st.session_state["lab6_out"] = None
        st.session_state["lab6_ai_review"] = None
        st.session_state["lab6_calc_inputs"] = None
        st.session_state["lab6_calc_error"] = None
        st.rerun()

    # =========================================================================
    # Παράμετροι Πάγκου & Περιβάλλοντος
    # =========================================================================
    with st.expander(
        "Παράμετροι Περιβάλλοντος & Γεωμετρίας Εξοπλισμού", expanded=False
    ):
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.markdown("**Περιβάλλον & Ρευστά**")
            t_amb_c = st.number_input(
                "Θερμοκρασία Tₐₘᵦ (°C)", value=20.0, max_value=2000.0, step=0.5, key="l6_tamb"
            )
            p_atm_pa = st.number_input(
                "Ατμ. πίεση Pₐₜₘ (Pa)", value=101325.0, max_value=2_000_000.0, step=100.0, key="l6_patm"
            )
            rho_water = st.number_input(
                "Πυκνότητα νερού ρ (kg/m³)", value=998.2, max_value=100_000.0, step=0.5, key="l6_rhow"
            )
            mu_oil_pas = st.number_input(
                "Ιξώδες λαδιού μ (Pa·s)",
                value=0.40,
                max_value=100_000.0,
                step=0.05,
                format="%.2f",
                key="l6_muoil",
            )

        with c2:
            st.markdown("**Σταθμός Α (Αέρας)**")
            pipe_d_mm = st.number_input(
                "Διάμετρος σωλήνα D (mm)", value=12.7, max_value=10000.0, step=0.1, key="l6_piped"
            )
            pipe_l_89_m = st.number_input(
                "Μήκος τμήματος 8–9 L (m)", value=1.87, max_value=10000.0, step=0.05, key="l6_pipel"
            )
            rot_ref = st.number_input(
                "Ένδειξη πλωτήρα απωλειών E", max_value=10000.0, step=0.5, key="l6_rotref"
            )
            orifice_ref_ma = st.number_input(
                "Ρεύμα orifice απωλειών I (mA)", max_value=1000.0, step=0.1, key="l6_iref"
            )
            k_elbow_lit = st.number_input(
                "Βιβλ. K γωνίας 90°", value=0.74, max_value=1000.0, step=0.02, key="l6_kelbow"
            )

        with c3:
            st.markdown("**Σταθμός Β (Φυγοκεντρικές)**")
            p_cav_bar = st.number_input(
                "Πίεση σπηλαίωσης P𝒸ₐᵥ (bar)",
                max_value=1000.0,
                step=0.05,
                format="%.2f",
                key="l6_pcav",
            )
            q1_max_lmin = st.number_input(
                "Q₁,ₘₐₓ @ 100 (L/min)", value=16.0, max_value=1_000_000.0, step=0.5, key="l6_q1max"
            )
            q2_max_lmin = st.number_input(
                "Q₂,ₘₐₓ @ 250 (L/min)", value=21.2, max_value=1_000_000.0, step=0.5, key="l6_q2max"
            )
            z_tank_m = st.number_input(
                "Στάθμη δεξαμενής zₜₐₙₖ (m)",
                value=-1.07,
                max_value=10000.0,
                step=0.05,
                format="%.2f",
                key="l6_ztank",
            )
            dz_pump_m = st.number_input(
                "Υψομ. διαφορά αντλίας Δz (m)",
                value=0.59,
                max_value=10000.0,
                step=0.05,
                format="%.2f",
                key="l6_dzp",
            )

        with c4:
            st.markdown("**Σταθμός Γ (Θετικής Εκτόπισης)**")
            gear_q_max = st.number_input(
                "Qₘₐₓ γραναζωτής @ 100 (L/min)", value=10.8, max_value=1_000_000.0, step=0.2, key="l6_gqmax"
            )
            gear_vd_in = st.number_input(
                "Εκτόπισμα Vd (cm³/rev, 0=αυτόματο)",
                value=0.0,
                min_value=0.0,
                max_value=1_000_000.0,
                step=1.0,
                key="l6_gvd",
            )
            st.caption("Υπολογιστής όγκου δεξαμενής διαφραγματικής:")
            tank_d_cm = st.number_input(
                "Διάμετρος δοχείου d (cm)", value=22.0, max_value=10000.0, step=0.5, key="l6_td"
            )
            tank_h_cm = st.number_input(
                "Ύψος πλήρωσης h (cm)", value=23.0, max_value=10000.0, step=0.5, key="l6_th"
            )
            calc_v_lit = (
                (math.pi * ((tank_d_cm / 100.0) ** 2) / 4.0)
                * (tank_h_cm / 100.0)
                * 1000.0
            )
            st.markdown(f"Όγκος δοχείου: **{calc_v_lit:.2f} L**")

    # =========================================================================
    # Καρτέλες Εισαγωγής & Αποτελεσμάτων
    # =========================================================================
    tab_in, tab_a, tab_b, tab_c = st.tabs(
        ["Εισαγωγή", "Σταθμός Α", "Σταθμός Β", "Σταθμός Γ"]
    )

    data = st.session_state["lab6_data"]

    with tab_in:
        if st.button(
            "Εφαρμογή Όγκου Δοχείου στον Στ. Γ", use_container_width=False
        ):
            data["diaphragm"]["V1_lit"] = round(calc_v_lit, 2)
            st.session_state.pop(editor_widget_key("lab6", "ed_l6_dia"), None)
            bump_editor_nonce("lab6")
            st.rerun()

        section_title("Σταθμός Α: βαθμονόμηση και απώλειες")
        col_a1, col_a2 = st.columns(2)
        with col_a1:
            st.caption("Α.1 Βαθμονόμηση Ροομέτρων Πλωτήρα & Διαφράγματος")
            calib_ed = st.data_editor(
                data["calib"],
                num_rows="dynamic",
                use_container_width=True,
                key=editor_widget_key("lab6", "ed_l6_calib"),
                column_config={
                    "rotameter_E": st.column_config.NumberColumn(
                        "Ένδειξη E", format="%.1f"
                    ),
                    "I_mA": st.column_config.NumberColumn("I (mA)", format="%.2f"),
                    "dP_34_mmWS": st.column_config.NumberColumn(
                        "ΔP₃₋₄ (mmWS)", format="%.1f"
                    ),
                    "V_lit": st.column_config.NumberColumn("V (L)", format="%.1f"),
                    "t_sec": st.column_config.NumberColumn("t (s)", format="%.1f"),
                },
            )
        with col_a2:
            st.caption("Α.2 Μετρήσεις Απωλειών (mmWS)")
            losses_ed = st.data_editor(
                data["losses"],
                num_rows="dynamic",
                use_container_width=True,
                key=editor_widget_key("lab6", "ed_l6_losses"),
                column_config={
                    "valve_opening_pct": st.column_config.NumberColumn(
                        "Άνοιγμα Βάνας %", format="%.0f"
                    ),
                    "dP_12_mmWS": st.column_config.NumberColumn("ΔP₁₋₂", format="%.1f"),
                    "dP_34_mmWS": st.column_config.NumberColumn("ΔP₃₋₄", format="%.1f"),
                    "dP_56_mmWS": st.column_config.NumberColumn("ΔP₅₋₆", format="%.1f"),
                    "dP_78_mmWS": st.column_config.NumberColumn("ΔP₇₋₈", format="%.1f"),
                    "dP_89_mmWS": st.column_config.NumberColumn("ΔP₈₋₉", format="%.1f"),
                },
            )

        section_title("Σταθμός Β: φυγοκεντρικές αντλίες (bar)")
        st.caption("Β.1 Αντλία 1 μόνη της")
        pump1_ed = st.data_editor(
            data["pump1"],
            num_rows="dynamic",
            use_container_width=True,
            column_config={
                "line": st.column_config.TextColumn("Γραμμή"),
                "Q1_ind": st.column_config.NumberColumn("Q₁ ένδ.", format="%.1f"),
                "P_in_bar": st.column_config.NumberColumn("Pᵢₙ (bar)", format="%.2f"),
                "P_in1_bar": st.column_config.NumberColumn("Pᵢₙ₁ (bar)", format="%.2f"),
                "P_out1_bar": st.column_config.NumberColumn("Pₒᵤₜ₁ (bar)", format="%.2f"),
                "P_out_bar": st.column_config.NumberColumn("Pₒᵤₜ (bar)", format="%.2f"),
            },
            key=editor_widget_key("lab6", "ed_l6_p1"),
        )

        col_b1, col_b2 = st.columns(2)
        with col_b1:
            st.caption("Β.2 Αντλία 1 + Αντλία 2 (Παράλληλα)")
            par_ed = st.data_editor(
                data["parallel"],
                num_rows="dynamic",
                use_container_width=True,
                column_config={
                    "line": st.column_config.TextColumn("Γραμμή"),
                    "Q1_ind": st.column_config.NumberColumn("Q₁ ένδ.", format="%.1f"),
                    "Q2_ind": st.column_config.NumberColumn("Q₂ ένδ.", format="%.1f"),
                    "P_in_bar": st.column_config.NumberColumn("Pᵢₙ (bar)", format="%.2f"),
                    "P_in1_bar": st.column_config.NumberColumn("Pᵢₙ₁ (bar)", format="%.2f"),
                    "P_out1_bar": st.column_config.NumberColumn("Pₒᵤₜ₁ (bar)", format="%.2f"),
                    "P_in2_bar": st.column_config.NumberColumn("Pᵢₙ₂ (bar)", format="%.2f"),
                    "P_out2_bar": st.column_config.NumberColumn("Pₒᵤₜ₂ (bar)", format="%.2f"),
                    "P_out_bar": st.column_config.NumberColumn("Pₒᵤₜ (bar)", format="%.2f"),
                },
                key=editor_widget_key("lab6", "ed_l6_par"),
            )
        with col_b2:
            st.caption("Β.3 Αντλία 1 + Αντλία 2 (Σε Σειρά)")
            ser_ed = st.data_editor(
                data["series"],
                num_rows="dynamic",
                use_container_width=True,
                column_config={
                    "line": st.column_config.TextColumn("Γραμμή"),
                    "Q2_ind": st.column_config.NumberColumn("Q₂ ένδ.", format="%.1f"),
                    "P_in_bar": st.column_config.NumberColumn("Pᵢₙ (bar)", format="%.2f"),
                    "P_in1_bar": st.column_config.NumberColumn("Pᵢₙ₁ (bar)", format="%.2f"),
                    "P_out1_bar": st.column_config.NumberColumn("Pₒᵤₜ₁ (bar)", format="%.2f"),
                    "P_in2_bar": st.column_config.NumberColumn("Pᵢₙ₂ (bar)", format="%.2f"),
                    "P_out2_bar": st.column_config.NumberColumn("Pₒᵤₜ₂ (bar)", format="%.2f"),
                    "P_out_bar": st.column_config.NumberColumn("Pₒᵤₜ (bar)", format="%.2f"),
                },
                key=editor_widget_key("lab6", "ed_l6_ser"),
            )

        section_title("Σταθμός Γ: αντλίες θετικής εκτόπισης")
        col_c1, col_c2 = st.columns(2)
        with col_c1:
            st.caption("Γ.1 Αντλία Διαφράγματος Διπλής Δράσης")
            dia_ed = st.data_editor(
                data["diaphragm"],
                num_rows="dynamic",
                use_container_width=True,
                column_config={
                    "P_air_bar": st.column_config.NumberColumn("Pₐᵢᵣ (bar)", format="%.2f"),
                    "V1_lit": st.column_config.NumberColumn("V₁ (L)", format="%.2f"),
                    "t1_sec": st.column_config.NumberColumn("t₁ (s)", format="%.2f"),
                    "V2_lit": st.column_config.NumberColumn("V₂ (L)", format="%.2f"),
                    "t2_sec": st.column_config.NumberColumn("t₂ (s)", format="%.2f"),
                },
                key=editor_widget_key("lab6", "ed_l6_dia"),
            )
        with col_c2:
            st.caption("Γ.2 Γραναζωτή Αντλία Λαδιού (SAE 90)")
            gear_ed = st.data_editor(
                data["gear"],
                num_rows="dynamic",
                use_container_width=True,
                column_config={
                    "outlet_line": st.column_config.NumberColumn("Γραμμή", format="%d"),
                    "Q_ind": st.column_config.NumberColumn("Q ένδ.", format="%.1f"),
                    "P_in_bar": st.column_config.NumberColumn("Pᵢₙ (bar)", format="%.2f"),
                    "P_out_bar": st.column_config.NumberColumn("Pₒᵤₜ (bar)", format="%.2f"),
                    "N_rpm": st.column_config.NumberColumn("N (rpm)", format="%.1f"),
                },
                key=editor_widget_key("lab6", "ed_l6_gear"),
            )

        loaded_tables = measurement_session_bar(
            lab_key="lab6",
            tables={
                "calib": calib_ed,
                "losses": losses_ed,
                "pump1": pump1_ed,
                "parallel": par_ed,
                "series": ser_ed,
                "diaphragm": dia_ed,
                "gear": gear_ed,
            },
            specs=_LAB6_TABLE_SPECS,
        )
        if loaded_tables is not None:
            st.session_state["lab6_data"] = loaded_tables
            for ed_key in (
                "ed_l6_calib",
                "ed_l6_losses",
                "ed_l6_p1",
                "ed_l6_par",
                "ed_l6_ser",
                "ed_l6_dia",
                "ed_l6_gear",
            ):
                st.session_state.pop(editor_widget_key("lab6", ed_key), None)
            bump_editor_nonce("lab6")
            st.session_state["lab6_calc_inputs"] = None
            st.session_state["lab6_out"] = None
            st.session_state["lab6_ai_review"] = None
            st.session_state["lab6_calc_error"] = None
            st.rerun()

        if st.button(
            "Εκτέλεση Υπολογισμών (Άσκηση 6)",
            type="primary",
            use_container_width=True,
        ):
            st.session_state["lab6_ai_review"] = None
            frames = [
                (calib_ed, "Σταθμός Α - Βαθμονόμηση"),
                (losses_ed, "Σταθμός Α - Απώλειες"),
                (pump1_ed, "Σταθμός Β - Αντλία 1"),
                (par_ed, "Σταθμός Β - Παράλληλα"),
                (ser_ed, "Σταθμός Β - Σε Σειρά"),
                (dia_ed, "Σταθμός Γ - Διαφραγματική"),
                (gear_ed, "Σταθμός Γ - Γραναζωτή"),
            ]
            row_errors = dataframe_row_limit_errors(frames)
            if row_errors:
                st.session_state["lab6_out"] = None
                st.session_state["lab6_calc_inputs"] = None
                st.session_state["lab6_calc_error"] = row_errors
            elif not _has_valid_lab6_data(
                calib_ed, losses_ed, pump1_ed, par_ed, ser_ed, dia_ed, gear_ed
            ):
                st.session_state["lab6_out"] = None
                st.session_state["lab6_calc_inputs"] = None
                st.session_state["lab6_calc_error"] = None
            else:
                st.session_state["lab6_calc_error"] = None
                st.session_state["lab6_calc_inputs"] = {
                    "calib": calib_ed.copy(),
                    "losses": losses_ed.copy(),
                    "pump1": pump1_ed.copy(),
                    "parallel": par_ed.copy(),
                    "series": ser_ed.copy(),
                    "diaphragm": dia_ed.copy(),
                    "gear": gear_ed.copy(),
                    "rot_ref": rot_ref,
                    "orifice_ref_ma": orifice_ref_ma,
                    "k_elbow_lit": k_elbow_lit,
                    "p_cav_bar": p_cav_bar,
                    "q1_max_lmin": q1_max_lmin,
                    "q2_max_lmin": q2_max_lmin,
                    "z_tank_m": z_tank_m,
                    "dz_pump_m": dz_pump_m,
                    "gear_q_max": gear_q_max,
                    "gear_vd": gear_vd_in if gear_vd_in > 0 else None,
                    "t_amb_c": t_amb_c,
                    "p_atm_pa": p_atm_pa,
                    "pipe_d_m": pipe_d_mm / 1000.0,
                    "pipe_l_89_m": pipe_l_89_m,
                    "rho_water": rho_water,
                    "mu_oil_pas": mu_oil_pas,
                }

    snap = st.session_state.get("lab6_calc_inputs")
    calc_error = st.session_state.get("lab6_calc_error")
    empty_msg = "Εισάγετε τις πειραματικές σας μετρήσεις και πατήστε Εκτέλεση υπολογισμών."
    if calc_error or not snap:
        if calc_error:
            for msg in calc_error if isinstance(calc_error, list) else [calc_error]:
                st.error(msg)
        for tab in (tab_a, tab_b, tab_c):
            with tab:
                empty_state(empty_msg)
        return None

    row_errors = dataframe_row_limit_errors(
        [
            (snap["calib"], "Σταθμός Α - Βαθμονόμηση"),
            (snap["losses"], "Σταθμός Α - Απώλειες"),
            (snap["pump1"], "Σταθμός Β - Αντλία 1"),
            (snap["parallel"], "Σταθμός Β - Παράλληλα"),
            (snap["series"], "Σταθμός Β - Σε Σειρά"),
            (snap["diaphragm"], "Σταθμός Γ - Διαφραγματική"),
            (snap["gear"], "Σταθμός Γ - Γραναζωτή"),
        ]
    )
    if row_errors:
        for msg in row_errors:
            st.error(msg)
        for tab in (tab_a, tab_b, tab_c):
            with tab:
                empty_state(empty_msg)
        return None

    try:
        lab = Lab6FluidPumps(
            calib_df=snap["calib"],
            losses_df=snap["losses"],
            rotameter_ref_reading=snap["rot_ref"],
            orifice_ref_ma=snap["orifice_ref_ma"],
            k_elbow_lit=snap["k_elbow_lit"],
            pump1_df=snap["pump1"],
            parallel_df=snap["parallel"],
            series_df=snap["series"],
            p_cav_bar=snap["p_cav_bar"],
            q1_max_lmin=snap["q1_max_lmin"],
            q2_max_lmin=snap["q2_max_lmin"],
            z_tank_m=snap["z_tank_m"],
            dz_pump_m=snap["dz_pump_m"],
            diaphragm_df=snap["diaphragm"],
            gear_df=snap["gear"],
            gear_q_max_lmin=snap["gear_q_max"],
            gear_vd_cm3_rev=snap["gear_vd"],
            t_amb_c=snap["t_amb_c"],
            p_atm_pa=snap["p_atm_pa"],
            pipe_d_m=snap["pipe_d_m"],
            pipe_l_89_m=snap["pipe_l_89_m"],
            rho_water=snap["rho_water"],
            mu_oil_pas=snap["mu_oil_pas"],
        )
    except (ValueError, KeyError, TypeError, ZeroDivisionError) as exc:
        st.session_state["lab6_calc_inputs"] = None
        st.error(f"Σφάλμα κατά την επεξεργασία των δεδομένων: {exc}")
        for tab in (tab_a, tab_b, tab_c):
            with tab:
                empty_state(empty_msg)
        return None

    warnings_block(lab.validate_physical_bounds())

    # =========================================================================
    # Tab 2: Σταθμός Α
    # =========================================================================
    with tab_a:
        fc = lab.station_a_flow_check
        ds = lab.darcy_summary
        f_cal = lab.calib_fits

        kpi_row(
            [
                (
                    "Αντιπροσωπευτική παροχή",
                    f"{fc['Q_rep_Ls']:.3f} L/s",
                    f"u = {fc['u_rep_ms']:.2f} m/s",
                ),
                ("Αριθμός Reynolds", f"{ds['Re']:.0f}", ds["regime"]),
                (
                    "fD πειραματικό (100%)",
                    f"{ds['f_D_exp']:.5f}",
                    f"Moody: {ds['f_D_moody']:.5f}",
                ),
                ("Εκθέτης διαφράγματος n", f"{f_cal['n_or']:.3f}", "Θεωρ. n ≈ 0.500"),
            ]
        )

        st.markdown(
            f"**Εξισώσεις Βαθμονόμησης:**  \n"
            f"- Πλωτήρας: $Q = {f_cal['a_rot']:.5f}\\,E {f_cal['b_rot']:+.5f}$ (L/s), $R^2 = {f_cal['r2_rot']:.4f}$  \n"
            f"- Διάφραγμα (νόμος ισχύος): $Q = {f_cal['a_or']:.3e}\\,(\\Delta P)^{{{f_cal['n_or']:.4f}}}$ (m³/s), $R^2 = {f_cal['r2_or']:.4f}$ | "
            f"Γραμμικότητα $Q^2(\\Delta P)$: $R^2 = {f_cal['r2_q2']:.4f}$  \n"
            f"- Μετατροπέας ρεύματος: $Q = {f_cal['a_i']:.5f}\\,I {f_cal['b_i']:+.5f}$ (L/s), $R^2 = {f_cal['r2_i']:.4f}$"
        )

        st.dataframe(
            lab.calib_res_df.round(4), use_container_width=True, hide_index=True
        )
        st.dataframe(
            lab.losses_res_df.round(4), use_container_width=True, hide_index=True
        )

        p_col1, p_col2 = st.columns(2)
        with p_col1:
            render_fig(lab.plot_station_a_rotameter)
            render_fig(lab.plot_station_a_orifice_q2)
            render_fig(lab.plot_station_a_valve_b)
        with p_col2:
            render_fig(lab.plot_station_a_orifice)
            render_fig(lab.plot_station_a_current)

    # =========================================================================
    # Tab 3: Σταθμός Β
    # =========================================================================
    with tab_b:
        cav = lab.cavitation_res
        station_b_kpis = [
            (
                "NPSHA σπηλαίωσης",
                f"{cav['NPSH_A_cav_m']:.2f} m",
                f"Pcav = {cav['P_cav_gauge_bar']:.2f} bar",
            )
        ]
        if not lab.pump1_res_df.empty:
            station_b_kpis.append(
                ("Μέγιστο μανομετρικό (1 αντλία)", f"{lab.pump1_res_df['H_P_m'].max():.2f} m")
            )
            station_b_kpis.append(
                ("Μέγιστη ισχύς (1 αντλία)", f"{lab.pump1_res_df['W_h_W'].max():.1f} W")
            )
        if not lab.series_res_df.empty:
            station_b_kpis.append(
                ("Μέγιστο μανομετρικό (σε σειρά)", f"{lab.series_res_df['H_P_m'].max():.2f} m")
            )
        kpi_row(station_b_kpis)

        st.subheader("Αντλία 1 (Μονή Λειτουργία)")
        st.dataframe(
            lab.pump1_res_df.round(3), use_container_width=True, hide_index=True
        )

        col_sb1, col_sb2 = st.columns(2)
        with col_sb1:
            st.subheader("Παράλληλη Σύνδεση")
            st.dataframe(
                lab.parallel_res_df.round(3), use_container_width=True, hide_index=True
            )
        with col_sb2:
            st.subheader("Σύνδεση σε Σειρά")
            st.dataframe(
                lab.series_res_df.round(3), use_container_width=True, hide_index=True
            )

        g_b1, g_b2 = st.columns(2)
        with g_b1:
            render_fig(lab.plot_station_b_characteristics)
        with g_b2:
            render_fig(lab.plot_station_b_power)

    # =========================================================================
    # Tab 4: Σταθμός Γ
    # =========================================================================
    with tab_c:
        vd_label = "εκτιμώμενο" if lab.gear_vd_estimated else "ονομαστικό"
        station_c_kpis = [
            (
                f"Εκτόπισμα γραναζωτής ({vd_label})",
                f"{lab.gear_vd_cm3_rev:.2f} cm³/rev",
            )
        ]
        if not lab.gear_res_df.empty:
            station_c_kpis.append(
                (
                    "Μέσος βαθμός απόδοσης",
                    f"{lab.gear_res_df['eta_v'].mean() * 100.0:.1f} %",
                )
            )
        if (
            not lab.diaphragm_res_df.empty
            and lab.diaphragm_res_df["Q1_Lmin"].notna().any()
        ):
            station_c_kpis.append(
                (
                    "Μέγιστη παροχή διαφραγματικής",
                    f"{lab.diaphragm_res_df['Q1_Lmin'].max():.2f} L/min",
                )
            )
        kpi_row(station_c_kpis)

        st.subheader("Αντλία Διαφράγματος Διπλής Δράσης")
        st.dataframe(
            lab.diaphragm_res_df.round(3), use_container_width=True, hide_index=True
        )

        st.subheader("Γραναζωτή Αντλία Λαδιού (SAE 90)")
        st.dataframe(
            lab.gear_res_df.round(3), use_container_width=True, hide_index=True
        )

        render_fig(lab.plot_station_c_diaphragm)
        g_c1, g_c2 = st.columns(2)
        with g_c1:
            render_fig(lab.plot_station_c_gear_p_vs_q)
        with g_c2:
            render_fig(lab.plot_station_c_gear_q_vs_n)

    # =========================================================================
    # Προετοιμασία Πακέτου Εξαγωγής για _render_common_actions στο app.py
    # =========================================================================
    out_payload = {
        "lab_key": "lab6",
        "lab_title": "Άσκηση 6: Μηχανική ρευστών και αντλίες",
        "docx_bytes": lab.generate_docx(),
        "file_name": "Askisi_6_Fluid_Mechanics_Pumps.docx",
        "summary": lab.get_summary_for_ai(),
    }
    st.session_state["lab6_out"] = out_payload
    return out_payload
