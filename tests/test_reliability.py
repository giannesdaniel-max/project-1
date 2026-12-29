"""Regression tests for the no-ai reliability fixes."""

from __future__ import annotations

import json
import math
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from docx import Document

from labs.lab2_boiling_condensation import BoilingCondensationLab
from labs.lab3_fluidized_bed import FluidizedBedFinalReport
from labs.lab5_heat_exchanger import HeatExchangerFinalReport
from labs.lab6_fluid_pumps import Lab6FluidPumps
from labs.lab7_heat_transfer import HeatTransferFinalReport
from utils.docx_helpers import _format_table_cell
from utils.security import dataframe_row_limit_errors
from views.lab2_ui import _parse_chf_pressures, _sample_boil_df, _sample_sat_df
from views.lab3_ui import _sample_meas_df, _sample_sieve_df
from views.lab5_ui import _sample_steady_df, _sample_trans_df
from views.lab6_ui import _sample_datasets
from views.lab7_ui import _format_measurement_steps_text, _sample_lab7_df

ROOT = Path(__file__).resolve().parents[1]

LAB2_EQ = {
    "p_gauge_kpa": -15.0,
    "t_liquid_c": 23.0,
    "t_vapor_c": 23.0,
    "p_barom_hpa": 1022.0,
    "q_first_bubble_w": 31.0,
    "q_film_boiling_w": 301.0,
}
LAB2_COND = {
    "p_gauge_kpa": 19.0,
    "q_watt": 250.0,
    "t_in_w": 17.0,
    "t_out_w": 31.0,
    "t_vapor": 36.0,
    "t_liquid": 36.0,
    "m_w_gs": 4.0,
}
LAB2_CHF = [60.0, 100.0, 140.0, 180.0, 240.0, 300.0]
LAB3_CONST = {
    "D_cm": 5.0,
    "L0_cm": 12.5,
    "m_s_g": 400.0,
    "rho_s": 2500.0,
    "phi_s": 1.0,
    "rho_f": 998.2,
    "mu_f_mPas": 1.002,
    "rho_man": 13600.0,
    "submerged_man": True,
    "dp_override_mm": 0.0,
    "g": 9.81,
}
LAB5_CONST = {
    "Ds_cm": 15.4,
    "B_cm": 16.5,
    "n_baffle_spaces": 6,
    "PT_cm": 1.847,
    "dti_cm": 1.02,
    "dto_cm": 1.27,
    "k_wall_imp": 15.0,
    "pitch_type": "Τριγωνική (Triangular)",
    "n1": 4,
    "L1_cm": 193.0,
    "n2": 5,
    "L2_cm": 184.0,
    "n3": 6,
    "L3_cm": 177.0,
    "rep_meas_num": 1,
}
LAB7_CONST = {
    "D_mm": 15.8,
    "L_mm": 62.5,
    "R_ohm": 66.0,
    "p_amb": 101325.0,
    "rep_meas_num": 1,
}


def _lab2(boil=None, sat=None) -> BoilingCondensationLab:
    return BoilingCondensationLab(
        eq_data=LAB2_EQ,
        boiling_df=_sample_boil_df() if boil is None else boil,
        p1_gauge_kpa=30.0,
        q_crit_watt=300.0,
        sat_df=_sample_sat_df() if sat is None else sat,
        cond_data=LAB2_COND,
        chf_pressures_kpa=LAB2_CHF,
    )


