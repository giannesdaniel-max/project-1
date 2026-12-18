"""Backend calculations, plots, validation, and Word report for Lab 6 (Fluid Mechanics & Pumps)."""

from __future__ import annotations

import io
import math

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from docx.shared import Inches

from utils.docx_equations import add_word_equation
from utils.docx_helpers import (
    CaptionSequence,
    add_formatted_heading,
    add_formatted_paragraph,
    add_styled_table,
    create_lab_document,
)
from utils.security import enforce_dataframe_row_limits, validate_dataframe_bounds


def get_air_properties(t_celsius: float, p_atm_pa: float) -> dict[str, float]:
    """Υπολογίζει πυκνότητα (ιδανικό αέριο) και δυναμικό ιξώδες αέρα (Sutherland) στο SI."""
    t_k = t_celsius + 273.15
    r_air = 287.05  # J/(kg·K)
    rho = p_atm_pa / (r_air * t_k)
    mu_0 = 1.716e-5  # Pa·s @ 273.15 K
    t_0 = 273.15
    s_const = 110.4
    mu = mu_0 * ((t_k / t_0) ** 1.5) * ((t_0 + s_const) / (t_k + s_const))
    return {"T_K": t_k, "rho": rho, "mu": mu}


def get_water_vapor_pressure(t_celsius: float) -> float:
    """Εκτιμά την τάση ατμών νερού P_v [Pa] συναρτήσει T [°C] (εξίσωση Magnus-Tetens)."""
    p_kpa = 0.61078 * math.exp((17.27 * t_celsius) / (t_celsius + 237.3))
    return p_kpa * 1000.0


def _colebrook_white(re_num: float, rel_roughness: float) -> float:
    """Επιλύει επαναληπτικά την εξίσωση Colebrook-White για τον συντελεστή τριβής Darcy f_D."""
    if re_num <= 0:
        return 0.0
    if re_num < 2300.0:
        return 64.0 / re_num
    inv_sqrt_f = -1.8 * math.log10(((rel_roughness / 3.7) ** 1.11) + (6.9 / re_num))
    f_val = 1.0 / (inv_sqrt_f**2)
    for _ in range(25):
        rhs = -2.0 * math.log10(
            (rel_roughness / 3.7) + (2.51 / (re_num * math.sqrt(f_val)))
        )
        f_val = 1.0 / (rhs**2)
    return f_val


def _fit_centrifugal_hq(q_m3s: np.ndarray, h_m: np.ndarray) -> tuple[float, float]:
    """Προσαρμόζει καμπύλη φυγοκεντρικής αντλίας H_P(Q) = H_0 - K_p * Q^2."""
    if len(q_m3s) == 0:
        return 0.0, 0.0
    if len(q_m3s) == 1:
        return float(h_m[0]), 0.0
    q2 = q_m3s**2
    if np.ptp(q2) < 1e-18:
        return float(np.mean(h_m)), 0.0
    slope, intercept = np.polyfit(q2, h_m, 1)
    k_p = max(float(-slope), 0.0)
    h_0 = float(intercept) if slope <= 0 else float(np.max(h_m))
    return h_0, k_p


