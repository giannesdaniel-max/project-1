"""Regression tests for config parsing, sample-data runs, and input limits."""

from __future__ import annotations

import inspect
import io
import logging
import re
import zipfile
from pathlib import Path

import pandas as pd
import pytest

from labs.lab2_boiling_condensation import BoilingCondensationLab
from labs.lab3_fluidized_bed import FluidizedBedFinalReport
from labs.lab5_heat_exchanger import HeatExchangerFinalReport
from labs.lab6_fluid_pumps import Lab6FluidPumps
from labs.lab7_heat_transfer import HeatTransferFinalReport
from utils.docx_helpers import _table_cell_text, add_styled_table, create_lab_document
from utils.security import enforce_dataframe_row_limit
from views.lab2_ui import _sample_boil_df, _sample_sat_df, parse_chf_pressures
from views.lab3_ui import _sample_meas_df, _sample_sieve_df
from views.lab5_ui import _sample_steady_df, _sample_trans_df
from views.lab6_ui import _sample_datasets
from views.lab7_ui import _sample_lab7_df, measurement_step_latex

ROOT = Path(__file__).resolve().parents[1]


def _docx_text_nodes(buf: io.BytesIO) -> list[str]:
    buf.seek(0)
    with zipfile.ZipFile(buf) as archive:
        xml = archive.read("word/document.xml").decode("utf-8")
    return re.findall(r"<w:t[^>]*>([^<]*)</w:t>", xml) + re.findall(
        r"<m:t[^>]*>([^<]*)</m:t>", xml
    )


def _lab2_kwargs(boil_df: pd.DataFrame, sat_df: pd.DataFrame | None = None) -> dict:
    return {
        "eq_data": {
            "p_gauge_kpa": -15.0,
            "t_liquid_c": 23.0,
            "t_vapor_c": 23.0,
            "p_barom_hpa": 1022.0,
            "q_first_bubble_w": 31.0,
            "q_film_boiling_w": 301.0,
        },
        "boiling_df": boil_df,
        "p1_gauge_kpa": 30.0,
        "q_crit_watt": 300.0,
        "sat_df": _sample_sat_df() if sat_df is None else sat_df,
        "cond_data": {
            "p_gauge_kpa": 19.0,
            "q_watt": 250.0,
            "t_in_w": 17.0,
            "t_out_w": 31.0,
            "t_vapor": 36.0,
            "t_liquid": 36.0,
            "m_w_gs": 4.0,
        },
        "chf_pressures_kpa": [60.0, 100.0, 140.0, 180.0, 240.0, 300.0],
    }


