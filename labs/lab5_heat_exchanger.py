import io
import math

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from docx.shared import Inches

from utils.docx_helpers import (
    add_formatted_heading,
    add_formatted_paragraph,
    add_styled_table,
    create_lab_document,
)
from utils.security import validate_dataframe_bounds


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

    def generate_plots(self):
        """Δημιουργεί το διάγραμμα Μεταβατικής Κατάστασης (T vs Χρόνος) με τίτλους και τίτλους αξόνων."""
        fig_trans = None
        if not self.trans_df.empty:
            fig_trans, ax = plt.subplots(figsize=(8.2, 4.6))
            t = self.trans_df["Χρόνος (min)"]
            ax.plot(t, self.trans_df["T1 (°C)"], "o-", linewidth=1.8, markersize=5, label="Θέση 1: Είσοδος Ψυχρού (T1)")
            ax.plot(t, self.trans_df["T2 (°C)"], "s-", linewidth=1.8, markersize=5, label="Θέση 2: Έξοδος Ψυχρού (T2)")
            ax.plot(t, self.trans_df["T3 (°C)"], "^-", linewidth=1.8, markersize=5, label="Θέση 3: Είσοδος Θερμού (T3)")
            ax.plot(t, self.trans_df["T4 (°C)"], "d-", linewidth=1.8, markersize=5, label="Θέση 4: Έξοδος Θερμού (T4)")

            t_ss = self.summary.get("t_ss")
            if t_ss is not None:
                ax.axvline(t_ss, color="black", linestyle="--", linewidth=1.5, label=f"Ελάχιστος χρόνος μόνιμης κατάστασης (t = {t_ss:.0f} min)")

            ax.set_title("Πείραμα Μεταβατικής Κατάστασης: Μεταβολή Θερμοκρασιών συναρτήσει του Χρόνου")
            ax.set_xlabel("Χρόνος (min)")
            ax.set_ylabel("Θερμοκρασία (°C)")
            ax.grid(True, linestyle="--", alpha=0.5)
            ax.legend(loc="best", fontsize=8.5)
            plt.tight_layout()

        return fig_trans

    def _format_steady_steps(self, r: pd.Series) -> str:
        """Επιστρέφει όλα τα βήματα i–vi με πλήρη αλγεβρική μορφή, αντικατάσταση αριθμών και μονάδες."""
        hdirt_str = f"{r['hdirt (W/m²·K)']:.2f} W/(m²·K)" if math.isfinite(r["hdirt (W/m²·K)"]) else "∞"
        s_h = r["ρ_h"] / 999.0
        s_c = r["ρ_c"] / 999.0
        vt_fps = (r["Gt (kg/m²·s)"] / r["ρ_h"]) * 3.28084
        dti_ft = self.dti * 3.28084
        L_tot_ft = self.L_total_m * 3.28084
        Ds_ft = self.Ds * 3.28084
        de_ft = self.de * 3.28084

        return (
            f"i. Ισοζύγιο ενέργειας στον εναλλάκτη (Q̇h = Q̇c + Q̇loss):\n"
            f"   Th,m = (Th,in + Th,out) / 2 = ({r['Thot,in (°C)']:.1f} + {r['Thot,out (°C)']:.1f}) / 2 = {r['Th,m (°C)']:.2f} °C  →  ρ_h = {r['ρ_h']:.1f} kg/m³, Cp,h = {r['Cp_h']:.0f} J/(kg·K), μ_h = {r['μ_h']*1e3:.3f} mPa·s, kh = {r['k_h']:.3f} W/(m·K)\n"
            f"   Tc,m = (Tc,in + Tc,out) / 2 = ({r['Tcold,in (°C)']:.1f} + {r['Tcold,out (°C)']:.1f}) / 2 = {r['Tc,m (°C)']:.2f} °C  →  ρ_c = {r['ρ_c']:.1f} kg/m³, Cp,c = {r['Cp_c']:.0f} J/(kg·K), μ_c = {r['μ_c']*1e3:.3f} mPa·s, kc = {r['k_c']:.3f} W/(m·K)\n"
            f"   ṁh = V̇h · ρ_h = ({r['Qhot (L/hr)']:.0f}·10⁻³ / 3600 m³/s) · {r['ρ_h']:.1f} kg/m³ = {r['mh (kg/s)']:.5f} kg/s\n"
            f"   ṁc = V̇c · ρ_c = ({r['Qcold (L/hr)']:.0f}·10⁻³ / 3600 m³/s) · {r['ρ_c']:.1f} kg/m³ = {r['mc (kg/s)']:.5f} kg/s\n"
            f"   Q̇h = ṁh · Cp,h · (Th,in - Th,out) = {r['mh (kg/s)']:.5f} · {r['Cp_h']:.0f} · ({r['Thot,in (°C)']:.1f} - {r['Thot,out (°C)']:.1f}) = {r['Qh (W)']:.2f} W\n"
            f"   Q̇c = ṁc · Cp,c · (Tc,out - Tc,in) = {r['mc (kg/s)']:.5f} · {r['Cp_c']:.0f} · ({r['Tcold,out (°C)']:.1f} - {r['Tcold,in (°C)']:.1f}) = {r['Qc (W)']:.2f} W\n"
            f"   Q̇loss = Q̇h - Q̇c = {r['Qh (W)']:.2f} - {r['Qc (W)']:.2f} = {r['Qloss (W)']:.2f} W\n\n"

            f"ii. Πειραματικός ολικός συντελεστής μεταφοράς θερμότητας (Utot,exp):\n"
            f"   Σ(ni·Li) = {self.n1}·{self.L1_cm/100:.2f} + {self.n2}·{self.L2_cm/100:.2f} + {self.n3}·{self.L3_cm/100:.2f} = {self.L_total_m:.2f} m\n"
            f"   Ao = π · dt,o · Σ(ni·Li) = π · {self.dto:.4f} m · {self.L_total_m:.2f} m = {self.Ao:.4f} m²\n"
            f"   ΔT1 = Th,in - Tc,out = {r['Thot,in (°C)']:.1f} - {r['Tcold,out (°C)']:.1f} = {r['ΔT1 (°C)']:.1f} °C\n"
            f"   ΔT2 = Th,out - Tc,in = {r['Thot,out (°C)']:.1f} - {r['Tcold,in (°C)']:.1f} = {r['ΔT2 (°C)']:.1f} °C\n"
            f"   ΔTlm,CF = (ΔT1 - ΔT2) / ln(ΔT1 / ΔT2) = ({r['ΔT1 (°C)']:.1f} - {r['ΔT2 (°C)']:.1f}) / ln({r['ΔT1 (°C)']:.1f} / {r['ΔT2 (°C)']:.1f}) = {r['ΔTlm,CF (°C)']:.2f} °C\n"
            f"   η_H = (Th,out - Th,in) / (Tc,in - Th,in) = ({r['Thot,out (°C)']:.1f} - {r['Thot,in (°C)']:.1f}) / ({r['Tcold,in (°C)']:.1f} - {r['Thot,in (°C)']:.1f}) = {r['η_H']:.4f}\n"
            f"   Z = (Tc,in - Tc,out) / (Th,out - Th,in) = ({r['Tcold,in (°C)']:.1f} - {r['Tcold,out (°C)']:.1f}) / ({r['Thot,out (°C)']:.1f} - {r['Thot,in (°C)']:.1f}) = {r['Z']:.4f}  →  FG = {r['FG']:.3f}\n"
            f"   Utot,exp = Q̇h / (Ao · FG · ΔTlm,CF) = {r['Qh (W)']:.2f} / ({self.Ao:.4f} · {r['FG']:.3f} · {r['ΔTlm,CF (°C)']:.2f}) = {r['Utot,exp (W/m²·K)']:.2f} W/(m²·K)\n\n"

            f"iii. Θεωρητικοί μερικοί συντελεστές μεταφοράς θερμότητας (hi & ho):\n"
            f"   • Πλευρά αυλών (θερμό ρεύμα):\n"
            f"     at = Nt · (π · dt,i² / 4) = {self.N_tubes} · (π · {self.dti:.4f}² / 4) = {self.at:.6f} m²\n"
            f"     Gt = ṁh / at = {r['mh (kg/s)']:.5f} / {self.at:.6f} = {r['Gt (kg/m²·s)']:.2f} kg/(m²·s) = {r['Gt_imp (lb/hr·ft²)']:.1f} lb/(hr·ft²)\n"
            f"     Ret = (dt,i · Gt) / μ_h = ({self.dti:.4f} · {r['Gt (kg/m²·s)']:.2f}) / {r['μ_h']:.3e} = {r['Re_t']:.0f}\n"
            f"     Pr_t = (Cp,h · μ_h) / kh = ({r['Cp_h']:.0f} · {r['μ_h']:.3e}) / {r['k_h']:.3f} = {r['Pr_t']:.2f}  →  jH,t = {r['jH,t']:.2f}\n"
            f"     hi = jH,t · (kh / dt,i) · Pr_t^(1/3) = {r['jH,t']:.2f} · ({r['k_h']:.3f} / {self.dti:.4f}) · {r['Pr_t']:.2f}^(1/3) = {r['hi (W/m²·K)']:.2f} W/(m²·K)\n"
            f"   • Πλευρά κελύφους (ψυχρό ρεύμα):\n"
            f"     C' = PT - dt,o = {self.PT:.5f} - {self.dto:.4f} = {self.C_prime:.5f} m\n"
            f"     as = (Ds · C' · B) / PT = ({self.Ds:.3f} · {self.C_prime:.5f} · {self.B:.3f}) / {self.PT:.5f} = {self.as_area:.6f} m²\n"
            f"     de = {self.de:.5f} m\n"
            f"     Gs = ṁc / as = {r['mc (kg/s)']:.5f} / {self.as_area:.6f} = {r['Gs (kg/m²·s)']:.2f} kg/(m²·s) = {r['Gs_imp (lb/hr·ft²)']:.1f} lb/(hr·ft²)\n"
            f"     Res = (de · Gs) / μ_c = ({self.de:.5f} · {r['Gs (kg/m²·s)']:.2f}) / {r['μ_c']:.3e} = {r['Re_s']:.0f}\n"
            f"     Pr_s = (Cp,c · μ_c) / kc = ({r['Cp_c']:.0f} · {r['μ_c']:.3e}) / {r['k_c']:.3f} = {r['Pr_s']:.2f}  →  jH,s = {r['jH,s']:.2f}\n"
            f"     ho = jH,s · (kc / de) · Pr_s^(1/3) = {r['jH,s']:.2f} · ({r['k_c']:.3f} / {self.de:.5f}) · {r['Pr_s']:.2f}^(1/3) = {r['ho (W/m²·K)']:.2f} W/(m²·K)\n\n"

            f"iv. Θεωρητικός ολικός συντελεστής μεταφοράς θερμότητας (Utot,th):\n"
            f"   xw = dt,o - dt,i = {self.dto:.4f} - {self.dti:.4f} = {self.xw:.4f} m\n"
            f"   dLM = (dt,o - dt,i) / ln(dt,o / dt,i) = ({self.dto:.4f} - {self.dti:.4f}) / ln({self.dto:.4f} / {self.dti:.4f}) = {self.dLM:.5f} m\n"
            f"   kw = {self.k_wall_imp:.1f} Btu/(ft·hr·°F) · 1.7307 = {self.k_wall:.2f} W/(m·K)\n"
            f"   Utot,th = [ (1/hi)·(dt,o/dt,i) + (xw/kw)·(dt,o/dLM) + (1/ho) ]⁻¹\n"
            f"          = [ (1/{r['hi (W/m²·K)']:.2f})·({self.dto:.4f}/{self.dti:.4f}) + ({self.xw:.4f}/{self.k_wall:.2f})·({self.dto:.4f}/{self.dLM:.5f}) + (1/{r['ho (W/m²·K)']:.2f}) ]⁻¹ = {r['Utot,th (W/m²·K)']:.2f} W/(m²·K)\n\n"

            f"v. Συντελεστής ρύπανσης (hdirt):\n"
            f"   1/hdirt = (Utot,th - Utot,exp) / (Utot,th · Utot,exp) = ({r['Utot,th (W/m²·K)']:.2f} - {r['Utot,exp (W/m²·K)']:.2f}) / ({r['Utot,th (W/m²·K)']:.2f} · {r['Utot,exp (W/m²·K)']:.2f}) = {r['1/hdirt (m²·K/W)']:.6f} m²·K/W\n"
            f"   hdirt = {hdirt_str}\n\n"

            f"vi. Πτώση πίεσης αυλών (ΔPt,th) και κελύφους (ΔPs,th):\n"
            f"   • Αυλοί: dt,i = {dti_ft:.4f} ft, Σ(Li·ni) = {L_tot_ft:.2f} ft, ft = {r['ft (ft²/in²)']:.6f} ft²/in², sh = {s_h:.3f}, φt = 1\n"
            f"     ΔPt = [ft · Gt² · Σ(Li·ni)] / (5.22·10¹⁰ · dt,i · sh · φt) = [{r['ft (ft²/in²)']:.6f} · {r['Gt_imp (lb/hr·ft²)']:.1f}² · {L_tot_ft:.2f}] / (5.22·10¹⁰ · {dti_ft:.4f} · {s_h:.3f} · 1) = {r['ΔPt (psi)']:.5f} psi\n"
            f"     V = Gt / ρ_h = {vt_fps:.3f} ft/s  →  ΔPr = (4·n / sh) · (V² / 2g') · (62.5 / 144) = (4·{self.n_passes} / {s_h:.3f}) · ({vt_fps:.3f}² / 64.348) · (62.5 / 144) = {r['ΔPr (psi)']:.5f} psi\n"
            f"     ΔPt,th = ΔPt + ΔPr = {r['ΔPt (psi)']:.5f} + {r['ΔPr (psi)']:.5f} = {r['ΔPt,th (psi)']:.5f} psi = {r['ΔPt,th (Pa)']:.2f} Pa (ΔPt,exp = {r['ΔPt,exp (bar)']:.2f} bar)\n"
            f"   • Κέλυφος: Ds = {Ds_ft:.4f} ft, de = {de_ft:.4f} ft, N+1 = {self.n_baffle_spaces}, fs = {r['fs (ft²/in²)']:.6f} ft²/in², sc = {s_c:.3f}, φs = 1\n"
            f"     ΔPs,th = [fs · Gs² · Ds · (N+1)] / (5.22·10¹⁰ · de · sc · φs) = [{r['fs (ft²/in²)']:.6f} · {r['Gs_imp (lb/hr·ft²)']:.1f}² · {Ds_ft:.4f} · {self.n_baffle_spaces}] / (5.22·10¹⁰ · {de_ft:.4f} · {s_c:.3f} · 1) = {r['ΔPs,th (psi)']:.5f} psi = {r['ΔPs,th (Pa)']:.2f} Pa (ΔPs,exp = {r['ΔPs,exp (bar)']:.2f} bar)"
        )

    def generate_docx(self) -> io.BytesIO:
        """Δημιουργεί το Word αποκλειστικά με τα εργαστηριακά δεδομένα, τους υπολογισμούς, τους πίνακες και τα διαγράμματα."""
        doc = create_lab_document("ΕΡΓΑΣΤΗΡΙΑΚΗ ΑΣΚΗΣΗ 5: ΕΝΑΛΛΑΚΤΗΣ ΘΕΡΜΟΤΗΤΑΣ")

        s = self.summary
        t_ss_txt = f"{s['t_ss']:.0f} min" if s.get("t_ss") is not None else "—"

        # 1. Πίνακες Πειραματικών Μετρήσεων
        add_formatted_heading(doc, "1. Πειραματικές Μετρήσεις", level=1)
        if not self.trans_df.empty:
            add_formatted_heading(doc, "Πίνακας 1: Πείραμα Μεταβατικής Κατάστασης", level=2)
            add_styled_table(doc, self.trans_df, font_size=8)

        add_formatted_heading(doc, "Πίνακας 2: Πείραμα Μόνιμης Κατάστασης", level=2)
        t_steady_in = self.results_df[[
            "Αριθμός πειράματος", "Thot,in (°C)", "Thot,out (°C)", "Tcold,in (°C)", "Tcold,out (°C)",
            "Qhot (L/hr)", "Qcold (L/hr)", "ΔPt,exp (bar)", "ΔPs,exp (bar)", "W (kW)"
        ]].copy()
        add_styled_table(doc, t_steady_in, font_size=8)

        # 2. Διάγραμμα Μεταβατικής Κατάστασης
        add_formatted_heading(doc, "2. Διάγραμμα Μεταβατικής Κατάστασης", level=1)
        fig_trans = self.generate_plots()
        if fig_trans is not None:
            buf_t = io.BytesIO()
            fig_trans.savefig(buf_t, format="png", dpi=300, bbox_inches="tight")
            plt.close(fig_trans)
            buf_t.seek(0)
            doc.add_picture(buf_t, width=Inches(6.0))
        add_formatted_paragraph(doc, f"Ελάχιστος χρόνος επίτευξης μόνιμης κατάστασης (μέγιστη μεταβολή ≤ 0.1 °C): t = {t_ss_txt}.")

        # 3. Αναλυτικοί Υπολογισμοί Μόνιμης Κατάστασης (i–vi)
        add_formatted_heading(doc, "3. Υπολογισμοί Μόνιμης Κατάστασης", level=1)
        rep_row = self.results_df[self.results_df["Αριθμός πειράματος"] == self.rep_idx].iloc[0]
        add_formatted_paragraph(doc, self._format_steady_steps(rep_row))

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
        add_styled_table(doc, app_df, font_size=8)

        other_rows = self.results_df[self.results_df["Αριθμός πειράματος"] != self.rep_idx]
        if not other_rows.empty:
            add_formatted_paragraph(doc, "\n")
            for _, r in other_rows.iterrows():
                add_formatted_paragraph(doc, f"Πείραμα #{int(r['Αριθμός πειράματος'])}:", bold=True)
                add_formatted_paragraph(doc, self._format_steady_steps(r))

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