class Lab6FluidPumps:
    """Εργαστηριακή Άσκηση 6: Μετρήσεις Μηχανικής Ρευστών και Αντλίες."""

    def __init__(
        self,
        # Σταθμός Α δεδομένα
        calib_df: pd.DataFrame,
        losses_df: pd.DataFrame,
        rotameter_ref_reading: float = 31.0,
        orifice_ref_ma: float = 10.6,
        orifice_ref_dp_mmws: float | None = None,
        u_vol_lit: float = 0.1,
        u_time_sec: float = 0.2,
        k_elbow_lit: float = 0.74,
        # Σταθμός Β δεδομένα
        pump1_df: pd.DataFrame | None = None,
        parallel_df: pd.DataFrame | None = None,
        series_df: pd.DataFrame | None = None,
        p_cav_bar: float = -0.80,
        q1_max_lmin: float = 16.0,
        q2_max_lmin: float = 21.2,
        z_tank_m: float = -1.07,
        dz_pump_m: float = 0.59,
        # Σταθμός Γ δεδομένα
        diaphragm_df: pd.DataFrame | None = None,
        gear_df: pd.DataFrame | None = None,
        gear_q_max_lmin: float = 10.8,
        gear_vd_cm3_rev: float | None = None,
        # Περιβαλλοντικές & γεωμετρικές σταθερές
        t_amb_c: float = 20.0,
        p_atm_pa: float = 101325.0,
        pipe_d_m: float = 0.0127,
        pipe_l_89_m: float = 1.87,
        pipe_roughness_m: float = 1.5e-6,
        manifold_d_m: float = 0.020,
        rho_water: float = 998.2,
        mu_oil_pas: float = 0.40,
        rho_oil: float = 890.0,
        g: float = 9.81,
    ):
        enforce_dataframe_row_limits(
            [
                (calib_df, "Σταθμός Α - Βαθμονόμηση"),
                (losses_df, "Σταθμός Α - Απώλειες"),
                (pump1_df, "Σταθμός Β - Αντλία 1"),
                (parallel_df, "Σταθμός Β - Παράλληλα"),
                (series_df, "Σταθμός Β - Σε Σειρά"),
                (diaphragm_df, "Σταθμός Γ - Διαφραγματική"),
                (gear_df, "Σταθμός Γ - Γραναζωτή"),
            ]
        )
        self.calib_df = calib_df.dropna(how="all").reset_index(drop=True).copy()
        self.losses_df = losses_df.dropna(how="all").reset_index(drop=True).copy()
        self.rotameter_ref_reading = float(rotameter_ref_reading)
        self.orifice_ref_ma = float(orifice_ref_ma)
        self.orifice_ref_dp_mmws = (
            float(orifice_ref_dp_mmws) if orifice_ref_dp_mmws is not None else None
        )
        self.u_vol_lit = max(float(u_vol_lit), 0.0)
        self.u_time_sec = max(float(u_time_sec), 0.0)
        self.k_elbow_lit = float(k_elbow_lit)

        self.pump1_df = (
            (pump1_df if pump1_df is not None else pd.DataFrame())
            .dropna(how="all")
            .reset_index(drop=True)
            .copy()
        )
        self.parallel_df = (
            (parallel_df if parallel_df is not None else pd.DataFrame())
            .dropna(how="all")
            .reset_index(drop=True)
            .copy()
        )
        self.series_df = (
            (series_df if series_df is not None else pd.DataFrame())
            .dropna(how="all")
            .reset_index(drop=True)
            .copy()
        )
        self.p_cav_bar = float(p_cav_bar)
        self.q1_max_lmin = float(q1_max_lmin)
        self.q2_max_lmin = float(q2_max_lmin)
        self.z_tank_m = float(z_tank_m)
        self.dz_pump_m = float(dz_pump_m)

        self.diaphragm_df = (
            (diaphragm_df if diaphragm_df is not None else pd.DataFrame())
            .dropna(how="all")
            .reset_index(drop=True)
            .copy()
        )
        self.gear_df = (
            (gear_df if gear_df is not None else pd.DataFrame())
            .dropna(how="all")
            .reset_index(drop=True)
            .copy()
        )
        self.gear_q_max_lmin = float(gear_q_max_lmin)
        self.gear_vd_input = (
            float(gear_vd_cm3_rev) if gear_vd_cm3_rev is not None else None
        )

        self.t_amb_c = float(t_amb_c)
        self.p_atm_pa = float(p_atm_pa)
        self.pipe_d_m = max(float(pipe_d_m), 1e-6)
        self.pipe_l_89_m = max(float(pipe_l_89_m), 1e-6)
        self.pipe_roughness_m = max(float(pipe_roughness_m), 0.0)
        self.manifold_d_m = max(float(manifold_d_m), 1e-6)
        self.rho_water = float(rho_water)
        self.mu_oil_pas = float(mu_oil_pas)
        self.rho_oil = float(rho_oil)
        self.g = float(g)

        self.air_props = get_air_properties(self.t_amb_c, self.p_atm_pa)
        self.pv_water_pa = get_water_vapor_pressure(self.t_amb_c)
        self.mmws_to_pa = 1000.0 * self.g * 1e-3  # 1 mm H2O = 9.81 Pa

        self._compute_all()

    def validate_physical_bounds(self) -> list[str]:
        """Ελέγχει όρια DataFrames, φυσική συνέπεια μετρήσεων και πιθανά outliers."""
        warnings: list[str] = []

        for df, name, opt_cols in [
            (self.calib_df, "Σταθμός Α - Βαθμονόμηση", ["rotameter_E"]),
            (self.losses_df, "Σταθμός Α - Απώλειες", []),
            (self.pump1_df, "Σταθμός Β - Αντλία 1", []),
            (self.parallel_df, "Σταθμός Β - Παράλληλα", ["P_in2_bar"]),
            (self.series_df, "Σταθμός Β - Σε Σειρά", ["P_out_bar"]),
            (self.diaphragm_df, "Σταθμός Γ - Διαφραγματική", ["V2_lit", "t2_sec"]),
            (self.gear_df, "Σταθμός Γ - Γραναζωτή", []),
        ]:
            if not df.empty:
                check_df = df.drop(columns=opt_cols, errors="ignore")
                warnings.extend(validate_dataframe_bounds(check_df, table_name=name))

        if not self.calib_df.empty:
            if (self.calib_df["V_lit"] <= 0).any() or (
                self.calib_df["t_sec"] <= 0
            ).any():
                warnings.append(
                    "Σταθμός Α: Μη θετικός όγκος V ή χρόνος t στη βαθμονόμηση."
                )
            if (self.calib_df["I_mA"] < 3.5).any() or (
                self.calib_df["I_mA"] > 20.5
            ).any():
                warnings.append(
                    "Σταθμός Α: Ένδειξη ρεύματος I εκτός τυπικού εύρους 4–20 mA."
                )
            if len(self.calib_res_df) >= 2:
                cal_sorted = self.calib_res_df.sort_values("dP_34_mmWS")
                q_sorted = cal_sorted["Q_Ls"].to_numpy(dtype=float)
                if np.any(np.diff(q_sorted) <= 0):
                    warnings.append(
                        "Σταθμός Α (Βαθμονόμηση): Μη μονοτονική αύξηση της παροχής Q ως προς ΔP₃₋₄ — "
                        "πιθανή ασυνέπεια καταγραφής όγκου V ή χρόνου t."
                    )

        if not self.losses_df.empty and "dP_78_mmWS" in self.losses_df.columns:
            dp78 = self.losses_df["dP_78_mmWS"].to_numpy(dtype=float)
            if (
                len(dp78) > 1
                and np.min(dp78) > 0
                and (np.max(dp78) / np.min(dp78)) > 5.0
            ):
                warnings.append(
                    "Σταθμός Α: Απότομο άλμα στο ΔP_{7-8} (λόγος max/min > 5) — πιθανό outlier μέτρησης στη γωνία."
                )

        p_cav_abs = self.p_cav_bar * 1e5 + self.p_atm_pa
        if p_cav_abs <= self.pv_water_pa:
            warnings.append(
                "Σταθμός Β: P_cav,abs ≤ P_v(T) — πλήρης εξάτμιση/σπηλαίωση στην αναρρόφηση."
            )

        if not self.series_df.empty:
            for idx, r in self.series_df.iterrows():
                p_out2_val = (
                    float(r.get("P_out2_bar", 0.0))
                    if pd.notna(r.get("P_out2_bar"))
                    else 0.0
                )
                p_out_val = (
                    float(r.get("P_out_bar", 0.0))
                    if pd.notna(r.get("P_out_bar"))
                    else np.nan
                )
                if p_out2_val > 1.0 and (
                    not math.isfinite(p_out_val) or p_out_val <= 0.0
                ):
                    warnings.append(
                        f"Σταθμός Β (Σε σειρά, γραμμή {idx + 1}): P_εξ μη έγκυρο/τερματισμένο ({p_out_val}) ενώ P_εξ2 = {p_out2_val} bar "
                        "(χρησιμοποιήθηκε αυτόματα το P_εξ2)."
                    )

        if not self.gear_res_df.empty and (self.gear_res_df["eta_v"] > 1.02).any():
            warnings.append(
                "Σταθμός Γ (Γραναζωτή): Ογκομετρικός βαθμός απόδοσης η_v > 102% — ελέγξτε το εκτόπισμα V_d ή τη μέγιστη κλίμακα ροομέτρου."
            )

        return warnings

    def _compute_all(self) -> None:
        self._compute_station_a()
        self._compute_station_b()
        self._compute_station_c()

    # =========================================================================
    # ΣΤΑΘΜΟΣ Α — Βαθμονόμηση Ροομέτρων, Τοπικές & Κατανεμημένες Απώλειες
    # =========================================================================
    def _compute_station_a(self) -> None:
        area_pipe = math.pi * (self.pipe_d_m**2) / 4.0
        self.pipe_area_m2 = area_pipe
        rho_a = self.air_props["rho"]
        mu_a = self.air_props["mu"]
        t_k = self.air_props["T_K"]

        # Συντελεστής αναγωγής σε κανονικές συνθήκες (0 °C = 273.15 K, 101325 Pa) — Εξ. 7 οδηγού
        norm_factor = math.sqrt((self.p_atm_pa / 101325.0) * (273.15 / t_k))
        self.air_norm_factor = norm_factor

        c_rows = []
        for idx, r in self.calib_df.iterrows():
            e_rot = float(r["rotameter_E"])
            i_ma = float(r["I_mA"])
            dp_mmws = float(r["dP_34_mmWS"])
            v_lit = float(r["V_lit"])
            t_sec = max(float(r["t_sec"]), 1e-6)

            q_ls = v_lit / t_sec
            q_norm_ls = q_ls * norm_factor
            q_m3s = q_ls * 1e-3
            rel_unc_pct = 100.0 * math.sqrt(
                (self.u_vol_lit / max(v_lit, 1e-6)) ** 2
                + (self.u_time_sec / t_sec) ** 2
            )
            dp_pa = dp_mmws * self.mmws_to_pa
            u_ms = q_m3s / area_pipe
            re_num = (rho_a * u_ms * self.pipe_d_m) / mu_a

            c_rows.append(
                {
                    "Α/Α": idx + 1,
                    "E_rot": e_rot,
                    "I_mA": i_ma,
                    "dP_34_mmWS": dp_mmws,
                    "dP_34_Pa": dp_pa,
                    "V_lit": v_lit,
                    "t_sec": t_sec,
                    "Q_Ls": q_ls,
                    "Q_norm_Ls": q_norm_ls,
                    "u_Q_pct": rel_unc_pct,
                    "Q_m3s": q_m3s,
                    "u_ms": u_ms,
                    "Re": re_num,
                }
            )
        self.calib_res_df = pd.DataFrame(c_rows)

        if self.calib_res_df.empty:
            e_arr = np.array([], dtype=float)
            q_ls_arr = np.array([], dtype=float)
            q_m3s_arr = np.array([], dtype=float)
            dp_pa_arr = np.array([], dtype=float)
            i_arr = np.array([], dtype=float)
        else:
            e_arr = self.calib_res_df["E_rot"].to_numpy(dtype=float)
            q_ls_arr = self.calib_res_df["Q_Ls"].to_numpy(dtype=float)
            q_m3s_arr = self.calib_res_df["Q_m3s"].to_numpy(dtype=float)
            dp_pa_arr = self.calib_res_df["dP_34_Pa"].to_numpy(dtype=float)
            i_arr = self.calib_res_df["I_mA"].to_numpy(dtype=float)

        ss_tot_q = (
            float(np.sum((q_ls_arr - np.mean(q_ls_arr)) ** 2))
            if len(q_ls_arr) > 0
            else 0.0
        )

        # 5.1.1 Ροόμετρο πλωτήρα: Q [L/s] = a_rot * E + b_rot
        valid_e = np.isfinite(e_arr) & np.isfinite(q_ls_arr)
        e_valid = e_arr[valid_e]
        q_rot_valid = q_ls_arr[valid_e]
        if len(e_valid) >= 2 and np.ptp(e_valid) > 1e-12:
            a_rot, b_rot = np.polyfit(e_valid, q_rot_valid, 1)
            q_rot_pred = a_rot * e_valid + b_rot
            ss_tot_rot = float(np.sum((q_rot_valid - np.mean(q_rot_valid)) ** 2))
            r2_rot = 1.0 - float(np.sum((q_rot_valid - q_rot_pred) ** 2)) / max(
                ss_tot_rot, 1e-12
            )
        else:
            a_rot, b_rot, r2_rot = 0.0, 0.0, 0.0

        # 5.1.2α Orifice νόμος ισχύος: Q [m³/s] = a_or * (ΔP [Pa])^n_or
        valid_or = (dp_pa_arr > 0) & (q_m3s_arr > 0)
        if np.sum(valid_or) >= 2 and np.ptp(dp_pa_arr[valid_or]) > 1e-12:
            n_or, log_a_or = np.polyfit(
                np.log(dp_pa_arr[valid_or]), np.log(q_m3s_arr[valid_or]), 1
            )
            a_or = float(math.exp(log_a_or))
            q_or_pred_ls = (a_or * (dp_pa_arr**n_or)) * 1e3
            r2_or = 1.0 - float(np.sum((q_ls_arr - q_or_pred_ls) ** 2)) / max(
                ss_tot_q, 1e-12
            )
        else:
            a_or, n_or, r2_or = 0.0, 0.5, 0.0

        # 5.1.2β Orifice έλεγχος γραμμικότητας Q² [L²/s²] = m_q2 * ΔP [Pa] + c_q2
        q2_arr = q_ls_arr**2
        if len(dp_pa_arr) >= 2 and np.ptp(dp_pa_arr) > 1e-12:
            m_q2, c_q2 = np.polyfit(dp_pa_arr, q2_arr, 1)
            q2_pred = m_q2 * dp_pa_arr + c_q2
            ss_tot_q2 = float(np.sum((q2_arr - np.mean(q2_arr)) ** 2))
            r2_q2 = 1.0 - float(np.sum((q2_arr - q2_pred) ** 2)) / max(ss_tot_q2, 1e-12)
        else:
            m_q2, c_q2, r2_q2 = 0.0, 0.0, 0.0

        # 5.1.2γ Ηλεκτρικό σήμα: γραμμικό Q [L/s] = a_i * I + b_i
        if len(i_arr) >= 2 and np.ptp(i_arr) > 1e-12:
            a_i, b_i = np.polyfit(i_arr, q_ls_arr, 1)
            q_i_pred = a_i * i_arr + b_i
            r2_i = 1.0 - float(np.sum((q_ls_arr - q_i_pred) ** 2)) / max(
                ss_tot_q, 1e-12
            )
        else:
            a_i, b_i, r2_i = 0.0, 0.0, 0.0
        i_zero_est = -b_i / a_i if abs(a_i) > 1e-9 else 4.0

        self.calib_fits = {
            "a_rot": float(a_rot),
            "b_rot": float(b_rot),
            "r2_rot": float(r2_rot),
            "e_min": float(np.min(e_valid)) if len(e_valid) > 0 else 0.0,
            "e_max": float(np.max(e_valid)) if len(e_valid) > 0 else 0.0,
            "a_or": float(a_or),
            "n_or": float(n_or),
            "r2_or": float(r2_or),
            "m_q2": float(m_q2),
            "c_q2": float(c_q2),
            "r2_q2": float(r2_q2),
            "a_i": float(a_i),
            "b_i": float(b_i),
            "r2_i": float(r2_i),
            "i_zero_est": float(i_zero_est),
        }

        # Α.2 Τριπλός έλεγχος παροχής αναφοράς & υπολογισμός απωλειών
        dp_ref_mmws = (
            self.orifice_ref_dp_mmws
            if self.orifice_ref_dp_mmws is not None
            else (
                float(self.losses_df.iloc[0]["dP_34_mmWS"])
                if not self.losses_df.empty
                else 0.0
            )
        )
        dp_ref_pa = dp_ref_mmws * self.mmws_to_pa

        q_from_rot_ls = a_rot * self.rotameter_ref_reading + b_rot
        q_from_i_ls = a_i * self.orifice_ref_ma + b_i
        q_from_dp_ls = (
            (a_or * (dp_ref_pa**n_or)) * 1e3 if dp_ref_pa > 0 else q_from_rot_ls
        )

        q_rep_ls = (q_from_rot_ls + q_from_i_ls + q_from_dp_ls) / 3.0
        q_rep_m3s = q_rep_ls * 1e-3
        u_rep = q_rep_m3s / area_pipe
        q_dyn_pa = 0.5 * rho_a * (u_rep**2)
        re_rep = (rho_a * u_rep * self.pipe_d_m) / mu_a

        self.station_a_flow_check = {
            "Q_from_rot_Ls": float(q_from_rot_ls),
            "Q_from_I_Ls": float(q_from_i_ls),
            "Q_from_dP_Ls": float(q_from_dp_ls),
            "dP_ref_Pa": float(dp_ref_pa),
            "Q_rep_Ls": float(q_rep_ls),
            "Q_rep_m3s": float(q_rep_m3s),
            "u_rep_ms": float(u_rep),
            "q_dyn_Pa": float(q_dyn_pa),
            "Re_rep": float(re_rep),
        }

        loss_rows = []
        for idx, r in self.losses_df.iterrows():
            opening = float(r["valve_opening_pct"])
            dp12_pa = float(r["dP_12_mmWS"]) * self.mmws_to_pa
            dp34_pa = float(r["dP_34_mmWS"]) * self.mmws_to_pa
            dp56_pa = float(r["dP_56_mmWS"]) * self.mmws_to_pa
            dp78_pa = float(r["dP_78_mmWS"]) * self.mmws_to_pa
            dp89_pa = float(r["dP_89_mmWS"]) * self.mmws_to_pa

            k_valve_b = dp12_pa / max(q_dyn_pa, 1e-9)
            k_orifice = dp34_pa / max(q_dyn_pa, 1e-9)
            k_elbow_1 = dp56_pa / max(q_dyn_pa, 1e-9)
            k_elbow_2 = dp78_pa / max(q_dyn_pa, 1e-9)
            f_darcy = (dp89_pa * self.pipe_d_m) / max(self.pipe_l_89_m * q_dyn_pa, 1e-9)

            loss_rows.append(
                {
                    "Α/Α": idx + 1,
                    "valve_opening_pct": opening,
                    "dP_12_mmWS": float(r["dP_12_mmWS"]),
                    "dP_34_mmWS": float(r["dP_34_mmWS"]),
                    "dP_56_mmWS": float(r["dP_56_mmWS"]),
                    "dP_78_mmWS": float(r["dP_78_mmWS"]),
                    "dP_89_mmWS": float(r["dP_89_mmWS"]),
                    "K_B": k_valve_b,
                    "K_orifice": k_orifice,
                    "K_elbow_56": k_elbow_1,
                    "K_elbow_78": k_elbow_2,
                    "f_D": f_darcy,
                }
            )
        self.losses_res_df = pd.DataFrame(loss_rows)

        rel_eps = self.pipe_roughness_m / self.pipe_d_m
        f_moody = _colebrook_white(re_rep, rel_eps)
        f_blasius = (
            0.3164 * (re_rep**-0.25) if re_rep > 2300 else 64.0 / max(re_rep, 1.0)
        )
        f_exp_100 = (
            float(self.losses_res_df.iloc[0]["f_D"])
            if not self.losses_res_df.empty
            else 0.0
        )
        err_fd = abs(f_exp_100 - f_moody) / f_moody * 100.0 if f_moody > 0 else 0.0

        self.darcy_summary = {
            "Re": float(re_rep),
            "regime": "Τυρβώδης (Re > 4000)"
            if re_rep > 4000
            else ("Μεταβατική" if re_rep >= 2300 else "Στρωτή"),
            "rel_roughness": float(rel_eps),
            "f_D_exp": float(f_exp_100),
            "f_D_moody": float(f_moody),
            "f_D_blasius": float(f_blasius),
            "err_pct": float(err_fd),
            "k_elbow_lit": self.k_elbow_lit,
        }

    # =========================================================================
    # ΣΤΑΘΜΟΣ Β — Φυγοκεντρικές Αντλίες & Σπηλαίωση
    # =========================================================================
    def _spiral_area_m2(self, line_label: str) -> float:
        """Υπολογίζει τη σωστή διατομή ροής ανάλογα με τον/τους σπιράλ σωλήνες κατάθλιψης."""
        lbl = line_label.replace(" ", "").lower()
        a_3 = math.pi * (0.003**2) / 4.0
        a_10 = math.pi * (0.010**2) / 4.0
        if "3mm" in lbl and "10mm" in lbl:
            return a_3 + a_10
        if "3mm" in lbl:
            return a_3
        if "10mm" in lbl:
            return a_10
        return math.pi * (self.manifold_d_m**2) / 4.0

    def _compute_station_b(self) -> None:
        rho_w = self.rho_water
        g = self.g
        a_manifold = math.pi * (self.manifold_d_m**2) / 4.0

        # Β.1 Αντλία 1 μόνη της
        p1_rows = []
        for idx, r in self.pump1_df.iterrows():
            line_str = str(r["line"])
            q1_ind = float(r["Q1_ind"])
            q_lmin = (q1_ind / 100.0) * self.q1_max_lmin
            q_m3s = q_lmin / 60000.0
            q_m3h = q_lmin * 0.06

            p_in_bar = float(r["P_in_bar"])
            p_in1_bar = float(r.get("P_in1_bar", p_in_bar))
            p_out1_bar = float(r.get("P_out1_bar", r["P_out_bar"]))
            p_out_bar = float(r["P_out_bar"])

            ps_bar = p_in1_bar if (abs(p_in1_bar) > 1e-6 or q_lmin == 0) else p_in_bar
            pd_bar = p_out1_bar if (abs(p_out1_bar) > 1e-6) else p_out_bar

            ps_pa = ps_bar * 1e5
            pd_pa = pd_bar * 1e5
            ps_abs_pa = ps_pa + self.p_atm_pa

            u_pump = q_m3s / a_manifold
            a_spiral = self._spiral_area_m2(line_str)
            u_spiral = (q_m3s / a_spiral) if q_m3s > 0 else 0.0

            h_pump = ((pd_pa - ps_pa) / (rho_w * g)) + self.dz_pump_m
            w_hyd_w = rho_w * g * q_m3s * h_pump

            # Bernoulli από δεξαμενή (z_tank = -0.5 m, P=0) έως είσοδο αντλίας (z=0, P=Ps)
            h_fs = self.z_tank_m - (ps_pa / (rho_w * g)) - ((u_pump**2) / (2.0 * g))
            # Bernoulli από έξοδο αντλίας (z=0, P=Pd) έως επιστροφή δεξαμενής (z_tank, P=0)
            h_fd = (
                (pd_pa / (rho_w * g)) + ((u_spiral**2) / (2.0 * g)) - self.z_tank_m
                if q_m3s > 0
                else 0.0
            )
            npsh_a = (
                (ps_abs_pa / (rho_w * g))
                + ((u_pump**2) / (2.0 * g))
                - (self.pv_water_pa / (rho_w * g))
            )

            p1_rows.append(
                {
                    "Α/Α": idx + 1,
                    "line": line_str,
                    "Q1_ind": q1_ind,
                    "Q_Lmin": q_lmin,
                    "Q_m3h": q_m3h,
                    "Q_m3s": q_m3s,
                    "P_s_bar": ps_bar,
                    "P_d_bar": pd_bar,
                    "u_spiral_ms": u_spiral,
                    "h_fs_m": h_fs,
                    "h_fd_m": h_fd,
                    "NPSH_A_m": npsh_a,
                    "H_P_m": h_pump,
                    "W_h_W": w_hyd_w,
                }
            )
        self.pump1_res_df = pd.DataFrame(p1_rows)

        # Έναρξη σπηλαίωσης
        p_cav_pa = self.p_cav_bar * 1e5
        p_cav_abs_pa = p_cav_pa + self.p_atm_pa
        npsh_cav = (p_cav_abs_pa - self.pv_water_pa) / (rho_w * g)
        self.cavitation_res = {
            "P_cav_gauge_bar": self.p_cav_bar,
            "P_cav_abs_kPa": p_cav_abs_pa / 1000.0,
            "P_v_kPa": self.pv_water_pa / 1000.0,
            "NPSH_A_cav_m": float(npsh_cav),
        }

        # Β.2 Παράλληλη σύνδεση
        par_rows = []
        for idx, r in self.parallel_df.iterrows():
            q1_ind = float(r["Q1_ind"])
            q2_ind = float(r["Q2_ind"])
            q1_lmin = (q1_ind / 100.0) * self.q1_max_lmin
            q2_lmin = (q2_ind / 250.0) * self.q2_max_lmin
            q_tot_lmin = q1_lmin + q2_lmin
            q_tot_m3s = q_tot_lmin / 60000.0

            p_in_bar = float(r["P_in_bar"])
            p_in1_bar = (
                float(r["P_in1_bar"]) if pd.notna(r.get("P_in1_bar")) else p_in_bar
            )
            p_in2_bar = (
                float(r["P_in2_bar"]) if pd.notna(r.get("P_in2_bar")) else p_in1_bar
            )
            p_out1_bar = float(r["P_out1_bar"])
            p_out2_bar = float(r["P_out2_bar"])
            p_out_bar = float(r["P_out_bar"])

            h_1 = ((p_out1_bar - p_in1_bar) * 1e5 / (rho_w * g)) + self.dz_pump_m
            h_2 = ((p_out2_bar - p_in2_bar) * 1e5 / (rho_w * g)) + self.dz_pump_m
            h_tot = ((p_out_bar - p_in_bar) * 1e5 / (rho_w * g)) + self.dz_pump_m
            w_hyd_w = rho_w * g * q_tot_m3s * h_tot

            par_rows.append(
                {
                    "Α/Α": idx + 1,
                    "line": str(r["line"]),
                    "Q1_Lmin": q1_lmin,
                    "Q2_Lmin": q2_lmin,
                    "Q_tot_Lmin": q_tot_lmin,
                    "Q_tot_m3h": q_tot_lmin * 0.06,
                    "Q_tot_m3s": q_tot_m3s,
                    "H_P1_m": h_1,
                    "H_P2_m": h_2,
                    "H_P_m": h_tot,
                    "W_h_W": w_hyd_w,
                }
            )
        self.parallel_res_df = pd.DataFrame(par_rows)

        # Β.3 Σύνδεση σε σειρά
        ser_rows = []
        for idx, r in self.series_df.iterrows():
            q2_ind = float(r["Q2_ind"])
            q_lmin = (q2_ind / 250.0) * self.q2_max_lmin
            q_m3s = q_lmin / 60000.0

            p_in_bar = float(r["P_in_bar"])
            p_in1_bar = float(r["P_in1_bar"])
            p_out1_bar = float(r["P_out1_bar"])
            p_in2_bar = float(r["P_in2_bar"])
            p_out2_bar = float(r["P_out2_bar"])
            p_out_raw_val = r.get("P_out_bar")
            p_out_raw = float(p_out_raw_val) if pd.notna(p_out_raw_val) else np.nan
            p_out_bar = (
                p_out2_bar
                if (
                    p_out2_bar > 1.0
                    and (not math.isfinite(p_out_raw) or p_out_raw <= 0.0)
                )
                else p_out_raw
            )

            h_1 = ((p_out1_bar - p_in1_bar) * 1e5 / (rho_w * g)) + self.dz_pump_m
            h_2 = ((p_out2_bar - p_in2_bar) * 1e5 / (rho_w * g)) + self.dz_pump_m
            h_tot = ((p_out_bar - p_in_bar) * 1e5 / (rho_w * g)) + self.dz_pump_m
            w_hyd_w = rho_w * g * q_m3s * h_tot

            ser_rows.append(
                {
                    "Α/Α": idx + 1,
                    "line": str(r["line"]),
                    "Q2_ind": q2_ind,
                    "Q_Lmin": q_lmin,
                    "Q_m3h": q_lmin * 0.06,
                    "Q_m3s": q_m3s,
                    "H_P1_m": h_1,
                    "H_P2_m": h_2,
                    "H_sum_m": h_1 + h_2,
                    "H_P_m": h_tot,
                    "W_h_W": w_hyd_w,
                }
            )
        self.series_res_df = pd.DataFrame(ser_rows)

        # Προσαρμογές μοντέλων H_P(Q) = H_0 - K_p * Q^2
        h0_1, kp_1 = (
            _fit_centrifugal_hq(
                self.pump1_res_df["Q_m3s"].to_numpy(),
                self.pump1_res_df["H_P_m"].to_numpy(),
            )
            if not self.pump1_res_df.empty
            else (0.0, 0.0)
        )
        h0_p, kp_p = (
            _fit_centrifugal_hq(
                self.parallel_res_df["Q_tot_m3s"].to_numpy(),
                self.parallel_res_df["H_P_m"].to_numpy(),
            )
            if not self.parallel_res_df.empty
            else (0.0, 0.0)
        )
        h0_s, kp_s = (
            _fit_centrifugal_hq(
                self.series_res_df["Q_m3s"].to_numpy(),
                self.series_res_df["H_P_m"].to_numpy(),
            )
            if not self.series_res_df.empty
            else (0.0, 0.0)
        )
        self.pump_fits = {
            "single_H0": h0_1,
            "single_Kp": kp_1,
            "parallel_H0": h0_p,
            "parallel_Kp": kp_p,
            "series_H0": h0_s,
            "series_Kp": kp_s,
        }

    # =========================================================================
    # ΣΤΑΘΜΟΣ Γ — Αντλίες Θετικής Εκτόπισης (Διαφραγματική & Γραναζωτή)
    # =========================================================================
    def _compute_station_c(self) -> None:
        # Γ.1 Αντλία διαφράγματος διπλής δράσης
        dia_rows = []
        for idx, r in self.diaphragm_df.iterrows():
            p_air = float(r["P_air_bar"])
            v1 = float(r["V1_lit"]) if pd.notna(r.get("V1_lit")) else np.nan
            t1 = float(r["t1_sec"]) if pd.notna(r.get("t1_sec")) else np.nan
            v2 = float(r["V2_lit"]) if pd.notna(r.get("V2_lit")) else np.nan
            t2 = float(r["t2_sec"]) if pd.notna(r.get("t2_sec")) else np.nan

            q1_lmin = (
                (v1 / t1) * 60.0
                if (math.isfinite(v1) and math.isfinite(t1) and t1 > 0)
                else np.nan
            )
            q2_lmin = (
                (v2 / t2) * 60.0
                if (math.isfinite(v2) and math.isfinite(t2) and t2 > 0)
                else np.nan
            )

            dia_rows.append(
                {
                    "Α/Α": idx + 1,
                    "P_air_bar": p_air,
                    "V1_lit": v1,
                    "t1_sec": t1,
                    "Q1_Lmin": q1_lmin,
                    "V2_lit": v2,
                    "t2_sec": t2,
                    "Q2_Lmin": q2_lmin,
                }
            )
        self.diaphragm_res_df = pd.DataFrame(dia_rows)

        # Γ.2 Γραναζωτή αντλία (λάδι SAE 90)
        if self.gear_vd_input is not None and self.gear_vd_input > 0:
            self.gear_vd_cm3_rev = self.gear_vd_input
            self.gear_vd_estimated = False
        elif not self.gear_df.empty:
            low_res = self.gear_df[self.gear_df["outlet_line"] == 2]
            ref_df = low_res if not low_res.empty else self.gear_df
            q_ref_lmin = (
                ref_df["Q_ind"].to_numpy(dtype=float) / 100.0
            ) * self.gear_q_max_lmin
            n_ref_rpm = ref_df["N_rpm"].to_numpy(dtype=float)
            slope_l_rev = float(
                np.sum(n_ref_rpm * q_ref_lmin) / max(np.sum(n_ref_rpm**2), 1e-9)
            )
            self.gear_vd_cm3_rev = (slope_l_rev / 0.95) * 1000.0
            self.gear_vd_estimated = True
        else:
            self.gear_vd_cm3_rev = 35.0
            self.gear_vd_estimated = True

        gear_rows = []
        vd_m3_rev = self.gear_vd_cm3_rev * 1e-6
        for idx, r in self.gear_df.iterrows():
            outlet = int(r["outlet_line"])
            q_ind = float(r["Q_ind"])
            p_in_bar = float(r["P_in_bar"])
            p_out_bar = float(r["P_out_bar"])
            n_rpm = float(r["N_rpm"])

            q_lmin = (q_ind / 100.0) * self.gear_q_max_lmin
            q_m3s = q_lmin / 60000.0
            n_rps = n_rpm / 60.0
            q_th_m3s = vd_m3_rev * n_rps
            q_th_lmin = q_th_m3s * 60000.0
            q_slip_lmin = q_th_lmin - q_lmin
            eta_v = q_m3s / q_th_m3s if q_th_m3s > 0 else 0.0
            dp_bar = p_out_bar - p_in_bar
            w_hyd_w = (dp_bar * 1e5) * q_m3s

            gear_rows.append(
                {
                    "Α/Α": idx + 1,
                    "outlet_line": outlet,
                    "Q_ind": q_ind,
                    "P_in_bar": p_in_bar,
                    "P_out_bar": p_out_bar,
                    "dP_bar": dp_bar,
                    "N_rpm": n_rpm,
                    "Q_Lmin": q_lmin,
                    "Q_th_Lmin": q_th_lmin,
                    "Q_slip_Lmin": q_slip_lmin,
                    "eta_v": eta_v,
                    "W_h_W": w_hyd_w,
                }
            )
        self.gear_res_df = pd.DataFrame(gear_rows)

    # =========================================================================
    # Αναλυτικά Βήματα Πράξεων (Native Word Equations OMML σε 3 στάδια)
    # =========================================================================
    @staticmethod
    def _add_3stage_eq(
        doc,
        label: str,
        sym_latex: str,
        sub_latex: str,
        res_latex: str,
    ) -> None:
        """Προσθέτει ετικέτα και 3 διαδοχικές OMML εξισώσεις (Τύπος / Αντικατάσταση / Αποτέλεσμα)."""
        add_formatted_paragraph(doc, label)
        add_word_equation(doc, sym_latex)
        add_word_equation(doc, sub_latex)
        add_word_equation(doc, res_latex)

    def _format_calib_step(self, doc, r: pd.Series) -> None:
        e_str = f"{r['E_rot']:.1f}" if pd.notna(r["E_rot"]) else "—"
        add_formatted_paragraph(
            doc,
            f"Μέτρηση {int(r['Α/Α'])} (E = {e_str}, I = {r['I_mA']:.2f} mA, ΔP_3-4 = {r['dP_34_mmWS']:.1f} mmWS):",
            bold=True,
        )
        self._add_3stage_eq(
            doc,
            "• Ογκομετρική παροχή:",
            r"Q = \frac{V}{t}",
            rf"Q = \frac{{{r['V_lit']:.2f}\,\text{{L}}}}{{{r['t_sec']:.2f}\,\text{{s}}}}",
            rf"Q = {r['Q_Ls']:.3f}\,\text{{L/s}} = {r['Q_m3s']:.3e}\,\text{{m}}^3/\text{{s}}",
        )
        t_k = self.air_props["T_K"]
        self._add_3stage_eq(
            doc,
            "• Ανηγμένη παροχή σε κανονικές συνθήκες:",
            r"Q_n = Q \cdot \sqrt{\frac{P_{\text{atm}}}{101325\,\text{Pa}} \cdot \frac{273.15\,\text{K}}{T}}",
            rf"Q_n = \left({r['Q_Ls']:.3f}\,\text{{L/s}}\right) \cdot \sqrt{{\frac{{{self.p_atm_pa:.0f}\,\text{{Pa}}}}{{101325\,\text{{Pa}}}} \cdot \frac{{273.15\,\text{{K}}}}{{{t_k:.2f}\,\text{{K}}}}}}",
            rf"Q_n = {r['Q_norm_Ls']:.3f}\,\text{{L/s}}",
        )
        self._add_3stage_eq(
            doc,
            "• Σχετική αβεβαιότητα παροχής:",
            r"\frac{u_Q}{Q} = \sqrt{\left(\frac{u_V}{V}\right)^2 + \left(\frac{u_t}{t}\right)^2} \times 100\%",
            rf"\frac{{u_Q}}{{Q}} = \sqrt{{\left(\frac{{{self.u_vol_lit:.2f}\,\text{{L}}}}{{{r['V_lit']:.2f}\,\text{{L}}}}\right)^2 + \left(\frac{{{self.u_time_sec:.2f}\,\text{{s}}}}{{{r['t_sec']:.2f}\,\text{{s}}}}\right)^2}} \times 100\%",
            rf"\frac{{u_Q}}{{Q}} = \pm {r['u_Q_pct']:.2f}\%",
        )
        self._add_3stage_eq(
            doc,
            "• Διαφορά πίεσης διαφράγματος:",
            r"\Delta P_{3-4} = \Delta P_{3-4,\text{mmWS}} \cdot \rho_{\text{H}_2\text{O}} \cdot g \cdot 10^{-3}",
            rf"\Delta P_{{3-4}} = \left({r['dP_34_mmWS']:.1f}\,\text{{mmWS}}\right) \cdot \left(1000\,\text{{kg/m}}^3\right) \cdot \left({self.g:.2f}\,\text{{m/s}}^2\right) \cdot 10^{{-3}}",
            rf"\Delta P_{{3-4}} = {r['dP_34_Pa']:.1f}\,\text{{Pa}}",
        )
        self._add_3stage_eq(
            doc,
            "• Μέση ταχύτητα ροής:",
            r"u = \frac{Q}{A}",
            rf"u = \frac{{{r['Q_m3s']:.3e}\,\text{{m}}^3/\text{{s}}}}{{{self.pipe_area_m2:.3e}\,\text{{m}}^2}}",
            rf"u = {r['u_ms']:.2f}\,\text{{m/s}}",
        )
        self._add_3stage_eq(
            doc,
            "• Αριθμός Reynolds:",
            r"\text{Re} = \frac{\rho_{\text{air}} \cdot u \cdot D}{\mu_{\text{air}}}",
            rf"\text{{Re}} = \frac{{\left({self.air_props['rho']:.3f}\,\text{{kg/m}}^3\right) \cdot \left({r['u_ms']:.2f}\,\text{{m/s}}\right) \cdot \left({self.pipe_d_m:.4f}\,\text{{m}}\right)}}{{{self.air_props['mu']:.3e}\,\text{{Pa}}\cdot\text{{s}}}}",
            rf"\text{{Re}} = {r['Re']:.0f}",
        )

    def _format_pump1_step(self, doc, r: pd.Series) -> None:
        add_formatted_paragraph(
            doc,
            f"Διαμόρφωση «{r['line']}» (Ένδειξη Q_1 = {r['Q1_ind']:.1f}):",
            bold=True,
        )
        self._add_3stage_eq(
            doc,
            "• Ογκομετρική παροχή:",
            r"Q = \frac{Q_{1,\text{ind}}}{100} \cdot Q_{1,\max}",
            rf"Q = \frac{{{r['Q1_ind']:.1f}}}{{100}} \cdot \left({self.q1_max_lmin:.1f}\,\text{{L/min}}\right)",
            rf"Q = {r['Q_Lmin']:.2f}\,\text{{L/min}} = {r['Q_m3s']:.3e}\,\text{{m}}^3/\text{{s}}",
        )
        ps_pa = r["P_s_bar"] * 1e5
        pd_pa = r["P_d_bar"] * 1e5
        self._add_3stage_eq(
            doc,
            "• Μανομετρικό ύψος αντλίας:",
            r"H_P = \frac{P_d - P_s}{\rho_w \cdot g} + \Delta z_{\text{pump}}",
            rf"H_P = \frac{{\left({pd_pa:.0f}\,\text{{Pa}}\right) - \left({ps_pa:.0f}\,\text{{Pa}}\right)}}{{\left({self.rho_water:.1f}\,\text{{kg/m}}^3\right) \cdot \left({self.g:.2f}\,\text{{m/s}}^2\right)}} + \left({self.dz_pump_m:.2f}\,\text{{m}}\right)",
            rf"H_P = {r['H_P_m']:.2f}\,\text{{m}}",
        )
        a_manifold = math.pi * (self.manifold_d_m**2) / 4.0
        u_pump = r["Q_m3s"] / a_manifold
        self._add_3stage_eq(
            doc,
            "• Απώλειες γραμμής αναρρόφησης:",
            r"h_{f,s} = z_{\text{tank}} - \frac{P_s}{\rho_w \cdot g} - \frac{u_{\text{pump}}^2}{2g}",
            rf"h_{{f,s}} = \left({self.z_tank_m:.2f}\,\text{{m}}\right) - \frac{{{ps_pa:.0f}\,\text{{Pa}}}}{{\left({self.rho_water:.1f}\,\text{{kg/m}}^3\right) \cdot \left({self.g:.2f}\,\text{{m/s}}^2\right)}} - \frac{{\left({u_pump:.3f}\,\text{{m/s}}\right)^2}}{{2 \cdot \left({self.g:.2f}\,\text{{m/s}}^2\right)}}",
            rf"h_{{f,s}} = {r['h_fs_m']:.2f}\,\text{{m}}",
        )
        self._add_3stage_eq(
            doc,
            "• Απώλειες γραμμής κατάθλιψης:",
            r"h_{f,d} = \frac{P_d}{\rho_w \cdot g} + \frac{u_{\text{spiral}}^2}{2g} - z_{\text{tank}}",
            rf"h_{{f,d}} = \frac{{{pd_pa:.0f}\,\text{{Pa}}}}{{\left({self.rho_water:.1f}\,\text{{kg/m}}^3\right) \cdot \left({self.g:.2f}\,\text{{m/s}}^2\right)}} + \frac{{\left({r['u_spiral_ms']:.3f}\,\text{{m/s}}\right)^2}}{{2 \cdot \left({self.g:.2f}\,\text{{m/s}}^2\right)}} - \left({self.z_tank_m:.2f}\,\text{{m}}\right)",
            rf"h_{{f,d}} = {r['h_fd_m']:.2f}\,\text{{m}}",
        )
        ps_abs_pa = ps_pa + self.p_atm_pa
        self._add_3stage_eq(
            doc,
            "• Διαθέσιμο καθαρό θετικό ύψος αναρρόφησης:",
            r"\text{NPSH}_A = \frac{P_{s,\text{abs}}}{\rho_w \cdot g} + \frac{u_{\text{pump}}^2}{2g} - \frac{P_v}{\rho_w \cdot g}",
            rf"\text{{NPSH}}_A = \frac{{{ps_abs_pa:.0f}\,\text{{Pa}}}}{{\left({self.rho_water:.1f}\,\text{{kg/m}}^3\right) \cdot \left({self.g:.2f}\,\text{{m/s}}^2\right)}} + \frac{{\left({u_pump:.3f}\,\text{{m/s}}\right)^2}}{{2 \cdot \left({self.g:.2f}\,\text{{m/s}}^2\right)}} - \frac{{{self.pv_water_pa:.0f}\,\text{{Pa}}}}{{\left({self.rho_water:.1f}\,\text{{kg/m}}^3\right) \cdot \left({self.g:.2f}\,\text{{m/s}}^2\right)}}",
            rf"\text{{NPSH}}_A = {r['NPSH_A_m']:.2f}\,\text{{m}}",
        )
        self._add_3stage_eq(
            doc,
            "• Ωφέλιμη υδραυλική ισχύς:",
            r"\dot{W}_h = \rho_w \cdot g \cdot Q \cdot H_P",
            rf"\dot{{W}}_h = \left({self.rho_water:.1f}\,\text{{kg/m}}^3\right) \cdot \left({self.g:.2f}\,\text{{m/s}}^2\right) \cdot \left({r['Q_m3s']:.3e}\,\text{{m}}^3/\text{{s}}\right) \cdot \left({r['H_P_m']:.2f}\,\text{{m}}\right)",
            rf"\dot{{W}}_h = {r['W_h_W']:.1f}\,\text{{W}}",
        )

    def _format_gear_step(self, doc, r: pd.Series) -> None:
        add_formatted_paragraph(
            doc,
            f"Αγωγός {int(r['outlet_line'])} — N = {r['N_rpm']:.1f} rpm (Ένδειξη Q = {r['Q_ind']:.1f}):",
            bold=True,
        )
        self._add_3stage_eq(
            doc,
            "• Πραγματική ογκομετρική παροχή:",
            r"Q = \frac{Q_{\text{ind}}}{100} \cdot Q_{\max,\text{gear}}",
            rf"Q = \frac{{{r['Q_ind']:.1f}}}{{100}} \cdot \left({self.gear_q_max_lmin:.1f}\,\text{{L/min}}\right)",
            rf"Q = {r['Q_Lmin']:.2f}\,\text{{L/min}}",
        )
        self._add_3stage_eq(
            doc,
            "• Θεωρητική παροχή εκτοπίσματος:",
            r"Q_{\text{th}} = V_d \cdot N \cdot 10^{-3}",
            rf"Q_{{\text{{th}}}} = \left({self.gear_vd_cm3_rev:.2f}\,\text{{cm}}^3/\text{{rev}}\right) \cdot \left({r['N_rpm']:.1f}\,\text{{rpm}}\right) \cdot 10^{{-3}}",
            rf"Q_{{\text{{th}}}} = {r['Q_th_Lmin']:.2f}\,\text{{L/min}}",
        )
        self._add_3stage_eq(
            doc,
            "• Παροχή διαρροής (slip):",
            r"Q_{\text{slip}} = Q_{\text{th}} - Q",
            rf"Q_{{\text{{slip}}}} = \left({r['Q_th_Lmin']:.2f}\,\text{{L/min}}\right) - \left({r['Q_Lmin']:.2f}\,\text{{L/min}}\right)",
            rf"Q_{{\text{{slip}}}} = {r['Q_slip_Lmin']:.2f}\,\text{{L/min}}",
        )
        self._add_3stage_eq(
            doc,
            "• Διαφορά πίεσης:",
            r"\Delta P = P_{\text{out}} - P_{\text{in}}",
            rf"\Delta P = \left({r['P_out_bar']:.2f}\,\text{{bar}}\right) - \left({r['P_in_bar']:.2f}\,\text{{bar}}\right)",
            rf"\Delta P = {r['dP_bar']:.2f}\,\text{{bar}}",
        )
        self._add_3stage_eq(
            doc,
            "• Ογκομετρικός βαθμός απόδοσης:",
            r"\eta_v = \frac{Q}{Q_{\text{th}}} \times 100\%",
            rf"\eta_v = \frac{{{r['Q_Lmin']:.2f}\,\text{{L/min}}}}{{{r['Q_th_Lmin']:.2f}\,\text{{L/min}}}} \times 100\%",
            rf"\eta_v = {r['eta_v'] * 100:.1f}\%",
        )

    # =========================================================================
    # 10 Διαγράμματα (Ενότητες 5.1 – 5.5 του οδηγού)
    # =========================================================================
    def plot_station_a_rotameter(self, show_title: bool = True):
        fig, ax = plt.subplots(figsize=(7.0, 4.3), dpi=150)
        df = (
            self.calib_res_df.dropna(subset=["E_rot", "Q_Ls"])
            if not self.calib_res_df.empty
            else self.calib_res_df
        )
        f = self.calib_fits
        if not df.empty:
            ax.plot(
                df["E_rot"], df["Q_Ls"], "o", markersize=7, label="Πειραματικά σημεία"
            )
            e_line = np.linspace(df["E_rot"].min(), df["E_rot"].max(), 50)
            ax.plot(
                e_line,
                f["a_rot"] * e_line + f["b_rot"],
                "--",
                linewidth=2,
                label=rf"$Q = {f['a_rot']:.4f}\cdot E {f['b_rot']:+.4f}$ ($R^{{2}}={f['r2_rot']:.4f}$)",
            )
        ax.set_xlabel(r"Ένδειξη ροομέτρου πλωτήρα $E$ [-]")
        ax.set_ylabel(r"Ογκομετρική παροχή $Q$ [L/s]")
        if show_title:
            ax.set_title("Καμπύλη βαθμονόμησης ροομέτρου πλωτήρα")
        ax.grid(True, linestyle="--", alpha=0.5)
        ax.legend()
        fig.tight_layout()
        return fig

    def plot_station_a_orifice(self, show_title: bool = True):
        fig, ax = plt.subplots(figsize=(7.0, 4.3), dpi=150)
        df = self.calib_res_df
        f = self.calib_fits
        if not df.empty:
            ax.plot(
                df["dP_34_Pa"],
                df["Q_Ls"],
                "s",
                markersize=7,
                color="darkorange",
                label="Πειραματικά σημεία",
            )
            dp_grid = np.linspace(
                max(df["dP_34_Pa"].min(), 0.1), df["dP_34_Pa"].max(), 80
            )
            q_fit_ls = (f["a_or"] * (dp_grid ** f["n_or"])) * 1e3
            ax.plot(
                dp_grid,
                q_fit_ls,
                "-",
                linewidth=2,
                color="firebrick",
                label=rf"$Q = {f['a_or'] * 1e3:.4f}\cdot\Delta P^{{{f['n_or']:.4f}}}$ L/s ($R^{{2}}={f['r2_or']:.4f}$)",
            )
        ax.set_xlabel(r"Διαφορά πίεσης διαφράγματος $\Delta P_{3-4}$ [Pa]")
        ax.set_ylabel(r"Ογκομετρική παροχή $Q$ [L/s]")
        if show_title:
            ax.set_title(r"Καμπύλη βαθμονόμησης διαφράγματος $Q(\Delta P)$")
        ax.grid(True, linestyle="--", alpha=0.5)
        ax.legend()
        fig.tight_layout()
        return fig

    def plot_station_a_orifice_q2(self, show_title: bool = True):
        fig, ax = plt.subplots(figsize=(7.0, 4.3), dpi=150)
        df = self.calib_res_df
        f = self.calib_fits
        if not df.empty:
            q2_vals = df["Q_Ls"] ** 2
            ax.plot(
                df["dP_34_Pa"],
                q2_vals,
                "d",
                markersize=7,
                color="teal",
                label=r"Πειραματικά σημεία ($Q^{2}$)",
            )
            dp_grid = np.linspace(df["dP_34_Pa"].min(), df["dP_34_Pa"].max(), 50)
            ax.plot(
                dp_grid,
                f["m_q2"] * dp_grid + f["c_q2"],
                "--",
                linewidth=2,
                color="darkslategray",
                label=rf"$Q^{{2}} = {f['m_q2']:.4f}\cdot\Delta P {f['c_q2']:+.4f}$ ($R^{{2}}={f['r2_q2']:.4f}$)",
            )
        ax.set_xlabel(r"Διαφορά πίεσης διαφράγματος $\Delta P_{3-4}$ [Pa]")
        ax.set_ylabel(r"Τετράγωνο παροχής $Q^{2}$ [(L/s)$^{2}$]")
        if show_title:
            ax.set_title(r"Έλεγχος γραμμικότητας διαφράγματος $Q^{2}(\Delta P)$")
        ax.grid(True, linestyle="--", alpha=0.5)
        ax.legend()
        fig.tight_layout()
        return fig

    def plot_station_a_current(self, show_title: bool = True):
        fig, ax = plt.subplots(figsize=(7.0, 4.3), dpi=150)
        df = self.calib_res_df
        f = self.calib_fits
        if not df.empty:
            ax.plot(
                df["I_mA"],
                df["Q_Ls"],
                "^",
                markersize=7,
                color="seagreen",
                label="Πειραματικά σημεία",
            )
            i_grid = np.linspace(df["I_mA"].min(), df["I_mA"].max(), 50)
            ax.plot(
                i_grid,
                f["a_i"] * i_grid + f["b_i"],
                "--",
                linewidth=2,
                color="darkgreen",
                label=rf"$Q = {f['a_i']:.4f}\cdot I {f['b_i']:+.4f}$ ($R^{{2}}={f['r2_i']:.4f}$)",
            )
        ax.set_xlabel(r"Ηλεκτρικό σήμα μετατροπέα $I$ [mA]")
        ax.set_ylabel(r"Ογκομετρική παροχή $Q$ [L/s]")
        if show_title:
            ax.set_title(r"Βαθμονόμηση ηλεκτρικού σήματος μετατροπέα $Q(I)$")
        ax.grid(True, linestyle="--", alpha=0.5)
        ax.legend()
        fig.tight_layout()
        return fig

    def plot_station_a_valve_b(self, show_title: bool = True):
        fig, ax = plt.subplots(figsize=(7.0, 4.3), dpi=150)
        df = self.losses_res_df.sort_values("valve_opening_pct")
        if not df.empty:
            ax.plot(
                df["valve_opening_pct"],
                df["K_B"],
                "D-",
                linewidth=2,
                markersize=7,
                color="purple",
            )
        ax.set_xlabel("Άνοιγμα βάνας B [%]")
        ax.set_ylabel(r"Συντελεστής τοπικής απώλειας $K_B$ [-]")
        if show_title:
            ax.set_title(r"Μεταβολή του συντελεστή απωλειών $K_B$ με το άνοιγμα της βάνας")
        ax.grid(True, linestyle="--", alpha=0.5)
        fig.tight_layout()
        return fig

    def plot_station_b_characteristics(self, show_title: bool = True):
        fig, ax = plt.subplots(figsize=(7.3, 4.7), dpi=150)
        pf = self.pump_fits
        if not self.pump1_res_df.empty:
            df1 = self.pump1_res_df.sort_values("Q_Lmin")
            ax.plot(
                df1["Q_Lmin"],
                df1["H_P_m"],
                "o",
                markersize=7,
                color="tab:blue",
                label="Αντλία 1 (Πειραματικά)",
            )
            q_grid = np.linspace(0.0, max(df1["Q_Lmin"].max() * 1.05, 1.0), 60)
            q_grid_m3s = q_grid / 60000.0
            h_fit_1 = pf["single_H0"] - pf["single_Kp"] * (q_grid_m3s**2)
            ax.plot(
                q_grid,
                h_fit_1,
                "-",
                linewidth=2,
                color="tab:blue",
                label=r"Προσαρμογή αντλίας 1 ($H_0 - K\cdot Q^{2}$)",
            )
            ax.plot(
                q_grid,
                2.0 * h_fit_1,
                ":",
                linewidth=1.4,
                color="tab:green",
                label=r"Θεωρητική σύνδεση σε σειρά ($2\cdot H_1$)",
            )
            ax.plot(
                2.0 * q_grid,
                h_fit_1,
                ":",
                linewidth=1.4,
                color="darkorange",
                label=r"Θεωρητική παράλληλη σύνδεση ($2\cdot Q_1$)",
            )

        if not self.parallel_res_df.empty:
            dfp = self.parallel_res_df.sort_values("Q_tot_Lmin")
            ax.plot(
                dfp["Q_tot_Lmin"],
                dfp["H_P_m"],
                "s",
                markersize=7,
                color="darkorange",
                label="Παράλληλα (Πειραματικά)",
            )
            qp_grid = np.linspace(0.0, max(dfp["Q_tot_Lmin"].max() * 1.05, 1.0), 50)
            ax.plot(
                qp_grid,
                pf["parallel_H0"] - pf["parallel_Kp"] * ((qp_grid / 60000.0) ** 2),
                "--",
                linewidth=1.8,
                color="darkorange",
                label="Προσαρμογή Παράλληλα",
            )

        if not self.series_res_df.empty:
            dfs = self.series_res_df.sort_values("Q_Lmin")
            ax.plot(
                dfs["Q_Lmin"],
                dfs["H_P_m"],
                "^",
                markersize=7,
                color="seagreen",
                label="Σε Σειρά (Πειραματικά)",
            )
            qs_grid = np.linspace(0.0, max(dfs["Q_Lmin"].max() * 1.05, 1.0), 50)
            ax.plot(
                qs_grid,
                pf["series_H0"] - pf["series_Kp"] * ((qs_grid / 60000.0) ** 2),
                "--",
                linewidth=1.8,
                color="seagreen",
                label="Προσαρμογή Σε Σειρά",
            )

        ax.set_xlabel(r"Ογκομετρική παροχή $Q$ [L/min]")
        ax.set_ylabel(r"Μανομετρικό ύψος $H_P$ [m]")
        if show_title:
            ax.set_title(r"Χαρακτηριστικές καμπύλες $H(Q)$ φυγοκεντρικών αντλιών")
        ax.grid(True, linestyle="--", alpha=0.5)
        ax.legend(fontsize=8.0, ncol=2)
        fig.tight_layout()
        return fig

    def plot_station_b_power(self, show_title: bool = True):
        fig, ax = plt.subplots(figsize=(7.0, 4.3), dpi=150)
        if not self.pump1_res_df.empty:
            df1 = self.pump1_res_df.sort_values("Q_Lmin")
            ax.plot(df1["Q_Lmin"], df1["W_h_W"], "o-", linewidth=2, label="Αντλία 1")
        if not self.parallel_res_df.empty:
            dfp = self.parallel_res_df.sort_values("Q_tot_Lmin")
            ax.plot(
                dfp["Q_tot_Lmin"], dfp["W_h_W"], "s-", linewidth=2, label="Παράλληλα"
            )
        if not self.series_res_df.empty:
            dfs = self.series_res_df.sort_values("Q_Lmin")
            ax.plot(dfs["Q_Lmin"], dfs["W_h_W"], "^-", linewidth=2, label="Σε Σειρά")
        ax.set_xlabel(r"Ογκομετρική παροχή $Q$ [L/min]")
        ax.set_ylabel(r"Ωφέλιμη υδραυλική ισχύς $\dot{W}_h$ [W]")
        if show_title:
            ax.set_title(r"Ωφέλιμη υδραυλική ισχύς $\dot{W}_h$ συναρτήσει της παροχής")
        ax.grid(True, linestyle="--", alpha=0.5)
        ax.legend()
        fig.tight_layout()
        return fig

    def plot_station_c_diaphragm(self, show_title: bool = True):
        fig, ax = plt.subplots(figsize=(7.0, 4.3), dpi=150)
        df = self.diaphragm_res_df
        if not df.empty:
            valid1 = df.dropna(subset=["Q1_Lmin"])
            if not valid1.empty:
                ax.plot(
                    valid1["P_air_bar"],
                    valid1["Q1_Lmin"],
                    "o-",
                    linewidth=2,
                    markersize=7,
                    label=r"Αγωγός 1 ($Q_1$)",
                )
            valid2 = df.dropna(subset=["Q2_Lmin"])
            if not valid2.empty:
                ax.plot(
                    valid2["P_air_bar"],
                    valid2["Q2_Lmin"],
                    "s-",
                    linewidth=2,
                    markersize=7,
                    label=r"Αγωγός 2 ($Q_2$)",
                )
        ax.set_xlabel(r"Πίεση αέρα οδήγησης $P_{\mathrm{air}}$ [bar]")
        ax.set_ylabel(r"Παροχή νερού $Q$ [L/min]")
        if show_title:
            ax.set_title(r"Αντλία διαφράγματος: παροχή $Q$ συναρτήσει $P_{\mathrm{air}}$")
        ax.grid(True, linestyle="--", alpha=0.5)
        ax.legend()
        fig.tight_layout()
        return fig

    def plot_station_c_gear_p_vs_q(self, show_title: bool = True):
        fig, ax = plt.subplots(figsize=(7.0, 4.3), dpi=150)
        df = self.gear_res_df
        for line_id, marker, label in [
            (1, "o-", "Αγωγός 1 (Υψηλότερη αντίσταση)"),
            (2, "s-", "Αγωγός 2 (Χαμηλότερη αντίσταση)"),
        ]:
            sub = df[df["outlet_line"] == line_id].sort_values("Q_Lmin")
            if not sub.empty:
                ax.plot(
                    sub["Q_Lmin"],
                    sub["P_out_bar"],
                    marker,
                    linewidth=2,
                    markersize=7,
                    label=label,
                )
        ax.set_xlabel(r"Παροχή λαδιού $Q$ [L/min]")
        ax.set_ylabel(r"Πίεση εξόδου $P_{\mathrm{out}}$ [bar]")
        if show_title:
            ax.set_title(r"Γραναζωτή αντλία: πίεση εξόδου $P_{\mathrm{out}}$ συναρτήσει της παροχής")
        ax.grid(True, linestyle="--", alpha=0.5)
        ax.legend()
        fig.tight_layout()
        return fig

    def plot_station_c_gear_q_vs_n(self, show_title: bool = True):
        fig, ax = plt.subplots(figsize=(7.0, 4.3), dpi=150)
        df = self.gear_res_df
        for line_id, marker, label in [
            (1, "o-", "Αγωγός 1 (Πειραματική Q)"),
            (2, "s-", "Αγωγός 2 (Πειραματική Q)"),
        ]:
            sub = df[df["outlet_line"] == line_id].sort_values("N_rpm")
            if not sub.empty:
                ax.plot(
                    sub["N_rpm"],
                    sub["Q_Lmin"],
                    marker,
                    linewidth=2,
                    markersize=7,
                    label=label,
                )
        if not df.empty:
            n_grid = np.linspace(df["N_rpm"].min() * 0.95, df["N_rpm"].max() * 1.05, 50)
            q_th_grid = (self.gear_vd_cm3_rev * 1e-3) * n_grid
            tag = "εκτ." if self.gear_vd_estimated else "ονομ."
            ax.plot(
                n_grid,
                q_th_grid,
                "k--",
                linewidth=1.8,
                label=rf"Θεωρητική $Q_{{\mathrm{{th}}}} = V_d \cdot N$ ($V_d={self.gear_vd_cm3_rev:.1f}$ cm³/rev, {tag})",
            )
        ax.set_xlabel(r"Συχνότητα περιστροφής $N$ [rpm]")
        ax.set_ylabel(r"Παροχή λαδιού $Q$ [L/min]")
        if show_title:
            ax.set_title(r"Γραναζωτή αντλία: παροχή $Q$ συναρτήσει των στροφών $N$")
        ax.grid(True, linestyle="--", alpha=0.5)
        ax.legend()
        fig.tight_layout()
        return fig

    # =========================================================================
    # Σύνοψη για Gemini AI Reviewer
    # =========================================================================
    def get_summary_for_ai(self) -> dict:
        return {
            "lab": "Άσκηση 6: Μετρήσεις Μηχανικής Ρευστών και Αντλίες",
            "station_a_calibration": {
                k: round(v, 4) for k, v in self.calib_fits.items()
            },
            "station_a_darcy": {
                "Re": round(self.darcy_summary["Re"], 1),
                "f_D_exp": round(self.darcy_summary["f_D_exp"], 5),
                "f_D_moody": round(self.darcy_summary["f_D_moody"], 5),
                "err_pct": round(self.darcy_summary["err_pct"], 2),
                "k_elbow_lit": self.k_elbow_lit,
            },
            "station_a_valve_b": self.losses_res_df[
                ["valve_opening_pct", "K_B", "K_orifice", "K_elbow_56", "K_elbow_78"]
            ]
            .round(3)
            .to_dict(orient="records")
            if not self.losses_res_df.empty
            else [],
            "station_b_cavitation": {
                k: round(v, 3) for k, v in self.cavitation_res.items()
            },
            "station_b_pump1": self.pump1_res_df[
                ["Q_Lmin", "H_P_m", "h_fs_m", "h_fd_m", "NPSH_A_m", "W_h_W"]
            ]
            .round(3)
            .to_dict(orient="records")
            if not self.pump1_res_df.empty
            else [],
            "station_b_parallel": self.parallel_res_df[["Q_tot_Lmin", "H_P_m", "W_h_W"]]
            .round(3)
            .to_dict(orient="records")
            if not self.parallel_res_df.empty
            else [],
            "station_b_series": self.series_res_df[["Q_Lmin", "H_P_m", "W_h_W"]]
            .round(3)
            .to_dict(orient="records")
            if not self.series_res_df.empty
            else [],
            "station_c_diaphragm": self.diaphragm_res_df[
                ["P_air_bar", "Q1_Lmin", "Q2_Lmin"]
            ]
            .round(3)
            .to_dict(orient="records")
            if not self.diaphragm_res_df.empty
            else [],
            "station_c_gear": self.gear_res_df[
                ["outlet_line", "N_rpm", "P_out_bar", "Q_Lmin", "Q_th_Lmin", "eta_v"]
            ]
            .round(3)
            .to_dict(orient="records")
            if not self.gear_res_df.empty
            else [],
        }

    # =========================================================================
    # Εξαγωγή Αναφοράς Word (.docx)
    # =========================================================================
    def _embed_figure(self, doc, fig_fn, caps: CaptionSequence, title: str) -> None:
        fig = fig_fn(show_title=False)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=180)
        plt.close(fig)
        buf.seek(0)
        doc.add_picture(buf, width=Inches(6.0))
        caps.figure(doc, title)

    def generate_docx(self) -> io.BytesIO:
        doc = create_lab_document(
            "Εργαστηριακή Άσκηση 6: Μετρήσεις Μηχανικής Ρευστών και Αντλίες"
        )
        caps = CaptionSequence()

        # Ενότητα 5.1
        add_formatted_heading(
            doc, "5.1 Καμπύλες Βαθμονόμησης Ροομέτρων (Σταθμός Α1)", level=1
        )
        f = self.calib_fits
        t_k = self.air_props["T_K"]
        self._add_3stage_eq(
            doc,
            "• Πυκνότητα αέρα (Νόμος Ιδανικών Αερίων):",
            r"\rho_{\text{air}} = \frac{P_{\text{atm}}}{R_{\text{air}} \cdot T}",
            rf"\rho_{{\text{{air}}}} = \frac{{{self.p_atm_pa:.0f}\,\text{{Pa}}}}{{\left(287.05\,\text{{J/(kg}}\cdot\text{{K)}}\right) \cdot \left({t_k:.2f}\,\text{{K}}\right)}}",
            rf"\rho_{{\text{{air}}}} = {self.air_props['rho']:.3f}\,\text{{kg/m}}^3",
        )
        self._add_3stage_eq(
            doc,
            "• Δυναμικό ιξώδες αέρα (Σχέση Sutherland):",
            r"\mu_{\text{air}} = \mu_0 \left(\frac{T}{T_0}\right)^{3/2} \frac{T_0 + S}{T + S}",
            rf"\mu_{{\text{{air}}}} = \left(1.716\times 10^{{-5}}\,\text{{Pa}}\cdot\text{{s}}\right)\left(\frac{{{t_k:.2f}\,\text{{K}}}}{{273.15\,\text{{K}}}}\right)^{{3/2}}\frac{{273.15\,\text{{K}} + 110.4\,\text{{K}}}}{{{t_k:.2f}\,\text{{K}} + 110.4\,\text{{K}}}}",
            rf"\mu_{{\text{{air}}}} = {self.air_props['mu']:.3e}\,\text{{Pa}}\cdot\text{{s}}",
        )
        self._add_3stage_eq(
            doc,
            f"• 5.1.1 Ροόμετρο πλωτήρα (εύρος E ∈ [{f['e_min']:.1f}, {f['e_max']:.1f}], R² = {f['r2_rot']:.4f}):",
            r"Q = a_{\text{rot}} \cdot E + b_{\text{rot}}",
            rf"Q = \left({f['a_rot']:.5f}\,\text{{L/s}}\right) \cdot E + \left({f['b_rot']:+.5f}\,\text{{L/s}}\right)",
            rf"Q(E) = {f['a_rot']:.5f} E {f['b_rot']:+.5f}\,\text{{L/s}}",
        )
        self._add_3stage_eq(
            doc,
            f"• 5.1.2α Ροόμετρο διαφράγματος — Νόμος ισχύος (R² = {f['r2_or']:.4f}):",
            r"Q = a_{\text{or}} \cdot \left(\Delta P_{3-4}\right)^{n_{\text{or}}}",
            rf"Q = \left({f['a_or']:.3e}\,\text{{m}}^3/(\text{{s}}\cdot\text{{Pa}}^{{n}})\right) \cdot \left(\Delta P_{{3-4}}\,[\text{{Pa}}]\right)^{{{f['n_or']:.4f}}}",
            rf"Q(\Delta P) = {f['a_or']:.3e}\,\Delta P^{{{f['n_or']:.4f}}}\,\text{{m}}^3/\text{{s}}",
        )
        self._add_3stage_eq(
            doc,
            f"• 5.1.2β Έλεγχος γραμμικότητας Q²(ΔP) (R² = {f['r2_q2']:.4f}):",
            r"Q^2 = m_{Q^2} \cdot \Delta P_{3-4} + c_{Q^2}",
            rf"Q^2 = \left({f['m_q2']:.4f}\,\frac{{(\text{{L/s}})^2}}{{\text{{Pa}}}}\right)\Delta P_{{3-4}} + \left({f['c_q2']:+.4f}\,(\text{{L/s}})^2\right)",
            rf"Q^2(\Delta P) = {f['m_q2']:.4f}\,\Delta P {f['c_q2']:+.4f}\,(\text{{L/s}})^2",
        )
        self._add_3stage_eq(
            doc,
            f"• 5.1.2γ Μετατροπέας σήματος ρεύματος (R² = {f['r2_i']:.4f}, I_0 = {f['i_zero_est']:.2f} mA):",
            r"Q = a_I \cdot I + b_I",
            rf"Q = \left({f['a_i']:.5f}\,\frac{{\text{{L/s}}}}{{\text{{mA}}}}\right) I + \left({f['b_i']:+.5f}\,\text{{L/s}}\right)",
            rf"Q(I) = {f['a_i']:.5f} I {f['b_i']:+.5f}\,\text{{L/s}}",
        )
        if not self.calib_res_df.empty:
            self._format_calib_step(doc, self.calib_res_df.iloc[0])
            t_cal = pd.DataFrame(
                {
                    "E_rot (-)": self.calib_res_df["E_rot"].round(1),
                    "I (mA)": self.calib_res_df["I_mA"].round(2),
                    "ΔP₃₋₄ (Pa)": self.calib_res_df["dP_34_Pa"].round(1),
                    "Q (L/s)": self.calib_res_df["Q_Ls"].round(3),
                    "Q_n (L/s)": self.calib_res_df["Q_norm_Ls"].round(3),
                    "u_Q/Q (%)": self.calib_res_df["u_Q_pct"].round(2),
                    "Re (-)": self.calib_res_df["Re"].round(0),
                }
            )
            caps.table(doc, "Βαθμονόμηση ροομέτρων")
            add_styled_table(doc, t_cal)

        for fig_fn, title in (
            (self.plot_station_a_rotameter, "Καμπύλη βαθμονόμησης ροομέτρου πλωτήρα"),
            (self.plot_station_a_orifice, "Καμπύλη βαθμονόμησης διαφράγματος"),
            (self.plot_station_a_orifice_q2, "Έλεγχος γραμμικότητας διαφράγματος"),
            (self.plot_station_a_current, "Βαθμονόμηση ηλεκτρικού σήματος μετατροπέα"),
        ):
            self._embed_figure(doc, fig_fn, caps, title)

        # Ενότητα 5.2
        add_formatted_heading(
            doc, "5.2 Τοπικές Απώλειες και Συντελεστής Darcy f_D (Σταθμός Α2)", level=1
        )
        fc = self.station_a_flow_check
        ds = self.darcy_summary
        self._add_3stage_eq(
            doc,
            "• Τριπλός έλεγχος αντιπροσωπευτικής παροχής:",
            r"Q_{\text{rep}} = \frac{Q_{\text{rot}}(E) + Q_I(I) + Q_{\Delta P}(\Delta P)}{3}",
            rf"Q_{{\text{{rep}}}} = \frac{{{fc['Q_from_rot_Ls']:.3f}\,\text{{L/s}} + {fc['Q_from_I_Ls']:.3f}\,\text{{L/s}} + {fc['Q_from_dP_Ls']:.3f}\,\text{{L/s}}}}{{3}}",
            rf"Q_{{\text{{rep}}}} = {fc['Q_rep_Ls']:.3f}\,\text{{L/s}} = {fc['Q_rep_m3s']:.3e}\,\text{{m}}^3/\text{{s}}",
        )
        self._add_3stage_eq(
            doc,
            "• Δυναμική πίεση αναφοράς:",
            r"q_{\text{dyn}} = \frac{1}{2} \rho_{\text{air}} u_{\text{rep}}^2",
            rf"q_{{\text{{dyn}}}} = \frac{{1}}{{2}}\left({self.air_props['rho']:.3f}\,\text{{kg/m}}^3\right)\left({fc['u_rep_ms']:.2f}\,\text{{m/s}}\right)^2",
            rf"q_{{\text{{dyn}}}} = {fc['q_dyn_Pa']:.2f}\,\text{{Pa}}",
        )
        if not self.losses_res_df.empty:
            r0 = self.losses_res_df.iloc[0]
            dp89_pa0 = float(r0["dP_89_mmWS"]) * self.mmws_to_pa
            self._add_3stage_eq(
                doc,
                f"• 5.2.3 Πειραματικός συντελεστής τριβής Darcy (L = {self.pipe_l_89_m:.2f} m, D = {self.pipe_d_m * 1000:.1f} mm, Re = {ds['Re']:.0f} — {ds['regime']}):",
                r"f_{D,\text{exp}} = \frac{\Delta P_{8-9} \cdot D}{L_{8-9} \cdot q_{\text{dyn}}}",
                rf"f_{{D,\text{{exp}}}} = \frac{{\left({dp89_pa0:.2f}\,\text{{Pa}}\right) \cdot \left({self.pipe_d_m:.4f}\,\text{{m}}\right)}}{{\left({self.pipe_l_89_m:.2f}\,\text{{m}}\right) \cdot \left({fc['q_dyn_Pa']:.2f}\,\text{{Pa}}\right)}}",
                rf"f_{{D,\text{{exp}}}} = {ds['f_D_exp']:.5f}",
            )
        self._add_3stage_eq(
            doc,
            f"• Σχετικό σφάλμα έναντι εξίσωσης Colebrook-White / Moody (ε/D = {ds['rel_roughness']:.2e}, f_D,Moody = {ds['f_D_moody']:.5f}, f_D,Blasius = {ds['f_D_blasius']:.5f}):",
            r"\%\text{Σφάλμα} = \frac{|f_{D,\text{exp}} - f_{D,\text{Moody}}|}{f_{D,\text{Moody}}} \times 100\%",
            rf"\%\text{{Σφάλμα}} = \frac{{|{ds['f_D_exp']:.5f} - {ds['f_D_moody']:.5f}|}}{{{ds['f_D_moody']:.5f}}} \times 100\%",
            rf"\%\text{{Σφάλμα}} = {ds['err_pct']:.2f}\%",
        )
        add_formatted_paragraph(
            doc,
            f"• 5.2.2 Βιβλιογραφικός συντελεστής τοπικών απωλειών γωνιών 90°: K_βιβλ = {ds['k_elbow_lit']:.2f}",
        )
        if not self.losses_res_df.empty:
            t_loss = pd.DataFrame(
                {
                    "Άνοιγμα Βάνας (%)": self.losses_res_df["valve_opening_pct"].round(
                        0
                    ),
                    "K_B (-)": self.losses_res_df["K_B"].round(2),
                    "K_orifice (-)": self.losses_res_df["K_orifice"].round(2),
                    "K_γωνία(5-6) (-)": self.losses_res_df["K_elbow_56"].round(3),
                    "K_γωνία(7-8) (-)": self.losses_res_df["K_elbow_78"].round(3),
                    "f_D (-)": self.losses_res_df["f_D"].round(5),
                }
            )
            caps.table(doc, "Τοπικές απώλειες και συντελεστής Darcy")
            add_styled_table(doc, t_loss)
        self._embed_figure(doc, self.plot_station_a_valve_b, caps, "Συντελεστής απωλειών βάνας")

        # Ενότητα 5.3
        add_formatted_heading(
            doc, "5.3 Φυγοκεντρικές Αντλίες & Σπηλαίωση (Σταθμός Β)", level=1
        )
        cav = self.cavitation_res
        pf = self.pump_fits
        add_formatted_paragraph(
            doc,
            f"• Παραδοχές αναφοράς: z_tank = {self.z_tank_m:.2f} m, Δz_pump = {self.dz_pump_m:.2f} m, "
            f"P_v({self.t_amb_c:.1f} °C) = {cav['P_v_kPa']:.2f} kPa, D_manifold = {self.manifold_d_m * 1000:.0f} mm.",
        )
        p_cav_abs_pa = cav["P_cav_abs_kPa"] * 1000.0
        self._add_3stage_eq(
            doc,
            "• 5.3.1 Διαθέσιμο NPSH στην έναρξη σπηλαίωσης:",
            r"\text{NPSH}_{A,\text{cav}} = \frac{P_{\text{cav,abs}} - P_v}{\rho_w \cdot g}",
            rf"\text{{NPSH}}_{{A,\text{{cav}}}} = \frac{{{p_cav_abs_pa:.0f}\,\text{{Pa}} - {self.pv_water_pa:.0f}\,\text{{Pa}}}}{{\left({self.rho_water:.1f}\,\text{{kg/m}}^3\right) \cdot \left({self.g:.2f}\,\text{{m/s}}^2\right)}}",
            rf"\text{{NPSH}}_{{A,\text{{cav}}}} = {cav['NPSH_A_cav_m']:.2f}\,\text{{m}}",
        )
        self._add_3stage_eq(
            doc,
            "• Προσαρμογή χαρακτηριστικής καμπύλης Αντλίας 1:",
            r"H_P(Q) = H_0 - K_p \cdot Q^2",
            rf"H_P(Q) = \left({pf['single_H0']:.2f}\,\text{{m}}\right) - \left({pf['single_Kp']:.3e}\,\frac{{\text{{s}}^2}}{{\text{{m}}^5}}\right) Q^2",
            rf"H_{{0,\text{{single}}}} = {pf['single_H0']:.2f}\,\text{{m}},\; H_{{0,\text{{par}}}} = {pf['parallel_H0']:.2f}\,\text{{m}},\; H_{{0,\text{{ser}}}} = {pf['series_H0']:.2f}\,\text{{m}}",
        )
        if not self.pump1_res_df.empty:
            self._format_pump1_step(doc, self.pump1_res_df.iloc[0])
            t_p1 = pd.DataFrame(
                {
                    "Γραμμή": self.pump1_res_df["line"],
                    "Q (L/min)": self.pump1_res_df["Q_Lmin"].round(2),
                    "h_f,s (m)": self.pump1_res_df["h_fs_m"].round(2),
                    "h_f,d (m)": self.pump1_res_df["h_fd_m"].round(2),
                    "NPSH_A (m)": self.pump1_res_df["NPSH_A_m"].round(2),
                    "H_P (m)": self.pump1_res_df["H_P_m"].round(2),
                    "Ẇ_h (W)": self.pump1_res_df["W_h_W"].round(1),
                }
            )
            caps.table(doc, "Αντλία 1")
            add_styled_table(doc, t_p1)

        if not self.parallel_res_df.empty:
            add_formatted_heading(
                doc, "5.3.4β Παράλληλη Σύνδεση (Αντλία 1 + Αντλία 2)", level=2
            )
            t_par = pd.DataFrame(
                {
                    "Γραμμή": self.parallel_res_df["line"],
                    "Q₁ (L/min)": self.parallel_res_df["Q1_Lmin"].round(2),
                    "Q₂ (L/min)": self.parallel_res_df["Q2_Lmin"].round(2),
                    "Q_ολ (L/min)": self.parallel_res_df["Q_tot_Lmin"].round(2),
                    "H_P1 (m)": self.parallel_res_df["H_P1_m"].round(2),
                    "H_P2 (m)": self.parallel_res_df["H_P2_m"].round(2),
                    "H_P,ολ (m)": self.parallel_res_df["H_P_m"].round(2),
                    "Ẇ_h (W)": self.parallel_res_df["W_h_W"].round(1),
                }
            )
            caps.table(doc, "Παράλληλη σύνδεση αντλιών")
            add_styled_table(doc, t_par)

        if not self.series_res_df.empty:
            add_formatted_heading(
                doc, "5.3.4γ Σύνδεση σε Σειρά (Αντλία 1 + Αντλία 2)", level=2
            )
            t_ser = pd.DataFrame(
                {
                    "Γραμμή": self.series_res_df["line"],
                    "Q (L/min)": self.series_res_df["Q_Lmin"].round(2),
                    "H_P1 (m)": self.series_res_df["H_P1_m"].round(2),
                    "H_P2 (m)": self.series_res_df["H_P2_m"].round(2),
                    "H₁+H₂ (m)": self.series_res_df["H_sum_m"].round(2),
                    "H_P,ολ (m)": self.series_res_df["H_P_m"].round(2),
                    "Ẇ_h (W)": self.series_res_df["W_h_W"].round(1),
                }
            )
            caps.table(doc, "Σύνδεση αντλιών σε σειρά")
            add_styled_table(doc, t_ser)

        for fig_fn, title in (
            (self.plot_station_b_characteristics, "Χαρακτηριστικές καμπύλες φυγοκεντρικών αντλιών"),
            (self.plot_station_b_power, "Υδραυλική ισχύς συναρτήσει της παροχής"),
        ):
            self._embed_figure(doc, fig_fn, caps, title)

        # Ενότητα 5.4
        add_formatted_heading(
            doc, "5.4 Αντλία Διαφράγματος Διπλής Δράσης (Σταθμός Γ1)", level=1
        )
        if not self.diaphragm_res_df.empty:
            t_dia = pd.DataFrame(
                {
                    "P_air (bar)": self.diaphragm_res_df["P_air_bar"].round(2),
                    "V₁ (L)": self.diaphragm_res_df["V1_lit"].round(2),
                    "t₁ (s)": self.diaphragm_res_df["t1_sec"].round(2),
                    "Q₁ (L/min)": self.diaphragm_res_df["Q1_Lmin"].round(2),
                    "Q₂ (L/min)": self.diaphragm_res_df["Q2_Lmin"].round(2),
                }
            )
            caps.table(doc, "Αντλία διαφράγματος")
            add_styled_table(doc, t_dia)
        self._embed_figure(doc, self.plot_station_c_diaphragm, caps, "Παροχή αντλίας διαφράγματος")

        # Ενότητα 5.5
        add_formatted_heading(
            doc, "5.5 Γραναζωτή Αντλία Λαδιού SAE 90 (Σταθμός Γ2)", level=1
        )
        if not self.gear_res_df.empty:
            self._format_gear_step(doc, self.gear_res_df.iloc[0])
            t_gear = pd.DataFrame(
                {
                    "Αγωγός": self.gear_res_df["outlet_line"],
                    "N (rpm)": self.gear_res_df["N_rpm"].round(1),
                    "ΔP (bar)": self.gear_res_df["dP_bar"].round(2),
                    "Q (L/min)": self.gear_res_df["Q_Lmin"].round(2),
                    "Q_th (L/min)": self.gear_res_df["Q_th_Lmin"].round(2),
                    "Q_slip (L/min)": self.gear_res_df["Q_slip_Lmin"].round(2),
                    "η_v (%)": (self.gear_res_df["eta_v"] * 100.0).round(1),
                }
            )
            caps.table(doc, "Γραναζωτή αντλία")
            add_styled_table(doc, t_gear)

        for fig_fn, title in (
            (self.plot_station_c_gear_p_vs_q, "Πίεση εξόδου γραναζωτής αντλίας"),
            (self.plot_station_c_gear_q_vs_n, "Παροχή γραναζωτής αντλίας συναρτήσει των στροφών"),
        ):
            self._embed_figure(doc, fig_fn, caps, title)

        # Παράρτημα
        doc.add_page_break()
        add_formatted_heading(
            doc, "Παράρτημα: Αναλυτικοί Υπολογισμοί Υπόλοιπων Μετρήσεων", level=1
        )
        for i in range(1, len(self.calib_res_df)):
            self._format_calib_step(doc, self.calib_res_df.iloc[i])
        for i in range(1, len(self.pump1_res_df)):
            self._format_pump1_step(doc, self.pump1_res_df.iloc[i])
        for i in range(1, len(self.gear_res_df)):
            self._format_gear_step(doc, self.gear_res_df.iloc[i])

        out_buf = io.BytesIO()
        doc.save(out_buf)
        out_buf.seek(0)
        return out_buf


