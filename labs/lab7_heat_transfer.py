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


class HeatTransferFinalReport:
    # Πρότυπος πίνακας θερμοφυσικών ιδιοτήτων ξηρού αέρα σε p = 1 atm (101325 Pa)
    _T_TABLE = np.array([0.0, 10.0, 15.0, 20.0, 25.0, 30.0, 35.0, 40.0, 50.0, 60.0, 80.0, 100.0])
    _NU_TABLE = np.array([13.30, 14.20, 14.66, 15.11, 15.52, 16.00, 16.48, 16.96, 17.98, 18.99, 21.09, 23.28]) * 1e-6
    _K_TABLE = np.array([0.0243, 0.0251, 0.0255, 0.0259, 0.0262, 0.0266, 0.0270, 0.0273, 0.0281, 0.0288, 0.0303, 0.0317])
    _PR_TABLE = np.array([0.715, 0.712, 0.708, 0.705, 0.702, 0.701, 0.700, 0.699, 0.698, 0.696, 0.694, 0.692])

    SERIES_CONST_RE = "Σταθερό N_Re / Παροχή (Μεταβλητό V)"
    SERIES_CONST_V = "Σταθερή Τάση V (Μεταβλητό ΔP)"

    def __init__(self, constants: dict, meas_df: pd.DataFrame):
        self.c = constants
        self.meas_raw = meas_df.copy()

        # Σταθερές διάταξης σε SI
        self.D_mm = float(self.c.get("D_mm", 15.8))
        self.L_mm = float(self.c.get("L_mm", 62.5))
        self.D = self.D_mm / 1000.0                          # m
        self.L = self.L_mm / 1000.0                          # m
        self.R = float(self.c.get("R_ohm", 66.0))            # Ohm
        self.p_amb = float(self.c.get("p_amb", 101325.0))    # Pa
        self.rep_idx = int(self.c.get("rep_meas_num", 1))

        # Επιφάνεια εναλλαγής θερμότητας A = π * D * L
        self.A = math.pi * self.D * self.L                   # m^2

        self.results_df = pd.DataFrame()
        self.summary = {}

    def _air_properties(self, Ta_c: float, nu_ov: float, k_ov: float, pr_ov: float):
        """Επιστρέφει (ν [m^2/s], k [W/m·K], N_Pr [-]) στη θερμοκρασία αέρα Ta (1 atm)."""
        nu = (nu_ov * 1e-6) if nu_ov > 0 else float(np.interp(Ta_c, self._T_TABLE, self._NU_TABLE))
        k = k_ov if k_ov > 0 else float(np.interp(Ta_c, self._T_TABLE, self._K_TABLE))
        pr = pr_ov if pr_ov > 0 else float(np.interp(Ta_c, self._T_TABLE, self._PR_TABLE))
        return nu, k, pr

    def calculate(self) -> pd.DataFrame:
        """Εκτελεί τους υπολογισμούς i–vii για όλες τις έγκυρες μετρήσεις."""
        enforce_dataframe_row_limit(self.meas_raw, table_name="Πειραματικές Μετρήσεις")

        if self.R <= 0 or self.A <= 0 or self.p_amb <= 0 or self.D <= 0:
            self.results_df = pd.DataFrame()
            self.summary = {}
            return self.results_df

        req_cols = ["V (Volt)", "ΔP (mmH2O)", "Ta (°C)", "Ts (°C)"]
        records = []

        for _, row in self.meas_raw.iterrows():
            if any(pd.isna(row[col]) for col in req_cols):
                continue
            try:
                series_type = str(row.get("Σειρά Πειράματος", self.SERIES_CONST_RE))
                V = float(row["V (Volt)"])
                dP_mmH2O = float(row["ΔP (mmH2O)"])
                Ta = float(row["Ta (°C)"])
                Ts = float(row["Ts (°C)"])

                if V == 0 and dP_mmH2O == 0 and Ta == 0 and Ts == 0:
                    continue

                nu_ov = float(row["ν (10⁻⁶ m²/s)"]) if not pd.isna(row.get("ν (10⁻⁶ m²/s)", np.nan)) else 0.0
                k_ov = float(row["k (W/m·K)"]) if not pd.isna(row.get("k (W/m·K)", np.nan)) else 0.0
                pr_ov = float(row["N_Pr"]) if not pd.isna(row.get("N_Pr", np.nan)) else 0.0

                # i. Ρυθμός μεταφοράς θερμότητας Q = V^2 / R (W)
                Q_dot = (V**2) / self.R

                # ii. Ρυθμός μεταφοράς θερμότητας ανά μονάδα επιφάνειας Φ = Q / A (W/m^2)
                Phi = Q_dot / self.A

                # iii. Διαφορά θερμοκρασιών Ts - Ta (°C)
                dT = Ts - Ta

                # iv. Μέση ταχύτητα αέρα εντός του αεραγωγού u (m/s)
                Ta_K = Ta + 273.15
                u = 74.294 * math.sqrt(max(0.0, (Ta_K * dP_mmH2O) / self.p_amb))

                # Ιδιότητες αέρα σε Ta (p = 1 atm)
                nu, k_air, Pr = self._air_properties(Ta, nu_ov, k_ov, pr_ov)

                # v. Αδιάστατος αριθμός Reynolds
                N_Re = (u * self.D) / nu

                # vi. Πειραματικός μέσος συντελεστής μεταφοράς θερμότητας h_πειρ
                h_exp = (Q_dot / (self.A * dT)) if dT > 0 else 0.0

                # vii. Θεωρητικός μέσος συντελεστής μεταφοράς θερμότητας h_θεωρ
                # N_Nu = (0.45 * N_Re^0.5 + 0.06 * N_Re^0.666) * N_Pr^0.4 (με (μ_a/μ_s)^0.25 = 1)
                N_Nu = (0.45 * (N_Re**0.5) + 0.06 * (N_Re**0.666)) * (Pr**0.4)
                h_th = (N_Nu * k_air) / self.D

                rel_err_pct = (abs(h_exp - h_th) / h_th * 100.0) if h_th > 0 else 0.0

                records.append({
                    "Αριθμός πειράματος": len(records) + 1,
                    "Σειρά Πειράματος": series_type,
                    "V (Volt)": round(V, 2),
                    "ΔP (mmH2O)": round(dP_mmH2O, 2),
                    "Ta (°C)": round(Ta, 2),
                    "Ts (°C)": round(Ts, 2),
                    "Q (W)": Q_dot,
                    "Φ (W/m²)": Phi,
                    "Ts - Ta (°C)": dT,
                    "U (m/s)": u,
                    "ν (m²/s)": nu,
                    "k (W/m·K)": k_air,
                    "N_Pr": Pr,
                    "N_Re": N_Re,
                    "N_Nu": N_Nu,
                    "h_πειρ (W/m² °C)": h_exp,
                    "h_θεωρ (W/m² °C)": h_th,
                    "Απόκλιση (%)": rel_err_pct,
                })
            except (ValueError, TypeError):
                continue

        df = pd.DataFrame(records)
        self.results_df = df
        if df.empty:
            return df

        self.rep_idx = max(1, min(self.rep_idx, len(df)))

        df_const_v = df[df["Σειρά Πειράματος"] == self.SERIES_CONST_V]
        df_const_re = df[df["Σειρά Πειράματος"] == self.SERIES_CONST_RE]

        # Προσαρμογή για Διάγραμμα viii: (Ts - Ta) vs N_Re (σταθερή τάση V)
        slope_re, intercept_re, r2_re = 0.0, 0.0, 0.0
        if len(df_const_v) >= 2 and df_const_v["N_Re"].nunique() >= 2:
            x_re = df_const_v["N_Re"].values
            y_dt1 = df_const_v["Ts - Ta (°C)"].values
            slope_re, intercept_re = np.polyfit(x_re, y_dt1, 1)
            y_pred1 = slope_re * x_re + intercept_re
            ss_res1 = np.sum((y_dt1 - y_pred1) ** 2)
            ss_tot1 = np.sum((y_dt1 - np.mean(y_dt1)) ** 2)
            r2_re = 1.0 - (ss_res1 / ss_tot1) if ss_tot1 > 0 else 1.0

        # Προσαρμογή για Διάγραμμα ix: (Ts - Ta) vs V (σταθερός N_Re)
        poly_v_coeffs = np.array([0.0, 0.0, 0.0])
        r2_v = 0.0
        if len(df_const_re) >= 3 and df_const_re["V (Volt)"].nunique() >= 3:
            x_v = df_const_re["V (Volt)"].values
            y_dt2 = df_const_re["Ts - Ta (°C)"].values
            poly_v_coeffs = np.polyfit(x_v, y_dt2, 2)
            y_pred2 = np.polyval(poly_v_coeffs, x_v)
            ss_res2 = np.sum((y_dt2 - y_pred2) ** 2)
            ss_tot2 = np.sum((y_dt2 - np.mean(y_dt2)) ** 2)
            r2_v = 1.0 - (ss_res2 / ss_tot2) if ss_tot2 > 0 else 1.0

        self.summary = {
            "A_m2": self.A,
            "h_exp_mean": float(df["h_πειρ (W/m² °C)"].mean()),
            "h_th_mean": float(df["h_θεωρ (W/m² °C)"].mean()),
            "err_mean_pct": float(df["Απόκλιση (%)"].mean()),
            "err_min_pct": float(df["Απόκλιση (%)"].min()),
            "Ts_max": float(df["Ts (°C)"].max()),
            "Re_min": float(df["N_Re"].min()),
            "Re_max": float(df["N_Re"].max()),
            "slope_re": float(slope_re),
            "intercept_re": float(intercept_re),
            "r2_re": float(r2_re),
            "poly_v_coeffs": poly_v_coeffs,
            "r2_v": float(r2_v),
        }

        return self.results_df

    def generate_plots(self, show_title: bool = True):
        """Δημιουργεί τα 2 διαγράμματα (σταθερή τάση και σταθερός Reynolds)."""
        if self.results_df.empty:
            return None, None

        df = self.results_df
        s = self.summary
        df_const_v = df[df["Σειρά Πειράματος"] == self.SERIES_CONST_V].sort_values("N_Re")
        df_const_re = df[df["Σειρά Πειράματος"] == self.SERIES_CONST_RE].sort_values("V (Volt)")

        # --- Διάγραμμα viii: (Ts - Ta) συναρτήσει του N_Re (σταθερή τάση V) ---
        fig1, ax1 = plt.subplots(figsize=(7.5, 4.6))
        if not df_const_v.empty:
            v_val = df_const_v["V (Volt)"].iloc[0]
            ax1.scatter(
                df_const_v["N_Re"],
                df_const_v["Ts - Ta (°C)"],
                color="#1f77b4",
                s=65,
                zorder=3,
                label=f"Πειραματικές μετρήσεις (V = {v_val:.0f} V)",
            )
            if len(df_const_v) >= 2 and s["slope_re"] != 0:
                x_line = np.linspace(df_const_v["N_Re"].min(), df_const_v["N_Re"].max(), 60)
                y_line = s["slope_re"] * x_line + s["intercept_re"]
                ax1.plot(x_line, y_line, "k--", linewidth=1.6, label=rf"Γραμμική προσαρμογή ($R^2$ = {s['r2_re']:.3f})")
            ax1.legend()
        else:
            ax1.text(0.5, 0.5, "Δεν υπάρχουν μετρήσεις με σταθερή τάση V", ha="center", va="center", transform=ax1.transAxes)

        if show_title:
            ax1.set_title(r"Διαφορά θερμοκρασίας ($T_s - T_a$) συναρτήσει του $N_{Re}$ (σταθερή τάση V)")
        ax1.set_xlabel(r"Αριθμός Reynolds, $N_{Re}$ (-)")
        ax1.set_ylabel(r"Διαφορά θερμοκρασίας, $T_s - T_a$ (°C)")
        ax1.grid(True, linestyle="--", alpha=0.5)
        plt.tight_layout()

        # --- Διάγραμμα ix: (Ts - Ta) συναρτήσει της τάσης V (σταθερός N_Re) ---
        fig2, ax2 = plt.subplots(figsize=(7.5, 4.6))
        if not df_const_re.empty:
            dp_val = df_const_re["ΔP (mmH2O)"].iloc[0]
            re_avg = df_const_re["N_Re"].mean()
            ax2.scatter(
                df_const_re["V (Volt)"],
                df_const_re["Ts - Ta (°C)"],
                color="#d62728",
                s=65,
                zorder=3,
                label=rf"Πειραματικές μετρήσεις ($\Delta P$ = {dp_val:.1f} mmH$_2$O, $N_{{Re}}$ ≈ {re_avg:.0f})",
            )
            if len(df_const_re) >= 3 and np.any(s["poly_v_coeffs"] != 0):
                v_smooth = np.linspace(df_const_re["V (Volt)"].min(), df_const_re["V (Volt)"].max(), 80)
                dt_smooth = np.polyval(s["poly_v_coeffs"], v_smooth)
                ax2.plot(v_smooth, dt_smooth, "k--", linewidth=1.6, label=rf"Παραβολική προσαρμογή ~ $V^2$ ($R^2$ = {s['r2_v']:.4f})")
            ax2.legend()
        else:
            ax2.text(0.5, 0.5, r"Δεν υπάρχουν μετρήσεις με σταθερό $N_{Re}$", ha="center", va="center", transform=ax2.transAxes)

        if show_title:
            ax2.set_title(r"Διαφορά θερμοκρασίας ($T_s - T_a$) συναρτήσει της τάσης V (σταθερός $N_{Re}$)")
        ax2.set_xlabel("Εφαρμοζόμενη ηλεκτρική τάση, V (Volt)")
        ax2.set_ylabel(r"Διαφορά θερμοκρασίας, $T_s - T_a$ (°C)")
        ax2.grid(True, linestyle="--", alpha=0.5)
        plt.tight_layout()

        return fig1, fig2

    def _format_measurement_steps(self, doc, r: pd.Series) -> None:
        """Αποδίδει τα βήματα i–vii σε native Word Equations (OMML) σε 3 διαδοχικά στάδια."""
        V = r["V (Volt)"]
        dP = r["ΔP (mmH2O)"]
        Ta = r["Ta (°C)"]
        Ts = r["Ts (°C)"]
        Q = r["Q (W)"]
        Phi = r["Φ (W/m²)"]
        dT = r["Ts - Ta (°C)"]
        u = r["U (m/s)"]
        nu = r["ν (m²/s)"]
        k_air = r["k (W/m·K)"]
        Pr = r["N_Pr"]
        Re = r["N_Re"]
        Nu = r["N_Nu"]
        h_exp = r["h_πειρ (W/m² °C)"]
        h_th = r["h_θεωρ (W/m² °C)"]

        add_3stage_equation(
            doc,
            "i. Ρυθμός μεταφοράς θερμότητας (Q̇):",
            r"\dot{Q} = \frac{V^2}{R}",
            rf"\dot{{Q}} = \frac{{\left({V:.1f}\,\text{{V}}\right)^2}}{{{self.R:.1f}\,\Omega}}",
            rf"\dot{{Q}} = {Q:.3f}\,\text{{W}}",
        )
        add_3stage_equation(
            doc,
            "ii.α Επιφάνεια μεταφοράς θερμότητας (A):",
            r"A = \pi \cdot D \cdot L",
            rf"A = \pi \cdot \left({self.D_mm:.1f}\cdot 10^{{-3}}\,\text{{m}}\right) \cdot \left({self.L_mm:.1f}\cdot 10^{{-3}}\,\text{{m}}\right)",
            rf"A = {self.A:.6f}\,\text{{m}}^2",
        )
        add_3stage_equation(
            doc,
            "ii.β Ρυθμός μεταφοράς θερμότητας ανά μονάδα επιφάνειας (Φ):",
            r"\Phi = \frac{\dot{Q}}{A}",
            rf"\Phi = \frac{{{Q:.3f}\,\text{{W}}}}{{{self.A:.6f}\,\text{{m}}^2}}",
            rf"\Phi = {Phi:.3f}\,\text{{W/m}}^2",
        )
        add_3stage_equation(
            doc,
            "iii. Διαφορά θερμοκρασιών (Ts - Ta):",
            r"\Delta T = T_s - T_a",
            rf"\Delta T = {Ts:.1f}\,^\circ\text{{C}} - {Ta:.1f}\,^\circ\text{{C}}",
            rf"\Delta T = {dT:.1f}\,^\circ\text{{C}}",
        )
        add_3stage_equation(
            doc,
            "iv. Μέση ταχύτητα του αέρα εντός του αεραγωγού (u):",
            r"u = 74.294 \cdot \sqrt{\frac{(T_a + 273.15) \cdot \Delta P}{p}}",
            rf"u = 74.294 \cdot \sqrt{{\frac{{({Ta:.1f} + 273.15)\,\text{{K}} \cdot \left({dP:.1f}\,\text{{mmH}}_2\text{{O}}\right)}}{{{self.p_amb:.0f}\,\text{{Pa}}}}}}",
            rf"u = {u:.3f}\,\text{{m/s}}",
        )
        add_3stage_equation(
            doc,
            f"v. Αριθμός Reynolds (για Ta = {Ta:.1f} °C, p = 1 atm: ν = {nu*1e6:.2f}·10⁻⁶ m²/s):",
            r"N_{\text{Re}} = \frac{u \cdot D}{\nu}",
            rf"N_{{\text{{Re}}}} = \frac{{\left({u:.3f}\,\text{{m/s}}\right) \cdot \left({self.D:.4f}\,\text{{m}}\right)}}{{{nu:.4e}\,\text{{m}}^2/\text{{s}}}}",
            rf"N_{{\text{{Re}}}} = {Re:.0f}",
        )
        add_3stage_equation(
            doc,
            "vi. Πειραματικός μέσος συντελεστής μεταφοράς θερμότητας (h_πειρ):",
            r"h_{\text{πειρ}} = \frac{\dot{Q}}{A \cdot (T_s - T_a)}",
            rf"h_{{\text{{πειρ}}}} = \frac{{{Q:.3f}\,\text{{W}}}}{{\left({self.A:.6f}\,\text{{m}}^2\right) \cdot \left({dT:.1f}\,^\circ\text{{C}}\right)}}",
            rf"h_{{\text{{πειρ}}}} = {h_exp:.3f}\,\text{{W/(m}}^2\cdot\,^\circ\text{{C)}}",
        )
        add_3stage_equation(
            doc,
            f"vii.α Αριθμός Nusselt (για Ta = {Ta:.1f} °C: k = {k_air:.4f} W/(m·°C), N_Pr = {Pr:.4f}, (μ_a/μ_s)^0.25 = 1):",
            r"N_{\text{Nu}} = \left(0.45\,N_{\text{Re}}^{0.5} + 0.06\,N_{\text{Re}}^{0.666}\right) N_{\text{Pr}}^{0.4}",
            rf"N_{{\text{{Nu}}}} = \left(0.45 \cdot {Re:.0f}^{{0.5}} + 0.06 \cdot {Re:.0f}^{{0.666}}\right) \cdot {Pr:.4f}^{{0.4}}",
            rf"N_{{\text{{Nu}}}} = {Nu:.3f}",
        )
        add_3stage_equation(
            doc,
            "vii.β Θεωρητικός μέσος συντελεστής μεταφοράς θερμότητας (h_θεωρ):",
            r"h_{\text{θεωρ}} = \frac{N_{\text{Nu}} \cdot k}{D}",
            rf"h_{{\text{{θεωρ}}}} = \frac{{{Nu:.3f} \cdot \left({k_air:.4f}\,\text{{W/(m}}\cdot\,^\circ\text{{C)}}\right)}}{{{self.D:.4f}\,\text{{m}}}}",
            rf"h_{{\text{{θεωρ}}}} = {h_th:.3f}\,\text{{W/(m}}^2\cdot\,^\circ\text{{C)}}",
        )

    def generate_docx(self) -> io.BytesIO:
        """Δημιουργεί το Word αποκλειστικά με τις μετρήσεις, τους υπολογισμούς (i–ix), τα διαγράμματα και τον πίνακα αποτελεσμάτων."""
        doc = create_lab_document("ΕΡΓΑΣΤΗΡΙΑΚΗ ΑΣΚΗΣΗ 7: ΣΥΝΤΕΛΕΣΤΗΣ ΜΕΤΑΦΟΡΑΣ ΘΕΡΜΟΤΗΤΑΣ")
        caps = ReportCaptions()

        # 1. Πίνακας Πειραματικών Μετρήσεων
        add_formatted_heading(doc, "1. Πίνακας Πειραματικών Μετρήσεων", level=1)
        t_meas_df = self.results_df[["Αριθμός πειράματος", "Σειρά Πειράματος", "V (Volt)", "ΔP (mmH2O)", "Ta (°C)", "Ts (°C)"]].copy()
        caps.table(doc, "Πειραματικές μετρήσεις")
        add_styled_table(doc, t_meas_df, font_size=9)

        # 2. Υπολογισμοί (i–ix)
        add_formatted_heading(doc, "2. Υπολογισμοί", level=1)
        rep_row = self.results_df[self.results_df["Αριθμός πειράματος"] == self.rep_idx].iloc[0]
        self._format_measurement_steps(doc, rep_row)

        fig1, fig2 = self.generate_plots(show_title=False)

        if fig1 is not None:
            buf1 = io.BytesIO()
            fig1.savefig(buf1, format="png", dpi=300, bbox_inches="tight")
            plt.close(fig1)
            buf1.seek(0)
            doc.add_picture(buf1, width=Inches(5.8))
            caps.figure(doc, "Διαφορά θερμοκρασίας συναρτήσει του αριθμού Reynolds (σταθερή τάση)")

        if fig2 is not None:
            buf2 = io.BytesIO()
            fig2.savefig(buf2, format="png", dpi=300, bbox_inches="tight")
            plt.close(fig2)
            buf2.seek(0)
            doc.add_picture(buf2, width=Inches(5.8))
            caps.figure(doc, "Διαφορά θερμοκρασίας συναρτήσει της τάσης (σταθερός αριθμός Reynolds)")

        # 3. Πίνακας Αποτελεσμάτων
        add_formatted_heading(doc, "3. Πίνακας Αποτελεσμάτων", level=1)
        t_res_df = pd.DataFrame({
            "Αριθμός πειράματος": self.results_df["Αριθμός πειράματος"],
            "Q̇ (W)": self.results_df["Q (W)"].map(lambda v: f"{v:.3f}"),
            "Φ (W/m²)": self.results_df["Φ (W/m²)"].map(lambda v: f"{v:.3f}"),
            "Ts - Ta (°C)": self.results_df["Ts - Ta (°C)"].map(lambda v: f"{v:.1f}"),
            "U (m/s)": self.results_df["U (m/s)"].map(lambda v: f"{v:.3f}"),
            "N_Re": self.results_df["N_Re"].map(lambda v: f"{v:.0f}"),
            "h_πειρ (W/m² °C)": self.results_df["h_πειρ (W/m² °C)"].map(lambda v: f"{v:.3f}"),
            "h_θεωρ (W/m² °C)": self.results_df["h_θεωρ (W/m² °C)"].map(lambda v: f"{v:.3f}"),
        })
        caps.table(doc, "Αποτελέσματα μεταφοράς θερμότητας")
        add_styled_table(doc, t_res_df, font_size=9)

        # Παράρτημα (σε νέα σελίδα)
        doc.add_page_break()
        add_formatted_heading(doc, "Παράρτημα: Αναλυτικοί Υπολογισμοί Υπολοίπων Μετρήσεων & Ιδιότητες Αέρα", level=1)
        prop_df = pd.DataFrame({
            "Αριθμός πειράματος": self.results_df["Αριθμός πειράματος"],
            "Ta (°C)": self.results_df["Ta (°C)"],
            "ν (10⁻⁶ m²/s)": self.results_df["ν (m²/s)"].map(lambda v: f"{v*1e6:.2f}"),
            "k (W/m·K)": self.results_df["k (W/m·K)"].map(lambda v: f"{v:.4f}"),
            "N_Pr": self.results_df["N_Pr"].map(lambda v: f"{v:.4f}"),
            "N_Nu": self.results_df["N_Nu"].map(lambda v: f"{v:.3f}"),
            "Απόκλιση (%)": self.results_df["Απόκλιση (%)"].map(lambda v: f"{v:.2f}%"),
        })
        caps.table(doc, "Ιδιότητες αέρα και αδιάστατοι αριθμοί")
        add_styled_table(doc, prop_df, font_size=9)
        add_formatted_paragraph(doc, "\n")

        other_rows = self.results_df[self.results_df["Αριθμός πειράματος"] != self.rep_idx]
        if other_rows.empty:
            add_formatted_paragraph(doc, "Δεν υπάρχουν επιπλέον μετρήσεις πέραν της αντιπροσωπευτικής.")
        else:
            for _, r in other_rows.iterrows():
                add_formatted_paragraph(
                    doc,
                    f"Πείραμα #{int(r['Αριθμός πειράματος'])} ({r['Σειρά Πειράματος']}):",
                    bold=True,
                )
                self._format_measurement_steps(doc, r)

        out_buf = io.BytesIO()
        doc.save(out_buf)
        out_buf.seek(0)
        return out_buf

    def validate_physical_bounds(self) -> list[str]:
        """Ελέγχει φυσικά όρια (π.χ. Ts < 100 °C) και ασυνέπειες μετρήσεων."""
        warnings: list[str] = []
        if not self.meas_raw.empty:
            warnings.extend(validate_dataframe_bounds(self.meas_raw, table_name="Πειραματικές Μετρήσεις"))
        if not self.results_df.empty:
            if (self.results_df["Ts - Ta (°C)"] <= 0).any():
                warnings.append("Εντοπίστηκε μέτρηση με Ts ≤ Ta (μη θετική διαφορά θερμοκρασίας).")
            if (self.results_df["ΔP (mmH2O)"] < 0).any():
                warnings.append("Εντοπίστηκε αρνητική πτώση πίεσης ΔP < 0 mmH₂O.")
        if self.summary and self.summary.get("Ts_max", 0.0) >= 100.0:
            warnings.append(
                f"Η μέγιστη θερμοκρασία επιφάνειας ({self.summary['Ts_max']:.1f} °C) υπερβαίνει το όριο των 100 °C."
            )
        return warnings

    def get_summary_for_ai(self) -> dict:
        """Επιστρέφει καθαρό λεξικό σύνοψης αποτελεσμάτων για τον AI reviewer."""
        if not self.summary:
            return {"lab": "Άσκηση 7: Συντελεστής Μεταφοράς Θερμότητας"}
        s = self.summary
        return {
            "lab": "Άσκηση 7: Συντελεστής Μεταφοράς Θερμότητας",
            "A_m2": round(float(s["A_m2"]), 6),
            "h_exp_mean_W_m2C": round(float(s["h_exp_mean"]), 2),
            "h_th_mean_W_m2C": round(float(s["h_th_mean"]), 2),
            "err_mean_pct": round(float(s["err_mean_pct"]), 2),
            "err_min_pct": round(float(s["err_min_pct"]), 2),
            "Ts_max_C": round(float(s["Ts_max"]), 2),
            "Re_min": round(float(s["Re_min"]), 1),
            "Re_max": round(float(s["Re_max"]), 1),
            "r2_re": round(float(s["r2_re"]), 4),
            "r2_v": round(float(s["r2_v"]), 4),
        }