def _lab6(data=None) -> Lab6FluidPumps:
    data = _sample_datasets() if data is None else data
    return Lab6FluidPumps(
        calib_df=data["calib"],
        losses_df=data["losses"],
        rotameter_ref_reading=31.0,
        orifice_ref_ma=10.6,
        k_elbow_lit=0.74,
        pump1_df=data["pump1"],
        parallel_df=data["parallel"],
        series_df=data["series"],
        p_cav_bar=-0.80,
        q1_max_lmin=16.0,
        q2_max_lmin=21.2,
        z_tank_m=-1.07,
        dz_pump_m=0.59,
        diaphragm_df=data["diaphragm"],
        gear_df=data["gear"],
        gear_q_max_lmin=10.8,
        gear_vd_cm3_rev=None,
        t_amb_c=20.0,
        p_atm_pa=101325.0,
        pipe_d_m=12.7 / 1000.0,
        pipe_l_89_m=1.87,
        rho_water=998.2,
        mu_oil_pas=0.40,
    )


def _repeat(df: pd.DataFrame, n_rows: int) -> pd.DataFrame:
    copies = (n_rows + len(df) - 1) // len(df)
    return pd.concat([df] * copies, ignore_index=True).iloc[:n_rows].reset_index(drop=True)


def test_gitignore_excludes_streamlit_secrets():
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".streamlit/secrets.toml" in ignored


def test_config_toml_is_utf8_without_bom_and_parses():
    raw = (ROOT / ".streamlit" / "config.toml").read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    data = tomllib.loads(raw.decode("utf-8"))
    assert data["client"]["showErrorDetails"] is False
    assert data["browser"]["gatherUsageStats"] is False
    assert data["server"]["enableXsrfProtection"] is True
    assert data["server"]["enableCORS"] is True
    assert data["server"]["maxUploadSize"] == 5
    assert data["theme"]["primaryColor"] == "#053F67"
    assert data["theme"]["backgroundColor"] == "#FBFBFB"
    assert data["theme"]["secondaryBackgroundColor"] == "#F0F1F4"
    assert data["theme"]["textColor"] == "#2A2A2A"
    assert data["theme"]["font"] == "sans serif"


