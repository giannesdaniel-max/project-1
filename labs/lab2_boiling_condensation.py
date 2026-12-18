import io
import math

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from docx.shared import Inches

from utils.docx_equations import add_3stage_equation
from utils.docx_helpers import (
    CaptionSequence,
    add_formatted_heading,
    add_formatted_paragraph,
    add_styled_table,
    create_lab_document,
)
from utils.security import enforce_dataframe_row_limits, validate_dataframe_bounds

# Πίνακας κορεσμού Forane 141b (R-141b) — Πηγή: NIST Chemistry WebBook (Παράρτημα Β)
_NIST_R141B = pd.DataFrame([
    # P_MPa, T_C,    rho_l,  v_v,      h_l,    h_v,    cp_l,   mu_l_uPas, k_l,      sigma_mNm
    (0.05,   13.374, 1256.1, 0.39755,  215.15, 446.65, 1.1393, 467.78,    0.093904, 19.641),
    (0.06,   17.935, 1247.4, 0.33546,  220.36, 449.75, 1.1448, 443.07,    0.092613, 19.071),
    (0.07,   21.926, 1239.7, 0.29058,  224.94, 452.46, 1.1499, 422.92,    0.091488, 18.575),
    (0.08,   25.488, 1232.8, 0.25657,  229.05, 454.89, 1.1545, 405.99,    0.090490, 18.135),
    (0.09,   28.715, 1226.6, 0.22987,  232.79, 457.09, 1.1589, 391.44,    0.089590, 17.737),
    (0.10,   31.671, 1220.8, 0.20833,  236.23, 459.11, 1.1631, 378.73,    0.088769, 17.375),
    (0.11,   34.404, 1215.4, 0.19058,  239.41, 460.98, 1.1670, 367.47,    0.088014, 17.041),
    (0.12,   36.950, 1210.4, 0.17569,  242.39, 462.71, 1.1708, 357.39,    0.087314, 16.731),
    (0.13,   39.335, 1205.6, 0.16301,  245.19, 464.34, 1.1744, 348.27,    0.086662, 16.441),
    (0.14,   41.581, 1201.1, 0.15208,  247.84, 465.87, 1.1779, 339.96,    0.086050, 16.169),
    (0.15,   43.706, 1196.8, 0.14255,  250.35, 467.32, 1.1812, 332.33,    0.085473, 15.913),
    (0.16,   45.725, 1192.7, 0.13418,  252.74, 468.70, 1.1845, 325.30,    0.084928, 15.670),
    (0.17,   47.648, 1188.8, 0.12675,  255.03, 470.01, 1.1876, 318.77,    0.084411, 15.439),
    (0.18,   49.485, 1185.1, 0.12012,  257.22, 471.26, 1.1907, 312.70,    0.083919, 15.219),
    (0.19,   51.246, 1181.4, 0.11416,  259.32, 472.46, 1.1937, 307.01,    0.083449, 15.009),
    (0.20,   52.937, 1178.0, 0.10878,  261.34, 473.61, 1.1966, 301.68,    0.083000, 14.808),
    (0.21,   54.564, 1174.6, 0.10389,  263.30, 474.71, 1.1994, 296.66,    0.082569, 14.615),
    (0.22,   56.133, 1171.3, 0.099425, 265.18, 475.78, 1.2021, 291.92,    0.082155, 14.429),
    (0.23,   57.648, 1168.1, 0.095337, 267.01, 476.80, 1.2049, 287.43,    0.081758, 14.250),
    (0.24,   59.113, 1165.1, 0.091577, 268.78, 477.80, 1.2075, 283.17,    0.081374, 14.077),
    (0.25,   60.533, 1162.1, 0.088107, 270.50, 478.76, 1.2101, 279.12,    0.081004, 13.910),
    (0.26,   61.910, 1159.1, 0.084893, 272.17, 479.69, 1.2127, 275.25,    0.080646, 13.748),
    (0.27,   63.248, 1156.3, 0.081909, 273.80, 480.59, 1.2152, 271.57,    0.080300, 13.591),
    (0.28,   64.548, 1153.5, 0.079130, 275.38, 481.47, 1.2176, 268.04,    0.079965, 13.439),
    (0.29,   65.813, 1150.8, 0.076535, 276.93, 482.32, 1.2201, 264.66,    0.079639, 13.291),
    (0.30,   67.046, 1148.1, 0.074107, 278.44, 483.15, 1.2225, 261.42,    0.079324, 13.148),
    (0.31,   68.248, 1145.5, 0.071829, 279.91, 483.96, 1.2248, 258.31,    0.079017, 13.008),
    (0.32,   69.421, 1143.0, 0.069688, 281.35, 484.75, 1.2272, 255.31,    0.078718, 12.872),
    (0.33,   70.567, 1140.5, 0.067673, 282.76, 485.51, 1.2295, 252.43,    0.078428, 12.739),
    (0.34,   71.686, 1138.1, 0.065771, 284.14, 486.26, 1.2317, 249.65,    0.078145, 12.610),
    (0.35,   72.781, 1135.6, 0.063973, 285.50, 487.00, 1.2340, 246.96,    0.077869, 12.483),
], columns=["P_MPa", "T_C", "rho_l", "v_v", "h_l", "h_v", "cp_l", "mu_l_uPas", "k_l", "sigma_mNm"])

_NIST_R141B["P_kPa"] = _NIST_R141B["P_MPa"] * 1000.0
_NIST_R141B["rho_v"] = 1.0 / _NIST_R141B["v_v"]
_NIST_R141B["h_fg"] = (_NIST_R141B["h_v"] - _NIST_R141B["h_l"]) * 1000.0       # J/kg
_NIST_R141B["cp_l_SI"] = _NIST_R141B["cp_l"] * 1000.0                           # J/(kg·K)
_NIST_R141B["mu_l_SI"] = _NIST_R141B["mu_l_uPas"] * 1e-6                        # Pa·s
_NIST_R141B["sigma_SI"] = _NIST_R141B["sigma_mNm"] * 1e-3                       # N/m
_NIST_R141B["Pr_l"] = (_NIST_R141B["cp_l_SI"] * _NIST_R141B["mu_l_SI"]) / _NIST_R141B["k_l"]


