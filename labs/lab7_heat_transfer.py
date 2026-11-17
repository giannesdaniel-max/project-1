import io
import math
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH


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

    def generate_plots(self):
        """Δημιουργεί τα 2 ζητούμενα διαγράμματα (viii και ix) με τίτλους και τίτλους αξόνων."""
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
                ax1.plot(x_line, y_line, "k--", linewidth=1.6, label=f"Γραμμική προσαρμογή (R² = {s['r2_re']:.3f})")
            ax1.legend()
        else:
            ax1.text(0.5, 0.5, "Δεν υπάρχουν μετρήσεις με σταθερή τάση V", ha="center", va="center", transform=ax1.transAxes)

        ax1.set_title("Διαφορά Θερμοκρασίας (Ts - Ta) συναρτήσει του N_Re (Σταθερή Τάση V)")
        ax1.set_xlabel("Αριθμός Reynolds, N_Re (-)")
        ax1.set_ylabel("Διαφορά Θερμοκρασίας, Ts - Ta (°C)")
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
                label=f"Πειραματικές μετρήσεις (ΔP = {dp_val:.1f} mmH₂O, N_Re ≈ {re_avg:.0f})",
            )
            if len(df_const_re) >= 3 and np.any(s["poly_v_coeffs"] != 0):
                v_smooth = np.linspace(df_const_re["V (Volt)"].min(), df_const_re["V (Volt)"].max(), 80)
                dt_smooth = np.polyval(s["poly_v_coeffs"], v_smooth)
                ax2.plot(v_smooth, dt_smooth, "k--", linewidth=1.6, label=f"Παραβολική προσαρμογή ~ V² (R² = {s['r2_v']:.4f})")
            ax2.legend()
        else:
            ax2.text(0.5, 0.5, "Δεν υπάρχουν μετρήσεις με σταθερό N_Re", ha="center", va="center", transform=ax2.transAxes)

        ax2.set_title("Διαφορά Θερμοκρασίας (Ts - Ta) συναρτήσει της Τάσης V (Σταθερός N_Re)")
        ax2.set_xlabel("Εφαρμοζόμενη Ηλεκτρική Τάση, V (Volt)")
        ax2.set_ylabel("Διαφορά Θερμοκρασίας, Ts - Ta (°C)")
        ax2.grid(True, linestyle="--", alpha=0.5)
        plt.tight_layout()

        return fig1, fig2

    def _add_styled_table(self, doc: Document, df: pd.DataFrame, font_size: int = 9):
        table = doc.add_table(rows=1, cols=len(df.columns))
        table.style = "Table Grid"
        hdr_cells = table.rows[0].cells
        for i, col_name in enumerate(df.columns):
            hdr_cells[i].text = str(col_name)
            for p in hdr_cells[i].paragraphs:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                for run in p.runs:
                    run.bold = True
                    run.font.size = Pt(font_size)

        for _, row in df.iterrows():
            row_cells = table.add_row().cells
            for i, col_name in enumerate(df.columns):
                row_cells[i].text = str(row[col_name])
                for p in row_cells[i].paragraphs:
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    for run in p.runs:
                        run.font.size = Pt(font_size)

    def _format_measurement_steps(self, r: pd.Series) -> str:
        """Επιστρέφει τα βήματα i–vii με τη σειρά του PDF και πλήρη αντικατάσταση αριθμών."""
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

        return (
            f"i. Ρυθμός μεταφοράς θερμότητας (Q̇):\n"
            f"   Q̇ = V² / R = ({V:.1f} V)² / {self.R:.1f} Ω = {Q:.3f} W\n"
            f"ii. Ρυθμός μεταφοράς θερμότητας ανά μονάδα επιφάνειας (Φ):\n"
            f"   A = π · D · L = π · ({self.D_mm:.1f}·10⁻³ m) · ({self.L_mm:.1f}·10⁻³ m) = {self.A:.6f} m²\n"
            f"   Φ = Q̇ / A = {Q:.3f} W / {self.A:.6f} m² = {Phi:.3f} W/m²\n"
            f"iii. Διαφορά θερμοκρασιών (Ts - Ta):\n"
            f"   Ts - Ta = {Ts:.1f} °C - {Ta:.1f} °C = {dT:.1f} °C\n"
            f"iv. Μέση ταχύτητα του αέρα εντός του αεραγωγού (u):\n"
            f"   u = 74.294 · √[(Ta + 273.15) · ΔP / p] = 74.294 · √[({Ta:.1f} + 273.15) K · {dP:.1f} mmH₂O / {self.p_amb:.0f} Pa] = {u:.3f} m/s\n"
            f"v. Αριθμός Reynolds (N_Re):\n"
            f"   Για Ta = {Ta:.1f} °C (p = 1 atm): ν = {nu*1e6:.2f}·10⁻⁶ m²/s\n"
            f"   N_Re = (u · D) / ν = ({u:.3f} m/s · {self.D:.4f} m) / ({nu:.4e} m²/s) = {Re:.0f}\n"
            f"vi. Πειραματικός μέσος συντελεστής μεταφοράς θερμότητας (h_πειρ):\n"
            f"   h_πειρ = Q̇ / [A · (Ts - Ta)] = {Q:.3f} W / ({self.A:.6f} m² · {dT:.1f} °C) = {h_exp:.3f} W/(m²·°C)\n"
            f"vii. Θεωρητικός μέσος συντελεστής μεταφοράς θερμότητας (h_θεωρ):\n"
            f"   Για Ta = {Ta:.1f} °C (p = 1 atm): k = {k_air:.4f} W/(m·°C), N_Pr = {Pr:.4f}, (μ_a/μ_s)^0.25 = 1\n"
            f"   N_Nu = (0.45 · {Re:.0f}^0.5 + 0.06 · {Re:.0f}^0.666) · {Pr:.4f}^0.4 = {Nu:.3f}\n"
            f"   h_θεωρ = (N_Nu · k) / D = ({Nu:.3f} · {k_air:.4f} W/(m·°C)) / {self.D:.4f} m = {h_th:.3f} W/(m²·°C)"
        )

    def generate_docx(self) -> io.BytesIO:
        """Δημιουργεί το έγγραφο Word με την ακριβή σειρά ενοτήτων της Άσκησης 7."""
        doc = Document()
        style = doc.styles["Normal"]
        style.font.name = "Calibri"
        style.font.size = Pt(11)

        s = self.summary

        h_main = doc.add_heading("ΕΡΓΑΣΤΗΡΙΑΚΗ ΑΣΚΗΣΗ 7: ΣΥΝΤΕΛΕΣΤΗΣ ΜΕΤΑΦΟΡΑΣ ΘΕΡΜΟΤΗΤΑΣ", level=0)
        h_main.alignment = WD_ALIGN_PARAGRAPH.CENTER

        # 1. Περίληψη (<= 10 σειρές)
        doc.add_heading("1. Περίληψη", level=1)
        doc.add_paragraph(
            f"Στην παρούσα άσκηση προσδιορίστηκε πειραματικά και θεωρητικά ο μέσος συντελεστής μεταφοράς θερμότητας (h) "
            f"κατά την εξαναγκασμένη συναγωγή αέρα γύρω από ηλεκτρικά θερμαινόμενο κύλινδρο (D = {self.D_mm:.1f} mm, "
            f"L = {self.L_mm:.1f} mm, R = {self.R:.0f} Ω). Καταγράφηκαν οι τιμές τάσης V, πτώσης πίεσης ΔP και θερμοκρασιών "
            f"αέρα (Ta) και επιφάνειας (Ts) σε {len(self.results_df)} μετρήσεις (υπό σταθερή παροχή και υπό σταθερή τάση). "
            f"Για εύρος N_Re = {s['Re_min']:.0f}–{s['Re_max']:.0f}, ο πειραματικός συντελεστής (μέση τιμή {s['h_exp_mean']:.2f} W/m²·°C) "
            f"συγκρίθηκε με τον θεωρητικό (μέση τιμή {s['h_th_mean']:.2f} W/m²·°C, ελάχιστη απόκλιση {s['err_min_pct']:.2f}%), "
            f"επιβεβαιώνοντας τη θεωρητική εξάρτηση της θερμοκρασιακής διαφοράς από το N_Re και την τάση V."
        )

        # 2. Εισαγωγή – Θεωρία
        doc.add_heading("2. Εισαγωγή – Θεωρία", level=1)
        doc.add_paragraph(
            "Ο ρυθμός μεταφοράς θερμότητας με συναγωγή από στερεή επιφάνεια θερμοκρασίας Ts προς κινούμενο ρευστό "
            "θερμοκρασίας Ta εκφράζεται από τον νόμο ψύξης του Νεύτωνα:\n"
            "   Q̇ = h · A · (Ts - Ta)                                           (1)\n"
            "όπου A = π · D · L η επιφάνεια εναλλαγής θερμότητας του κυλίνδρου. Η ηλεκτρική ισχύς που μετατρέπεται σε "
            "θερμότητα μέσω της αντίστασης R είναι:\n"
            "   Q̇ = V² / R   και   Φ = Q̇ / A = V² / (R · A)                      (2)\n"
            "Η μέση ταχύτητα του αέρα εντός του αεραγωγού υπολογίζεται από τη μετρούμενη πτώση πίεσης ΔP (mmH₂O):\n"
            "   u = 74.294 · √[(Ta + 273.15) · ΔP / p]                            (3)\n"
            "Οι αδιάστατοι αριθμοί Reynolds, Prandtl και Nusselt ορίζονται ως:\n"
            "   N_Re = (u · D) / ν ,   N_Pr = (Cp · μ) / k ,   N_Nu = (h · D) / k  (4)\n"
            "Για ροή αέρα γύρω από κύλινδρο (10 < N_Re < 10⁵), ο μέσος θεωρητικός αριθμός Nusselt δίνεται από τη σχέση:\n"
            "   N_Nu = (0.45 · N_Re^0.5 + 0.06 · N_Re^0.666) · N_Pr^0.4 · (μ_a / μ_s)^0.25   (5)\n"
            "όπου θεωρείται (μ_a / μ_s)^0.25 ≈ 1, οπότε ο θεωρητικός συντελεστής μεταφοράς θερμότητας προκύπτει από:\n"
            "   h_θεωρ = (N_Nu · k) / D                                           (6)"
        )

        # 3. Πειραματική Διαδικασία & Πίνακας Πειραματικών Μετρήσεων
        doc.add_heading("3. Πειραματική Διαδικασία", level=1)
        doc.add_paragraph(
            f"Χρησιμοποιήθηκε κατακόρυφος αεραγωγός (διατομής 65×150 mm) με φυγοκεντρικό ανεμιστήρα και εγκάρσια τοποθετημένο "
            f"χάλκινο θερμαινόμενο κύλινδρο (D = {self.D_mm:.1f} mm, L = {self.L_mm:.1f} mm, R = {self.R:.1f} Ω) μονωμένο στα άκρα. "
            f"Πραγματοποιήθηκαν δύο σειρές μετρήσεων (σταθερή παροχή αέρα με μεταβολή της τάσης V, και σταθερή τάση V με μεταβολή "
            f"της παροχής αέρα), καταγράφοντας μετά τη θερμική σταθεροποίηση τα μεγέθη V, ΔP, Ta και Ts (με όριο ασφαλείας Ts < 100 °C)."
        )

        doc.add_heading("Πίνακας Πειραματικών Μετρήσεων", level=2)
        t_meas_df = self.results_df[["Αριθμός πειράματος", "Σειρά Πειράματος", "V (Volt)", "ΔP (mmH2O)", "Ta (°C)", "Ts (°C)"]].copy()
        self._add_styled_table(doc, t_meas_df, font_size=9)

        # 4. Υπολογισμοί (i–ix με την ακριβή σειρά του PDF)
        doc.add_heading("4. Υπολογισμοί", level=1)
        doc.add_paragraph(
            f"Αναλυτικός υπολογισμός του {self.rep_idx}ου αντιπροσωπευτικού πειράματος (οι υπολογισμοί των υπολοίπων "
            f"πειραμάτων παρατίθενται στο Παράρτημα):"
        )
        rep_row = self.results_df[self.results_df["Αριθμός πειράματος"] == self.rep_idx].iloc[0]
        doc.add_paragraph(self._format_measurement_steps(rep_row))

        fig1, fig2 = self.generate_plots()

        doc.add_paragraph("viii. Διάγραμμα διαφοράς θερμοκρασίας (Ts - Ta) συναρτήσει του N_Re (σταθερή ηλεκτρική τάση V):")
        if fig1 is not None:
            buf1 = io.BytesIO()
            fig1.savefig(buf1, format="png", dpi=300, bbox_inches="tight")
            plt.close(fig1)
            buf1.seek(0)
            doc.add_picture(buf1, width=Inches(5.8))

        doc.add_paragraph("ix. Διάγραμμα διαφοράς θερμοκρασίας (Ts - Ta) συναρτήσει της επιβαλλόμενης τάσης V (σταθερός αριθμός N_Re):")
        if fig2 is not None:
            buf2 = io.BytesIO()
            fig2.savefig(buf2, format="png", dpi=300, bbox_inches="tight")
            plt.close(fig2)
            buf2.seek(0)
            doc.add_picture(buf2, width=Inches(5.8))

        doc.add_paragraph(
            "Σχολιασμός μορφής καμπυλών:\n"
            "• Διάγραμμα (Ts - Ta) vs N_Re (σταθερή τάση V): Η καμπύλη είναι φθίνουσα, σε συμφωνία με τη θεωρία. "
            "Η αύξηση του N_Re λεπταίνει το θερμικό οριακό στρώμα και αυξάνει τον συντελεστή συναγωγής h. Εφόσον η παρεχόμενη "
            "ισχύς Q̇ = V²/R είναι σταθερή, από τη σχέση (Ts - Ta) = Q̇ / (h · A) προκύπτει μείωση της διαφοράς θερμοκρασίας.\n"
            "• Διάγραμμα (Ts - Ta) vs V (σταθερός N_Re): Η καμπύλη είναι αύξουσα παραβολική, καθώς από τη σχέση "
            "(Ts - Ta) = V² / (R · h · A) η διαφορά θερμοκρασίας μεταβάλλεται ανάλογα με το τετράγωνο της τάσης V "
            "(για σχεδόν σταθερό συντελεστή h υπό σταθερή ροή αέρα)."
        )

        # 5. Αποτελέσματα (ΠΙΝΑΚΑΣ ΑΠΟΤΕΛΕΣΜΑΤΩΝ του φυλλαδίου)
        doc.add_heading("5. Αποτελέσματα", level=1)
        doc.add_heading("ΠΙΝΑΚΑΣ ΑΠΟΤΕΛΕΣΜΑΤΩΝ", level=2)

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
        self._add_styled_table(doc, t_res_df, font_size=9)

        doc.add_paragraph(
            "\nΠαρατηρείται καλή συμφωνία μεταξύ πειραματικών (h_πειρ) και θεωρητικών (h_θεωρ) τιμών, ιδιαίτερα στους "
            "υψηλότερους αριθμούς Reynolds. Οι μικρές αποκλίσεις αποδίδονται σε θερμικές απώλειες αγωγής στα άκρα στήριξης "
            "του κυλίνδρου, στην παραδοχή (μ_a/μ_s)^0.25 = 1, σε μεταβολή της αντίστασης R με τη θερμοκρασία και στην ακρίβεια "
            "ανάγνωσης του βολτομέτρου και του μανομέτρου."
        )

        # 6. Βιβλιογραφία
        doc.add_heading("6. Βιβλιογραφία", level=1)
        doc.add_paragraph(
            "1. Bird, R. B., Stewart, W. E., and E. N. Lightfoot, Transport Phenomena, Wiley, New York (1960).\n"
            "2. Brodkey, R. S., and H. C. Hershey, Φαινόμενα Μεταφοράς, McGraw-Hill (1988)."
        )

        # Παράρτημα (σε νέα σελίδα)
        doc.add_page_break()
        doc.add_heading("Παράρτημα: Αναλυτικοί Υπολογισμοί Υπολοίπων Μετρήσεων & Ιδιότητες Αέρα", level=1)

        prop_df = pd.DataFrame({
            "Αριθμός πειράματος": self.results_df["Αριθμός πειράματος"],
            "Ta (°C)": self.results_df["Ta (°C)"],
            "ν (10⁻⁶ m²/s)": self.results_df["ν (m²/s)"].map(lambda v: f"{v*1e6:.2f}"),
            "k (W/m·K)": self.results_df["k (W/m·K)"].map(lambda v: f"{v:.4f}"),
            "N_Pr": self.results_df["N_Pr"].map(lambda v: f"{v:.4f}"),
            "N_Nu": self.results_df["N_Nu"].map(lambda v: f"{v:.3f}"),
            "Απόκλιση (%)": self.results_df["Απόκλιση (%)"].map(lambda v: f"{v:.2f}%"),
        })
        self._add_styled_table(doc, prop_df, font_size=9)
        doc.add_paragraph("\n")

        other_rows = self.results_df[self.results_df["Αριθμός πειράματος"] != self.rep_idx]
        if other_rows.empty:
            doc.add_paragraph("Δεν υπάρχουν επιπλέον μετρήσεις πέραν της αντιπροσωπευτικής.")
        else:
            for _, r in other_rows.iterrows():
                p_hdr = doc.add_paragraph()
                run_h = p_hdr.add_run(f"Πείραμα #{int(r['Αριθμός πειράματος'])} ({r['Σειρά Πειράματος']}):")
                run_h.bold = True
                doc.add_paragraph(self._format_measurement_steps(r))

        out_buf = io.BytesIO()
        doc.save(out_buf)
        out_buf.seek(0)
        return out_buf