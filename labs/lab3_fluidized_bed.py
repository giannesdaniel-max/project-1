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


class FluidizedBedFinalReport:
    def __init__(self, constants: dict, sieve_df: pd.DataFrame, meas_df: pd.DataFrame):
        self.c = constants
        self.sieve_raw = sieve_df.copy()
        self.meas_raw = meas_df.copy()

        # Σταθερές σε SI
        self.D_cm = float(self.c.get("D_cm", 5.0))
        self.L0_cm = float(self.c.get("L0_cm", 12.5))
        self.m_s_g = float(self.c.get("m_s_g", 400.0))
        self.rho_s = float(self.c.get("rho_s", 2500.0))
        self.phi_s = float(self.c.get("phi_s", 1.0))
        self.rho_f = float(self.c.get("rho_f", 998.2))
        self.mu_f_mPas = float(self.c.get("mu_f_mPas", 1.002))
        self.rho_man = float(self.c.get("rho_man", 13600.0))
        self.submerged_man = bool(self.c.get("submerged_man", True))
        self.dp_override_mm = float(self.c.get("dp_override_mm", 0.0))
        self.g = float(self.c.get("g", 9.81))

        self.D = self.D_cm / 100.0                      # m
        self.L0 = self.L0_cm / 100.0                    # m
        self.m_s = self.m_s_g / 1000.0                  # kg
        self.mu_f = self.mu_f_mPas * 1e-3               # Pa·s
        self.A = math.pi * (self.D**2) / 4.0            # m^2
        self.rho_man_eff = (self.rho_man - self.rho_f) if self.submerged_man else self.rho_man

        self.sieve_df = pd.DataFrame()
        self.results_df = pd.DataFrame()
        self.summary = {}

    def calculate(self) -> pd.DataFrame:
        enforce_dataframe_row_limit(self.sieve_raw, table_name="Ανάλυση Κοσκίνισης")
        enforce_dataframe_row_limit(self.meas_raw, table_name="Πειραματικές Μετρήσεις")

        if (
            self.D <= 0
            or self.L0 <= 0
            or self.m_s <= 0
            or self.rho_s <= 0
            or self.rho_f <= 0
            or self.mu_f <= 0
            or self.phi_s <= 0
            or self.rho_s <= self.rho_f
        ):
            self.results_df = pd.DataFrame()
            self.summary = {}
            return self.results_df

        # 1. Ανάλυση Κοσκίνισης -> Μέση διάμετρος Sauter d_pm
        s_cols = ["Άνοιγμα Κοσκίνου (mm)", "Μάζα Συγκρατηθέντος (g)"]
        s_clean = self.sieve_raw.dropna(subset=s_cols).copy()
        for col in s_cols:
            s_clean[col] = pd.to_numeric(s_clean[col], errors="coerce")
        s_clean = s_clean[(s_clean["Άνοιγμα Κοσκίνου (mm)"] > 0) & (s_clean["Μάζα Συγκρατηθέντος (g)"] >= 0)].copy()

        if self.dp_override_mm > 0:
            d_pm_mm = self.dp_override_mm
            self.sieve_df = pd.DataFrame()
        elif not s_clean.empty and s_clean["Μάζα Συγκρατηθέντος (g)"].sum() > 0:
            s_clean = s_clean.sort_values("Άνοιγμα Κοσκίνου (mm)", ascending=False).reset_index(drop=True)
            m_tot = s_clean["Μάζα Συγκρατηθέντος (g)"].sum()
            s_clean["Κλάσμα Μάζας x_i (-)"] = s_clean["Μάζα Συγκρατηθέντος (g)"] / m_tot
            s_clean["Αθροιστικό Διερχόμενο (%)"] = 100.0 * (1.0 - s_clean["Κλάσμα Μάζας x_i (-)"].cumsum())
            s_clean["x_i / d_pi (mm⁻¹)"] = s_clean["Κλάσμα Μάζας x_i (-)"] / s_clean["Άνοιγμα Κοσκίνου (mm)"]
            d_pm_mm = 1.0 / s_clean["x_i / d_pi (mm⁻¹)"].sum()
            self.sieve_df = s_clean
        else:
            d_pm_mm = 0.50
            self.sieve_df = pd.DataFrame()

        d_pm = d_pm_mm / 1000.0  # m

        # 2. Αρχικό πορώδες ε0 & θεωρητική πτώση πίεσης ΔP_th
        V0 = self.A * self.L0
        eps0 = max(0.05, min(0.95, 1.0 - (self.m_s / (self.rho_s * V0))))
        dP_th = self.L0 * (1.0 - eps0) * (self.rho_s - self.rho_f) * self.g

        # 3. Επεξεργασία πειραματικών μετρήσεων ρευστοποίησης
        m_cols = ["Παροχή Q (L/h)", "h1 (mm)", "h2 (mm)", "Ύψος Κλίνης L (cm)"]
        records = []
        for _, row in self.meas_raw.iterrows():
            if any(pd.isna(row[c]) for c in m_cols):
                continue
            try:
                Q_Lh = float(row["Παροχή Q (L/h)"])
                h1 = float(row["h1 (mm)"])
                h2 = float(row["h2 (mm)"])
                L_cm = float(row["Ύψος Κλίνης L (cm)"])
                if L_cm <= 0 or (Q_Lh <= 0 and h1 == 0 and h2 == 0):
                    continue

                Q_m3s = (Q_Lh * 1e-3) / 3600.0
                U0 = Q_m3s / self.A
                dh_mm = abs(h1 - h2)
                dh_m = dh_mm / 1000.0
                dP_exp = dh_m * self.rho_man_eff * self.g
                L_m = L_cm / 100.0
                eps = max(0.05, min(0.99, 1.0 - (self.m_s / (self.rho_s * self.A * L_m))))
                regime = "Ρευστοποιημένη" if L_cm > (self.L0_cm + 0.15) else "Σταθερή"

                records.append({
                    "Α/Α": len(records) + 1,
                    "Παροχή Q (L/h)": Q_Lh,
                    "Q (m³/s)": Q_m3s,
                    "U₀ (m/s)": U0,
                    "h1 (mm)": h1,
                    "h2 (mm)": h2,
                    "Δh (mm)": dh_mm,
                    "ΔP_πειρ (Pa)": dP_exp,
                    "Ύψος L (cm)": L_cm,
                    "Πορώδες ε (-)": eps,
                    "Καθεστώς": regime,
                })
            except (ValueError, TypeError):
                continue

        df = pd.DataFrame(records)
        if df.empty:
            self.results_df = df
            self.summary = {}
            return df

        df = df.sort_values("U₀ (m/s)").reset_index(drop=True)
        df["Α/Α"] = np.arange(1, len(df) + 1)
        self.results_df = df

        # 4. Πειραματικό U_mf,exp & ΔP_plateau
        fixed_df = df[df["Καθεστώς"] == "Σταθερή"]
        fluid_df = df[df["Καθεστώς"] == "Ρευστοποιημένη"]

        if not fluid_df.empty:
            dP_plateau_exp = float(fluid_df["ΔP_πειρ (Pa)"].mean())
        else:
            dP_plateau_exp = float(df["ΔP_πειρ (Pa)"].max())

        if len(fixed_df) >= 2 and fixed_df["U₀ (m/s)"].sum() > 0:
            # Γραμμική προσαρμογή ΔP = k_fix * U0 διερχόμενη από την αρχή των αξόνων
            u_fix = fixed_df["U₀ (m/s)"].values
            dp_fix = fixed_df["ΔP_πειρ (Pa)"].values
            slope_fixed = float(np.sum(u_fix * dp_fix) / np.sum(u_fix**2))
            U_mf_exp = (dP_plateau_exp / slope_fixed) if slope_fixed > 0 else float(fixed_df["U₀ (m/s)"].max())
        elif not fixed_df.empty:
            slope_fixed = float(fixed_df["ΔP_πειρ (Pa)"].iloc[0] / max(fixed_df["U₀ (m/s)"].iloc[0], 1e-9))
            U_mf_exp = float(fixed_df["U₀ (m/s)"].max())
        else:
            slope_fixed = 0.0
            U_mf_exp = float(df["U₀ (m/s)"].min())

        # 5. Θεωρητικά μοντέλα (Archimedes, Ergun, Wen-Yu) & Κριτήριο Romero-Johanson
        Ar = ((d_pm**3) * self.rho_f * (self.rho_s - self.rho_f) * self.g) / (self.mu_f**2)

        # Ergun: (1.75 / (φ_s * ε0^3)) * Re_mf^2 + (150 * (1 - ε0) / (φ_s^2 * ε0^3)) * Re_mf - Ar = 0
        A_erg = 1.75 / (self.phi_s * (eps0**3))
        B_erg = (150.0 * (1.0 - eps0)) / ((self.phi_s**2) * (eps0**3))
        Re_mf_ergun = (-B_erg + math.sqrt((B_erg**2) + 4.0 * A_erg * Ar)) / (2.0 * A_erg)
        U_mf_ergun = (Re_mf_ergun * self.mu_f) / (d_pm * self.rho_f)

        # Wen & Yu
        Re_mf_wy = math.sqrt(33.7**2 + 0.0408 * Ar) - 33.7
        U_mf_wy = (Re_mf_wy * self.mu_f) / (d_pm * self.rho_f)

        err_ergun_pct = (abs(U_mf_exp - U_mf_ergun) / U_mf_ergun * 100.0) if U_mf_ergun > 0 else 0.0

        # Romero & Johanson
        Fr_mf = (U_mf_exp**2) / (self.g * d_pm)
        Re_mf_exp = (d_pm * U_mf_exp * self.rho_f) / self.mu_f
        K_rj = Fr_mf * Re_mf_exp * ((self.rho_s - self.rho_f) / self.rho_f) * (self.L0 / self.D)
        fluid_type = "Ομαλή (Σωματιδιακή) Ρευστοποίηση" if K_rj < 100.0 else "Φυσαλιδώδης (Συσσωματωματική) Ρευστοποίηση"

        self.summary = {
            "d_pm_mm": d_pm_mm,
            "d_pm_m": d_pm,
            "eps0": eps0,
            "dP_th": dP_th,
            "dP_plateau_exp": dP_plateau_exp,
            "slope_fixed": slope_fixed,
            "U_mf_exp": U_mf_exp,
            "Ar": Ar,
            "A_erg": A_erg,
            "B_erg": B_erg,
            "Re_mf_ergun": Re_mf_ergun,
            "U_mf_ergun": U_mf_ergun,
            "Umf_err_ergun_pct": err_ergun_pct,
            "Re_mf_wy": Re_mf_wy,
            "U_mf_wy": U_mf_wy,
            "Fr_mf": Fr_mf,
            "Re_mf_exp": Re_mf_exp,
            "K_rj": K_rj,
            "fluid_type": fluid_type,
        }
        return self.results_df

    def generate_plots(self, show_title: bool = True):
        if self.results_df.empty:
            return None, None

        df = self.results_df
        s = self.summary

        fig_main, (ax1, ax2) = plt.subplots(2, 1, figsize=(8.0, 7.2), sharex=True)

        ax1.plot(df["U₀ (m/s)"], df["ΔP_πειρ (Pa)"], "o-", color="#1f77b4", linewidth=1.8, label=r"Πειραματική $\Delta P$")
        ax1.axhline(s["dP_th"], color="#d62728", linestyle="--", linewidth=1.4, label=rf"Θεωρητική $\Delta P_{{th}}$ = {s['dP_th']:.1f} Pa")
        ax1.axvline(s["U_mf_exp"], color="#2ca02c", linestyle=":", linewidth=1.6, label=rf"$U_{{mf,exp}}$ = {s['U_mf_exp']:.5f} m/s")
        if show_title:
            ax1.set_title(r"Πτώση πίεσης $\Delta P$ και ύψος κλίνης $L$ συναρτήσει της επιφανειακής ταχύτητας $U_0$")
        ax1.set_ylabel(r"Πτώση πίεσης, $\Delta P$ (Pa)")
        ax1.grid(True, linestyle="--", alpha=0.5)
        ax1.legend(loc="best", fontsize=8.5)

        ax2.plot(df["U₀ (m/s)"], df["Ύψος L (cm)"], "s-", color="#ff7f0e", linewidth=1.8, label="Πειραματικό ύψος L")
        ax2.axvline(s["U_mf_exp"], color="#2ca02c", linestyle=":", linewidth=1.6, label=rf"$U_{{mf,exp}}$ = {s['U_mf_exp']:.5f} m/s")
        ax2.set_xlabel(r"Επιφανειακή ταχύτητα ρευστού, $U_0$ (m/s)")
        ax2.set_ylabel("Ύψος κλίνης, L (cm)")
        ax2.grid(True, linestyle="--", alpha=0.5)
        ax2.legend(loc="best", fontsize=8.5)
        plt.tight_layout()

        fig_sieve = None
        if not self.sieve_df.empty:
            fig_sieve, ax_s = plt.subplots(figsize=(7.8, 4.2))
            ax_s.plot(
                self.sieve_df["Άνοιγμα Κοσκίνου (mm)"],
                self.sieve_df["Αθροιστικό Διερχόμενο (%)"],
                "o-",
                color="#9467bd",
                linewidth=1.8,
            )
            ax_s.axvline(s["d_pm_mm"], color="black", linestyle="--", linewidth=1.4, label=rf"Μέση διάμετρος $d_{{pm}}$ = {s['d_pm_mm']:.3f} mm")
            if show_title:
                ax_s.set_title(r"Καμπύλη κοκκομετρικής ανάλυσης (αθροιστικό διερχόμενο συναρτήσει ανοίγματος)")
            ax_s.set_xlabel(r"Άνοιγμα κοσκίνου, $d_p$ (mm)")
            ax_s.set_ylabel("Αθροιστικό διερχόμενο (%)")
            ax_s.grid(True, linestyle="--", alpha=0.5)
            ax_s.legend(loc="best")
            plt.tight_layout()

        return fig_main, fig_sieve

    def _format_point_steps(self, doc, r: pd.Series) -> None:
        add_formatted_paragraph(
            doc,
            f"• Πείραμα #{int(r['Α/Α'])} (Q = {r['Παροχή Q (L/h)']:.1f} L/h, h1 = {r['h1 (mm)']:.1f} mm, h2 = {r['h2 (mm)']:.1f} mm, L = {r['Ύψος L (cm)']:.2f} cm, {r['Καθεστώς']}):",
            bold=True,
        )
        add_3stage_equation(
            doc,
            "  Ογκομετρική παροχή (SI):",
            r"Q = \frac{Q_{\text{L/h}} \cdot 10^{-3}}{3600}",
            rf"Q = \frac{{{r['Παροχή Q (L/h)']:.1f}\,\text{{L/h}} \cdot 10^{{-3}}\,\text{{m}}^3/\text{{L}}}}{{3600\,\text{{s/h}}}}",
            rf"Q = {r['Q (m³/s)']:.6e}\,\text{{m}}^3/\text{{s}}",
        )
        add_3stage_equation(
            doc,
            "  Επιφανειακή ταχύτητα:",
            r"U_0 = \frac{Q}{A}",
            rf"U_0 = \frac{{{r['Q (m³/s)']:.6e}\,\text{{m}}^3/\text{{s}}}}{{{self.A:.6e}\,\text{{m}}^2}}",
            rf"U_0 = {r['U₀ (m/s)']:.6f}\,\text{{m/s}}",
        )
        add_3stage_equation(
            doc,
            "  Υψομετρική διαφορά μανομέτρου:",
            r"\Delta h = |h_1 - h_2|",
            rf"\Delta h = |{r['h1 (mm)']:.1f}\,\text{{mm}} - {r['h2 (mm)']:.1f}\,\text{{mm}}|",
            rf"\Delta h = {r['Δh (mm)']:.1f}\,\text{{mm}} = {r['Δh (mm)']/1000.0:.4f}\,\text{{m}}",
        )
        add_3stage_equation(
            doc,
            "  Πειραματική πτώση πίεσης:",
            r"\Delta P_{\text{πειρ}} = \Delta h \cdot \rho_{\text{man,eff}} \cdot g",
            rf"\Delta P_{{\text{{πειρ}}}} = \left({r['Δh (mm)']/1000.0:.4f}\,\text{{m}}\right) \cdot \left({self.rho_man_eff:.1f}\,\text{{kg/m}}^3\right) \cdot \left({self.g:.2f}\,\text{{m/s}}^2\right)",
            rf"\Delta P_{{\text{{πειρ}}}} = {r['ΔP_πειρ (Pa)']:.2f}\,\text{{Pa}}",
        )
        add_3stage_equation(
            doc,
            "  Πορώδες κλίνης:",
            r"\varepsilon = 1 - \frac{m_s}{\rho_s \cdot A \cdot L}",
            rf"\varepsilon = 1 - \frac{{{self.m_s:.4f}\,\text{{kg}}}}{{\left({self.rho_s:.1f}\,\text{{kg/m}}^3\right) \cdot \left({self.A:.6e}\,\text{{m}}^2\right) \cdot \left({r['Ύψος L (cm)']/100.0:.4f}\,\text{{m}}\right)}}",
            rf"\varepsilon = {r['Πορώδες ε (-)']:.4f}",
        )

    def _format_full_derivations(self, doc) -> None:
        s = self.summary
        if not s or self.results_df.empty:
            return
        r0 = self.results_df.iloc[0]

        if not self.sieve_df.empty:
            terms = [rf"\frac{{{row['Κλάσμα Μάζας x_i (-)']:.4f}}}{{{row['Άνοιγμα Κοσκίνου (mm)']:.3f}}}" for _, row in self.sieve_df.iterrows()]
            add_3stage_equation(
                doc,
                "i. Μέση διάμετρος σωματιδίων Sauter (d_pm):",
                r"d_{pm} = \frac{1}{\sum (x_i / d_{p,i})}",
                rf"d_{{pm}} = \frac{{1}}{{{' + '.join(terms)}}}\,\text{{mm}}",
                rf"d_{{pm}} = {s['d_pm_mm']:.3f}\,\text{{mm}} = {s['d_pm_m']:.6f}\,\text{{m}}",
            )
        else:
            add_formatted_paragraph(
                doc,
                f"i. Μέση διάμετρος σωματιδίων: d_pm = {s['d_pm_mm']:.3f} mm = {s['d_pm_m']:.6f} m",
            )

        add_formatted_paragraph(doc, "ii. Διατομή στήλης (A), αρχικό πορώδες (ε₀) και θεωρητική πτώση πίεσης (ΔP_th):", bold=True)
        add_3stage_equation(
            doc,
            "• Διατομή στήλης:",
            r"A = \frac{\pi D^2}{4}",
            rf"A = \frac{{\pi \cdot \left({self.D:.4f}\,\text{{m}}\right)^2}}{{4}}",
            rf"A = {self.A:.6e}\,\text{{m}}^2",
        )
        add_3stage_equation(
            doc,
            "• Αρχικό πορώδες κλίνης:",
            r"\varepsilon_0 = 1 - \frac{m_s}{\rho_s \cdot A \cdot L_0}",
            rf"\varepsilon_0 = 1 - \frac{{{self.m_s:.4f}\,\text{{kg}}}}{{\left({self.rho_s:.1f}\,\text{{kg/m}}^3\right) \cdot \left({self.A:.6e}\,\text{{m}}^2\right) \cdot \left({self.L0:.4f}\,\text{{m}}\right)}}",
            rf"\varepsilon_0 = {s['eps0']:.4f}",
        )
        add_3stage_equation(
            doc,
            "• Θεωρητική πτώση πίεσης ρευστοποίησης:",
            r"\Delta P_{\text{th}} = L_0 (1 - \varepsilon_0)(\rho_s - \rho_f) g",
            rf"\Delta P_{{\text{{th}}}} = \left({self.L0:.4f}\,\text{{m}}\right)(1 - {s['eps0']:.4f})\left({self.rho_s:.1f} - {self.rho_f:.1f}\,\text{{kg/m}}^3\right)\left({self.g:.2f}\,\text{{m/s}}^2\right)",
            rf"\Delta P_{{\text{{th}}}} = {s['dP_th']:.2f}\,\text{{Pa}}",
        )

        add_formatted_paragraph(doc, "iii. Αντιπροσωπευτικός υπολογισμός πειραματικού σημείου (#1):", bold=True)
        self._format_point_steps(doc, r0)

        add_formatted_paragraph(doc, "iv. Πειραματική ελάχιστη ταχύτητα ρευστοποίησης (U_mf,exp):", bold=True)
        add_3stage_equation(
            doc,
            f"• Μέση πτώση πίεσης πλατό ΔP_plateau = {s['dP_plateau_exp']:.2f} Pa, κλίση σταθερής κλίνης k = {s['slope_fixed']:.1f} Pa·s/m:",
            r"U_{mf,\text{exp}} = \frac{\Delta P_{\text{plateau}}}{k}",
            rf"U_{{mf,\text{{exp}}}} = \frac{{{s['dP_plateau_exp']:.2f}\,\text{{Pa}}}}{{{s['slope_fixed']:.1f}\,\text{{Pa}}\cdot\text{{s/m}}}}",
            rf"U_{{mf,\text{{exp}}}} = {s['U_mf_exp']:.6f}\,\text{{m/s}}",
        )

        add_formatted_paragraph(doc, "v. Θεωρητική U_mf μέσω εξίσωσης Ergun:", bold=True)
        add_3stage_equation(
            doc,
            "• Αριθμός Αρχιμήδη (Ar):",
            r"\text{Ar} = \frac{d_{pm}^3 \cdot \rho_f \cdot (\rho_s - \rho_f) \cdot g}{\mu_f^2}",
            rf"\text{{Ar}} = \frac{{\left({s['d_pm_m']:.6f}\,\text{{m}}\right)^3 \cdot \left({self.rho_f:.1f}\,\text{{kg/m}}^3\right) \cdot \left({self.rho_s:.1f} - {self.rho_f:.1f}\,\text{{kg/m}}^3\right) \cdot \left({self.g:.2f}\,\text{{m/s}}^2\right)}}{{\left({self.mu_f:.4e}\,\text{{Pa}}\cdot\text{{s}}\right)^2}}",
            rf"\text{{Ar}} = {s['Ar']:.2f}",
        )
        add_3stage_equation(
            doc,
            f"• Συντελεστής A_erg (ε_mf ≈ ε₀ = {s['eps0']:.4f}, φ_s = {self.phi_s:.2f}):",
            r"A_{\text{erg}} = \frac{1.75}{\phi_s \cdot \varepsilon_0^3}",
            rf"A_{{\text{{erg}}}} = \frac{{1.75}}{{{self.phi_s:.2f} \cdot {s['eps0']:.4f}^3}}",
            rf"A_{{\text{{erg}}}} = {s['A_erg']:.3f}",
        )
        add_3stage_equation(
            doc,
            "• Συντελεστής B_erg:",
            r"B_{\text{erg}} = \frac{150(1 - \varepsilon_0)}{\phi_s^2 \cdot \varepsilon_0^3}",
            rf"B_{{\text{{erg}}}} = \frac{{150(1 - {s['eps0']:.4f})}}{{{self.phi_s:.2f}^2 \cdot {s['eps0']:.4f}^3}}",
            rf"B_{{\text{{erg}}}} = {s['B_erg']:.2f}",
        )
        add_3stage_equation(
            doc,
            "• Επίλυση εξίσωσης Ergun για Re_mf:",
            r"A_{\text{erg}}\,\text{Re}_{mf}^2 + B_{\text{erg}}\,\text{Re}_{mf} - \text{Ar} = 0",
            rf"{s['A_erg']:.3f}\,\text{{Re}}_{{mf}}^2 + {s['B_erg']:.2f}\,\text{{Re}}_{{mf}} - {s['Ar']:.2f} = 0",
            rf"\text{{Re}}_{{mf,\text{{Ergun}}}} = {s['Re_mf_ergun']:.4f}",
        )
        add_3stage_equation(
            doc,
            "• Θεωρητική ταχύτητα U_mf,Ergun:",
            r"U_{mf,\text{Ergun}} = \frac{\text{Re}_{mf,\text{Ergun}} \cdot \mu_f}{d_{pm} \cdot \rho_f}",
            rf"U_{{mf,\text{{Ergun}}}} = \frac{{{s['Re_mf_ergun']:.4f} \cdot \left({self.mu_f:.4e}\,\text{{Pa}}\cdot\text{{s}}\right)}}{{\left({s['d_pm_m']:.6f}\,\text{{m}}\right) \cdot \left({self.rho_f:.1f}\,\text{{kg/m}}^3\right)}}",
            rf"U_{{mf,\text{{Ergun}}}} = {s['U_mf_ergun']:.6f}\,\text{{m/s}}",
        )
        add_3stage_equation(
            doc,
            "• Σχετική απόκλιση Ergun:",
            r"\%\text{Απόκλιση} = \frac{|U_{mf,\text{exp}} - U_{mf,\text{Ergun}}|}{U_{mf,\text{Ergun}}} \times 100\%",
            rf"\%\text{{Απόκλιση}} = \frac{{|{s['U_mf_exp']:.6f} - {s['U_mf_ergun']:.6f}|}}{{{s['U_mf_ergun']:.6f}}} \times 100\%",
            rf"\%\text{{Απόκλιση}} = {s['Umf_err_ergun_pct']:.2f}\%",
        )

        add_formatted_paragraph(doc, "vi. Θεωρητική U_mf μέσω συσχέτισης Wen & Yu:", bold=True)
        add_3stage_equation(
            doc,
            "• Αριθμός Reynolds Wen & Yu:",
            r"\text{Re}_{mf,\text{WY}} = \sqrt{33.7^2 + 0.0408\,\text{Ar}} - 33.7",
            rf"\text{{Re}}_{{mf,\text{{WY}}}} = \sqrt{{1135.69 + 0.0408 \cdot {s['Ar']:.2f}}} - 33.7",
            rf"\text{{Re}}_{{mf,\text{{WY}}}} = {s['Re_mf_wy']:.4f}",
        )
        add_3stage_equation(
            doc,
            "• Θεωρητική ταχύτητα U_mf,WY:",
            r"U_{mf,\text{WY}} = \frac{\text{Re}_{mf,\text{WY}} \cdot \mu_f}{d_{pm} \cdot \rho_f}",
            rf"U_{{mf,\text{{WY}}}} = \frac{{{s['Re_mf_wy']:.4f} \cdot \left({self.mu_f:.4e}\,\text{{Pa}}\cdot\text{{s}}\right)}}{{\left({s['d_pm_m']:.6f}\,\text{{m}}\right) \cdot \left({self.rho_f:.1f}\,\text{{kg/m}}^3\right)}}",
            rf"U_{{mf,\text{{WY}}}} = {s['U_mf_wy']:.6f}\,\text{{m/s}}",
        )

        add_formatted_paragraph(doc, "vii. Κριτήριο ποιότητας ρευστοποίησης Romero & Johanson:", bold=True)
        add_3stage_equation(
            doc,
            "• Αριθμός Froude (Fr_mf):",
            r"\text{Fr}_{mf} = \frac{U_{mf,\text{exp}}^2}{g \cdot d_{pm}}",
            rf"\text{{Fr}}_{{mf}} = \frac{{\left({s['U_mf_exp']:.6f}\,\text{{m/s}}\right)^2}}{{\left({self.g:.2f}\,\text{{m/s}}^2\right) \cdot \left({s['d_pm_m']:.6f}\,\text{{m}}\right)}}",
            rf"\text{{Fr}}_{{mf}} = {s['Fr_mf']:.5f}",
        )
        add_3stage_equation(
            doc,
            "• Πειραματικός Reynolds (Re_mf,exp):",
            r"\text{Re}_{mf,\text{exp}} = \frac{d_{pm} \cdot U_{mf,\text{exp}} \cdot \rho_f}{\mu_f}",
            rf"\text{{Re}}_{{mf,\text{{exp}}}} = \frac{{\left({s['d_pm_m']:.6f}\,\text{{m}}\right) \cdot \left({s['U_mf_exp']:.6f}\,\text{{m/s}}\right) \cdot \left({self.rho_f:.1f}\,\text{{kg/m}}^3\right)}}{{{self.mu_f:.4e}\,\text{{Pa}}\cdot\text{{s}}}}",
            rf"\text{{Re}}_{{mf,\text{{exp}}}} = {s['Re_mf_exp']:.4f}",
        )
        add_3stage_equation(
            doc,
            f"• Κριτήριο Romero & Johanson ({s['fluid_type']}):",
            r"K_{RJ} = \text{Fr}_{mf} \cdot \text{Re}_{mf,\text{exp}} \cdot \frac{\rho_s - \rho_f}{\rho_f} \cdot \frac{L_0}{D}",
            rf"K_{{RJ}} = {s['Fr_mf']:.5f} \cdot {s['Re_mf_exp']:.4f} \cdot \frac{{{self.rho_s:.1f} - {self.rho_f:.1f}}}{{{self.rho_f:.1f}}} \cdot \frac{{{self.L0:.4f}}}{{{self.D:.4f}}}",
            rf"K_{{RJ}} = {s['K_rj']:.3f}",
        )

    def generate_docx(self) -> io.BytesIO:
        """Δημιουργεί το Word αποκλειστικά με μετρήσεις, αναλυτικούς υπολογισμούς, διαγράμματα και παράρτημα."""
        doc = create_lab_document("ΕΡΓΑΣΤΗΡΙΑΚΗ ΑΣΚΗΣΗ 3: ΡΕΥΣΤΟΣΤΕΡΕΑ ΚΛΙΝΗ")
        caps = ReportCaptions()

        # 1. Πίνακες Πειραματικών Μετρήσεων
        add_formatted_heading(doc, "1. Πειραματικές Μετρήσεις", level=1)
        if not self.sieve_df.empty:
            s_out = pd.DataFrame({
                "Άνοιγμα Κοσκίνου (mm)": self.sieve_df["Άνοιγμα Κοσκίνου (mm)"].map(lambda v: f"{v:.3f}"),
                "Μάζα Συγκρατηθέντος (g)": self.sieve_df["Μάζα Συγκρατηθέντος (g)"].map(lambda v: f"{v:.2f}"),
                "Κλάσμα Μάζας x_i (-)": self.sieve_df["Κλάσμα Μάζας x_i (-)"].map(lambda v: f"{v:.4f}"),
                "Αθροιστικό Διερχόμενο (%)": self.sieve_df["Αθροιστικό Διερχόμενο (%)"].map(lambda v: f"{v:.2f}"),
            })
            caps.table(doc, "Κοκκομετρική ανάλυση (κοσκίνιση)")
            add_styled_table(doc, s_out, font_size=8)

        m_in = self.results_df[["Α/Α", "Παροχή Q (L/h)", "h1 (mm)", "h2 (mm)", "Δh (mm)", "Ύψος L (cm)"]].copy()
        caps.table(doc, "Πειραματικές μετρήσεις ρευστοποίησης")
        add_styled_table(doc, m_in, font_size=8)

        # 2. Αναλυτικοί Υπολογισμοί
        add_formatted_heading(doc, "2. Αναλυτικοί Υπολογισμοί", level=1)
        self._format_full_derivations(doc)

        # 3. Διαγράμματα
        add_formatted_heading(doc, "3. Διαγράμματα", level=1)
        fig_main, fig_sieve = self.generate_plots(show_title=False)
        if fig_main is not None:
            buf1 = io.BytesIO()
            fig_main.savefig(buf1, format="png", dpi=300, bbox_inches="tight")
            plt.close(fig_main)
            buf1.seek(0)
            doc.add_picture(buf1, width=Inches(6.0))
            caps.figure(doc, r"Πτώση πίεσης και ύψος κλίνης συναρτήσει της επιφανειακής ταχύτητας")
        if fig_sieve is not None:
            buf2 = io.BytesIO()
            fig_sieve.savefig(buf2, format="png", dpi=300, bbox_inches="tight")
            plt.close(fig_sieve)
            buf2.seek(0)
            doc.add_picture(buf2, width=Inches(5.8))
            caps.figure(doc, "Καμπύλη κοκκομετρικής ανάλυσης")

        # 4. Συγκεντρωτικός Πίνακας Αποτελεσμάτων
        add_formatted_heading(doc, "4. Συγκεντρωτικός Πίνακας Αποτελεσμάτων", level=1)
        res_out = pd.DataFrame({
            "Α/Α": self.results_df["Α/Α"],
            "Παροχή Q (L/h)": self.results_df["Παροχή Q (L/h)"].map(lambda v: f"{v:.1f}"),
            "U₀ (m/s)": self.results_df["U₀ (m/s)"].map(lambda v: f"{v:.5f}"),
            "ΔP_πειρ (Pa)": self.results_df["ΔP_πειρ (Pa)"].map(lambda v: f"{v:.2f}"),
            "Ύψος L (cm)": self.results_df["Ύψος L (cm)"].map(lambda v: f"{v:.2f}"),
            "Πορώδες ε (-)": self.results_df["Πορώδες ε (-)"].map(lambda v: f"{v:.4f}"),
            "Καθεστώς": self.results_df["Καθεστώς"],
        })
        caps.table(doc, "Συγκεντρωτικά αποτελέσματα ρευστοποίησης")
        add_styled_table(doc, res_out, font_size=8)

        # Παράρτημα: Αναλυτικές πράξεις για τα υπόλοιπα σημεία παροχής
        doc.add_page_break()
        add_formatted_heading(doc, "Παράρτημα: Αναλυτικοί Υπολογισμοί Υπολοίπων Μετρήσεων Παροχής", level=1)
        for _, r in self.results_df.iloc[1:].iterrows():
            self._format_point_steps(doc, r)

        out_buf = io.BytesIO()
        doc.save(out_buf)
        out_buf.seek(0)
        return out_buf

    def validate_physical_bounds(self) -> list[str]:
        """Ελέγχει φυσικά όρια συσκευής/υλικών και ασυνέπειες μετρήσεων."""
        warnings: list[str] = []
        if not self.sieve_raw.empty:
            warnings.extend(validate_dataframe_bounds(self.sieve_raw, table_name="Ανάλυση Κοσκίνισης"))
        if not self.meas_raw.empty:
            warnings.extend(validate_dataframe_bounds(self.meas_raw, table_name="Πειραματικές Μετρήσεις"))
        if self.rho_s <= self.rho_f:
            warnings.append("Η πυκνότητα στερεών ρ_s πρέπει να είναι μεγαλύτερη από τη ρ_f.")
        if not self.results_df.empty:
            if (self.results_df["Ύψος L (cm)"] < self.L0_cm - 0.5).any():
                warnings.append("Εντοπίστηκε ύψος κλίνης L μικρότερο από το αρχικό L₀.")
            if (self.results_df["Δh (mm)"] < 0).any():
                warnings.append("Εντοπίστηκε αρνητική διαφορά στάθμης Δh.")
        if self.summary and self.summary.get("U_mf_exp", 0.0) <= 0:
            warnings.append("Η πειραματική ταχύτητα ελάχιστης ρευστοποίησης U_mf,exp είναι μη θετική.")
        return warnings

    def get_summary_for_ai(self) -> dict:
        """Επιστρέφει καθαρό λεξικό σύνοψης αποτελεσμάτων για τον AI reviewer."""
        if not self.summary:
            return {"lab": "Άσκηση 3: Ρευστοστερεά Κλίνη"}
        s = self.summary
        return {
            "lab": "Άσκηση 3: Ρευστοστερεά Κλίνη",
            "d_pm_mm": round(float(s["d_pm_mm"]), 4),
            "eps0": round(float(s["eps0"]), 4),
            "dP_th_Pa": round(float(s["dP_th"]), 2),
            "dP_plateau_exp_Pa": round(float(s["dP_plateau_exp"]), 2),
            "U_mf_exp_ms": round(float(s["U_mf_exp"]), 6),
            "U_mf_ergun_ms": round(float(s["U_mf_ergun"]), 6),
            "U_mf_wen_yu_ms": round(float(s["U_mf_wy"]), 6),
            "Umf_err_ergun_pct": round(float(s["Umf_err_ergun_pct"]), 2),
            "Ar": round(float(s["Ar"]), 2),
            "K_rj": round(float(s["K_rj"]), 3),
            "fluid_type": s["fluid_type"],
        }