if __name__ == "__main__":
    sample_calib = pd.DataFrame(
        [
            {
                "rotameter_E": 16.0,
                "I_mA": 4.9,
                "dP_34_mmWS": 77.0,
                "V_lit": 10.0,
                "t_sec": 20.01,
            },
            {
                "rotameter_E": 29.0,
                "I_mA": 8.3,
                "dP_34_mmWS": 155.0,
                "V_lit": 10.0,
                "t_sec": 7.95,
            },
            {
                "rotameter_E": 34.0,
                "I_mA": 10.1,
                "dP_34_mmWS": 169.0,
                "V_lit": 20.0,
                "t_sec": 15.19,
            },
            {
                "rotameter_E": np.nan,
                "I_mA": 11.2,
                "dP_34_mmWS": 218.0,
                "V_lit": 20.0,
                "t_sec": 19.18,
            },
        ]
    )
    sample_losses = pd.DataFrame(
        [
            {
                "valve_opening_pct": 100.0,
                "dP_12_mmWS": 5.0,
                "dP_34_mmWS": 193.0,
                "dP_56_mmWS": 5.0,
                "dP_78_mmWS": 3.0,
                "dP_89_mmWS": 10.0,
            },
            {
                "valve_opening_pct": 70.0,
                "dP_12_mmWS": 28.0,
                "dP_34_mmWS": 192.0,
                "dP_56_mmWS": 5.0,
                "dP_78_mmWS": 2.0,
                "dP_89_mmWS": 10.0,
            },
            {
                "valve_opening_pct": 50.0,
                "dP_12_mmWS": 64.0,
                "dP_34_mmWS": 188.0,
                "dP_56_mmWS": 5.0,
                "dP_78_mmWS": 1.5,
                "dP_89_mmWS": 10.0,
            },
        ]
    )
    sample_pump1 = pd.DataFrame(
        [
            {
                "line": "3 mm + 10 mm",
                "Q1_ind": 90.0,
                "P_in_bar": -0.18,
                "P_in1_bar": -0.19,
                "P_out1_bar": 3.2,
                "P_out_bar": 2.85,
            },
            {
                "line": "3 mm",
                "Q1_ind": 10.0,
                "P_in_bar": -0.01,
                "P_in1_bar": 0.0,
                "P_out1_bar": 3.6,
                "P_out_bar": 3.65,
            },
            {
                "line": "10 mm",
                "Q1_ind": 89.0,
                "P_in_bar": -0.16,
                "P_in1_bar": -0.16,
                "P_out1_bar": 3.2,
                "P_out_bar": 3.00,
            },
            {
                "line": "Κλειστή κατάθλιψη",
                "Q1_ind": 0.0,
                "P_in_bar": 0.0,
                "P_in1_bar": 0.0,
                "P_out1_bar": 3.7,
                "P_out_bar": 3.8,
            },
        ]
    )
    sample_parallel = pd.DataFrame(
        [
            {
                "line": "3 mm + 10 mm",
                "Q1_ind": 46.0,
                "Q2_ind": 99.0,
                "P_in_bar": -0.18,
                "P_in1_bar": -0.17,
                "P_out1_bar": 3.4,
                "P_in2_bar": np.nan,
                "P_out2_bar": 3.1,
                "P_out_bar": 3.2,
            },
            {
                "line": "Κλειστή κατάθλιψη",
                "Q1_ind": 0.0,
                "Q2_ind": 0.0,
                "P_in_bar": 0.0,
                "P_in1_bar": 0.0,
                "P_out1_bar": 3.7,
                "P_in2_bar": np.nan,
                "P_out2_bar": 3.55,
                "P_out_bar": 3.8,
            },
        ]
    )
    sample_series = pd.DataFrame(
        [
            {
                "line": "10 mm",
                "Q2_ind": 150.0,
                "P_in_bar": -0.29,
                "P_in1_bar": -0.30,
                "P_out1_bar": 2.9,
                "P_in2_bar": 2.3,
                "P_out2_bar": 5.5,
                "P_out_bar": 4.5,
            },
            {
                "line": "Κλειστή κατάθλιψη",
                "Q2_ind": 0.0,
                "P_in_bar": 0.0,
                "P_in1_bar": 0.0,
                "P_out1_bar": 3.5,
                "P_in2_bar": 2.8,
                "P_out2_bar": 7.0,
                "P_out_bar": 0.0,
            },
        ]
    )
    sample_diaphragm = pd.DataFrame(
        [
            {
                "P_air_bar": 1.2,
                "V1_lit": (math.pi * (0.22**2) / 4.0) * 0.28 * 1000.0,
                "t1_sec": 20.08,
                "V2_lit": np.nan,
                "t2_sec": np.nan,
            },
            {
                "P_air_bar": 1.5,
                "V1_lit": (math.pi * (0.22**2) / 4.0) * 0.25 * 1000.0,
                "t1_sec": 16.90,
                "V2_lit": np.nan,
                "t2_sec": np.nan,
            },
            {
                "P_air_bar": 2.0,
                "V1_lit": (math.pi * (0.22**2) / 4.0) * 0.22 * 1000.0,
                "t1_sec": 14.10,
                "V2_lit": np.nan,
                "t2_sec": np.nan,
            },
        ]
    )
    sample_gear = pd.DataFrame(
        [
            {
                "outlet_line": 1,
                "Q_ind": 67.0,
                "P_in_bar": -0.15,
                "P_out_bar": 1.90,
                "N_rpm": 146.3,
            },
            {
                "outlet_line": 1,
                "Q_ind": 61.0,
                "P_in_bar": -0.14,
                "P_out_bar": 1.70,
                "N_rpm": 132.9,
            },
            {
                "outlet_line": 1,
                "Q_ind": 56.0,
                "P_in_bar": -0.24,
                "P_out_bar": 1.55,
                "N_rpm": 122.9,
            },
            {
                "outlet_line": 1,
                "Q_ind": 49.0,
                "P_in_bar": -0.19,
                "P_out_bar": 1.35,
                "N_rpm": 108.9,
            },
            {
                "outlet_line": 2,
                "Q_ind": 74.0,
                "P_in_bar": -0.16,
                "P_out_bar": 0.80,
                "N_rpm": 146.3,
            },
            {
                "outlet_line": 2,
                "Q_ind": 67.0,
                "P_in_bar": -0.15,
                "P_out_bar": 0.70,
                "N_rpm": 132.2,
            },
            {
                "outlet_line": 2,
                "Q_ind": 62.0,
                "P_in_bar": -0.14,
                "P_out_bar": 0.65,
                "N_rpm": 122.9,
            },
            {
                "outlet_line": 2,
                "Q_ind": 55.0,
                "P_in_bar": -0.13,
                "P_out_bar": 0.55,
                "N_rpm": 108.9,
            },
        ]
    )

    lab = Lab6FluidPumps(
        calib_df=sample_calib,
        losses_df=sample_losses,
        pump1_df=sample_pump1,
        parallel_df=sample_parallel,
        series_df=sample_series,
        diaphragm_df=sample_diaphragm,
        gear_df=sample_gear,
    )

    print("=== VALIDATION WARNINGS ===")
    for w in lab.validate_physical_bounds():
        print("-", w)

    print("\n=== STATION A: FITS, FLOW CHECK & DARCY ===")
    print(lab.calib_fits)
    print(lab.station_a_flow_check)
    print(lab.darcy_summary)

    print("\n=== STATION B: PUMP 1, SERIES & CAVITATION ===")
    print(lab.cavitation_res)
    print(
        lab.pump1_res_df[
            ["line", "Q_Lmin", "H_P_m", "h_fs_m", "h_fd_m", "NPSH_A_m", "W_h_W"]
        ]
    )
    print(lab.series_res_df[["line", "Q_Lmin", "H_P_m", "W_h_W"]])

    print("\n=== STATION C: GEAR PUMP ===")
    print(f"Estimated V_d = {lab.gear_vd_cm3_rev:.2f} cm³/rev")
    print(
        lab.gear_res_df[
            ["outlet_line", "N_rpm", "dP_bar", "Q_Lmin", "Q_th_Lmin", "eta_v"]
        ]
    )

    docx_io = lab.generate_docx()
    with open("test_lab6.docx", "wb") as f_out:
        f_out.write(docx_io.read())
    print("\nSaved test_lab6.docx successfully!")