def get_r141b_props_by_p(p_kpa: float) -> dict:
    """Γραμμική παρεμβολή ιδιοτήτων κορεσμού R-141b συναρτήσει P_abs [kPa]."""
    p_arr = _NIST_R141B["P_kPa"].values
    props = {}
    for col in ["T_C", "rho_l", "rho_v", "h_fg", "cp_l_SI", "mu_l_SI", "k_l", "sigma_SI", "Pr_l"]:
        props[col] = float(np.interp(p_kpa, p_arr, _NIST_R141B[col].values))
    props["P_kPa"] = float(p_kpa)
    return props


def get_r141b_p_by_t(t_c: float) -> float:
    """Γραμμική παρεμβολή τάσης ατμών P_sat [kPa] συναρτήσει T [°C]."""
    return float(np.interp(t_c, _NIST_R141B["T_C"].values, _NIST_R141B["P_kPa"].values))


class BoilingCondensationLab:
    """Εργαστηριακή Άσκηση 2: Βρασμός και Συμπύκνωση (Συσκευή H655 P.A. Hilton)."""

    def __init__(
        self,
        eq_data: dict,
        boiling_df: pd.DataFrame,
        p1_gauge_kpa: float,
        q_crit_watt: float,
        sat_df: pd.DataFrame,
        cond_data: dict,
        chf_pressures_kpa: list[float],
        a_heater: float = 0.0018,
        a_coil: float = 0.032,
        cp_water: float = 4180.0,
        c_sf: float = 0.0074,
        n_exp: float = 1.7,
        c_cr: float = 0.079,
        g: float = 9.81,
    ):
        enforce_dataframe_row_limits(
            [
                (boiling_df, "Πίνακας Βρασμού"),
                (sat_df, "Πίνακας Κορεσμού"),
            ]
        )
        self.eq_data = eq_data
        self.boiling_df = boiling_df.dropna().reset_index(drop=True).copy()
        self.p1_gauge_kpa = float(p1_gauge_kpa)
        self.q_crit_watt = float(q_crit_watt)
        self.sat_df = sat_df.dropna().reset_index(drop=True).copy()
        self.cond_data = cond_data
        self.chf_pressures_kpa = [float(p) for p in chf_pressures_kpa]

        self.a_heater = max(float(a_heater), 1e-9)
        self.a_coil = max(float(a_coil), 1e-9)
        self.cp_water = float(cp_water)
        self.c_sf = float(c_sf)
        self.n_exp = float(n_exp)
        self.c_cr = float(c_cr)
        self.g = float(g)

        self.p_atm_kpa = float(eq_data["p_barom_hpa"]) * 0.1
        self._compute_all()

    def validate_physical_bounds(self) -> list[str]:
        """Ελέγχει φυσικά/κατασκευαστικά όρια της διάταξης H655 και ασυνέπειες μετρήσεων."""
        warnings = []
        warnings.extend(validate_dataframe_bounds(self.boiling_df, table_name="Πίνακας Βρασμού"))
        warnings.extend(validate_dataframe_bounds(self.sat_df, table_name="Πίνακας Κορεσμού"))
        if not self.boiling_df.empty:
            if (self.boiling_df["T_s_C"] > 160.0).any():
                warnings.append("Εντοπίστηκε T_s > 160 °C (όριο θερμικού διακόπτη ασφαλείας της H655).")
            if (self.boiling_df["T_s_C"] <= self.boiling_df["T_liquid_C"]).any():
                warnings.append("Εντοπίστηκε μέτρηση με T_s ≤ T_liquid (μη θετική ΔT_excess).")
        if self.p1_gauge_kpa > 220.0 or float(self.cond_data["p_gauge_kpa"]) > 220.0:
            warnings.append("Πίεση gauge > 220 kPa (όριο πνευματικού διακόπτη ασφαλείας της H655).")
        c = self.cond_res
        if c["t_out"] >= c["t_cond"]:
            warnings.append("Η θερμοκρασία εξόδου νερού t_out,w υπερβαίνει ή ισούται με T_cond (μη φυσικό ΔT_2).")
        if c["q_l"] < 0:
            warnings.append("Αρνητικές θερμικές απώλειες Q̇_L < 0 (Q̇_w > Q̇_e) — ελέγξτε παροχή/θερμοκρασίες νερού.")
        return warnings

    def _compute_all(self) -> None:
        # --- Α. Αρχική Κατάσταση Ισορροπίας & Οπτικές Παρατηρήσεις (Διορθωμένες σε W) ---
        p_g0 = float(self.eq_data["p_gauge_kpa"])
        t_liq0 = float(self.eq_data["t_liquid_c"])
        q_onb_w = float(self.eq_data.get("q_first_bubble_w", 31.0))
        q_film_w = float(self.eq_data.get("q_film_boiling_w", 301.0))

        p_abs0 = p_g0 + self.p_atm_kpa
        p_sat_nist0 = get_r141b_p_by_t(t_liq0)
        err_p0 = abs(p_abs0 - p_sat_nist0) / p_sat_nist0 * 100.0 if p_sat_nist0 > 0 else 0.0
        self.eq_res = {
            "p_gauge": p_g0,
            "p_atm": self.p_atm_kpa,
            "p_abs": p_abs0,
            "t_liq": t_liq0,
            "t_vap": float(self.eq_data["t_vapor_c"]),
            "p_sat_nist": p_sat_nist0,
            "err_pct": err_p0,
            "q_first_bubble_w": q_onb_w,
            "q_onb_kW_m2": (q_onb_w / self.a_heater) / 1000.0,
            "q_film_boiling_w": q_film_w,
            "q_film_obs_kW_m2": (q_film_w / self.a_heater) / 1000.0,
        }

        # --- Β.1 Καμπύλη Βρασμού & Rohsenow σε Σταθερή Πίεση ---
        self.p1_abs_kpa = self.p1_gauge_kpa + self.p_atm_kpa
        self.props_b1 = get_r141b_props_by_p(self.p1_abs_kpa)
        p_b = self.props_b1

        b_rows = []
        for idx, row in self.boiling_df.iterrows():
            q_w = float(row["Q_W"])
            t_liq = float(row["T_liquid_C"])
            t_s = float(row["T_s_C"])
            dt_exc = max(t_s - t_liq, 1e-6)

            q_flux_exp = q_w / self.a_heater                      # W/m²
            h_exp = q_flux_exp / dt_exc                           # W/(m²·K)

            # Σχέση Rohsenow (Εξ. 2)
            term1 = p_b["mu_l_SI"] * p_b["h_fg"]
            term2 = math.sqrt(self.g * (p_b["rho_l"] - p_b["rho_v"]) / p_b["sigma_SI"])
            term3 = ((p_b["cp_l_SI"] * dt_exc) / (self.c_sf * p_b["h_fg"] * (p_b["Pr_l"] ** self.n_exp))) ** 3
            q_flux_th = term1 * term2 * term3                     # W/m²
            h_th = q_flux_th / dt_exc                             # W/(m²·K)

            b_rows.append({
                "Α/Α": idx + 1,
                "Q_W": q_w,
                "T_liquid_C": t_liq,
                "T_s_C": t_s,
                "dT_excess": dt_exc,
                "q_exp_W_m2": q_flux_exp,
                "q_exp_kW_m2": q_flux_exp / 1000.0,
                "h_exp_W_m2K": h_exp,
                "h_exp_kW_m2K": h_exp / 1000.0,
                "q_th_W_m2": q_flux_th,
                "q_th_kW_m2": q_flux_th / 1000.0,
                "h_th_W_m2K": h_th,
                "h_th_kW_m2K": h_th / 1000.0,
            })
        self.boiling_res_df = pd.DataFrame(b_rows)

        # Κρίσιμη Θερμική Ροή (Εξ. 3)
        q_crit_exp_wm2 = self.q_crit_watt / self.a_heater
        q_crit_th_wm2 = (
            self.c_cr
            * p_b["h_fg"]
            * ((self.g * p_b["sigma_SI"] * (p_b["rho_v"] ** 2) * (p_b["rho_l"] - p_b["rho_v"])) ** 0.25)
        )
        err_chf = abs(q_crit_exp_wm2 - q_crit_th_wm2) / q_crit_th_wm2 * 100.0 if q_crit_th_wm2 > 0 else 0.0
        self.chf_res = {
            "q_crit_watt": self.q_crit_watt,
            "q_crit_exp_kW_m2": q_crit_exp_wm2 / 1000.0,
            "q_crit_th_kW_m2": q_crit_th_wm2 / 1000.0,
            "err_pct": err_chf,
        }

        # --- Β.2 Επίδραση Πίεσης Κορεσμού στην q_max ---
        chf_p_rows = []
        for p_kpa in self.chf_pressures_kpa:
            pr = get_r141b_props_by_p(p_kpa)
            q_max_wm2 = (
                self.c_cr
                * pr["h_fg"]
                * ((self.g * pr["sigma_SI"] * (pr["rho_v"] ** 2) * (pr["rho_l"] - pr["rho_v"])) ** 0.25)
            )
            chf_p_rows.append({
                "P_sat_kPa": p_kpa,
                "T_sat_C": pr["T_C"],
                "rho_v": pr["rho_v"],
                "h_fg_kJ_kg": pr["h_fg"] / 1000.0,
                "sigma_mN_m": pr["sigma_SI"] * 1000.0,
                "q_crit_kW_m2": q_max_wm2 / 1000.0,
            })
        self.chf_vs_p_df = pd.DataFrame(chf_p_rows)

        # --- Γ. Σχέση Πίεσης και Θερμοκρασίας Κορεσμού ---
        sat_rows = []
        for idx, row in self.sat_df.iterrows():
            p_g = float(row["P_gauge_kPa"])
            t_exp = float(row["T_liquid_C"])
            p_abs = p_g + self.p_atm_kpa
            pr = get_r141b_props_by_p(p_abs)
            t_nist = pr["T_C"]
            err_t = abs(t_exp - t_nist) / t_nist * 100.0 if t_nist != 0 else 0.0
            sat_rows.append({
                "Α/Α": idx + 1,
                "P_gauge_kPa": p_g,
                "P_abs_kPa": p_abs,
                "T_liquid_exp_C": t_exp,
                "T_sat_NIST_C": t_nist,
                "dT_abs_C": abs(t_exp - t_nist),
                "err_pct": err_t,
            })
        self.sat_res_df = pd.DataFrame(sat_rows)

        # --- Δ. Συμπύκνωση & Υπολογισμός Ολικού Συντελεστή U ---
        p_g_cond = float(self.cond_data["p_gauge_kpa"])
        p_abs_cond = p_g_cond + self.p_atm_kpa
        q_e = float(self.cond_data["q_watt"])
        t_in = float(self.cond_data["t_in_w"])
        t_out = float(self.cond_data["t_out_w"])
        t_vap = float(self.cond_data["t_vapor"])
        t_liq = float(self.cond_data["t_liquid"])
        m_w_gs = float(self.cond_data["m_w_gs"])
        m_w_kgs = m_w_gs / 1000.0

        t_cond = 0.5 * (t_vap + t_liq)
        q_w = m_w_kgs * self.cp_water * (t_out - t_in)
        q_l = q_e - q_w

        dt1 = max(t_cond - t_in, 1e-6)
        dt2 = max(t_cond - t_out, 1e-6)
        if abs(dt1 - dt2) < 1e-6:
            dt_lm = dt1
        else:
            dt_lm = (dt1 - dt2) / math.log(dt1 / dt2)

        u_overall = q_w / (self.a_coil * dt_lm)
        self.cond_res = {
            "p_gauge_kpa": p_g_cond,
            "p_abs_kpa": p_abs_cond,
            "q_e": q_e,
            "m_w_gs": m_w_gs,
            "m_w_kgs": m_w_kgs,
            "t_in": t_in,
            "t_out": t_out,
            "t_vap": t_vap,
            "t_liq": t_liq,
            "t_cond": t_cond,
            "q_w": q_w,
            "q_l": q_l,
            "dt1": dt1,
            "dt2": dt2,
            "dt_lm": dt_lm,
            "u_overall": u_overall,
        }

    # --- Αναλυτικές Πράξεις (Native Word Equations OMML σε 3 στάδια) ---
    def _format_boiling_step(self, doc, r: pd.Series) -> None:
        p = self.props_b1
        add_formatted_paragraph(
            doc,
            f"Μέτρηση {int(r['Α/Α'])} (Q̇ = {r['Q_W']:.1f} W, T_s = {r['T_s_C']:.1f} °C, T_sat = {r['T_liquid_C']:.1f} °C):",
            bold=True,
        )
        add_3stage_equation(
            doc,
            "• Περίσσεια θερμοκρασίας:",
            r"\Delta T_{\text{excess}} = T_s - T_{\text{sat}}",
            rf"\Delta T_{{\text{{excess}}}} = {r['T_s_C']:.1f}\,^\circ\text{{C}} - {r['T_liquid_C']:.1f}\,^\circ\text{{C}}",
            rf"\Delta T_{{\text{{excess}}}} = {r['dT_excess']:.2f}\,\text{{K}}",
        )
        add_3stage_equation(
            doc,
            "• Πειραματική θερμική ροή:",
            r"\dot{q}_{\text{exp}} = \frac{\dot{Q}}{A_{\text{heater}}}",
            rf"\dot{{q}}_{{\text{{exp}}}} = \frac{{{r['Q_W']:.1f}\,\text{{W}}}}{{{self.a_heater:.4f}\,\text{{m}}^2}}",
            rf"\dot{{q}}_{{\text{{exp}}}} = {r['q_exp_W_m2']:.1f}\,\text{{W/m}}^2 = {r['q_exp_kW_m2']:.2f}\,\text{{kW/m}}^2",
        )
        add_3stage_equation(
            doc,
            "• Πειραματικός συντελεστής συναγωγής:",
            r"h_{\text{exp}} = \frac{\dot{q}_{\text{exp}}}{\Delta T_{\text{excess}}}",
            rf"h_{{\text{{exp}}}} = \frac{{{r['q_exp_W_m2']:.1f}\,\text{{W/m}}^2}}{{{r['dT_excess']:.2f}\,\text{{K}}}}",
            rf"h_{{\text{{exp}}}} = {r['h_exp_W_m2K']:.1f}\,\text{{W/(m}}^2\cdot\text{{K)}} = {r['h_exp_kW_m2K']:.3f}\,\text{{kW/(m}}^2\cdot\text{{K)}}",
        )
        add_3stage_equation(
            doc,
            "• Θεωρητική θερμική ροή (σχέση Rohsenow):",
            r"\dot{q}_{\text{th}} = \mu_l h_{fg} \sqrt{\frac{g(\rho_l - \rho_v)}{\sigma}} \left(\frac{c_{p,l}\,\Delta T_{\text{excess}}}{C_{sf}\,h_{fg}\,\text{Pr}_l^n}\right)^3",
            rf"\dot{{q}}_{{\text{{th}}}} = \left({p['mu_l_SI']:.3e}\,\text{{Pa}}\cdot\text{{s}}\right)\left({p['h_fg']:.0f}\,\text{{J/kg}}\right)\sqrt{{\frac{{{self.g:.2f}({p['rho_l']:.1f}-{p['rho_v']:.2f})}}{{{p['sigma_SI']:.5f}}}}}\left(\frac{{{p['cp_l_SI']:.1f}\cdot {r['dT_excess']:.2f}}}{{{self.c_sf}\cdot {p['h_fg']:.0f}\cdot {p['Pr_l']:.3f}^{{{self.n_exp}}}}}\right)^3",
            rf"\dot{{q}}_{{\text{{th}}}} = {r['q_th_W_m2']:.1f}\,\text{{W/m}}^2 = {r['q_th_kW_m2']:.2f}\,\text{{kW/m}}^2",
        )
        add_3stage_equation(
            doc,
            "• Θεωρητικός συντελεστής συναγωγής:",
            r"h_{\text{th}} = \frac{\dot{q}_{\text{th}}}{\Delta T_{\text{excess}}}",
            rf"h_{{\text{{th}}}} = \frac{{{r['q_th_W_m2']:.1f}\,\text{{W/m}}^2}}{{{r['dT_excess']:.2f}\,\text{{K}}}}",
            rf"h_{{\text{{th}}}} = {r['h_th_W_m2K']:.1f}\,\text{{W/(m}}^2\cdot\text{{K)}} = {r['h_th_kW_m2K']:.3f}\,\text{{kW/(m}}^2\cdot\text{{K)}}",
        )

    def _format_sat_step(self, doc, r: pd.Series) -> None:
        add_formatted_paragraph(
            doc,
            f"Μέτρηση {int(r['Α/Α'])} (P_gauge = {r['P_gauge_kPa']:.1f} kPa, T_liquid = {r['T_liquid_exp_C']:.1f} °C):",
            bold=True,
        )
        add_3stage_equation(
            doc,
            "• Απόλυτη πίεση:",
            r"P_{\text{abs}} = P_{\text{gauge}} + P_{\text{atm}}",
            rf"P_{{\text{{abs}}}} = {r['P_gauge_kPa']:.1f}\,\text{{kPa}} + {self.p_atm_kpa:.2f}\,\text{{kPa}}",
            rf"P_{{\text{{abs}}}} = {r['P_abs_kPa']:.2f}\,\text{{kPa}}",
        )
        add_formatted_paragraph(
            doc,
            f"• Βιβλιογραφική θερμοκρασία κορεσμού (NIST @ {r['P_abs_kPa']:.2f} kPa): T_sat,NIST = {r['T_sat_NIST_C']:.2f} °C",
        )
        add_3stage_equation(
            doc,
            "• Σχετικό σφάλμα θερμοκρασίας:",
            r"\%\text{Σφάλμα} = \frac{|T_{\text{exp}} - T_{\text{sat,NIST}}|}{T_{\text{sat,NIST}}} \times 100\%",
            rf"\%\text{{Σφάλμα}} = \frac{{|{r['T_liquid_exp_C']:.1f}\,^\circ\text{{C}} - {r['T_sat_NIST_C']:.2f}\,^\circ\text{{C}}|}}{{{r['T_sat_NIST_C']:.2f}\,^\circ\text{{C}}}} \times 100\%",
            rf"\%\text{{Σφάλμα}} = {r['err_pct']:.2f}\%",
        )

    # --- Διαγράμματα ---
    def plot_boiling_curve(self, show_title: bool = True):
        fig, ax = plt.subplots(figsize=(7.2, 4.6), dpi=150)
        df = self.boiling_res_df
        df_pos = df[(df["dT_excess"] > 0) & (df["q_exp_kW_m2"] > 0) & (df["q_th_kW_m2"] > 0)] if not df.empty else df
        if not df_pos.empty:
            ax.loglog(df_pos["dT_excess"], df_pos["q_exp_kW_m2"], "o-", linewidth=2, markersize=6, label=r"Πειραματική καμπύλη ($\dot{q}_{\mathrm{exp}}$)")
            ax.loglog(df_pos["dT_excess"], df_pos["q_th_kW_m2"], "s--", linewidth=2, markersize=6, label=r"Θεωρητική Rohsenow ($\dot{q}_{\mathrm{th}}$)")
        ax.axhline(self.chf_res["q_crit_th_kW_m2"], color="crimson", linestyle=":", linewidth=1.6, label=rf"Θεωρητική CHF $\dot{{q}}_{{\mathrm{{max}}}} = {self.chf_res['q_crit_th_kW_m2']:.1f}$ kW/m²")
        ax.set_xlabel(r"Περίσσεια θερμοκρασίας $\Delta T_{\mathrm{excess}} = T_s - T_{\mathrm{sat}}$ [°C]")
        ax.set_ylabel(r"Θερμική ροή $\dot{q}$ [kW/m²]")
        if show_title:
            ax.set_title(rf"Καμπύλη βρασμού R-141b ($P_{{\mathrm{{abs}}}} = {self.p1_abs_kpa:.2f}$ kPa)")
        ax.grid(True, which="both", linestyle="--", alpha=0.5)
        ax.legend()
        fig.tight_layout()
        return fig

    def plot_htc_curve(self, show_title: bool = True):
        fig, ax = plt.subplots(figsize=(7.2, 4.6), dpi=150)
        df = self.boiling_res_df
        df_pos = df[(df["dT_excess"] > 0) & (df["h_exp_kW_m2K"] > 0) & (df["h_th_kW_m2K"] > 0)] if not df.empty else df
        if not df_pos.empty:
            ax.loglog(df_pos["dT_excess"], df_pos["h_exp_kW_m2K"], "o-", linewidth=2, markersize=6, label=r"Πειραματικός συντελεστής ($h_{\mathrm{exp}}$)")
            ax.loglog(df_pos["dT_excess"], df_pos["h_th_kW_m2K"], "s--", linewidth=2, markersize=6, label=r"Θεωρητικός Rohsenow ($h_{\mathrm{th}}$)")
        ax.set_xlabel(r"Περίσσεια θερμοκρασίας $\Delta T_{\mathrm{excess}} = T_s - T_{\mathrm{sat}}$ [°C]")
        ax.set_ylabel(r"Συντελεστής μεταφοράς θερμότητας $h$ [kW/(m²·K)]")
        if show_title:
            ax.set_title(r"Συντελεστής συναγωγής βρασμού $h$ συναρτήσει $\Delta T_{\mathrm{excess}}$")
        ax.grid(True, which="both", linestyle="--", alpha=0.5)
        ax.legend()
        fig.tight_layout()
        return fig

    def plot_chf_vs_pressure(self, show_title: bool = True):
        fig, ax = plt.subplots(figsize=(7.2, 4.4), dpi=150)
        df = self.chf_vs_p_df
        if not df.empty:
            ax.plot(df["P_sat_kPa"], df["q_crit_kW_m2"], "D-", color="darkorange", linewidth=2, markersize=6)
        ax.set_xlabel(r"Απόλυτη πίεση κορεσμού $P_{\mathrm{sat}}$ [kPa]")
        ax.set_ylabel(r"Κρίσιμη θερμική ροή $\dot{q}_{\mathrm{max}}$ [kW/m²]")
        if show_title:
            ax.set_title("Επίδραση της πίεσης κορεσμού στην κρίσιμη θερμική ροή R-141b")
        ax.grid(True, linestyle="--", alpha=0.5)
        fig.tight_layout()
        return fig

    def plot_saturation_curve(self, show_title: bool = True):
        fig, ax = plt.subplots(figsize=(7.2, 4.4), dpi=150)
        if not self.sat_res_df.empty:
            df = self.sat_res_df.sort_values("T_sat_NIST_C")
            ax.plot(df["T_liquid_exp_C"], df["P_abs_kPa"], "o", markersize=7, label=r"Πειραματικά δεδομένα ($T_{\mathrm{liquid}}$)")
            t_grid = np.linspace(min(df["T_sat_NIST_C"].min(), df["T_liquid_exp_C"].min()) - 1.0,
                                 max(df["T_sat_NIST_C"].max(), df["T_liquid_exp_C"].max()) + 1.0, 60)
            p_grid = [get_r141b_p_by_t(t) for t in t_grid]
            ax.plot(t_grid, p_grid, "-", linewidth=2, label="Καμπύλη κορεσμού NIST (R-141b)")
        ax.set_xlabel(r"Θερμοκρασία κορεσμού $T_{\mathrm{sat}}$ [°C]")
        ax.set_ylabel(r"Απόλυτη πίεση $P_{\mathrm{abs}}$ [kPa]")
        if show_title:
            ax.set_title("Καμπύλη τάσης ατμών Forane 141b (πειραματική και NIST)")
        ax.grid(True, linestyle="--", alpha=0.5)
        ax.legend()
        fig.tight_layout()
        return fig

    def get_summary_for_ai(self) -> dict:
        return {
            "lab": "Άσκηση 2: Βρασμός και Συμπύκνωση (Forane R-141b, H655)",
            "equilibrium_and_visual": {k: round(v, 3) for k, v in self.eq_res.items()},
            "P1_abs_kPa": round(self.p1_abs_kpa, 2),
            "boiling_runs": self.boiling_res_df[["Q_W", "dT_excess", "q_exp_kW_m2", "q_th_kW_m2", "h_exp_kW_m2K", "h_th_kW_m2K"]].round(3).to_dict(orient="records") if not self.boiling_res_df.empty else [],
            "CHF": {k: round(v, 3) for k, v in self.chf_res.items()},
            "saturation_curve": self.sat_res_df[["P_abs_kPa", "T_liquid_exp_C", "T_sat_NIST_C", "err_pct"]].round(3).to_dict(orient="records") if not self.sat_res_df.empty else [],
            "condensation": {k: round(v, 3) for k, v in self.cond_res.items()},
        }

    # --- Εξαγωγή Αναφοράς Word (.docx) ---
    def _save_figure(self, doc, fig, caps: CaptionSequence, title: str, width: float = 6.0) -> None:
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=180)
        plt.close(fig)
        buf.seek(0)
        doc.add_picture(buf, width=Inches(width))
        caps.figure(doc, title)

    def generate_docx(self) -> io.BytesIO:
        doc = create_lab_document("Εργαστηριακή Άσκηση 2: Βρασμός και Συμπύκνωση")
        caps = CaptionSequence()

        # 1. Αρχική Κατάσταση Ισορροπίας & Οπτικές Παρατηρήσεις
        add_formatted_heading(doc, "1. Αρχική Κατάσταση Ισορροπίας & Οπτική Παρατήρηση (Μέρος 1)", level=1)
        eq = self.eq_res
        add_3stage_equation(
            doc,
            "• Ατμοσφαιρική πίεση:",
            r"P_{\text{atm}} = P_{\text{barom}} \times 0.1",
            rf"P_{{\text{{atm}}}} = \left({self.eq_data['p_barom_hpa']:.1f}\,\text{{hPa}}\right) \times 0.1\,\frac{{\text{{kPa}}}}{{\text{{hPa}}}}",
            rf"P_{{\text{{atm}}}} = {eq['p_atm']:.2f}\,\text{{kPa}}",
        )
        add_3stage_equation(
            doc,
            "• Απόλυτη πίεση θαλάμου:",
            r"P_{\text{abs}} = P_{\text{gauge}} + P_{\text{atm}}",
            rf"P_{{\text{{abs}}}} = {eq['p_gauge']:.1f}\,\text{{kPa}} + {eq['p_atm']:.2f}\,\text{{kPa}}",
            rf"P_{{\text{{abs}}}} = {eq['p_abs']:.2f}\,\text{{kPa}}",
        )
        add_formatted_paragraph(
            doc,
            f"• Βιβλιογραφική τάση ατμών NIST (@ {eq['t_liq']:.1f} °C): P_sat,NIST = {eq['p_sat_nist']:.2f} kPa",
        )
        add_3stage_equation(
            doc,
            "• Σχετικό σφάλμα πίεσης:",
            r"\%\text{Σφάλμα} = \frac{|P_{\text{abs}} - P_{\text{sat,NIST}}|}{P_{\text{sat,NIST}}} \times 100\%",
            rf"\%\text{{Σφάλμα}} = \frac{{|{eq['p_abs']:.2f}\,\text{{kPa}} - {eq['p_sat_nist']:.2f}\,\text{{kPa}}|}}{{{eq['p_sat_nist']:.2f}\,\text{{kPa}}}} \times 100\%",
            rf"\%\text{{Σφάλμα}} = {eq['err_pct']:.2f}\%",
        )
        add_3stage_equation(
            doc,
            "• Θερμική ροή εμφάνισης πρώτων φυσαλίδων (ONB):",
            r"\dot{q}_{\text{ONB}} = \frac{\dot{Q}_{\text{ONB}}}{A_{\text{heater}}}",
            rf"\dot{{q}}_{{\text{{ONB}}}} = \frac{{{eq['q_first_bubble_w']:.1f}\,\text{{W}}}}{{{self.a_heater:.4f}\,\text{{m}}^2}}",
            rf"\dot{{q}}_{{\text{{ONB}}}} = {eq['q_onb_kW_m2']:.2f}\,\text{{kW/m}}^2",
        )
        add_3stage_equation(
            doc,
            "• Θερμική ροή μετάβασης σε βρασμό υμένα:",
            r"\dot{q}_{\text{film}} = \frac{\dot{Q}_{\text{film}}}{A_{\text{heater}}}",
            rf"\dot{{q}}_{{\text{{film}}}} = \frac{{{eq['q_film_boiling_w']:.1f}\,\text{{W}}}}{{{self.a_heater:.4f}\,\text{{m}}^2}}",
            rf"\dot{{q}}_{{\text{{film}}}} = {eq['q_film_obs_kW_m2']:.2f}\,\text{{kW/m}}^2",
        )

        # 2. Προσδιορισμός Θερμικής Ροής & Συντελεστή Συναγωγής
        add_formatted_heading(doc, "2. Καμπύλη Βρασμού σε Σταθερή Πίεση (Μέρος 2)", level=1)
        p_b = self.props_b1
        props_df = pd.DataFrame([{
            "P_abs (kPa)": round(self.p1_abs_kpa, 2),
            "T_sat (°C)": round(p_b["T_C"], 2),
            "ρ_l (kg/m³)": round(p_b["rho_l"], 2),
            "ρ_v (kg/m³)": round(p_b["rho_v"], 3),
            "h_fg (kJ/kg)": round(p_b["h_fg"] / 1000.0, 2),
            "c_p,l (kJ/kg·K)": round(p_b["cp_l_SI"] / 1000.0, 4),
            "μ_l (μPa·s)": round(p_b["mu_l_SI"] * 1e6, 2),
            "σ (mN/m)": round(p_b["sigma_SI"] * 1000.0, 3),
            "Pr_l (-)": round(p_b["Pr_l"], 3),
        }])
        caps.table(doc, "Ιδιότητες R-141b στην πίεση βρασμού")
        add_styled_table(doc, props_df)

        if not self.boiling_res_df.empty:
            add_formatted_heading(doc, "2.1 Ενδεικτικός Αναλυτικός Υπολογισμός (1η Μέτρηση)", level=2)
            self._format_boiling_step(doc, self.boiling_res_df.iloc[0])

        add_formatted_heading(doc, "2.2 Κρίσιμη Θερμική Ροή (CHF)", level=2)
        chf = self.chf_res
        add_3stage_equation(
            doc,
            "• Πειραματική κρίσιμη θερμική ροή:",
            r"\dot{q}_{\max,\text{exp}} = \frac{\dot{Q}_{\text{crit}}}{A_{\text{heater}}}",
            rf"\dot{{q}}_{{\max,\text{{exp}}}} = \frac{{{chf['q_crit_watt']:.1f}\,\text{{W}}}}{{{self.a_heater:.4f}\,\text{{m}}^2}}",
            rf"\dot{{q}}_{{\max,\text{{exp}}}} = {chf['q_crit_exp_kW_m2']:.2f}\,\text{{kW/m}}^2",
        )
        add_3stage_equation(
            doc,
            "• Θεωρητική κρίσιμη θερμική ροή (Zuber-Kutateladze):",
            r"\dot{q}_{\max,\text{th}} = C_{\text{cr}}\,h_{fg}\left[g\,\sigma\,\rho_v^2(\rho_l - \rho_v)\right]^{1/4}",
            rf"\dot{{q}}_{{\max,\text{{th}}}} = {self.c_cr}\cdot\left({p_b['h_fg']:.0f}\,\text{{J/kg}}\right)\left[{self.g:.2f}\cdot {p_b['sigma_SI']:.5f}\cdot {p_b['rho_v']:.2f}^2({p_b['rho_l']:.1f}-{p_b['rho_v']:.2f})\right]^{{1/4}}",
            rf"\dot{{q}}_{{\max,\text{{th}}}} = {chf['q_crit_th_kW_m2']:.2f}\,\text{{kW/m}}^2",
        )
        add_3stage_equation(
            doc,
            "• Σχετικό σφάλμα κρίσιμης θερμικής ροής:",
            r"\%\text{Σφάλμα} = \frac{|\dot{q}_{\max,\text{exp}} - \dot{q}_{\max,\text{th}}|}{\dot{q}_{\max,\text{th}}} \times 100\%",
            rf"\%\text{{Σφάλμα}} = \frac{{|{chf['q_crit_exp_kW_m2']:.2f}\,\text{{kW/m}}^2 - {chf['q_crit_th_kW_m2']:.2f}\,\text{{kW/m}}^2|}}{{{chf['q_crit_th_kW_m2']:.2f}\,\text{{kW/m}}^2}} \times 100\%",
            rf"\%\text{{Σφάλμα}} = {chf['err_pct']:.2f}\%",
        )

        self._save_figure(doc, self.plot_boiling_curve(show_title=False), caps, "Καμπύλη βρασμού")
        self._save_figure(doc, self.plot_htc_curve(show_title=False), caps, "Συντελεστής συναγωγής βρασμού")

        # 2.3 Επίδραση Πίεσης στην q_max
        add_formatted_heading(doc, "2.3 Επίδραση Πίεσης Κορεσμού στην Κρίσιμη Θερμική Ροή", level=2)
        if not self.chf_vs_p_df.empty:
            t_chf = self.chf_vs_p_df[["P_sat_kPa", "T_sat_C", "q_crit_kW_m2"]].round(2).rename(columns={
                "P_sat_kPa": "P_sat (kPa)",
                "T_sat_C": "T_sat (°C)",
                "q_crit_kW_m2": "q̇_critical (kW/m²)",
            })
            caps.table(doc, "Επίδραση της πίεσης κορεσμού στην κρίσιμη θερμική ροή")
            add_styled_table(doc, t_chf)
        self._save_figure(
            doc,
            self.plot_chf_vs_pressure(show_title=False),
            caps,
            "Κρίσιμη θερμική ροή συναρτήσει της πίεσης κορεσμού",
        )

        # 3. Σχέση Πίεσης και Θερμοκρασίας Κορεσμού
        add_formatted_heading(doc, "3. Σχέση Πίεσης και Θερμοκρασίας Κορεσμού (Μέρος 3)", level=1)
        if not self.sat_res_df.empty:
            self._format_sat_step(doc, self.sat_res_df.iloc[0])
        self._save_figure(
            doc,
            self.plot_saturation_curve(show_title=False),
            caps,
            "Καμπύλη τάσης ατμών",
        )

        # 4. Συμπύκνωση & Ολικός Συντελεστής U
        add_formatted_heading(doc, "4. Συμπύκνωση στη Σπείρα Ψύξης & Ολικός Συντελεστής U (Μέρος 4)", level=1)
        c = self.cond_res
        add_formatted_paragraph(doc, f"• Θερμική ισχύς ηλεκτρικής αντίστασης: Q̇_e = {c['q_e']:.1f} W")
        add_3stage_equation(
            doc,
            "• Θερμική ισχύς νερού ψύξης:",
            r"\dot{Q}_w = \dot{m}_w \cdot c_{p,w} \cdot (t_{\text{out},w} - t_{\text{in},w})",
            rf"\dot{{Q}}_w = \left({c['m_w_kgs']:.4f}\,\text{{kg/s}}\right) \cdot \left({self.cp_water:.0f}\,\text{{J/(kg}}\cdot\text{{K)}}\right) \cdot \left({c['t_out']:.1f} - {c['t_in']:.1f}\right)\,\text{{K}}",
            rf"\dot{{Q}}_w = {c['q_w']:.2f}\,\text{{W}}",
        )
        add_3stage_equation(
            doc,
            "• Θερμικές απώλειες προς το περιβάλλον:",
            r"\dot{Q}_L = \dot{Q}_e - \dot{Q}_w",
            rf"\dot{{Q}}_L = {c['q_e']:.1f}\,\text{{W}} - {c['q_w']:.2f}\,\text{{W}}",
            rf"\dot{{Q}}_L = {c['q_l']:.2f}\,\text{{W}}",
        )
        add_3stage_equation(
            doc,
            "• Θερμοκρασία συμπύκνωσης ατμών:",
            r"T_{\text{cond}} = \frac{T_{\text{vapor}} + T_{\text{liquid}}}{2}",
            rf"T_{{\text{{cond}}}} = \frac{{{c['t_vap']:.1f}\,^\circ\text{{C}} + {c['t_liq']:.1f}\,^\circ\text{{C}}}}{{2}}",
            rf"T_{{\text{{cond}}}} = {c['t_cond']:.2f}\,^\circ\text{{C}}",
        )
        add_3stage_equation(
            doc,
            "• Διαφορά θερμοκρασίας εισόδου άκρου:",
            r"\Delta T_1 = T_{\text{cond}} - t_{\text{in},w}",
            rf"\Delta T_1 = {c['t_cond']:.2f}\,^\circ\text{{C}} - {c['t_in']:.1f}\,^\circ\text{{C}}",
            rf"\Delta T_1 = {c['dt1']:.2f}\,\text{{K}}",
        )
        add_3stage_equation(
            doc,
            "• Διαφορά θερμοκρασίας εξόδου άκρου:",
            r"\Delta T_2 = T_{\text{cond}} - t_{\text{out},w}",
            rf"\Delta T_2 = {c['t_cond']:.2f}\,^\circ\text{{C}} - {c['t_out']:.1f}\,^\circ\text{{C}}",
            rf"\Delta T_2 = {c['dt2']:.2f}\,\text{{K}}",
        )
        add_3stage_equation(
            doc,
            "• Μέση Λογαριθμική Διαφορά Θερμοκρασίας (LMTD):",
            r"\Delta T_{lm} = \frac{\Delta T_1 - \Delta T_2}{\ln(\Delta T_1 / \Delta T_2)}",
            rf"\Delta T_{{lm}} = \frac{{{c['dt1']:.2f}\,\text{{K}} - {c['dt2']:.2f}\,\text{{K}}}}{{\ln({c['dt1']:.2f} / {c['dt2']:.2f})}}",
            rf"\Delta T_{{lm}} = {c['dt_lm']:.3f}\,\text{{K}}",
        )
        add_3stage_equation(
            doc,
            "• Ολικός συντελεστής μεταφοράς θερμότητας:",
            r"U = \frac{\dot{Q}_w}{A_{\text{coil}} \cdot \Delta T_{lm}}",
            rf"U = \frac{{{c['q_w']:.2f}\,\text{{W}}}}{{\left({self.a_coil:.3f}\,\text{{m}}^2\right) \cdot \left({c['dt_lm']:.3f}\,\text{{K}}\right)}}",
            rf"U = {c['u_overall']:.2f}\,\text{{W/(m}}^2\cdot\text{{K)}}",
        )

        # 5. Συγκεντρωτικοί Πίνακες (Πρότυπο Παραρτήματος Α)
        add_formatted_heading(doc, "5. Συγκεντρωτικοί Πίνακες Αποτελεσμάτων", level=1)
        if not self.boiling_res_df.empty:
            t_b1 = pd.DataFrame({
                "Q̇ (W)": self.boiling_res_df["Q_W"].round(1),
                "T_liquid (°C)": self.boiling_res_df["T_liquid_C"].round(1),
                "T_s (°C)": self.boiling_res_df["T_s_C"].round(1),
                "ΔT_excess (°C)": self.boiling_res_df["dT_excess"].round(2),
                "q̇_exp (kW/m²)": self.boiling_res_df["q_exp_kW_m2"].round(2),
                "h_exp (kW/m²·K)": self.boiling_res_df["h_exp_kW_m2K"].round(3),
                "q̇_th (kW/m²)": self.boiling_res_df["q_th_kW_m2"].round(2),
                "h_th (kW/m²·K)": self.boiling_res_df["h_th_kW_m2K"].round(3),
            })
            caps.table(doc, "Αποτελέσματα καμπύλης βρασμού")
            add_styled_table(doc, t_b1)

        if not self.sat_res_df.empty:
            t_sat = pd.DataFrame({
                "P_abs (kPa)": self.sat_res_df["P_abs_kPa"].round(2),
                "T_liquid (°C)": self.sat_res_df["T_liquid_exp_C"].round(1),
                "T_sat@P (°C)": self.sat_res_df["T_sat_NIST_C"].round(2),
                "Σφάλμα (%)": self.sat_res_df["err_pct"].round(2),
            })
            caps.table(doc, "Καμπύλη κορεσμού, πειραματική θερμοκρασία και NIST")
            add_styled_table(doc, t_sat)

        t_cond = pd.DataFrame([{
            "P_abs (kPa)": round(c["p_abs_kpa"], 2),
            "Q̇_w (W)": round(c["q_w"], 2),
            "Q̇_e (W)": round(c["q_e"], 1),
            "Q̇_L (W)": round(c["q_l"], 2),
            "ΔT_lm (K)": round(c["dt_lm"], 3),
            "U (W/m²·K)": round(c["u_overall"], 2),
        }])
        caps.table(doc, "Συμπύκνωση και ολικός συντελεστής μεταφοράς θερμότητας")
        add_styled_table(doc, t_cond)

        # Παράρτημα: Αναλυτικές πράξεις υπόλοιπων μετρήσεων
        doc.add_page_break()
        add_formatted_heading(doc, "Παράρτημα: Αναλυτικοί Υπολογισμοί Υπόλοιπων Μετρήσεων", level=1)
        add_formatted_heading(doc, "Α.1 Υπόλοιπες Μετρήσεις Καμπύλης Βρασμού", level=2)
        for i in range(1, len(self.boiling_res_df)):
            self._format_boiling_step(doc, self.boiling_res_df.iloc[i])

        add_formatted_heading(doc, "Α.2 Υπόλοιπες Μετρήσεις Καμπύλης Κορεσμού", level=2)
        for i in range(1, len(self.sat_res_df)):
            self._format_sat_step(doc, self.sat_res_df.iloc[i])

        out_buf = io.BytesIO()
        doc.save(out_buf)
        out_buf.seek(0)
        return out_buf