def _lab3_constants() -> dict:
    return {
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


def _lab5_constants() -> dict:
    return {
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


def _lab7_constants() -> dict:
    return {
        "D_mm": 15.8,
        "L_mm": 62.5,
        "R_ohm": 66.0,
        "p_amb": 101325.0,
        "rep_meas_num": 1,
    }


def _lab6_from_frames(**overrides) -> Lab6FluidPumps:
    data = _sample_datasets()
    data.update(overrides)
    return Lab6FluidPumps(
        calib_df=data["calib"],
        losses_df=data["losses"],
        rotameter_ref_reading=31.0,
        orifice_ref_ma=10.6,
        pump1_df=data["pump1"],
        parallel_df=data["parallel"],
        series_df=data["series"],
        p_cav_bar=-0.80,
        diaphragm_df=data["diaphragm"],
        gear_df=data["gear"],
    )


def _repeat(df: pd.DataFrame, n: int) -> pd.DataFrame:
    return pd.concat([df.iloc[[0]]] * n, ignore_index=True)


def test_gitignore_excludes_streamlit_secrets():
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".streamlit/secrets.toml" in ignored


def test_devcontainer_keeps_streamlit_cors_and_xsrf_enabled():
    raw = (ROOT / ".devcontainer" / "devcontainer.json").read_text(encoding="utf-8")
    assert "streamlit run app.py" in raw
    assert "--server.enableCORS false" not in raw
    assert "--server.enableXsrfProtection false" not in raw


def test_config_toml_is_utf8_without_bom():
    raw = (ROOT / ".streamlit" / "config.toml").read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8")
    assert not text.startswith("\ufeff")

    import tomllib

    parsed = tomllib.loads(text)
    assert parsed["server"]["enableXsrfProtection"] is True
    assert parsed["server"]["enableCORS"] is True
    assert parsed["server"]["maxUploadSize"] == 5
    assert parsed["client"]["showErrorDetails"] is False
    assert parsed["browser"]["gatherUsageStats"] is False
    assert parsed["theme"]["primaryColor"] == "#053F67"
    assert parsed["theme"]["backgroundColor"] == "#FBFBFB"
    assert parsed["theme"]["secondaryBackgroundColor"] == "#F0F1F4"
    assert parsed["theme"]["textColor"] == "#2A2A2A"
    assert parsed["theme"]["font"] == "sans serif"


def test_streamlit_parses_config_without_toml_error(caplog, monkeypatch):
    from streamlit.config import get_config_options, get_option

    monkeypatch.chdir(ROOT)
    with caplog.at_level(logging.ERROR, logger="streamlit.config"):
        get_config_options(force_reparse=True)

    assert "Error parsing config toml" not in caplog.text
    assert "TOMLDecodeError" not in caplog.text
    assert get_option("browser.gatherUsageStats") is False
    assert get_option("server.enableXsrfProtection") is True
    assert get_option("server.maxUploadSize") == 5
    assert get_option("theme.primaryColor") == "#053F67"
    assert get_option("theme.font") == "sans serif"


def test_requirements_are_utf8_with_unchanged_pins():
    raw = (ROOT / "requirements.txt").read_bytes()
    assert not raw.startswith((b"\xff\xfe", b"\xfe\xff"))
    text = raw.decode("utf-8")
    assert "\x00" not in text

    required_packages = {
        "altair",
        "google-genai",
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


def test_launch_json_has_the_correct_filename():
    vscode = ROOT / ".vscode"
    assert (vscode / "launch.json").is_file()
    assert not (vscode / "lauch.json").exists()


def test_chf_invalid_tokens_are_reported_and_valid_ones_kept():
    values, skipped = parse_chf_pressures("60, abc, 100, , foo")
    assert values == [60.0, 100.0]
    assert skipped == ["abc", "foo"]

    sample, sample_skipped = parse_chf_pressures(
        "60.0, 100.0, 140.0, 180.0, 240.0, 300.0"
    )
    assert sample_skipped == []
    assert sample == [60.0, 100.0, 140.0, 180.0, 240.0, 300.0]


@pytest.mark.parametrize(
    "module_name",
    ["views.lab2_ui", "views.lab3_ui", "views.lab5_ui", "views.lab7_ui"],
)
def test_lab_uis_catch_calculation_errors(module_name):
    import importlib

    module = importlib.import_module(module_name)
    source = inspect.getsource(module.render)
    assert "except _CALC_ERRORS" in source
    assert "Σφάλμα κατά την επεξεργασία των δεδομένων" in source


def test_lab2_sample_data_runs_and_exports():
    lab = BoilingCondensationLab(**_lab2_kwargs(_sample_boil_df()))
    assert not lab.boiling_res_df.empty
    assert not lab.chf_vs_p_df.empty
    assert round(lab.eq_res["p_abs"], 6) == 87.2
    assert round(lab.chf_res["q_crit_exp_kW_m2"], 6) == 166.666667
    assert round(lab.cond_res["u_overall"], 6) == 697.538057
    assert lab.generate_docx().getbuffer().nbytes > 1000


def test_lab3_sample_data_runs_and_exports():
    report = FluidizedBedFinalReport(
        _lab3_constants(), _sample_sieve_df(), _sample_meas_df()
    )
    results = report.calculate()
    assert not results.empty
    assert round(report.summary["U_mf_exp"], 8) == 0.01326291
    assert round(report.summary["U_mf_ergun"], 8) == 0.00160703
    assert round(report.summary["dP_th"], 4) == 1200.525
    assert report.generate_docx().getbuffer().nbytes > 1000


def test_lab5_sample_data_runs_and_exports():
    report = HeatExchangerFinalReport(
        _lab5_constants(), _sample_trans_df(), _sample_steady_df()
    )
    results = report.calculate()
    assert not results.empty
    assert round(report.summary["Utot_exp"], 6) == 179.940298
    assert round(report.summary["Qh_W"], 4) == 3904.3222
    assert report.summary["t_ss"] == 10.0
    assert report.generate_docx().getbuffer().nbytes > 1000


def test_lab6_sample_data_runs_and_exports():
    lab = _lab6_from_frames()
    assert not lab.calib_res_df.empty
    assert not lab.diaphragm_res_df.empty
    assert round(lab.station_a_flow_check["Q_rep_Ls"], 6) == 1.239086
    assert round(lab.darcy_summary["f_D_exp"], 8) == 0.01156601
    assert round(lab.gear_vd_cm3_rev, 4) == 57.4824
    assert lab.generate_docx().getbuffer().nbytes > 1000


def test_lab7_sample_ui_steps_and_report_do_not_crash():
    report = HeatTransferFinalReport(_lab7_constants(), _sample_lab7_df())
    results = report.calculate()
    assert len(results) == 8
    assert round(report.summary["h_exp_mean"], 6) == 104.891678
    assert round(report.summary["h_th_mean"], 6) == 94.116525
    docx = report.generate_docx()
    assert docx.getbuffer().nbytes > 1000

    for _, row in results.iterrows():
        expressions = measurement_step_latex(report, row)
        assert len(expressions) == 7
        assert f"{row['Q (W)']:.3f}" in expressions[0]
        assert f"{row['h_θεωρ (W/m² °C)']:.3f}" in expressions[-1]

    ui_source = inspect.getsource(
        __import__("views.lab7_ui", fromlist=["render"]).render
    )
    assert "_format_measurement_steps" not in ui_source
    signature = inspect.signature(HeatTransferFinalReport._format_measurement_steps)
    assert "doc" in signature.parameters
    with pytest.raises(TypeError):
        report._format_measurement_steps(results.iloc[0])


def test_styled_table_renders_nan_as_dash():
    assert _table_cell_text(float("nan")) == "—"
    assert _table_cell_text("nan") == "—"
    assert _table_cell_text(16.0) == "16.0"

    doc = create_lab_document("Δοκιμή")
    add_styled_table(
        doc,
        pd.DataFrame({"E_rot": [float("nan"), 16.0], "Q2": [pd.NA, 1.5]}),
    )
    buffer = io.BytesIO()
    doc.save(buffer)
    nodes = _docx_text_nodes(buffer)
    assert not any(node.strip().lower() == "nan" for node in nodes)
    assert "—" in nodes
    assert "16.0" in nodes


def test_lab6_sample_docx_has_no_raw_nan_cells():
    lab = _lab6_from_frames()
    nodes = _docx_text_nodes(lab.generate_docx())
    raw_nan = [node for node in nodes if node.strip().lower() == "nan"]
    assert raw_nan == []
    assert "—" in nodes
    assert any(pd.isna(value) for value in lab.calib_res_df["E_rot"])
    assert any(pd.isna(value) for value in lab.diaphragm_res_df["Q2_Lmin"])


def test_row_limit_helper_blocks_only_above_fifty_rows():
    enforce_dataframe_row_limit(pd.DataFrame({"a": range(50)}), table_name="Όριο")
    enforce_dataframe_row_limit(pd.DataFrame(), table_name="Κενό")
    with pytest.raises(ValueError, match="Υπέρβαση ορίου γραμμών"):
        enforce_dataframe_row_limit(pd.DataFrame({"a": range(51)}), table_name="Όριο")


def test_lab2_allows_fifty_rows_and_blocks_fifty_one():
    allowed = BoilingCondensationLab(**_lab2_kwargs(_repeat(_sample_boil_df(), 50)))
    assert len(allowed.boiling_res_df) == 50

    with pytest.raises(ValueError, match="Πίνακας Βρασμού"):
        BoilingCondensationLab(**_lab2_kwargs(_repeat(_sample_boil_df(), 51)))


def test_lab3_blocks_oversized_measurement_table():
    report = FluidizedBedFinalReport(
        _lab3_constants(), _sample_sieve_df(), _repeat(_sample_meas_df(), 51)
    )
    with pytest.raises(ValueError, match="Πειραματικές Μετρήσεις"):
        report.calculate()


def test_lab5_blocks_oversized_transient_table():
    report = HeatExchangerFinalReport(
        _lab5_constants(), _repeat(_sample_trans_df(), 51), _sample_steady_df()
    )
    with pytest.raises(ValueError, match="Μεταβατική Κατάσταση"):
        report.calculate()


def test_lab6_blocks_oversized_calibration_table():
    with pytest.raises(ValueError, match="Βαθμονόμηση"):
        _lab6_from_frames(calib=_repeat(_sample_datasets()["calib"], 51))


def test_lab7_blocks_oversized_measurement_table():
    report = HeatTransferFinalReport(
        _lab7_constants(), _repeat(_sample_lab7_df(), 51)
    )
    with pytest.raises(ValueError, match="Πειραματικές Μετρήσεις"):
        report.calculate()
