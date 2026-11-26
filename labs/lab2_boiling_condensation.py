import io
import math
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from docx.shared import Inches
from utils.docx_helpers import add_styled_table, create_lab_document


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
        self.eq_data = eq_data
        b_df = boiling_df.dropna(how="all").copy()
        for col in ["Q_W", "T_liquid_C", "T_s_C"]:
            if col in b_df.columns:
                b_df[col] = pd.to_numeric(b_df[col], errors="coerce")
        self.boiling_df = b_df.dropna(subset=[c for c in ["Q_W", "T_liquid_C", "T_s_C"] if c in b_df.columns]).reset_index(drop=True)

        self.p1_gauge_kpa = float(p1_gauge_kpa)
        self.q_crit_watt = float(q_crit_watt)

        s_df = sat_df.dropna(how="all").copy()
        for col in ["P_gauge_kPa", "T_liquid_C"]:
            if col in s_df.columns:
                s_df[col] = pd.to_numeric(s_df[col], errors="coerce")
        self.sat_df = s_df.dropna(subset=[c for c in ["P_gauge_kPa", "T_liquid_C"] if c in s_df.columns]).reset_index(drop=True)

        self.cond_data = cond_data
        self.chf_pressures_kpa = [float(p) for p in chf_pressures_kpa if pd.notna(p)]
        self.warnings: list[str] = []

        self.a_heater = float(a_heater)
        self.a_coil = float(a_coil)
        self.cp_water = float(cp_water)
        self.c_sf = float(c_sf)
        self.n_exp = float(n_exp)
        self.c_cr = float(c_cr)
        self.g = float(g)

        self.p_atm_kpa = float(eq_data["p_barom_hpa"]) * 0.1
        self._compute_all()

    def _compute_all(self) -> None:
        # --- Α. Αρχική Κατάσταση Ισορροπίας ---
        p_g0 = float(self.eq_data["p_gauge_kpa"])
        t_liq0 = float(self.eq_data["t_liquid_c"])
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
            if t_s <= t_liq:
                self.warnings.append(
                    f"Καμπύλη Βρασμού (μέτρηση {idx + 1}): μη φυσική θερμοκρασία T_s ({t_s:.1f} °C) ≤ T_liquid ({t_liq:.1f} °C)."
                )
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
        if t_out >= t_cond:
            self.warnings.append(
                f"Συμπύκνωση: μη φυσική θερμοκρασία νερού ψύξης t_out,w ({t_out:.1f} °C) ≥ T_cond ({t_cond:.2f} °C)."
            )
        if t_in >= t_cond:
            self.warnings.append(
                f"Συμπύκνωση: μη φυσική θερμοκρασία εισόδου νερού t_in,w ({t_in:.1f} °C) ≥ T_cond ({t_cond:.2f} °C)."
            )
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

    # --- Αναλυτικές Πράξεις (Τύπος = Αντικατάσταση = Αποτέλεσμα) ---
    def _format_boiling_step(self, r: pd.Series) -> str:
        p = self.props_b1
        return (
            f"Μέτρηση {int(r['Α/Α'])} (Q̇ = {r['Q_W']:.1f} W, T_s = {r['T_s_C']:.1f} °C, T_sat = {r['T_liquid_C']:.1f} °C):\n"
            f"• Περίσσεια θερμοκρασίας: ΔT_excess = T_s - T_sat = {r['T_s_C']:.1f} - {r['T_liquid_C']:.1f} = {r['dT_excess']:.2f} °C (K)\n"
            f"• Πειραματική θερμική ροή: q̇_exp = Q̇ / A_heater = {r['Q_W']:.1f} W / {self.a_heater:.4f} m² = {r['q_exp_W_m2']:.1f} W/m² ({r['q_exp_kW_m2']:.2f} kW/m²)\n"
            f"• Πειραματικός συντελεστής συναγωγής: h_exp = q̇_exp / ΔT_excess = {r['q_exp_W_m2']:.1f} / {r['dT_excess']:.2f} = {r['h_exp_W_m2K']:.1f} W/(m²·K) ({r['h_exp_kW_m2K']:.3f} kW/(m²·K))\n"
            f"• Θεωρητική θερμική ροή (Rohsenow): q̇_th = μ_l · h_fg · [g(ρ_l - ρ_v)/σ]^(1/2) · [c_p,l · ΔT_excess / (C_sf · h_fg · Pr_l^n)]^3 = "
            f"({p['mu_l_SI']:.3e} Pa·s) · ({p['h_fg']:.0f} J/kg) · [{self.g:.2f}·({p['rho_l']:.1f} - {p['rho_v']:.2f})/{p['sigma_SI']:.5f}]^(1/2) · "
            f"[{p['cp_l_SI']:.1f}·{r['dT_excess']:.2f} / ({self.c_sf}·{p['h_fg']:.0f}·{p['Pr_l']:.3f}^{self.n_exp})]^3 = "
            f"{r['q_th_W_m2']:.1f} W/m² ({r['q_th_kW_m2']:.2f} kW/m²)\n"
            f"• Θεωρητικός συντελεστής συναγωγής: h_th = q̇_th / ΔT_excess = {r['q_th_W_m2']:.1f} / {r['dT_excess']:.2f} = {r['h_th_W_m2K']:.1f} W/(m²·K) ({r['h_th_kW_m2K']:.3f} kW/(m²·K))\n"
        )

    def _format_sat_step(self, r: pd.Series) -> str:
        return (
            f"Μέτρηση {int(r['Α/Α'])} (P_gauge = {r['P_gauge_kPa']:.1f} kPa, T_liquid = {r['T_liquid_exp_C']:.1f} °C):\n"
            f"• Απόλυτη πίεση: P_abs = P_gauge + P_atm = {r['P_gauge_kPa']:.1f} + {self.p_atm_kpa:.2f} = {r['P_abs_kPa']:.2f} kPa\n"
            f"• Βιβλιογραφική θερμοκρασία κορεσμού (NIST @ {r['P_abs_kPa']:.2f} kPa): T_sat,NIST = {r['T_sat_NIST_C']:.2f} °C\n"
            f"• Σχετικό σφάλμα: %Σφάλμα = |{r['T_liquid_exp_C']:.1f} - {r['T_sat_NIST_C']:.2f}| / {r['T_sat_NIST_C']:.2f} × 100 = {r['err_pct']:.2f} %\n"
        )

    # --- Διαγράμματα ---
    def plot_boiling_curve(self):
        fig, ax = plt.subplots(figsize=(7.2, 4.6), dpi=150)
        df = self.boiling_res_df
        if df.empty or (df["q_exp_kW_m2"] <= 0).all():
            ax.text(0.5, 0.5, "Δεν υπάρχουν έγκυρες μετρήσεις καμπύλης βρασμού", ha="center", va="center", transform=ax.transAxes)
        else:
            df_pos = df[(df["dT_excess"] > 0) & (df["q_exp_kW_m2"] > 0) & (df["q_th_kW_m2"] > 0)]
            if df_pos.empty:
                ax.text(0.5, 0.5, "Μη έγκυρες τιμές για λογαριθμικό διάγραμμα", ha="center", va="center", transform=ax.transAxes)
            else:
                ax.loglog(df_pos["dT_excess"], df_pos["q_exp_kW_m2"], "o-", linewidth=2, markersize=6, label="Πειραματική Καμπύλη (q̇_exp)")
                ax.loglog(df_pos["dT_excess"], df_pos["q_th_kW_m2"], "s--", linewidth=2, markersize=6, label="Θεωρητική Rohsenow (q̇_th)")
                ax.axhline(self.chf_res["q_crit_th_kW_m2"], color="crimson", linestyle=":", linewidth=1.6, label=f"Θεωρ. CHF q̇_max = {self.chf_res['q_crit_th_kW_m2']:.1f} kW/m²")
                ax.legend()
        ax.set_xlabel("Περίσσεια Θερμοκρασίας ΔT_excess = T_s - T_sat [°C]")
        ax.set_ylabel("Θερμική Ροή q̇ [kW/m²]")
        ax.set_title(f"Καμπύλη Βρασμού R-141b (P_abs = {self.p1_abs_kpa:.2f} kPa)")
        ax.grid(True, which="both", linestyle="--", alpha=0.5)
        fig.tight_layout()
        return fig

    def plot_htc_curve(self):
        fig, ax = plt.subplots(figsize=(7.2, 4.6), dpi=150)
        df = self.boiling_res_df
        if df.empty or (df["h_exp_kW_m2K"] <= 0).all():
            ax.text(0.5, 0.5, "Δεν υπάρχουν έγκυρες μετρήσεις καμπύλης βρασμού", ha="center", va="center", transform=ax.transAxes)
        else:
            df_pos = df[(df["dT_excess"] > 0) & (df["h_exp_kW_m2K"] > 0) & (df["h_th_kW_m2K"] > 0)]
            if df_pos.empty:
                ax.text(0.5, 0.5, "Μη έγκυρες τιμές για λογαριθμικό διάγραμμα", ha="center", va="center", transform=ax.transAxes)
            else:
                ax.loglog(df_pos["dT_excess"], df_pos["h_exp_kW_m2K"], "o-", linewidth=2, markersize=6, label="Πειραματικός Συντελεστής (h_exp)")
                ax.loglog(df_pos["dT_excess"], df_pos["h_th_kW_m2K"], "s--", linewidth=2, markersize=6, label="Θεωρητικός Rohsenow (h_th)")
                ax.legend()
        ax.set_xlabel("Περίσσεια Θερμοκρασίας ΔT_excess = T_s - T_sat [°C]")
        ax.set_ylabel("Συντελεστής Μεταφοράς Θερμότητας h [kW/(m²·K)]")
        ax.set_title("Συντελεστής Συναγωγής Βρασμού h συναρτήσει ΔT_excess")
        ax.grid(True, which="both", linestyle="--", alpha=0.5)
        fig.tight_layout()
        return fig

    def plot_chf_vs_pressure(self):
        fig, ax = plt.subplots(figsize=(7.2, 4.4), dpi=150)
        df = self.chf_vs_p_df
        if df.empty:
            ax.text(0.5, 0.5, "Δεν καταχωρήθηκαν πιέσεις για q̇_max", ha="center", va="center", transform=ax.transAxes)
        else:
            ax.plot(df["P_sat_kPa"], df["q_crit_kW_m2"], "D-", color="darkorange", linewidth=2, markersize=6)
        ax.set_xlabel("Απόλυτη Πίεση Κορεσμού P_sat [kPa]")
        ax.set_ylabel("Κρίσιμη Θερμική Ροή q̇_max [kW/m²]")
        ax.set_title("Επίδραση της Πίεσης Κορεσμού στην Κρίσιμη Θερμική Ροή R-141b")
        ax.grid(True, linestyle="--", alpha=0.5)
        fig.tight_layout()
        return fig

    def plot_saturation_curve(self):
        fig, ax = plt.subplots(figsize=(7.2, 4.4), dpi=150)
        if self.sat_res_df.empty:
            ax.text(0.5, 0.5, "Δεν υπάρχουν έγκυρες μετρήσεις καμπύλης κορεσμού", ha="center", va="center", transform=ax.transAxes)
        else:
            df = self.sat_res_df.sort_values("T_sat_NIST_C")
            ax.plot(df["T_liquid_exp_C"], df["P_abs_kPa"], "o", markersize=7, label="Πειραματικά Δεδομένα (T_liquid)")
            t_grid = np.linspace(min(df["T_sat_NIST_C"].min(), df["T_liquid_exp_C"].min()) - 1.0,
                                 max(df["T_sat_NIST_C"].max(), df["T_liquid_exp_C"].max()) + 1.0, 60)
            p_grid = [get_r141b_p_by_t(t) for t in t_grid]
            ax.plot(t_grid, p_grid, "-", linewidth=2, label="Καμπύλη Κορεσμού NIST (R-141b)")
            ax.legend()
        ax.set_xlabel("Θερμοκρασία Κορεσμού T_sat [°C]")
        ax.set_ylabel("Απόλυτη Πίεση P_abs [kPa]")
        ax.set_title("Καμπύλη Τάσης Ατμών Forane 141b (Πειραματική vs NIST)")
        ax.grid(True, linestyle="--", alpha=0.5)
        fig.tight_layout()
        return fig

    def get_summary_for_ai(self) -> dict:
        boiling_runs = (
            self.boiling_res_df[["Q_W", "dT_excess", "q_exp_kW_m2", "q_th_kW_m2", "h_exp_kW_m2K", "h_th_kW_m2K"]].round(3).to_dict(orient="records")
            if not self.boiling_res_df.empty
            else []
        )
        sat_curve = (
            self.sat_res_df[["P_abs_kPa", "T_liquid_exp_C", "T_sat_NIST_C", "err_pct"]].round(3).to_dict(orient="records")
            if not self.sat_res_df.empty
            else []
        )
        return {
            "lab": "Άσκηση 2: Βρασμός και Συμπύκνωση (Forane R-141b, H655)",
            "equilibrium": self.eq_res,
            "P1_abs_kPa": round(self.p1_abs_kpa, 2),
            "boiling_runs": boiling_runs,
            "CHF": {k: round(v, 3) for k, v in self.chf_res.items()},
            "saturation_curve": sat_curve,
            "condensation": {k: round(v, 3) for k, v in self.cond_res.items()},
        }

    # --- Εξαγωγή Αναφοράς Word (.docx) ---
    def generate_docx(self) -> io.BytesIO:
        doc = create_lab_document("Εργαστηριακή Άσκηση 2: Βρασμός και Συμπύκνωση")

        # 1. Αρχική Κατάσταση Ισορροπίας
        doc.add_heading("1. Αρχική Κατάσταση Ισορροπίας (Μέρος 1)", level=1)
        eq = self.eq_res
        doc.add_paragraph(
            f"• Ατμοσφαιρική πίεση: P_atm = {self.eq_data['p_barom_hpa']:.1f} hPa × 0.1 = {eq['p_atm']:.2f} kPa\n"
            f"• Απόλυτη πίεση θαλάμου: P_abs = P_gauge + P_atm = {eq['p_gauge']:.1f} + {eq['p_atm']:.2f} = {eq['p_abs']:.2f} kPa\n"
            f"• Βιβλιογραφική τάση ατμών NIST (@ {eq['t_liq']:.1f} °C): P_sat,NIST = {eq['p_sat_nist']:.2f} kPa\n"
            f"• Σχετικό σφάλμα: %Σφάλμα = |{eq['p_abs']:.2f} - {eq['p_sat_nist']:.2f}| / {eq['p_sat_nist']:.2f} × 100 = {eq['err_pct']:.2f} %"
        )

        # 2. Προσδιορισμός Θερμικής Ροής & Συντελεστή Συναγωγής
        doc.add_heading("2. Καμπύλη Βρασμού σε Σταθερή Πίεση (Μέρος 2)", level=1)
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
        add_styled_table(doc, props_df)

        doc.add_heading("2.1 Ενδεικτικός Αναλυτικός Υπολογισμός (1η Μέτρηση)", level=2)
        if not self.boiling_res_df.empty:
            doc.add_paragraph(self._format_boiling_step(self.boiling_res_df.iloc[0]))
        else:
            doc.add_paragraph("Δεν καταχωρήθηκαν έγκυρες μετρήσεις καμπύλης βρασμού.")

        doc.add_heading("2.2 Κρίσιμη Θερμική Ροή (CHF)", level=2)
        chf = self.chf_res
        doc.add_paragraph(
            f"• Πειραματική κρίσιμη ροή: q̇_max,exp = Q̇_crit / A_heater = {chf['q_crit_watt']:.1f} W / {self.a_heater:.4f} m² = {chf['q_crit_exp_kW_m2']:.2f} kW/m²\n"
            f"• Θεωρητική κρίσιμη ροή: q̇_max,th = C_cr · h_fg · [g · σ · ρ_v² · (ρ_l - ρ_v)]^(1/4) = "
            f"{self.c_cr} · {p_b['h_fg']:.0f} · [{self.g:.2f} · {p_b['sigma_SI']:.5f} · {p_b['rho_v']:.2f}² · ({p_b['rho_l']:.1f} - {p_b['rho_v']:.2f})]^(1/4) = "
            f"{chf['q_crit_th_kW_m2']:.2f} kW/m²\n"
            f"• Σχετικό σφάλμα: %Σφάλμα = |{chf['q_crit_exp_kW_m2']:.2f} - {chf['q_crit_th_kW_m2']:.2f}| / {chf['q_crit_th_kW_m2']:.2f} × 100 = {chf['err_pct']:.2f} %"
        )

        for fig_fn in (self.plot_boiling_curve, self.plot_htc_curve):
            fig = fig_fn()
            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=180)
            plt.close(fig)
            buf.seek(0)
            doc.add_picture(buf, width=Inches(6.0))

        # 2.3 Επίδραση Πίεσης στην q_max
        doc.add_heading("2.3 Επίδραση Πίεσης Κορεσμού στην Κρίσιμη Θερμική Ροή", level=2)
        if not self.chf_vs_p_df.empty:
            t_chf = self.chf_vs_p_df[["P_sat_kPa", "T_sat_C", "q_crit_kW_m2"]].round(2).rename(columns={
                "P_sat_kPa": "P_sat (kPa)",
                "T_sat_C": "T_sat (°C)",
                "q_crit_kW_m2": "q̇_critical (kW/m²)",
            })
            add_styled_table(doc, t_chf)
            fig3 = self.plot_chf_vs_pressure()
            buf3 = io.BytesIO()
            fig3.savefig(buf3, format="png", dpi=180)
            plt.close(fig3)
            buf3.seek(0)
            doc.add_picture(buf3, width=Inches(6.0))
        else:
            doc.add_paragraph("Δεν καταχωρήθηκαν τιμές πίεσης για τον υπολογισμό της q̇_max.")

        # 3. Σχέση Πίεσης και Θερμοκρασίας Κορεσμού
        doc.add_heading("3. Σχέση Πίεσης και Θερμοκρασίας Κορεσμού (Μέρος 3)", level=1)
        if not self.sat_res_df.empty:
            doc.add_paragraph(self._format_sat_step(self.sat_res_df.iloc[0]))
            fig4 = self.plot_saturation_curve()
            buf4 = io.BytesIO()
            fig4.savefig(buf4, format="png", dpi=180)
            plt.close(fig4)
            buf4.seek(0)
            doc.add_picture(buf4, width=Inches(6.0))
        else:
            doc.add_paragraph("Δεν καταχωρήθηκαν έγκυρες μετρήσεις καμπύλης κορεσμού.")

        # 4. Συμπύκνωση & Ολικός Συντελεστής U
        doc.add_heading("4. Συμπύκνωση στη Σπείρα Ψύξης & Ολικός Συντελεστής U (Μέρος 4)", level=1)
        c = self.cond_res
        doc.add_paragraph(
            f"• Θερμική ισχύς αντίστασης: Q̇_e = {c['q_e']:.1f} W\n"
            f"• Θερμική ισχύς νερού ψύξης: Q̇_w = ṁ_w · c_p,w · (t_out,w - t_in,w) = "
            f"({c['m_w_kgs']:.4f} kg/s) · ({self.cp_water:.0f} J/(kg·K)) · ({c['t_out']:.1f} - {c['t_in']:.1f}) K = {c['q_w']:.2f} W\n"
            f"• Θερμικές απώλειες προς το περιβάλλον: Q̇_L = Q̇_e - Q̇_w = {c['q_e']:.1f} - {c['q_w']:.2f} = {c['q_l']:.2f} W\n"
            f"• Θερμοκρασία συμπύκνωσης ατμών: T_cond = (T_vapor + T_liquid)/2 = ({c['t_vap']:.1f} + {c['t_liq']:.1f})/2 = {c['t_cond']:.2f} °C\n"
            f"• Διαφορές θερμοκρασίας άκρων: ΔT_1 = T_cond - t_in,w = {c['t_cond']:.2f} - {c['t_in']:.1f} = {c['dt1']:.2f} K,  "
            f"ΔT_2 = T_cond - t_out,w = {c['t_cond']:.2f} - {c['t_out']:.1f} = {c['dt2']:.2f} K\n"
            f"• Μέση Λογαριθμική Διαφορά Θερμοκρασίας: ΔT_lm = (ΔT_1 - ΔT_2) / ln(ΔT_1 / ΔT_2) = "
            f"({c['dt1']:.2f} - {c['dt2']:.2f}) / ln({c['dt1']:.2f} / {c['dt2']:.2f}) = {c['dt_lm']:.3f} K\n"
            f"• Ολικός συντελεστής μεταφοράς θερμότητας: U = Q̇_w / (A_coil · ΔT_lm) = "
            f"{c['q_w']:.2f} W / ({self.a_coil:.3f} m² · {c['dt_lm']:.3f} K) = {c['u_overall']:.2f} W/(m²·K)"
        )

        # 5. Συγκεντρωτικοί Πίνακες (Πρότυπο Παραρτήματος Α)
        doc.add_heading("5. Συγκεντρωτικοί Πίνακες Αποτελεσμάτων", level=1)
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
            add_styled_table(doc, t_b1)

        if not self.sat_res_df.empty:
            t_sat = pd.DataFrame({
                "P_abs (kPa)": self.sat_res_df["P_abs_kPa"].round(2),
                "T_liquid (°C)": self.sat_res_df["T_liquid_exp_C"].round(1),
                "T_sat@P (°C)": self.sat_res_df["T_sat_NIST_C"].round(2),
                "Σφάλμα (%)": self.sat_res_df["err_pct"].round(2),
            })
            add_styled_table(doc, t_sat)

        t_cond = pd.DataFrame([{
            "P_abs (kPa)": round(c["p_abs_kpa"], 2),
            "Q̇_w (W)": round(c["q_w"], 2),
            "Q̇_e (W)": round(c["q_e"], 1),
            "Q̇_L (W)": round(c["q_l"], 2),
            "ΔT_lm (K)": round(c["dt_lm"], 3),
            "U (W/m²·K)": round(c["u_overall"], 2),
        }])
        add_styled_table(doc, t_cond)

        # Παράρτημα: Αναλυτικές πράξεις υπόλοιπων μετρήσεων
        doc.add_page_break()
        doc.add_heading("Παράρτημα: Αναλυτικοί Υπολογισμοί Υπόλοιπων Μετρήσεων", level=1)
        doc.add_heading("Α.1 Υπόλοιπες Μετρήσεις Καμπύλης Βρασμού", level=2)
        for i in range(1, len(self.boiling_res_df)):
            doc.add_paragraph(self._format_boiling_step(self.boiling_res_df.iloc[i]))

        doc.add_heading("Α.2 Υπόλοιπες Μετρήσεις Καμπύλης Κορεσμού", level=2)
        for i in range(1, len(self.sat_res_df)):
            doc.add_paragraph(self._format_sat_step(self.sat_res_df.iloc[i]))

        out_buf = io.BytesIO()
        doc.save(out_buf)
        out_buf.seek(0)
        return out_buf