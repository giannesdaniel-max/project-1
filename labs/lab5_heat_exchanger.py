import io
import math

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from docx.shared import Inches

from utils.docx_equations import add_3stage_equation
from utils.docx_helpers import (
    ReportCaptions,
    add_formatted_heading,
    add_formatted_paragraph,
    add_styled_table,
    create_lab_document,
)
from utils.security import enforce_dataframe_row_limit, validate_dataframe_bounds


class HeatExchangerFinalReport:
    # Ιδιότητες κορεσμένου νερού σε 1 atm (T [°C], ρ [kg/m³], Cp [J/kg·K], μ [Pa·s], k [W/m·K])
    _T_WATER = np.array([10.0, 15.0, 20.0, 25.0, 30.0, 35.0, 40.0, 45.0, 50.0, 60.0])
    _RHO_WATER = np.array([999.7, 999.1, 998.2, 997.0, 995.6, 994.0, 992.2, 990.2, 988.0, 983.2])
    _CP_WATER = np.array([4192.0, 4186.0, 4182.0, 4180.0, 4178.0, 4178.0, 4179.0, 4180.0, 4181.0, 4185.0])
    _MU_WATER = np.array([1.307, 1.138, 1.002, 0.890, 0.798, 0.719, 0.653, 0.596, 0.547, 0.467]) * 1e-3
    _K_WATER = np.array([0.580, 0.589, 0.598, 0.607, 0.615, 0.623, 0.631, 0.637, 0.644, 0.654])

    # Ψηφιοποιημένες καμπύλες Kern Fig. 28 (Shell-side jH vs Re_s)
    _RES_GRID = np.array([10.0, 20.0, 50.0, 100.0, 200.0, 500.0, 1000.0, 2000.0, 5000.0, 10000.0, 20000.0, 50000.0, 100000.0, 500000.0, 1000000.0])
    _JHS_GRID = np.array([1.90, 2.65, 4.20, 6.00, 8.60, 14.0, 20.0, 28.5, 46.0, 66.0, 95.0, 152.0, 218.0, 495.0, 710.0])

    # Ψηφιοποιημένες καμπύλες Kern Fig. 29 (Shell-side friction factor f_s [ft²/in²] vs Re_s)
    _FS_GRID = np.array([0.042, 0.022, 0.0102, 0.0063, 0.0044, 0.0031, 0.00255, 0.00215, 0.00178, 0.00155, 0.00138, 0.00118, 0.00105, 0.00083, 0.00075])

    # Ψηφιοποιημένο τυρβώδες τμήμα Kern Fig. 26 (Exchanger Tubes f_t [ft²/in²] vs Re_t)
    _RET_TURB_GRID = np.array([2100.0, 3000.0, 5000.0, 10000.0, 20000.0, 50000.0, 100000.0, 200000.0, 500000.0, 1000000.0])
    _FT_TURB_GRID = np.array([0.00021, 0.00027, 0.00025, 0.000215, 0.00018, 0.000145, 0.000125, 0.000108, 0.000092, 0.000083])

    def __init__(self, constants: dict, trans_df: pd.DataFrame, steady_df: pd.DataFrame):
        self.c = constants
        self.trans_raw = trans_df.copy()
        self.steady_raw = steady_df.copy()

        # Γεωμετρία Εναλλάκτη 1-2 (σε SI)
        self.Ds_cm = float(self.c.get("Ds_cm", 15.4))
        self.Ds = self.Ds_cm / 100.0
        self.B_cm = float(self.c.get("B_cm", 16.5))
        self.B = self.B_cm / 100.0
        self.n_baffle_spaces = int(self.c.get("n_baffle_spaces", 6))

        self.dti_cm = float(self.c.get("dti_cm", 1.02))
        self.dto_cm = float(self.c.get("dto_cm", 1.27))
        self.dti = self.dti_cm / 100.0
        self.dto = self.dto_cm / 100.0
        self.PT_cm = float(self.c.get("PT_cm", 1.847))
        self.PT = self.PT_cm / 100.0
        self.pitch_type = str(self.c.get("pitch_type", "Τριγωνική (Triangular)"))

        # Κατανομή αυλών U (4×193 cm, 5×184 cm, 6×177 cm)
        self.n1 = int(self.c.get("n1", 4))
        self.L1_cm = float(self.c.get("L1_cm", 193.0))
        self.n2 = int(self.c.get("n2", 5))
        self.L2_cm = float(self.c.get("L2_cm", 184.0))
        self.n3 = int(self.c.get("n3", 6))
        self.L3_cm = float(self.c.get("L3_cm", 177.0))

        # Θερμική αγωγιμότητα τοιχώματος αυλών: 15 Btu/(ft·hr·°F) -> W/(m·K)
        self.k_wall_imp = float(self.c.get("k_wall_imp", 15.0))
        self.k_wall = self.k_wall_imp * 1.730735
        self.rep_idx = int(self.c.get("rep_meas_num", 1))

        # Παράγωγα γεωμετρικά μεγέθη
        self.N_tubes = self.n1 + self.n2 + self.n3
        self.n_passes = 2
        self.L_total_m = (self.n1 * self.L1_cm + self.n2 * self.L2_cm + self.n3 * self.L3_cm) / 100.0
        self.L_single_tube_m = (self.L_total_m / self.N_tubes) * 2.0

        # Εξωτερική επιφάνεια εναλλαγής θερμότητας Ao = π * dt,o * Σ(ni * Li)
        self.Ao = math.pi * self.dto * self.L_total_m
        # Διατομή ροής αυλών at = N_tubes * (π * dt,i² / 4)
        self.at = self.N_tubes * (math.pi * (self.dti**2) / 4.0)

        # Πλευρά κελύφους: διάκενο C', διατομή as, ισοδύναμη διάμετρος de
        self.C_prime = self.PT - self.dto
        self.as_area = (self.Ds * self.C_prime * self.B) / self.PT
        if "Τετραγωνική" in self.pitch_type:
            self.de = (4.0 * (self.PT**2 - math.pi * (self.dto**2) / 4.0)) / (math.pi * self.dto)
        else:
            self.de = (4.0 * ((math.sqrt(3.0) / 4.0) * (self.PT**2) - (math.pi / 8.0) * (self.dto**2))) / ((math.pi / 2.0) * self.dto)

        # Πάχος xw = dt,o - dt,i & μέση λογαριθμική διάμετρος dLM (κατά το φυλλάδιο της άσκησης)
        self.xw = self.dto - self.dti
        self.dLM = (self.dto - self.dti) / math.log(self.dto / self.dti)

        self.trans_df = pd.DataFrame()
        self.results_df = pd.DataFrame()
        self.summary = {}

    def _water_props(self, T_c: float):
        rho = float(np.interp(T_c, self._T_WATER, self._RHO_WATER))
        cp = float(np.interp(T_c, self._T_WATER, self._CP_WATER))
        mu = float(np.interp(T_c, self._T_WATER, self._MU_WATER))
        k = float(np.interp(T_c, self._T_WATER, self._K_WATER))
        return rho, cp, mu, k

    @staticmethod
    def _calc_FG_1_2(eta_H: float, Z: float) -> float:
        if eta_H <= 0.0 or eta_H >= 1.0 or Z <= 0.0:
            return 1.0
        try:
            if abs(Z - 1.0) < 1e-6:
                num = (math.sqrt(2.0) * eta_H) / (1.0 - eta_H)
                den = math.log((2.0 - eta_H * (2.0 - math.sqrt(2.0))) / (2.0 - eta_H * (2.0 + math.sqrt(2.0))))
                val = num / den
            else:
                S = math.sqrt(Z**2 + 1.0)
                num = S * math.log((1.0 - eta_H) / (1.0 - Z * eta_H))
                den = (Z - 1.0) * math.log((2.0 - eta_H * (Z + 1.0 - S)) / (2.0 - eta_H * (Z + 1.0 + S)))
                val = num / den
            return float(np.clip(val, 0.50, 1.00))
        except (ValueError, ZeroDivisionError):
            return 0.95

    def _kern_jH_tube(self, Re_t: float) -> float:
        L_over_D = self.L_single_tube_m / self.dti
        if Re_t <= 2100.0:
            return 1.86 * ((max(Re_t, 1.0) / L_over_D) ** (1.0 / 3.0))
        j_2100 = 1.86 * ((2100.0 / L_over_D) ** (1.0 / 3.0))
        j_10000 = 0.027 * (10000.0**0.8)
        if Re_t >= 10000.0:
            return 0.027 * (Re_t**0.8)
        w = (math.log10(Re_t) - math.log10(2100.0)) / (math.log10(10000.0) - math.log10(2100.0))
        return 10.0 ** ((1.0 - w) * math.log10(j_2100) + w * math.log10(j_10000))

    def _kern_jH_shell(self, Re_s: float) -> float:
        re_clamped = float(np.clip(Re_s, 10.0, 1e6))
        log_j = np.interp(np.log10(re_clamped), np.log10(self._RES_GRID), np.log10(self._JHS_GRID))
        return float(10.0**log_j)

    def _kern_ft_tube(self, Re_t: float) -> float:
        if Re_t <= 2100.0:
            return 0.44444 / max(Re_t, 1.0)
        re_clamped = float(np.clip(Re_t, 2100.0, 1e6))
        log_f = np.interp(np.log10(re_clamped), np.log10(self._RET_TURB_GRID), np.log10(self._FT_TURB_GRID))
        return float(10.0**log_f)

    def _kern_fs_shell(self, Re_s: float) -> float:
        re_clamped = float(np.clip(Re_s, 10.0, 1e6))
        log_f = np.interp(np.log10(re_clamped), np.log10(self._RES_GRID), np.log10(self._FS_GRID))
        return float(10.0**log_f)

    def calculate(self) -> pd.DataFrame:
        enforce_dataframe_row_limit(self.trans_raw, table_name="Μεταβατική Κατάσταση")
        enforce_dataframe_row_limit(self.steady_raw, table_name="Μόνιμη Κατάσταση")

        # 1. Μεταβατική Κατάσταση
        t_cols = ["Χρόνος (min)", "T1 (°C)", "T2 (°C)", "T3 (°C)", "T4 (°C)"]
        t_clean = self.trans_raw.dropna(subset=t_cols).copy()
        for col in t_cols:
            t_clean[col] = pd.to_numeric(t_clean[col], errors="coerce")
        t_clean = t_clean.dropna().sort_values("Χρόνος (min)").reset_index(drop=True)
        self.trans_df = t_clean

        t_ss = None
        if len(t_clean) >= 2:
            diffs = t_clean[["T1 (°C)", "T2 (°C)", "T3 (°C)", "T4 (°C)"]].diff().abs().max(axis=1)
            candidates = t_clean[(t_clean["Χρόνος (min)"] >= 3) & (diffs <= 0.1)]
            if not candidates.empty:
                t_ss = float(candidates["Χρόνος (min)"].iloc[0])
            else:
                t_ss = float(t_clean["Χρόνος (min)"].iloc[-1])

        # 2. Μόνιμη Κατάσταση (Βήματα i–vi)
        req_s = ["Thot,in (°C)", "Thot,out (°C)", "Tcold,in (°C)", "Tcold,out (°C)", "Qhot (L/hr)", "Qcold (L/hr)", "ΔPt,exp (bar)", "ΔPs,exp (bar)", "W (kW)"]
        records = []

        for _, row in self.steady_raw.iterrows():
            if any(pd.isna(row[c]) for c in req_s):
                continue
            try:
                Th_in = float(row["Thot,in (°C)"])
                Th_out = float(row["Thot,out (°C)"])
                Tc_in = float(row["Tcold,in (°C)"])
                Tc_out = float(row["Tcold,out (°C)"])
                Qh_Lhr = float(row["Qhot (L/hr)"])
                Qc_Lhr = float(row["Qcold (L/hr)"])
                dPt_exp_bar = float(row["ΔPt,exp (bar)"])
                dPs_exp_bar = float(row["ΔPs,exp (bar)"])
                W_kW = float(row["W (kW)"])

                if Qh_Lhr <= 0 or Qc_Lhr <= 0 or (Th_in == 0 and Th_out == 0 and Tc_in == 0 and Tc_out == 0):
                    continue

                FG_ov = float(row.get("FG_manual", 0.0) or 0.0)
                jHt_ov = float(row.get("jHt_manual", 0.0) or 0.0)
                jHs_ov = float(row.get("jHs_manual", 0.0) or 0.0)
                ft_ov = float(row.get("ft_manual", 0.0) or 0.0)
                fs_ov = float(row.get("fs_manual", 0.0) or 0.0)

                # i. Ισοζύγιο ενέργειας: Qh = Qc + Qloss
                Th_m = 0.5 * (Th_in + Th_out)
                Tc_m = 0.5 * (Tc_in + Tc_out)
                rho_h, cp_h, mu_h, k_h = self._water_props(Th_m)
                rho_c, cp_c, mu_c, k_c = self._water_props(Tc_m)

                mh = (Qh_Lhr / 3600.0 / 1000.0) * rho_h
                mc = (Qc_Lhr / 3600.0 / 1000.0) * rho_c

                Qh_W = mh * cp_h * (Th_in - Th_out)
                Qc_W = mc * cp_c * (Tc_out - Tc_in)
                Qloss_W = Qh_W - Qc_W

                # ii. Πειραματικός ολικός συντελεστής μεταφοράς θερμότητας Utot,exp
                dT1 = Th_in - Tc_out
                dT2 = Th_out - Tc_in
                if dT1 > 0 and dT2 > 0 and abs(dT1 - dT2) > 1e-6:
                    dT_lm_CF = (dT1 - dT2) / math.log(dT1 / dT2)
                else:
                    dT_lm_CF = max(0.1, 0.5 * (dT1 + dT2))

                eta_H = (Th_out - Th_in) / (Tc_in - Th_in) if abs(Tc_in - Th_in) > 1e-6 else 0.0
                Z = (Tc_in - Tc_out) / (Th_out - Th_in) if abs(Th_out - Th_in) > 1e-6 else 0.0
                FG = FG_ov if FG_ov > 0 else self._calc_FG_1_2(eta_H, Z)

                Utot_exp = Qh_W / (self.Ao * FG * dT_lm_CF)

                # iii. Θεωρητικοί μερικοί συντελεστές hi & ho μέσω Kern jH
                Gt_SI = mh / self.at
                Re_t = (self.dti * Gt_SI) / mu_h
                Pr_t = (cp_h * mu_h) / k_h
                jH_t = jHt_ov if jHt_ov > 0 else self._kern_jH_tube(Re_t)
                hi = jH_t * (k_h / self.dti) * (Pr_t ** (1.0 / 3.0))

                Gs_SI = mc / self.as_area
                Re_s = (self.de * Gs_SI) / mu_c
                Pr_s = (cp_c * mu_c) / k_c
                jH_s = jHs_ov if jHs_ov > 0 else self._kern_jH_shell(Re_s)
                ho = jH_s * (k_c / self.de) * (Pr_s ** (1.0 / 3.0))

                # iv. Θεωρητικός ολικός συντελεστής μεταφοράς θερμότητας Utot,th
                R_tube = (1.0 / max(hi, 1e-12)) * (self.dto / self.dti)
                R_wall = (self.xw / self.k_wall) * (self.dto / self.dLM)
                R_shell = 1.0 / max(ho, 1e-12)
                Utot_th = 1.0 / (R_tube + R_wall + R_shell)

                # v. Συντελεστής ρύπανσης hdirt (διατηρείται το αλγεβρικό πρόσημο)
                inv_hdirt = ((Utot_th - Utot_exp) / (Utot_th * Utot_exp)) if abs(Utot_th * Utot_exp) > 1e-12 else 0.0
                hdirt = (1.0 / inv_hdirt) if abs(inv_hdirt) > 1e-12 else float("inf")

                # vi. Θεωρητική πτώση πίεσης αυλών (ΔPt,th = ΔPt + ΔPr) & κελύφους (ΔPs,th)
                Gt_imp = Gt_SI * 737.3381
                Gs_imp = Gs_SI * 737.3381
                dti_ft = self.dti * 3.28084
                L_total_ft = self.L_total_m * 3.28084
                Ds_ft = self.Ds * 3.28084
                de_ft = self.de * 3.28084
                s_h = rho_h / 999.0
                s_c = rho_c / 999.0

                ft = ft_ov if ft_ov > 0 else self._kern_ft_tube(Re_t)
                dPt_psi = (ft * (Gt_imp**2) * L_total_ft) / (5.22e10 * dti_ft * s_h * 1.0)

                vt_fps = (Gt_SI / rho_h) * 3.28084
                vel_head_psi = ((vt_fps**2) / (2.0 * 32.174)) * (62.5 / 144.0)
                dPr_psi = (4.0 * self.n_passes / s_h) * vel_head_psi

                dPt_th_psi = dPt_psi + dPr_psi
                dPt_th_Pa = dPt_th_psi * 6894.757

                fs = fs_ov if fs_ov > 0 else self._kern_fs_shell(Re_s)
                dPs_th_psi = (fs * (Gs_imp**2) * Ds_ft * self.n_baffle_spaces) / (5.22e10 * de_ft * s_c * 1.0)
                dPs_th_Pa = dPs_th_psi * 6894.757

                records.append({
                    "Αριθμός πειράματος": len(records) + 1,
                    "Thot,in (°C)": Th_in,
                    "Thot,out (°C)": Th_out,
                    "Tcold,in (°C)": Tc_in,
                    "Tcold,out (°C)": Tc_out,
                    "Qhot (L/hr)": Qh_Lhr,
                    "Qcold (L/hr)": Qc_Lhr,
                    "W (kW)": W_kW,
                    "Th,m (°C)": Th_m,
                    "Tc,m (°C)": Tc_m,
                    "mh (kg/s)": mh,
                    "mc (kg/s)": mc,
                    "Qh (W)": Qh_W,
                    "Qc (W)": Qc_W,
                    "Qloss (W)": Qloss_W,
                    "ΔT1 (°C)": dT1,
                    "ΔT2 (°C)": dT2,
                    "ΔTlm,CF (°C)": dT_lm_CF,
                    "η_H": eta_H,
                    "Z": Z,
                    "FG": FG,
                    "Utot,exp (W/m²·K)": Utot_exp,
                    "Gt (kg/m²·s)": Gt_SI,
                    "Gt_imp (lb/hr·ft²)": Gt_imp,
                    "Re_t": Re_t,
                    "Pr_t": Pr_t,
                    "jH,t": jH_t,
                    "hi (W/m²·K)": hi,
                    "Gs (kg/m²·s)": Gs_SI,
                    "Gs_imp (lb/hr·ft²)": Gs_imp,
                    "Re_s": Re_s,
                    "Pr_s": Pr_s,
                    "jH,s": jH_s,
                    "ho (W/m²·K)": ho,
                    "Utot,th (W/m²·K)": Utot_th,
                    "1/hdirt (m²·K/W)": inv_hdirt,
                    "hdirt (W/m²·K)": hdirt,
                    "ft (ft²/in²)": ft,
                    "ΔPt (psi)": dPt_psi,
                    "ΔPr (psi)": dPr_psi,
                    "ΔPt,th (psi)": dPt_th_psi,
                    "ΔPt,th (Pa)": dPt_th_Pa,
                    "ΔPt,exp (bar)": dPt_exp_bar,
                    "fs (ft²/in²)": fs,
                    "ΔPs,th (psi)": dPs_th_psi,
                    "ΔPs,th (Pa)": dPs_th_Pa,
                    "ΔPs,exp (bar)": dPs_exp_bar,
                    "ρ_h": rho_h, "Cp_h": cp_h, "μ_h": mu_h, "k_h": k_h,
                    "ρ_c": rho_c, "Cp_c": cp_c, "μ_c": mu_c, "k_c": k_c,
                })
            except (ValueError, TypeError):
                continue

        df = pd.DataFrame(records)
        self.results_df = df
        if df.empty:
            return df

        self.rep_idx = max(1, min(self.rep_idx, len(df)))
        r0 = df.iloc[0]
        self.summary = {
            "t_ss": t_ss,
            "Ao_m2": self.Ao,
            "at_m2": self.at,
            "as_m2": self.as_area,
            "de_m": self.de,
            "Qh_W": float(r0["Qh (W)"]),
            "Qc_W": float(r0["Qc (W)"]),
            "Qloss_W": float(r0["Qloss (W)"]),
            "Utot_exp": float(r0["Utot,exp (W/m²·K)"]),
            "Utot_th": float(r0["Utot,th (W/m²·K)"]),
            "hdirt": float(r0["hdirt (W/m²·K)"]),
            "dPt_th_Pa": float(r0["ΔPt,th (Pa)"]),
            "dPs_th_Pa": float(r0["ΔPs,th (Pa)"]),
        }
        return self.results_df

    def generate_plots(self, show_title: bool = True):
        """Δημιουργεί το διάγραμμα μεταβατικής κατάστασης (T συναρτήσει του χρόνου)."""
        fig_trans = None
        if not self.trans_df.empty:
            fig_trans, ax = plt.subplots(figsize=(8.2, 4.6))
            t = self.trans_df["Χρόνος (min)"]
            ax.plot(t, self.trans_df["T1 (°C)"], "o-", linewidth=1.8, markersize=5, label=r"Θέση 1: είσοδος ψυχρού ($T_1$)")
            ax.plot(t, self.trans_df["T2 (°C)"], "s-", linewidth=1.8, markersize=5, label=r"Θέση 2: έξοδος ψυχρού ($T_2$)")
            ax.plot(t, self.trans_df["T3 (°C)"], "^-", linewidth=1.8, markersize=5, label=r"Θέση 3: είσοδος θερμού ($T_3$)")
            ax.plot(t, self.trans_df["T4 (°C)"], "d-", linewidth=1.8, markersize=5, label=r"Θέση 4: έξοδος θερμού ($T_4$)")

            t_ss = self.summary.get("t_ss")
            if t_ss is not None:
                ax.axvline(t_ss, color="black", linestyle="--", linewidth=1.5, label=f"Ελάχιστος χρόνος μόνιμης κατάστασης (t = {t_ss:.0f} min)")

            if show_title:
                ax.set_title("Πείραμα μεταβατικής κατάστασης: μεταβολή θερμοκρασιών συναρτήσει του χρόνου")
            ax.set_xlabel("Χρόνος (min)")
            ax.set_ylabel("Θερμοκρασία (°C)")
            ax.grid(True, linestyle="--", alpha=0.5)
            ax.legend(loc="best", fontsize=8.5)
            plt.tight_layout()

        return fig_trans

    def _format_steady_steps(self, doc, r: pd.Series) -> None:
        """Αποδίδει όλα τα βήματα i–vi σε native Word Equations (OMML) σε 3 διαδοχικά στάδια."""
        hdirt_latex = (
            rf"{r['hdirt (W/m²·K)']:.2f}\,\text{{W/(m}}^2\cdot\text{{K)}}"
            if math.isfinite(r["hdirt (W/m²·K)"])
            else r"\infty"
        )
        s_h = r["ρ_h"] / 999.0
        s_c = r["ρ_c"] / 999.0
        vt_fps = (r["Gt (kg/m²·s)"] / r["ρ_h"]) * 3.28084
        dti_ft = self.dti * 3.28084
        L_tot_ft = self.L_total_m * 3.28084
        Ds_ft = self.Ds * 3.28084
        de_ft = self.de * 3.28084

        # i. Ισοζύγιο ενέργειας
        add_formatted_paragraph(doc, "i. Ισοζύγιο ενέργειας στον εναλλάκτη (Q̇h = Q̇c + Q̇loss):", bold=True)
        add_3stage_equation(
            doc,
            "• Μέση θερμοκρασία θερμού ρεύματος:",
            r"T_{h,m} = \frac{T_{h,\text{in}} + T_{h,\text{out}}}{2}",
            rf"T_{{h,m}} = \frac{{{r['Thot,in (°C)']:.1f}\,^\circ\text{{C}} + {r['Thot,out (°C)']:.1f}\,^\circ\text{{C}}}}{{2}}",
            rf"T_{{h,m}} = {r['Th,m (°C)']:.2f}\,^\circ\text{{C}}",
        )
        add_formatted_paragraph(
            doc,
            f"  Ιδιότητες θερμού νερού (@ {r['Th,m (°C)']:.2f} °C): ρ_h = {r['ρ_h']:.1f} kg/m³, Cp,h = {r['Cp_h']:.0f} J/(kg·K), μ_h = {r['μ_h']*1e3:.3f} mPa·s, kh = {r['k_h']:.3f} W/(m·K)",
        )
        add_3stage_equation(
            doc,
            "• Μέση θερμοκρασία ψυχρού ρεύματος:",
            r"T_{c,m} = \frac{T_{c,\text{in}} + T_{c,\text{out}}}{2}",
            rf"T_{{c,m}} = \frac{{{r['Tcold,in (°C)']:.1f}\,^\circ\text{{C}} + {r['Tcold,out (°C)']:.1f}\,^\circ\text{{C}}}}{{2}}",
            rf"T_{{c,m}} = {r['Tc,m (°C)']:.2f}\,^\circ\text{{C}}",
        )
        add_formatted_paragraph(
            doc,
            f"  Ιδιότητες ψυχρού νερού (@ {r['Tc,m (°C)']:.2f} °C): ρ_c = {r['ρ_c']:.1f} kg/m³, Cp,c = {r['Cp_c']:.0f} J/(kg·K), μ_c = {r['μ_c']*1e3:.3f} mPa·s, kc = {r['k_c']:.3f} W/(m·K)",
        )
        add_3stage_equation(
            doc,
            "• Παροχή μάζας θερμού ρεύματος:",
            r"\dot{m}_h = \dot{V}_h \cdot \rho_h",
            rf"\dot{{m}}_h = \left(\frac{{{r['Qhot (L/hr)']:.0f}\cdot 10^{{-3}}\,\text{{m}}^3/\text{{h}}}}{{3600\,\text{{s/h}}}}\right) \cdot \left({r['ρ_h']:.1f}\,\text{{kg/m}}^3\right)",
            rf"\dot{{m}}_h = {r['mh (kg/s)']:.5f}\,\text{{kg/s}}",
        )
        add_3stage_equation(
            doc,
            "• Παροχή μάζας ψυχρού ρεύματος:",
            r"\dot{m}_c = \dot{V}_c \cdot \rho_c",
            rf"\dot{{m}}_c = \left(\frac{{{r['Qcold (L/hr)']:.0f}\cdot 10^{{-3}}\,\text{{m}}^3/\text{{h}}}}{{3600\,\text{{s/h}}}}\right) \cdot \left({r['ρ_c']:.1f}\,\text{{kg/m}}^3\right)",
            rf"\dot{{m}}_c = {r['mc (kg/s)']:.5f}\,\text{{kg/s}}",
        )
        add_3stage_equation(
            doc,
            "• Θερμική ισχύς θερμού ρεύματος:",
            r"\dot{Q}_h = \dot{m}_h \cdot C_{p,h} \cdot (T_{h,\text{in}} - T_{h,\text{out}})",
            rf"\dot{{Q}}_h = \left({r['mh (kg/s)']:.5f}\,\text{{kg/s}}\right) \cdot \left({r['Cp_h']:.0f}\,\text{{J/(kg}}\cdot\text{{K)}}\right) \cdot \left({r['Thot,in (°C)']:.1f} - {r['Thot,out (°C)']:.1f}\right)\,\text{{K}}",
            rf"\dot{{Q}}_h = {r['Qh (W)']:.2f}\,\text{{W}}",
        )
        add_3stage_equation(
            doc,
            "• Θερμική ισχύς ψυχρού ρεύματος:",
            r"\dot{Q}_c = \dot{m}_c \cdot C_{p,c} \cdot (T_{c,\text{out}} - T_{c,\text{in}})",
            rf"\dot{{Q}}_c = \left({r['mc (kg/s)']:.5f}\,\text{{kg/s}}\right) \cdot \left({r['Cp_c']:.0f}\,\text{{J/(kg}}\cdot\text{{K)}}\right) \cdot \left({r['Tcold,out (°C)']:.1f} - {r['Tcold,in (°C)']:.1f}\right)\,\text{{K}}",
            rf"\dot{{Q}}_c = {r['Qc (W)']:.2f}\,\text{{W}}",
        )
        add_3stage_equation(
            doc,
            "• Θερμικές απώλειες προς το περιβάλλον:",
            r"\dot{Q}_{\text{loss}} = \dot{Q}_h - \dot{Q}_c",
            rf"\dot{{Q}}_{{\text{{loss}}}} = {r['Qh (W)']:.2f}\,\text{{W}} - {r['Qc (W)']:.2f}\,\text{{W}}",
            rf"\dot{{Q}}_{{\text{{loss}}}} = {r['Qloss (W)']:.2f}\,\text{{W}}",
        )

        # ii. Πειραματικός ολικός συντελεστής
        add_formatted_paragraph(doc, "ii. Πειραματικός ολικός συντελεστής μεταφοράς θερμότητας (Utot,exp):", bold=True)
        add_3stage_equation(
            doc,
            "• Συνολικό μήκος αυλών:",
            r"L_{\text{tot}} = \sum n_i L_i",
            rf"L_{{\text{{tot}}}} = {self.n1}\cdot {self.L1_cm/100:.2f}\,\text{{m}} + {self.n2}\cdot {self.L2_cm/100:.2f}\,\text{{m}} + {self.n3}\cdot {self.L3_cm/100:.2f}\,\text{{m}}",
            rf"L_{{\text{{tot}}}} = {self.L_total_m:.2f}\,\text{{m}}",
        )
        add_3stage_equation(
            doc,
            "• Εξωτερική επιφάνεια εναλλαγής θερμότητας:",
            r"A_o = \pi \cdot d_{t,o} \cdot L_{\text{tot}}",
            rf"A_o = \pi \cdot \left({self.dto:.4f}\,\text{{m}}\right) \cdot \left({self.L_total_m:.2f}\,\text{{m}}\right)",
            rf"A_o = {self.Ao:.4f}\,\text{{m}}^2",
        )
        add_3stage_equation(
            doc,
            "• Ακραία διαφορά θερμοκρασίας ΔT₁:",
            r"\Delta T_1 = T_{h,\text{in}} - T_{c,\text{out}}",
            rf"\Delta T_1 = {r['Thot,in (°C)']:.1f}\,^\circ\text{{C}} - {r['Tcold,out (°C)']:.1f}\,^\circ\text{{C}}",
            rf"\Delta T_1 = {r['ΔT1 (°C)']:.1f}\,\text{{K}}",
        )
        add_3stage_equation(
            doc,
            "• Ακραία διαφορά θερμοκρασίας ΔT₂:",
            r"\Delta T_2 = T_{h,\text{out}} - T_{c,\text{in}}",
            rf"\Delta T_2 = {r['Thot,out (°C)']:.1f}\,^\circ\text{{C}} - {r['Tcold,in (°C)']:.1f}\,^\circ\text{{C}}",
            rf"\Delta T_2 = {r['ΔT2 (°C)']:.1f}\,\text{{K}}",
        )
        add_3stage_equation(
            doc,
            "• Μέση Λογαριθμική Διαφορά Θερμοκρασίας (αντιρροή):",
            r"\Delta T_{lm,\text{CF}} = \frac{\Delta T_1 - \Delta T_2}{\ln(\Delta T_1 / \Delta T_2)}",
            rf"\Delta T_{{lm,\text{{CF}}}} = \frac{{{r['ΔT1 (°C)']:.1f}\,\text{{K}} - {r['ΔT2 (°C)']:.1f}\,\text{{K}}}}{{\ln({r['ΔT1 (°C)']:.1f} / {r['ΔT2 (°C)']:.1f})}}",
            rf"\Delta T_{{lm,\text{{CF}}}} = {r['ΔTlm,CF (°C)']:.2f}\,\text{{K}}",
        )
        add_3stage_equation(
            doc,
            "• Παράμετρος απόδοσης η_H:",
            r"\eta_H = \frac{T_{h,\text{out}} - T_{h,\text{in}}}{T_{c,\text{in}} - T_{h,\text{in}}}",
            rf"\eta_H = \frac{{{r['Thot,out (°C)']:.1f} - {r['Thot,in (°C)']:.1f}}}{{{r['Tcold,in (°C)']:.1f} - {r['Thot,in (°C)']:.1f}}}",
            rf"\eta_H = {r['η_H']:.4f}",
        )
        add_3stage_equation(
            doc,
            f"• Λόγος θερμοχωρητικοτήτων Z (συντελεστής διόρθωσης FG = {r['FG']:.3f}):",
            r"Z = \frac{T_{c,\text{in}} - T_{c,\text{out}}}{T_{h,\text{out}} - T_{h,\text{in}}}",
            rf"Z = \frac{{{r['Tcold,in (°C)']:.1f} - {r['Tcold,out (°C)']:.1f}}}{{{r['Thot,out (°C)']:.1f} - {r['Thot,in (°C)']:.1f}}}",
            rf"Z = {r['Z']:.4f}",
        )
        add_3stage_equation(
            doc,
            "• Πειραματικός ολικός συντελεστής μεταφοράς θερμότητας:",
            r"U_{\text{tot,exp}} = \frac{\dot{Q}_h}{A_o \cdot F_G \cdot \Delta T_{lm,\text{CF}}}",
            rf"U_{{\text{{tot,exp}}}} = \frac{{{r['Qh (W)']:.2f}\,\text{{W}}}}{{\left({self.Ao:.4f}\,\text{{m}}^2\right) \cdot {r['FG']:.3f} \cdot \left({r['ΔTlm,CF (°C)']:.2f}\,\text{{K}}\right)}}",
            rf"U_{{\text{{tot,exp}}}} = {r['Utot,exp (W/m²·K)']:.2f}\,\text{{W/(m}}^2\cdot\text{{K)}}",
        )

        # iii. Θεωρητικοί μερικοί συντελεστές
        add_formatted_paragraph(doc, "iii. Θεωρητικοί μερικοί συντελεστές μεταφοράς θερμότητας (hi & ho):", bold=True)
        add_formatted_paragraph(doc, "  • Πλευρά αυλών (θερμό ρεύμα):")
        add_3stage_equation(
            doc,
            "    Διατομή ροής αυλών:",
            r"a_t = N_t \cdot \frac{\pi d_{t,i}^2}{4}",
            rf"a_t = {self.N_tubes} \cdot \frac{{\pi \cdot \left({self.dti:.4f}\,\text{{m}}\right)^2}}{{4}}",
            rf"a_t = {self.at:.6f}\,\text{{m}}^2",
        )
        add_3stage_equation(
            doc,
            "    Μαζική παροχή επιφάνειας αυλών:",
            r"G_t = \frac{\dot{m}_h}{a_t}",
            rf"G_t = \frac{{{r['mh (kg/s)']:.5f}\,\text{{kg/s}}}}{{{self.at:.6f}\,\text{{m}}^2}}",
            rf"G_t = {r['Gt (kg/m²·s)']:.2f}\,\text{{kg/(m}}^2\cdot\text{{s)}} = {r['Gt_imp (lb/hr·ft²)']:.1f}\,\text{{lb/(hr}}\cdot\text{{ft}}^2\text{{)}}",
        )
        add_3stage_equation(
            doc,
            "    Αριθμός Reynolds αυλών:",
            r"\text{Re}_t = \frac{d_{t,i} \cdot G_t}{\mu_h}",
            rf"\text{{Re}}_t = \frac{{\left({self.dti:.4f}\,\text{{m}}\right) \cdot \left({r['Gt (kg/m²·s)']:.2f}\,\text{{kg/(m}}^2\cdot\text{{s)}}\right)}}{{{r['μ_h']:.3e}\,\text{{Pa}}\cdot\text{{s}}}}",
            rf"\text{{Re}}_t = {r['Re_t']:.0f}",
        )
        add_3stage_equation(
            doc,
            f"    Αριθμός Prandtl αυλών (jH,t = {r['jH,t']:.2f}):",
            r"\text{Pr}_t = \frac{C_{p,h} \cdot \mu_h}{k_h}",
            rf"\text{{Pr}}_t = \frac{{\left({r['Cp_h']:.0f}\,\text{{J/(kg}}\cdot\text{{K)}}\right) \cdot \left({r['μ_h']:.3e}\,\text{{Pa}}\cdot\text{{s}}\right)}}{{{r['k_h']:.3f}\,\text{{W/(m}}\cdot\text{{K)}}}}",
            rf"\text{{Pr}}_t = {r['Pr_t']:.2f}",
        )
        add_3stage_equation(
            doc,
            "    Συντελεστής συναγωγής αυλών:",
            r"h_i = j_{H,t} \cdot \frac{k_h}{d_{t,i}} \cdot \text{Pr}_t^{1/3}",
            rf"h_i = {r['jH,t']:.2f} \cdot \frac{{{r['k_h']:.3f}\,\text{{W/(m}}\cdot\text{{K)}}}}{{{self.dti:.4f}\,\text{{m}}}} \cdot {r['Pr_t']:.2f}^{{1/3}}",
            rf"h_i = {r['hi (W/m²·K)']:.2f}\,\text{{W/(m}}^2\cdot\text{{K)}}",
        )

        add_formatted_paragraph(doc, "  • Πλευρά κελύφους (ψυχρό ρεύμα):")
        add_3stage_equation(
            doc,
            "    Διάκενο μεταξύ αυλών:",
            r"C' = P_T - d_{t,o}",
            rf"C' = {self.PT:.5f}\,\text{{m}} - {self.dto:.4f}\,\text{{m}}",
            rf"C' = {self.C_prime:.5f}\,\text{{m}}",
        )
        add_3stage_equation(
            doc,
            f"    Διατομή ροής κελύφους (ισοδύναμη διάμετρος de = {self.de:.5f} m):",
            r"a_s = \frac{D_s \cdot C' \cdot B}{P_T}",
            rf"a_s = \frac{{\left({self.Ds:.3f}\,\text{{m}}\right) \cdot \left({self.C_prime:.5f}\,\text{{m}}\right) \cdot \left({self.B:.3f}\,\text{{m}}\right)}}{{{self.PT:.5f}\,\text{{m}}}}",
            rf"a_s = {self.as_area:.6f}\,\text{{m}}^2",
        )
        add_3stage_equation(
            doc,
            "    Μαζική παροχή επιφάνειας κελύφους:",
            r"G_s = \frac{\dot{m}_c}{a_s}",
            rf"G_s = \frac{{{r['mc (kg/s)']:.5f}\,\text{{kg/s}}}}{{{self.as_area:.6f}\,\text{{m}}^2}}",
            rf"G_s = {r['Gs (kg/m²·s)']:.2f}\,\text{{kg/(m}}^2\cdot\text{{s)}} = {r['Gs_imp (lb/hr·ft²)']:.1f}\,\text{{lb/(hr}}\cdot\text{{ft}}^2\text{{)}}",
        )
        add_3stage_equation(
            doc,
            "    Αριθμός Reynolds κελύφους:",
            r"\text{Re}_s = \frac{d_e \cdot G_s}{\mu_c}",
            rf"\text{{Re}}_s = \frac{{\left({self.de:.5f}\,\text{{m}}\right) \cdot \left({r['Gs (kg/m²·s)']:.2f}\,\text{{kg/(m}}^2\cdot\text{{s)}}\right)}}{{{r['μ_c']:.3e}\,\text{{Pa}}\cdot\text{{s}}}}",
            rf"\text{{Re}}_s = {r['Re_s']:.0f}",
        )
        add_3stage_equation(
            doc,
            f"    Αριθμός Prandtl κελύφους (jH,s = {r['jH,s']:.2f}):",
            r"\text{Pr}_s = \frac{C_{p,c} \cdot \mu_c}{k_c}",
            rf"\text{{Pr}}_s = \frac{{\left({r['Cp_c']:.0f}\,\text{{J/(kg}}\cdot\text{{K)}}\right) \cdot \left({r['μ_c']:.3e}\,\text{{Pa}}\cdot\text{{s}}\right)}}{{{r['k_c']:.3f}\,\text{{W/(m}}\cdot\text{{K)}}}}",
            rf"\text{{Pr}}_s = {r['Pr_s']:.2f}",
        )
        add_3stage_equation(
            doc,
            "    Συντελεστής συναγωγής κελύφους:",
            r"h_o = j_{H,s} \cdot \frac{k_c}{d_e} \cdot \text{Pr}_s^{1/3}",
            rf"h_o = {r['jH,s']:.2f} \cdot \frac{{{r['k_c']:.3f}\,\text{{W/(m}}\cdot\text{{K)}}}}{{{self.de:.5f}\,\text{{m}}}} \cdot {r['Pr_s']:.2f}^{{1/3}}",
            rf"h_o = {r['ho (W/m²·K)']:.2f}\,\text{{W/(m}}^2\cdot\text{{K)}}",
        )

        # iv. Θεωρητικός ολικός συντελεστής
        add_formatted_paragraph(doc, "iv. Θεωρητικός ολικός συντελεστής μεταφοράς θερμότητας (Utot,th):", bold=True)
        add_3stage_equation(
            doc,
            "• Πάχος τοιχώματος αυλού:",
            r"x_w = d_{t,o} - d_{t,i}",
            rf"x_w = {self.dto:.4f}\,\text{{m}} - {self.dti:.4f}\,\text{{m}}",
            rf"x_w = {self.xw:.4f}\,\text{{m}}",
        )
        add_3stage_equation(
            doc,
            "• Λογαριθμική μέση διάμετρος τοιχώματος:",
            r"d_{LM} = \frac{d_{t,o} - d_{t,i}}{\ln(d_{t,o} / d_{t,i})}",
            rf"d_{{LM}} = \frac{{{self.dto:.4f}\,\text{{m}} - {self.dti:.4f}\,\text{{m}}}}{{\ln({self.dto:.4f} / {self.dti:.4f})}}",
            rf"d_{{LM}} = {self.dLM:.5f}\,\text{{m}}",
        )
        add_3stage_equation(
            doc,
            f"• Θεωρητικός ολικός συντελεστής (kw = {self.k_wall:.2f} W/(m·K)):",
            r"U_{\text{tot,th}} = \left[\frac{1}{h_i}\frac{d_{t,o}}{d_{t,i}} + \frac{x_w}{k_w}\frac{d_{t,o}}{d_{LM}} + \frac{1}{h_o}\right]^{-1}",
            rf"U_{{\text{{tot,th}}}} = \left[\frac{{1}}{{{r['hi (W/m²·K)']:.2f}}}\frac{{{self.dto:.4f}}}{{{self.dti:.4f}}} + \frac{{{self.xw:.4f}}}{{{self.k_wall:.2f}}}\frac{{{self.dto:.4f}}}{{{self.dLM:.5f}}} + \frac{{1}}{{{r['ho (W/m²·K)']:.2f}}}\right]^{{-1}}",
            rf"U_{{\text{{tot,th}}}} = {r['Utot,th (W/m²·K)']:.2f}\,\text{{W/(m}}^2\cdot\text{{K)}}",
        )

        # v. Συντελεστής ρύπανσης
        add_formatted_paragraph(doc, "v. Συντελεστής ρύπανσης (hdirt):", bold=True)
        add_3stage_equation(
            doc,
            "• Αντίσταση ρύπανσης:",
            r"\frac{1}{h_{\text{dirt}}} = \frac{U_{\text{tot,th}} - U_{\text{tot,exp}}}{U_{\text{tot,th}} \cdot U_{\text{tot,exp}}}",
            rf"\frac{{1}}{{h_{{\text{{dirt}}}}}} = \frac{{{r['Utot,th (W/m²·K)']:.2f} - {r['Utot,exp (W/m²·K)']:.2f}}}{{{r['Utot,th (W/m²·K)']:.2f} \cdot {r['Utot,exp (W/m²·K)']:.2f}}}",
            rf"\frac{{1}}{{h_{{\text{{dirt}}}}}} = {r['1/hdirt (m²·K/W)']:.6f}\,\text{{m}}^2\cdot\text{{K/W}},\; h_{{\text{{dirt}}}} = {hdirt_latex}",
        )

        # vi. Πτώση πίεσης
        add_formatted_paragraph(doc, "vi. Πτώση πίεσης αυλών (ΔPt,th) και κελύφους (ΔPs,th):", bold=True)
        add_3stage_equation(
            doc,
            f"• Πτώση πίεσης τριβής αυλών (dt,i = {dti_ft:.4f} ft, Σ(Li·ni) = {L_tot_ft:.2f} ft, ft = {r['ft (ft²/in²)']:.6f} ft²/in², sh = {s_h:.3f}):",
            r"\Delta P_t = \frac{f_t \cdot G_t^2 \cdot \sum(L_i n_i)}{5.22\times 10^{10} \cdot d_{t,i} \cdot s_h \cdot \phi_t}",
            rf"\Delta P_t = \frac{{{r['ft (ft²/in²)']:.6f} \cdot {r['Gt_imp (lb/hr·ft²)']:.1f}^2 \cdot {L_tot_ft:.2f}}}{{5.22\times 10^{{10}} \cdot {dti_ft:.4f} \cdot {s_h:.3f} \cdot 1}}",
            rf"\Delta P_t = {r['ΔPt (psi)']:.5f}\,\text{{psi}}",
        )
        add_3stage_equation(
            doc,
            f"• Πτώση πίεσης επιστροφής αυλών (V = {vt_fps:.3f} ft/s):",
            r"\Delta P_r = \frac{4n}{s_h} \cdot \frac{V^2}{2g'} \cdot \frac{62.5}{144}",
            rf"\Delta P_r = \frac{{4 \cdot {self.n_passes}}}{{{s_h:.3f}}} \cdot \frac{{{vt_fps:.3f}^2}}{{64.348}} \cdot \frac{{62.5}}{{144}}",
            rf"\Delta P_r = {r['ΔPr (psi)']:.5f}\,\text{{psi}}",
        )
        add_3stage_equation(
            doc,
            f"• Συνολική θεωρητική πτώση πίεσης αυλών (ΔPt,exp = {r['ΔPt,exp (bar)']:.2f} bar):",
            r"\Delta P_{t,\text{th}} = \Delta P_t + \Delta P_r",
            rf"\Delta P_{{t,\text{{th}}}} = {r['ΔPt (psi)']:.5f}\,\text{{psi}} + {r['ΔPr (psi)']:.5f}\,\text{{psi}}",
            rf"\Delta P_{{t,\text{{th}}}} = {r['ΔPt,th (psi)']:.5f}\,\text{{psi}} = {r['ΔPt,th (Pa)']:.2f}\,\text{{Pa}}",
        )
        add_3stage_equation(
            doc,
            f"• Θεωρητική πτώση πίεσης κελύφους (Ds = {Ds_ft:.4f} ft, de = {de_ft:.4f} ft, N+1 = {self.n_baffle_spaces}, fs = {r['fs (ft²/in²)']:.6f} ft²/in², sc = {s_c:.3f}, ΔPs,exp = {r['ΔPs,exp (bar)']:.2f} bar):",
            r"\Delta P_{s,\text{th}} = \frac{f_s \cdot G_s^2 \cdot D_s \cdot (N+1)}{5.22\times 10^{10} \cdot d_e \cdot s_c \cdot \phi_s}",
            rf"\Delta P_{{s,\text{{th}}}} = \frac{{{r['fs (ft²/in²)']:.6f} \cdot {r['Gs_imp (lb/hr·ft²)']:.1f}^2 \cdot {Ds_ft:.4f} \cdot {self.n_baffle_spaces}}}{{5.22\times 10^{{10}} \cdot {de_ft:.4f} \cdot {s_c:.3f} \cdot 1}}",
            rf"\Delta P_{{s,\text{{th}}}} = {r['ΔPs,th (psi)']:.5f}\,\text{{psi}} = {r['ΔPs,th (Pa)']:.2f}\,\text{{Pa}}",
        )

    def generate_docx(self) -> io.BytesIO:
        """Δημιουργεί το Word αποκλειστικά με τα εργαστηριακά δεδομένα, τους υπολογισμούς, τους πίνακες και τα διαγράμματα."""
        doc = create_lab_document("ΕΡΓΑΣΤΗΡΙΑΚΗ ΑΣΚΗΣΗ 5: ΕΝΑΛΛΑΚΤΗΣ ΘΕΡΜΟΤΗΤΑΣ")
        caps = ReportCaptions()

        s = self.summary
        t_ss_txt = f"{s['t_ss']:.0f} min" if s.get("t_ss") is not None else "—"

        # 1. Πίνακες Πειραματικών Μετρήσεων
        add_formatted_heading(doc, "1. Πειραματικές Μετρήσεις", level=1)
        if not self.trans_df.empty:
            caps.table(doc, "Πείραμα μεταβατικής κατάστασης")
            add_styled_table(doc, self.trans_df, font_size=8)

        t_steady_in = self.results_df[[
            "Αριθμός πειράματος", "Thot,in (°C)", "Thot,out (°C)", "Tcold,in (°C)", "Tcold,out (°C)",
            "Qhot (L/hr)", "Qcold (L/hr)", "ΔPt,exp (bar)", "ΔPs,exp (bar)", "W (kW)"
        ]].copy()
        caps.table(doc, "Πείραμα μόνιμης κατάστασης")
        add_styled_table(doc, t_steady_in, font_size=8)

        add_formatted_heading(doc, "2. Μεταβατική κατάσταση", level=1)
        fig_trans = self.generate_plots(show_title=False)
        if fig_trans is not None:
            buf_t = io.BytesIO()
            fig_trans.savefig(buf_t, format="png", dpi=300, bbox_inches="tight")
            plt.close(fig_trans)
            buf_t.seek(0)
            doc.add_picture(buf_t, width=Inches(6.0))
            caps.figure(doc, "Μεταβολή θερμοκρασιών συναρτήσει του χρόνου")
        add_formatted_paragraph(doc, f"Ελάχιστος χρόνος επίτευξης μόνιμης κατάστασης (μέγιστη μεταβολή ≤ 0.1 °C): t = {t_ss_txt}.")

        # 3. Αναλυτικοί Υπολογισμοί Μόνιμης Κατάστασης (i–vi)
        add_formatted_heading(doc, "3. Υπολογισμοί Μόνιμης Κατάστασης", level=1)
        rep_row = self.results_df[self.results_df["Αριθμός πειράματος"] == self.rep_idx].iloc[0]
        self._format_steady_steps(doc, rep_row)

        # 4. Συγκεντρωτικός Πίνακας Αποτελεσμάτων
        add_formatted_heading(doc, "4. Συγκεντρωτικός Πίνακας Αποτελεσμάτων", level=1)
        t_res = pd.DataFrame({
            "Πείραμα": self.results_df["Αριθμός πειράματος"],
            "Q̇h (W)": self.results_df["Qh (W)"].map(lambda v: f"{v:.1f}"),
            "Q̇c (W)": self.results_df["Qc (W)"].map(lambda v: f"{v:.1f}"),
            "Q̇loss (W)": self.results_df["Qloss (W)"].map(lambda v: f"{v:.1f}"),
            "Utot,exp (W/m²·K)": self.results_df["Utot,exp (W/m²·K)"].map(lambda v: f"{v:.2f}"),
            "Utot,th (W/m²·K)": self.results_df["Utot,th (W/m²·K)"].map(lambda v: f"{v:.2f}"),
            "hdirt (W/m²·K)": self.results_df["hdirt (W/m²·K)"].map(lambda v: f"{v:.1f}" if math.isfinite(v) else "∞"),
            "ΔPt,th (Pa)": self.results_df["ΔPt,th (Pa)"].map(lambda v: f"{v:.2f}"),
            "ΔPs,th (Pa)": self.results_df["ΔPs,th (Pa)"].map(lambda v: f"{v:.2f}"),
        })
        caps.table(doc, "Συγκεντρωτικά αποτελέσματα μόνιμης κατάστασης")
        add_styled_table(doc, t_res, font_size=8)

        # Παράρτημα (σε νέα σελίδα)
        doc.add_page_break()
        add_formatted_heading(doc, "Παράρτημα: Αδιάστατοι Αριθμοί & Επιπλέον Πράξεις", level=1)
        app_df = pd.DataFrame({
            "Πείραμα": self.results_df["Αριθμός πειράματος"],
            "Re_t": self.results_df["Re_t"].map(lambda v: f"{v:.0f}"),
            "Pr_t": self.results_df["Pr_t"].map(lambda v: f"{v:.2f}"),
            "jH,t": self.results_df["jH,t"].map(lambda v: f"{v:.2f}"),
            "hi (W/m²·K)": self.results_df["hi (W/m²·K)"].map(lambda v: f"{v:.2f}"),
            "Re_s": self.results_df["Re_s"].map(lambda v: f"{v:.0f}"),
            "Pr_s": self.results_df["Pr_s"].map(lambda v: f"{v:.2f}"),
            "jH,s": self.results_df["jH,s"].map(lambda v: f"{v:.2f}"),
            "ho (W/m²·K)": self.results_df["ho (W/m²·K)"].map(lambda v: f"{v:.2f}"),
        })
        caps.table(doc, "Αδιάστατοι αριθμοί και συντελεστές συναγωγής")
        add_styled_table(doc, app_df, font_size=8)

        other_rows = self.results_df[self.results_df["Αριθμός πειράματος"] != self.rep_idx]
        if not other_rows.empty:
            for _, r in other_rows.iterrows():
                add_formatted_heading(doc, f"Πείραμα #{int(r['Αριθμός πειράματος'])}", level=2)
                self._format_steady_steps(doc, r)

        out_buf = io.BytesIO()
        doc.save(out_buf)
        out_buf.seek(0)
        return out_buf

    def validate_physical_bounds(self) -> list[str]:
        """Ελέγχει φυσικά όρια και θερμοδυναμική συνέπεια των μετρήσεων."""
        warnings: list[str] = []
        if not self.trans_raw.empty:
            warnings.extend(validate_dataframe_bounds(self.trans_raw, table_name="Μεταβατική Κατάσταση"))
        if not self.steady_raw.empty:
            warnings.extend(validate_dataframe_bounds(self.steady_raw, table_name="Μόνιμη Κατάσταση"))
        if not self.results_df.empty:
            if (self.results_df["ΔT1 (°C)"] <= 0).any() or (self.results_df["ΔT2 (°C)"] <= 0).any():
                warnings.append("Εντοπίστηκε μέτρηση με αρνητική ή μηδενική διαφορά θερμοκρασίας (ΔT₁ ≤ 0 ή ΔT₂ ≤ 0).")
            if (self.results_df["Qloss (W)"] < 0).any():
                warnings.append("Εντοπίστηκαν αρνητικές θερμικές απώλειες (Q̇_loss < 0, δηλαδή Q̇_c > Q̇_h).")
        return warnings

    def get_summary_for_ai(self) -> dict:
        """Επιστρέφει καθαρό λεξικό σύνοψης αποτελεσμάτων για τον AI reviewer."""
        if not self.summary:
            return {"lab": "Άσκηση 5: Εναλλάκτης Θερμότητας (Κελύφους–Αυλών 1-2)"}
        s = self.summary
        hdirt_val = round(float(s["hdirt"]), 2) if math.isfinite(float(s["hdirt"])) else None
        return {
            "lab": "Άσκηση 5: Εναλλάκτης Θερμότητας (Κελύφους–Αυλών 1-2)",
            "t_ss_min": round(float(s["t_ss"]), 2) if s.get("t_ss") is not None else None,
            "Ao_m2": round(float(s["Ao_m2"]), 4),
            "Qh_W": round(float(s["Qh_W"]), 2),
            "Qc_W": round(float(s["Qc_W"]), 2),
            "Qloss_W": round(float(s["Qloss_W"]), 2),
            "Utot_exp_W_m2K": round(float(s["Utot_exp"]), 2),
            "Utot_th_W_m2K": round(float(s["Utot_th"]), 2),
            "hdirt_W_m2K": hdirt_val,
            "dPt_th_Pa": round(float(s["dPt_th_Pa"]), 2),
            "dPs_th_Pa": round(float(s["dPs_th_Pa"]), 2),
        }