def test_streamlit_loads_config_without_toml_error():
    proc = subprocess.run(
        [sys.executable, "-m", "streamlit", "config", "show"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    combined = proc.stdout + proc.stderr
    assert proc.returncode == 0, combined
    assert "TOMLDecodeError" not in combined
    assert "Error parsing config" not in combined
    assert "showErrorDetails" in combined


def test_requirements_are_utf8_with_unchanged_pins():
    raw = (ROOT / "requirements.txt").read_bytes()
    assert not raw.startswith((b"\xff\xfe", b"\xfe\xff"))
    assert not raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8")
    assert "\x00" not in text

    required_packages = {
        "altair",
        "matplotlib",
        "numpy",
        "pandas",
        "python-docx",
        "streamlit",
    }
    pin_re = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==([^\s=]+)$")
    found: dict[str, str] = {}
    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        match = pin_re.fullmatch(line)
        assert match is not None, f"requirements.txt:{line_no} is not pinned as name==version: {raw_line}"
        name, version = match.group(1), match.group(2)
        key = name.lower()
        assert key not in found, f"duplicate requirement for {name}"
        found[key] = version

    missing = sorted(required_packages - set(found))
    assert missing == [], f"missing core packages: {missing}"
    assert "google-genai" not in found


def test_vscode_launch_json_name():
    assert (ROOT / ".vscode" / "launch.json").is_file()
    assert not (ROOT / ".vscode" / "lauch.json").exists()
    json.loads((ROOT / ".vscode" / "launch.json").read_text(encoding="utf-8"))


def test_chf_invalid_tokens_are_reported_and_valid_ones_kept():
    pressures, skipped = _parse_chf_pressures("60, abc, 100.5, , --, 140")
    assert pressures == [60.0, 100.5, 140.0]
    assert skipped == ["abc", "--"]
    pressures, skipped = _parse_chf_pressures("60.0, 100.0, 140.0")
    assert skipped == []
    assert pressures == [60.0, 100.0, 140.0]


def test_row_limit_blocks_51_and_allows_50():
    small = pd.DataFrame({"x": [1.0, 2.0]})
    assert dataframe_row_limit_errors([(small, "Πίνακας"), (None, "Κενό")]) == []

    df50 = _repeat(_sample_lab7_df(), 50)
    df51 = _repeat(_sample_lab7_df(), 51)
    assert dataframe_row_limit_errors([(df50, "Πειραματικές Μετρήσεις")]) == []
    errors = dataframe_row_limit_errors([(df51, "Πειραματικές Μετρήσεις")])
    assert len(errors) == 1
    assert "Υπέρβαση ορίου γραμμών (51 > 50)" in errors[0]
    assert "Οι υπολογισμοί δεν εκτελέστηκαν" in errors[0]

    report50 = HeatTransferFinalReport(LAB7_CONST, df50)
    assert not report50.calculate().empty
    with pytest.raises(ValueError, match="Υπέρβαση ορίου γραμμών"):
        HeatTransferFinalReport(LAB7_CONST, df51)

    with pytest.raises(ValueError, match="Πίνακας Βρασμού"):
        _lab2(boil=_repeat(_sample_boil_df(), 51))
    with pytest.raises(ValueError, match="Ανάλυση Κοσκίνισης"):
        FluidizedBedFinalReport(LAB3_CONST, _repeat(_sample_sieve_df(), 51), _sample_meas_df())
    with pytest.raises(ValueError, match="Μεταβατική Κατάσταση"):
        HeatExchangerFinalReport(LAB5_CONST, _repeat(_sample_trans_df(), 51), _sample_steady_df())

    data = _sample_datasets()
    data["diaphragm"] = _repeat(data["diaphragm"], 51)
    with pytest.raises(ValueError, match="Διαφραγματική"):
        _lab6(data)


def test_all_labs_run_sample_data_and_export_docx():
    lab2 = _lab2()
    assert math.isfinite(lab2.eq_res["p_abs"])
    assert math.isfinite(lab2.chf_res["q_crit_exp_kW_m2"])
    assert lab2.generate_docx().getvalue()[:2] == b"PK"

    lab3 = FluidizedBedFinalReport(LAB3_CONST, _sample_sieve_df(), _sample_meas_df())
    res3 = lab3.calculate()
    assert not res3.empty
    assert math.isfinite(lab3.summary["U_mf_exp"])
    assert lab3.generate_docx().getvalue()[:2] == b"PK"

    lab5 = HeatExchangerFinalReport(LAB5_CONST, _sample_trans_df(), _sample_steady_df())
    res5 = lab5.calculate()
    assert not res5.empty
    assert math.isfinite(lab5.summary["Utot_exp"])
    assert lab5.generate_docx().getvalue()[:2] == b"PK"

    lab6 = _lab6()
    assert math.isfinite(lab6.darcy_summary["f_D_exp"])
    assert math.isfinite(lab6.gear_vd_cm3_rev)
    assert lab6.generate_docx().getvalue()[:2] == b"PK"

    lab7 = HeatTransferFinalReport(LAB7_CONST, _sample_lab7_df())
    res7 = lab7.calculate()
    assert len(res7) == 8
    assert math.isfinite(lab7.summary["h_exp_mean"])
    other = res7[res7["Αριθμός πειράματος"] != lab7.rep_idx].iloc[0]
    steps = _format_measurement_steps_text(lab7, other)
    assert steps
    assert f"{other['Q (W)']:.3f}" in steps
    assert "nan" not in steps.lower()
    assert lab7.generate_docx().getvalue()[:2] == b"PK"

    ui_source = (ROOT / "views" / "lab7_ui.py").read_text(encoding="utf-8")
    assert "rep7._format_measurement_steps(" not in ui_source
    assert "_format_measurement_steps_text(rep7, r)" in ui_source


def test_missing_table_cells_are_not_literal_nan():
    assert _format_table_cell(float("nan")) == "—"
    assert _format_table_cell(np.float64("nan")) == "—"
    assert _format_table_cell(None) == "—"
    assert _format_table_cell("nan") == "—"
    assert _format_table_cell("NaN") == "—"
    assert _format_table_cell(12.5) == "12.5"
    assert _format_table_cell("Q₁") == "Q₁"

    lab6 = _lab6()
    doc = Document(lab6.generate_docx())
    cells = [cell.text.strip() for table in doc.tables for row in table.rows for cell in row.cells]
    assert cells
    assert not any(cell.lower() == "nan" for cell in cells)
    assert sum(cell == "—" for cell in cells) >= 4
    assert any(cell.startswith("4.9") or cell == "4.90" for cell in cells)


def _open_lab(at, number: str):
    next(b for b in at.button if b.label == f"Άνοιγμα άσκησης {number}").click().run()


def test_lab7_sample_ui_renders_results_and_download():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
    at.run()
    _open_lab(at, "7")
    next(b for b in at.button if "ενδεικτικών" in b.label).click().run()
    next(b for b in at.button if "Εκτέλεση" in b.label).click().run()

    assert not at.exception
    assert not at.error
    assert len(at.code) == 7
    assert any("Q̇ = V² / R" in (c.value or "") for c in at.code)
    assert any("Λήψη Word" in d.label for d in at.download_button)
    assert any(m.label.startswith("Μέσος h") for m in at.metric)


def test_lab2_ui_warns_when_chf_tokens_are_skipped():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
    at.run()
    _open_lab(at, "2")
    chf = next(t for t in at.text_input if "κορεσμού" in t.label)
    chf.set_value("60, nope, 100").run()
    next(b for b in at.button if "Εκτέλεση" in b.label).click().run()

    assert not at.exception
    assert any("nope" in w.value and "Παραλείφθηκαν" in w.value for w in at.warning)


def test_lab7_ui_source_keeps_word_formatter_on_the_lab_class():
    source = (ROOT / "labs" / "lab7_heat_transfer.py").read_text(encoding="utf-8")
    assert "def _format_measurement_steps(self, doc, r: pd.Series)" in source


def test_no_emoji_in_app_or_views():
    import re

    pattern = re.compile(
        "["
        "\U0001F000-\U0001FAFF"
        "\u2600-\u27BF"
        "\u2190-\u21FF"
        "\u2B00-\u2BFF"
        "\uFE0F"
        "⚗⚖"
        "]+"
    )
    paths = [ROOT / "app.py", *sorted((ROOT / "views").glob("*.py"))]
    for path in paths:
        text = path.read_text(encoding="utf-8")
        assert pattern.search(text) is None, path.name


def _outside_math(text: str) -> str:
    import re

    return re.sub(r"\$[^$]*\$", "", text)


def _figure_strings(fig) -> list[str]:
    texts = []
    for ax in fig.axes:
        texts.extend([ax.get_xlabel(), ax.get_ylabel(), ax.get_title()])
        legend = ax.get_legend()
        if legend is not None:
            texts.extend(item.get_text() for item in legend.get_texts())
        texts.extend(item.get_text() for item in ax.texts)
    return texts


def _assert_clean_figure(fig, *, titled: bool) -> None:
    import warnings

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        fig.canvas.draw()
    bad = [
        str(item.message)
        for item in caught
        if any(token in str(item.message).lower() for token in ("glyph", "font", "mathtext"))
    ]
    assert bad == []
    for text in _figure_strings(fig):
        plain = _outside_math(text)
        assert "_" not in plain and "^" not in plain, text
    titles = [ax.get_title() for ax in fig.axes]
    if titled:
        assert any(titles)
    else:
        assert titles == [""] * len(titles)


def test_chart_labels_use_mathtext_without_font_warnings():
    import matplotlib.pyplot as plt

    lab2 = _lab2()
    lab3 = FluidizedBedFinalReport(LAB3_CONST, _sample_sieve_df(), _sample_meas_df())
    lab3.calculate()
    lab5 = HeatExchangerFinalReport(LAB5_CONST, _sample_trans_df(), _sample_steady_df())
    lab5.calculate()
    lab6 = _lab6()
    lab7 = HeatTransferFinalReport(LAB7_CONST, _sample_lab7_df())
    lab7.calculate()

    singles = [
        lab2.plot_boiling_curve,
        lab2.plot_htc_curve,
        lab2.plot_chf_vs_pressure,
        lab2.plot_saturation_curve,
        lab6.plot_station_a_rotameter,
        lab6.plot_station_a_orifice,
        lab6.plot_station_a_orifice_q2,
        lab6.plot_station_a_current,
        lab6.plot_station_a_valve_b,
        lab6.plot_station_b_characteristics,
        lab6.plot_station_b_power,
        lab6.plot_station_c_diaphragm,
        lab6.plot_station_c_gear_p_vs_q,
        lab6.plot_station_c_gear_q_vs_n,
    ]
    for plot in singles:
        shown = plot(show_title=True)
        hidden = plot(show_title=False)
        _assert_clean_figure(shown, titled=True)
        _assert_clean_figure(hidden, titled=False)
        plt.close(shown)
        plt.close(hidden)

    for report in (lab3, lab5, lab7):
        shown = report.generate_plots(show_title=True)
        hidden = report.generate_plots(show_title=False)
        for fig in shown if isinstance(shown, tuple) else (shown,):
            if fig is not None:
                _assert_clean_figure(fig, titled=True)
                plt.close(fig)
        for fig in hidden if isinstance(hidden, tuple) else (hidden,):
            if fig is not None:
                _assert_clean_figure(fig, titled=False)
                plt.close(fig)


def _assert_word_captions(doc: Document) -> None:
    from docx.oxml.ns import qn
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    items = []
    for child in doc.element.body.iterchildren():
        if child.tag == qn("w:p"):
            items.append(("p", Paragraph(child, doc)))
        elif child.tag == qn("w:tbl"):
            items.append(("tbl", Table(child, doc)))

    table_no = 0
    figure_no = 0
    for index, (kind, block) in enumerate(items):
        if kind == "tbl":
            table_no += 1
            assert index > 0 and items[index - 1][0] == "p"
            caption = items[index - 1][1].text
            assert caption.startswith(f"Πίνακας {table_no}:"), caption
        if kind == "p" and block._p.xpath(".//w:drawing"):
            figure_no += 1
            assert index + 1 < len(items) and items[index + 1][0] == "p"
            caption = items[index + 1][1].text
            assert caption.startswith(f"Διάγραμμα {figure_no}:"), caption
    assert table_no >= 1
    assert figure_no >= 1


def test_word_captions_above_tables_and_below_figures():
    lab3 = FluidizedBedFinalReport(LAB3_CONST, _sample_sieve_df(), _sample_meas_df())
    lab3.calculate()
    lab5 = HeatExchangerFinalReport(LAB5_CONST, _sample_trans_df(), _sample_steady_df())
    lab5.calculate()
    lab7 = HeatTransferFinalReport(LAB7_CONST, _sample_lab7_df())
    lab7.calculate()
    documents = [
        Document(_lab2().generate_docx()),
        Document(lab3.generate_docx()),
        Document(lab5.generate_docx()),
        Document(_lab6().generate_docx()),
        Document(lab7.generate_docx()),
    ]
    for doc in documents:
        _assert_word_captions(doc)


def test_lab6_calculate_button_uses_snapshot():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=90)
    at.run()
    _open_lab(at, "6")
    next(b for b in at.button if "ενδεικτικών" in b.label).click().run()
    assert not any("Λήψη Word" in d.label for d in at.download_button)
    next(b for b in at.button if "Εκτέλεση Υπολογισμών (Άσκηση 6)" in b.label).click().run()
    assert not at.exception
    assert any("Λήψη Word" in d.label for d in at.download_button)
    assert at.session_state["lab6_calc_inputs"] is not None
