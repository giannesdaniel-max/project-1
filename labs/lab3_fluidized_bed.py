import io
import math
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH


class FluidizedBedFinalReport:
    def __init__(self, constants: dict, sieve_df: pd.DataFrame, meas_df: pd.DataFrame):
        self.c = constants
        self.sieve_raw = sieve_df.copy() if sieve_df is not None else pd.DataFrame()
        self.meas_raw = meas_df.copy()

        # Γεωμετρία & Σταθερές σε μονάδες SI
        self.D = float(self.c["D_cm"]) / 100.0                      # m
        self.A = (math.pi * self.D**2) / 4.0                        # m^2
        self.m_s = float(self.c["m_s_g"]) / 1000.0                  # kg
        self.rho_s = float(self.c["rho_s"])                         # kg/m^3
        self.phi_s = float(self.c["phi_s"])                         # -
        self.L0 = float(self.c["L0_cm"]) / 100.0                    # m
        self.rho_f = float(self.c["rho_f"])                         # kg/m^3
        self.mu_f = float(self.c["mu_f_mPas"]) * 1e-3               # Pa·s
        self.rho_man = float(self.c["rho_man"])                     # kg/m^3
        self.submerged_man = bool(self.c.get("submerged_man", True))
        self.g = float(self.c.get("g", 9.81))                       # m/s^2

        # Δραστική πυκνότητα μανομέτρου
        self.delta_rho_man = (
            (self.rho_man - self.rho_f) if self.submerged_man else self.rho_man
        )

        # Όγκος στερεών & Αρχικό πορώδες σταθερής κλίνης
        self.V_s = self.m_s / self.rho_s
        self.eps0 = 1.0 - (self.V_s / (self.A * self.L0))
        self.eps0 = max(0.05, min(0.95, self.eps0))

        # Αποτελέσματα επιμέρους σταδίων
        self.sieve_df = pd.DataFrame()
        self.d_pm_mm = 0.0
        self.d_pm = 0.0
        self.results_df = pd.DataFrame()
        self.summary = {}

    def _compute_sieve_analysis(self):
        """Υπολογισμός αντιπροσωπευτικής διαμέτρου Sauter (d_pm) από κοσκίνιση."""
        override_mm = float(self.c.get("dp_override_mm", 0.0))
        if override_mm > 0:
            self.d_pm_mm = override_mm
            self.d_pm = override_mm / 1000.0
            return

        cols = ["Άνοιγμα Κοσκίνου (mm)", "Μάζα Συγκρατηθέντος (g)"]
        rows = []
        for _, r in self.sieve_raw.iterrows():
            if any(pd.isna(r[col]) for col in cols):
                continue
            try:
                d_i = float(r["Άνοιγμα Κοσκίνου (mm)"])
                m_i = float(r["Μάζα Συγκρατηθέντος (g)"])
                if m_i >= 0 and d_i >= 0:
                    rows.append({"d_i": d_i, "m_i": m_i})
            except (ValueError, TypeError):
                continue

        if not rows:
            self.d_pm_mm = 0.50
            self.d_pm = 0.0005
            return

        df_s = pd.DataFrame(rows).sort_values("d_i", ascending=False).reset_index(drop=True)
        total_m = df_s["m_i"].sum()
        if total_m <= 0:
            self.d_pm_mm = 0.50
            self.d_pm = 0.0005
            return

        df_s["x_i"] = df_s["m_i"] / total_m
        # Αθροιστικό διερχόμενο %
        df_s["Διερχόμενο (%)"] = (1.0 - df_s["x_i"].cumsum()).clip(lower=0.0) * 100.0

        d_mean_list = []
        for idx in range(len(df_s)):
            d_curr = df_s.loc[idx, "d_i"]
            if idx == 0:
                d_mean_list.append(d_curr if d_curr > 0 else 0.5)
            else:
                d_prev = df_s.loc[idx - 1, "d_i"]
                d_mean_list.append((d_prev + d_curr) / 2.0)

        df_s["d_pi (mm)"] = d_mean_list
        df_s["x_i / d_pi"] = df_s["x_i"] / df_s["d_pi (mm)"]

        sum_ratio = df_s["x_i / d_pi"].sum()
        self.d_pm_mm = (1.0 / sum_ratio) if sum_ratio > 0 else 0.50
        self.d_pm = self.d_pm_mm / 1000.0

        self.sieve_df = df_s.rename(
            columns={
                "d_i": "Κόσκινο d_i (mm)",
                "m_i": "Μάζα m_i (g)",
                "x_i": "Κλάσμα Μάζας x_i",
            }
        )

    def _ergun_dp(self, U: float, L: float, eps: float) -> float:
        """Εξίσωση Ergun για πτώση πίεσης ΔP (Pa)."""
        if U <= 0:
            return 0.0
        term_visc = 150.0 * ((1.0 - eps) ** 2 / (eps**3)) * (self.mu_f * U / ((self.phi_s * self.d_pm) ** 2))
        term_iner = 1.75 * ((1.0 - eps) / (eps**3)) * (self.rho_f * (U**2) / (self.phi_s * self.d_pm))
        return L * (term_visc + term_iner)

    def calculate(self) -> pd.DataFrame:
        """Εκτελεί το σύνολο των υπολογισμών της Άσκησης 3."""
        self._compute_sieve_analysis()

        cols = ["Παροχή Q (L/h)", "h1 (mm)", "h2 (mm)", "Ύψος Κλίνης L (cm)"]
        records = []

        for _, row in self.meas_raw.iterrows():
            if any(pd.isna(row[c]) for c in cols):
                continue
            try:
                Q_Lh = float(row["Παροχή Q (L/h)"])
                h1 = float(row["h1 (mm)"])
                h2 = float(row["h2 (mm)"])
                L_cm = float(row["Ύψος Κλίνης L (cm)"])

                Q_m3s = (Q_Lh / 1000.0) / 3600.0
                U = Q_m3s / self.A
                dh_mm = abs(h1 - h2)
                dh_m = dh_mm / 1000.0
                dP_exp = self.delta_rho_man * self.g * dh_m

                L_m = L_cm / 100.0
                eps = 1.0 - (self.V_s / (self.A * L_m))
                eps = max(0.05, min(0.98, eps))

                dP_ergun = self._ergun_dp(U, self.L0, self.eps0)
                Re_p = (self.rho_f * U * self.d_pm) / self.mu_f

                regime = "Ρευστοποιημένη" if L_m > 1.015 * self.L0 else "Σταθερή"

                records.append({
                    "Μέτρηση": len(records) + 1,
                    "Παροχή Q (L/h)": round(Q_Lh, 2),
                    "Q (m³/s)": Q_m3s,
                    "U (m/s)": U,
                    "h1 (mm)": round(h1, 1),
                    "h2 (mm)": round(h2, 1),
                    "Δh (mm)": round(dh_mm, 1),
                    "ΔP_exp (Pa)": dP_exp,
                    "ΔP_Ergun (Pa)": dP_ergun,
                    "Ύψος L (cm)": round(L_cm, 2),
                    "Πορώδες ε": eps,
                    "Re_p": Re_p,
                    "Κατάσταση": regime,
                })
            except (ValueError, TypeError):
                continue

        df = pd.DataFrame(records)
        if df.empty:
            self.results_df = df
            return df

        df = df.sort_values("U (m/s)").reset_index(drop=True)
        df["Μέτρηση"] = np.arange(1, len(df) + 1)
        self.results_df = df

        # --- Θεωρητικά & Πειραματικά Κρίσιμα Μεγέθη ---
        dP_th = (self.m_s * self.g / self.A) * (1.0 - self.rho_f / self.rho_s)

        # Διαχωρισμός σταθερής & ρευστοποιημένης περιοχής
        fluid_df = df[df["Κατάσταση"] == "Ρευστοποιημένη"]
        fixed_df = df[(df["Κατάσταση"] == "Σταθερή") & (df["U (m/s)"] > 0)]

        if fluid_df.empty and len(df) >= 3:
            mid = len(df) // 2
            fixed_df = df.iloc[:mid]
            fluid_df = df.iloc[mid:]

        dP_plateau_exp = fluid_df["ΔP_exp (Pa)"].mean() if not fluid_df.empty else df["ΔP_exp (Pa)"].max()

        # Πειραματική U_mf από τομή ευθείας σταθερής κλίνης με ΔP_plateau_exp
        if len(fixed_df) >= 2:
            slope_fixed, intercept_fixed = np.polyfit(fixed_df["U (m/s)"], fixed_df["ΔP_exp (Pa)"], 1)
            U_mf_exp = (dP_plateau_exp - intercept_fixed) / slope_fixed if slope_fixed > 0 else fixed_df["U (m/s)"].max()
        elif len(fixed_df) == 1:
            u1 = fixed_df.iloc[0]["U (m/s)"]
            dp1 = fixed_df.iloc[0]["ΔP_exp (Pa)"]
            slope_fixed = dp1 / u1 if u1 > 0 else 1.0
            intercept_fixed = 0.0
            U_mf_exp = dP_plateau_exp / slope_fixed
        else:
            slope_fixed, intercept_fixed = 1.0, 0.0
            U_mf_exp = df["U (m/s)"].min()

        U_mf_exp = max(0.0, float(U_mf_exp))

        # Αριθμός Αρχιμήδη (Ar)
        Ar = (self.d_pm**3 * self.rho_f * (self.rho_s - self.rho_f) * self.g) / (self.mu_f**2)

        # Θεωρητική U_mf (1: Ergun με ε_mf = ε0, φ_s)
        a_erg = 1.75 / ((self.eps0**3) * self.phi_s)
        b_erg = 150.0 * (1.0 - self.eps0) / ((self.eps0**3) * (self.phi_s**2))
        disc = b_erg**2 + 4.0 * a_erg * Ar
        Re_mf_ergun = (-b_erg + math.sqrt(max(0.0, disc))) / (2.0 * a_erg)
        U_mf_ergun = (Re_mf_ergun * self.mu_f) / (self.rho_f * self.d_pm)

        # Θεωρητική U_mf (2: Εμπειρική Wen & Yu)
        Re_mf_wy = math.sqrt(33.7**2 + 0.0408 * Ar) - 33.7
        U_mf_wy = (Re_mf_wy * self.mu_f) / (self.rho_f * self.d_pm)

        # Μοντέλο Richardson-Zaki: ln(U) = ln(U_t) + n * ln(ε)
        rz_df = fluid_df[fluid_df["U (m/s)"] > 0]
        if len(rz_df) >= 2 and rz_df["Πορώδες ε"].nunique() >= 2:
            ln_eps = np.log(rz_df["Πορώδες ε"].values)
            ln_U = np.log(rz_df["U (m/s)"].values)
            n_rz, ln_Ut = np.polyfit(ln_eps, ln_U, 1)
            U_t_exp = math.exp(ln_Ut)
            ln_U_pred = ln_Ut + n_rz * ln_eps
            ss_res = np.sum((ln_U - ln_U_pred) ** 2)
            ss_tot = np.sum((ln_U - np.mean(ln_U)) ** 2)
            r2_rz = 1.0 - (ss_res / ss_tot) if ss_tot > 0 else 1.0
        else:
            n_rz, ln_Ut, U_t_exp, r2_rz = 0.0, 0.0, 0.0, 0.0

        # Κριτήριο Romero & Johanson
        Re_mf_exp = (self.rho_f * U_mf_exp * self.d_pm) / self.mu_f
        Fr_mf = (U_mf_exp**2) / (self.g * self.d_pm) if self.d_pm > 0 else 0.0
        K_rj = Fr_mf * Re_mf_exp * ((self.rho_s - self.rho_f) / self.rho_f) * (self.L0 / self.D)
        fluid_type = (
            "Ομοιογενής / Σωματιδιακή (K_RJ < 100)"
            if K_rj < 100.0
            else "Φυσαλιδώδης / Συναθροισματική (K_RJ ≥ 100)"
        )

        self.summary = {
            "d_pm_mm": self.d_pm_mm,
            "d_pm_m": self.d_pm,
            "eps0": self.eps0,
            "dP_th": dP_th,
            "dP_plateau_exp": dP_plateau_exp,
            "dP_err_pct": abs(dP_plateau_exp - dP_th) / dP_th * 100.0 if dP_th > 0 else 0.0,
            "U_mf_exp": U_mf_exp,
            "U_mf_ergun": U_mf_ergun,
            "U_mf_wy": U_mf_wy,
            "Umf_err_ergun_pct": abs(U_mf_exp - U_mf_ergun) / U_mf_ergun * 100.0 if U_mf_ergun > 0 else 0.0,
            "Ar": Ar,
            "Re_mf_exp": Re_mf_exp,
            "Re_mf_ergun": Re_mf_ergun,
            "Re_mf_wy": Re_mf_wy,
            "slope_fixed": slope_fixed,
            "intercept_fixed": intercept_fixed,
            "n_rz": n_rz,
            "ln_Ut": ln_Ut,
            "U_t_exp": U_t_exp,
            "r2_rz": r2_rz,
            "Fr_mf": Fr_mf,
            "K_rj": K_rj,
            "fluid_type": fluid_type,
        }

        return self.results_df

    def generate_plots(self):
        """Δημιουργεί τα διαγράμματα της άσκησης (4 βασικά + κοσκίνιση)."""
        if self.results_df.empty:
            return None, None

        df = self.results_df
        s = self.summary

        fig_main, axes = plt.subplots(2, 2, figsize=(13, 9.5))
        ax1, ax2, ax3, ax4 = axes.flatten()

        # 1. ΔP vs U (Πειραματικό, Ergun, Θεωρητικό Πλατό, U_mf)
        ax1.plot(df["U (m/s)"], df["ΔP_exp (Pa)"], "bo-", linewidth=2, markersize=6, label="ΔP Πειραματικό")
        ax1.plot(df["U (m/s)"], df["ΔP_Ergun (Pa)"], "g--", linewidth=1.8, label="ΔP Ergun (Σταθερή)")
        ax1.axhline(s["dP_th"], color="red", linestyle=":", linewidth=1.8, label=f"ΔP_th = {s['dP_th']:.1f} Pa")
        ax1.axhline(s["dP_plateau_exp"], color="purple", linestyle="-.", linewidth=1.5, label=f"ΔP_πλατό = {s['dP_plateau_exp']:.1f} Pa")
        ax1.axvline(s["U_mf_exp"], color="darkorange", linestyle="--", linewidth=1.8, label=f"U_mf,exp = {s['U_mf_exp']:.5f} m/s")
        ax1.set_title("1. Πτώση Πίεσης (ΔP) vs Φαινομενική Ταχύτητα (U)")
        ax1.set_xlabel("U (m/s)")
        ax1.set_ylabel("ΔP (Pa)")
        ax1.grid(True, linestyle="--", alpha=0.5)
        ax1.legend(fontsize=8)

        # 2. Log-Log ΔP vs U
        pos_df = df[(df["U (m/s)"] > 0) & (df["ΔP_exp (Pa)"] > 0)]
        if not pos_df.empty:
            ax2.loglog(pos_df["U (m/s)"], pos_df["ΔP_exp (Pa)"], "mo-", linewidth=2, markersize=6, label="Πειραματικά (log-log)")
            ax2.axvline(s["U_mf_exp"], color="darkorange", linestyle="--", linewidth=1.5, label=f"U_mf = {s['U_mf_exp']:.5f} m/s")
        ax2.set_title("2. Λογαριθμικό Διάγραμμα log(ΔP) vs log(U)")
        ax2.set_xlabel("log U (m/s)")
        ax2.set_ylabel("log ΔP (Pa)")
        ax2.grid(True, which="both", linestyle="--", alpha=0.5)
        ax2.legend(fontsize=8)

        # 3. Ύψος Κλίνης L & Πορώδες ε vs U
        ax3_twin = ax3.twinx()
        p1 = ax3.plot(df["U (m/s)"], df["Ύψος L (cm)"], "rs-", linewidth=2, markersize=6, label="Ύψος Κλίνης L (cm)")
        p2 = ax3_twin.plot(df["U (m/s)"], df["Πορώδες ε"], "c^-", linewidth=1.8, markersize=6, label="Πορώδες ε (-)")
        ax3.axvline(s["U_mf_exp"], color="darkorange", linestyle="--", linewidth=1.5)
        ax3.set_title("3. Διαστολή Κλίνης (L) & Πορώδες (ε) vs U")
        ax3.set_xlabel("U (m/s)")
        ax3.set_ylabel("Ύψος L (cm)", color="red")
        ax3_twin.set_ylabel("Πορώδες ε (-)", color="teal")
        ax3.grid(True, linestyle="--", alpha=0.5)
        lines = p1 + p2
        labels = [l.get_label() for l in lines]
        ax3.legend(lines, labels, loc="upper left", fontsize=8)

        # 4. Richardson-Zaki: ln(U) vs ln(ε)
        fluid_pos = df[(df["Κατάσταση"] == "Ρευστοποιημένη") & (df["U (m/s)"] > 0)]
        if len(fluid_pos) >= 2 and s["n_rz"] != 0:
            x_rz = np.log(fluid_pos["Πορώδες ε"].values)
            y_rz = np.log(fluid_pos["U (m/s)"].values)
            ax4.scatter(x_rz, y_rz, color="navy", s=50, label="Πειραματικά σημεία")
            x_line = np.linspace(x_rz.min(), x_rz.max(), 50)
            y_line = s["ln_Ut"] + s["n_rz"] * x_line
            ax4.plot(
                x_line,
                y_line,
                "r-",
                linewidth=2,
                label=f"ln(U) = {s['n_rz']:.2f}·ln(ε) + ({s['ln_Ut']:.2f})\nR² = {s['r2_rz']:.4f}, U_t = {s['U_t_exp']:.4f} m/s",
            )
            ax4.legend(fontsize=8)
        else:
            ax4.text(0.5, 0.5, "Ανεπαρκή σημεία διαστολής για Richardson-Zaki", ha="center", va="center", transform=ax4.transAxes)
        ax4.set_title("4. Μοντέλο Richardson-Zaki: ln(U) vs ln(ε)")
        ax4.set_xlabel("ln(ε)")
        ax4.set_ylabel("ln(U)")
        ax4.grid(True, linestyle="--", alpha=0.5)

        plt.tight_layout()

        # Διάγραμμα 5: Αθροιστική κατανομή κοσκίνισης
        fig_sieve = None
        if not self.sieve_df.empty:
            fig_sieve, ax_s = plt.subplots(figsize=(8, 4))
            ax_s.plot(
                self.sieve_df["Κόσκινο d_i (mm)"],
                self.sieve_df["Διερχόμενο (%)"],
                "ko-",
                linewidth=2,
                markersize=6,
                label="Αθροιστικό Διερχόμενο (%)",
            )
            ax_s.axvline(
                self.d_pm_mm,
                color="crimson",
                linestyle="--",
                linewidth=1.8,
                label=f"Αντιπροσωπευτικό d_pm = {self.d_pm_mm:.3f} mm",
            )
            ax_s.set_title("Αθροιστική Κατανομή Μεγέθους Σωματιδίων (Ανάλυση Κοσκίνισης)")
            ax_s.set_xlabel("Άνοιγμα Κοσκίνου d_i (mm)")
            ax_s.set_ylabel("Αθροιστικό Διερχόμενο (%)")
            ax_s.grid(True, linestyle="--", alpha=0.5)
            ax_s.legend()
            plt.tight_layout()

        return fig_main, fig_sieve

    def _add_styled_table(self, doc: Document, df: pd.DataFrame):
        table = doc.add_table(rows=1, cols=len(df.columns))
        table.style = "Table Grid"
        hdr_cells = table.rows[0].cells
        for i, col_name in enumerate(df.columns):
            hdr_cells[i].text = str(col_name)
            for p in hdr_cells[i].paragraphs:
                for run in p.runs:
                    run.bold = True
                    run.font.size = Pt(9)

        for _, row in df.iterrows():
            row_cells = table.add_row().cells
            for i, col_name in enumerate(df.columns):
                val = row[col_name]
                if isinstance(val, float):
                    row_cells[i].text = f"{val:.5g}"
                else:
                    row_cells[i].text = str(val)
                for p in row_cells[i].paragraphs:
                    for run in p.runs:
                        run.font.size = Pt(9)

    def generate_docx(self) -> io.BytesIO:
        """Παράγει πλήρη τεχνική αναφορά Word (.docx) με αναλυτικό Παράρτημα."""
        doc = Document()
        style = doc.styles["Normal"]
        style.font.name = "Calibri"
        style.font.size = Pt(11)

        t1 = doc.add_heading("Εργαστήριο Χημικής Μηχανικής Ι", level=0)
        t1.alignment = WD_ALIGN_PARAGRAPH.CENTER
        t2 = doc.add_heading("Άσκηση 3: Ρευστοστερεά Κλίνη", level=1)
        t2.alignment = WD_ALIGN_PARAGRAPH.CENTER

        s = self.summary

        # 1. Σταθερές & Χαρακτηριστικά Συσκευής
        doc.add_heading("1. Χαρακτηριστικά Συσκευής, Στερεών & Ρευστού", level=2)
        specs = [
            f"Διάμετρος στήλης: D = {self.c['D_cm']} cm = {self.D:.4f} m | Εμβαδόν διατομής: A = {self.A:.6f} m²",
            f"Μάζα στερεών: m_s = {self.c['m_s_g']} g = {self.m_s:.4f} kg | Πυκνότητα στερεών: ρ_s = {self.rho_s:.1f} kg/m³",
            f"Σφαιρικότητα σωματιδίων: φ_s = {self.phi_s:.3f} | Αντιπροσωπευτική διάμετρος: d_pm = {self.d_pm_mm:.4f} mm ({self.d_pm:.6e} m)",
            f"Αρχικό ύψος σταθερής κλίνης: L_0 = {self.c['L0_cm']} cm ({self.L0:.4f} m) | Αρχικό πορώδες: ε_0 = {self.eps0:.4f}",
            f"Ρευστό: ρ_f = {self.rho_f:.1f} kg/m³, μ_f = {self.mu_f:.6e} Pa·s | Δραστική πυκνότητα μανομέτρου: Δρ_man = {self.delta_rho_man:.1f} kg/m³",
        ]
        for item in specs:
            doc.add_paragraph(item, style="List Bullet")

        # 2. Συγκεντρωτικός Πίνακας Κρίσιμων Αποτελεσμάτων
        doc.add_heading("2. Συγκεντρωτικά Αποτελέσματα Ρευστοποίησης", level=2)
        summary_table_df = pd.DataFrame([
            {"Παράμετρος": "Πειραματική ελάχιστη ταχύτητα ρευστοαιώρησης U_mf,exp", "Τιμή": f"{s['U_mf_exp']:.6f} m/s"},
            {"Παράμετρος": "Θεωρητική U_mf (Εξίσωση Ergun)", "Τιμή": f"{s['U_mf_ergun']:.6f} m/s (Απόκλιση: {s['Umf_err_ergun_pct']:.2f}%)"},
            {"Παράμετρος": "Θεωρητική U_mf (Εμπειρική Wen & Yu)", "Τιμή": f"{s['U_mf_wy']:.6f} m/s"},
            {"Παράμετρος": "Αριθμός Αρχιμήδη (Ar)", "Τιμή": f"{s['Ar']:.2f}"},
            {"Παράμετρος": "Πειραματική πτώση πίεσης πλατό (ΔP_πλατό,exp)", "Τιμή": f"{s['dP_plateau_exp']:.2f} Pa"},
            {"Παράμετρος": "Θεωρητική πτώση πίεσης ρευστοποίησης (ΔP_th)", "Τιμή": f"{s['dP_th']:.2f} Pa (Απόκλιση: {s['dP_err_pct']:.2f}%)"},
            {"Παράμετρος": "Εκθέτης Richardson-Zaki (n) & Τερματική ταχύτητα (U_t,exp)", "Τιμή": f"n = {s['n_rz']:.3f}, U_t = {s['U_t_exp']:.5f} m/s (R² = {s['r2_rz']:.4f})"},
            {"Παράμετρος": "Κριτήριο Romero & Johanson (K_RJ)", "Τιμή": f"K_RJ = {s['K_rj']:.3f} → {s['fluid_type']}"},
        ])
        self._add_styled_table(doc, summary_table_df)

        # 3. Διαγράμματα
        doc.add_heading("3. Γραφικές Παραστάσεις", level=2)
        fig_main, fig_sieve = self.generate_plots()
        if fig_main is not None:
            buf1 = io.BytesIO()
            fig_main.savefig(buf1, format="png", dpi=300, bbox_inches="tight")
            plt.close(fig_main)
            buf1.seek(0)
            doc.add_picture(buf1, width=Inches(6.4))

        if fig_sieve is not None:
            buf2 = io.BytesIO()
            fig_sieve.savefig(buf2, format="png", dpi=300, bbox_inches="tight")
            plt.close(fig_sieve)
            buf2.seek(0)
            doc.add_picture(buf2, width=Inches(5.6))

        # 4. Παράρτημα (Πλήρεις Πίνακες & Όλες οι Πράξεις)
        doc.add_page_break()
        doc.add_heading("Παράρτημα: Αναλυτικοί Πίνακες & Πράξεις Ανά Μέτρηση", level=1)

        if not self.sieve_df.empty:
            doc.add_heading("Α.1 Πίνακας Ανάλυσης Κοσκίνισης", level=2)
            self._add_styled_table(doc, self.sieve_df)
            doc.add_paragraph(
                f"Αντιπροσωπευτική διάμετρος Sauter: d_pm = 1 / Σ(x_i / d_pi) = {self.d_pm_mm:.4f} mm = {self.d_pm:.6e} m"
            )

        doc.add_heading("Α.2 Συγκεντρωτικός Πίνακας Πειραματικών & Υπολογισμένων Μεγεθών", level=2)
        display_df = self.results_df.copy()
        display_df["Q (m³/s)"] = display_df["Q (m³/s)"].map(lambda v: f"{v:.4e}")
        display_df["U (m/s)"] = display_df["U (m/s)"].map(lambda v: f"{v:.5f}")
        display_df["ΔP_exp (Pa)"] = display_df["ΔP_exp (Pa)"].map(lambda v: f"{v:.2f}")
        display_df["ΔP_Ergun (Pa)"] = display_df["ΔP_Ergun (Pa)"].map(lambda v: f"{v:.2f}")
        display_df["Πορώδες ε"] = display_df["Πορώδες ε"].map(lambda v: f"{v:.4f}")
        display_df["Re_p"] = display_df["Re_p"].map(lambda v: f"{v:.2f}")
        self._add_styled_table(doc, display_df)

        doc.add_heading("Α.3 Αναλυτικές Πράξεις Για Κάθε Μέτρηση Ξεχωριστά", level=2)
        for _, r in self.results_df.iterrows():
            p = doc.add_paragraph()
            run_title = p.add_run(f"Μέτρηση #{int(r['Μέτρηση'])} ({r['Κατάσταση']}):\n")
            run_title.bold = True
            p.add_run(
                f"  1) Q = ({r['Παροχή Q (L/h)']} L/h) / (1000 · 3600) = {r['Q (m³/s)']:.6e} m³/s\n"
                f"  2) U = Q / A = {r['Q (m³/s)']:.6e} / {self.A:.6f} = {r['U (m/s)']:.5f} m/s\n"
                f"  3) Δh = |{r['h1 (mm)']} - {r['h2 (mm)']}| = {r['Δh (mm)']:.1f} mm = {r['Δh (mm)']/1000.0:.4f} m\n"
                f"  4) ΔP_exp = Δρ_man · g · Δh = {self.delta_rho_man:.1f} · {self.g} · {r['Δh (mm)']/1000.0:.4f} = {r['ΔP_exp (Pa)']:.2f} Pa\n"
                f"  5) ΔP_Ergun (για L_0={self.L0:.3f} m, ε_0={self.eps0:.4f}) = {r['ΔP_Ergun (Pa)']:.2f} Pa\n"
                f"  6) ε = 1 - (V_s / (A · L)) = 1 - ({self.V_s:.6e} / ({self.A:.6f} · {r['Ύψος L (cm)']/100.0:.4f})) = {r['Πορώδες ε']:.4f}\n"
                f"  7) Re_p = (ρ_f · U · d_pm) / μ_f = ({self.rho_f} · {r['U (m/s)']:.5f} · {self.d_pm:.6e}) / {self.mu_f:.6e} = {r['Re_p']:.2f}"
            )

        out_buf = io.BytesIO()
        doc.save(out_buf)
        out_buf.seek(0)
        return out_buf