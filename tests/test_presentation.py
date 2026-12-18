"""Presentation checks: theme, emoji-free UI, Word captions, and chart notation."""

from __future__ import annotations

import inspect
import re
from pathlib import Path

import matplotlib.axes
import matplotlib.pyplot as plt
import pytest
from docx import Document
from docx.oxml.ns import qn

from labs.lab2_boiling_condensation import BoilingCondensationLab
from labs.lab3_fluidized_bed import FluidizedBedFinalReport
from labs.lab5_heat_exchanger import HeatExchangerFinalReport
from labs.lab6_fluid_pumps import Lab6FluidPumps
from labs.lab7_heat_transfer import HeatTransferFinalReport
from tests.test_reliability import (
    _lab2_kwargs,
    _lab3_constants,
    _lab5_constants,
    _lab6_from_frames,
    _lab7_constants,
)
from views.lab2_ui import _sample_boil_df
from views.lab3_ui import _sample_meas_df, _sample_sieve_df
from views.lab5_ui import _sample_steady_df, _sample_trans_df
from views.lab6_ui import _sample_datasets, lab6_from_inputs
from views.lab7_ui import _sample_lab7_df

ROOT = Path(__file__).resolve().parents[1]
_EMOJI = re.compile(
    "["
    "\U0001F300-\U0001FAFF"
    "\u2600-\u27BF"
    "\u2190-\u21FF"
    "\u2B00-\u2BFF"
    "\uFE0F"
    "]+"
)


def _outside_mathtext(text: str) -> str:
    return re.sub(r"\$[^$]*\$", "", text)


def _axis_texts(fig) -> list[str]:
    collected: list[str] = []
    figures = fig if isinstance(fig, tuple) else (fig,)
    for item in figures:
        if item is None:
            continue
        for axis in item.axes:
            collected.extend([axis.get_xlabel(), axis.get_ylabel(), axis.get_title()])
            legend = axis.get_legend()
            if legend is not None:
                collected.extend(text.get_text() for text in legend.get_texts())
            collected.extend(text.get_text() for text in axis.texts)
    return collected


def _sample_reports():
    lab2 = BoilingCondensationLab(**_lab2_kwargs(_sample_boil_df()))
    lab3 = FluidizedBedFinalReport(_lab3_constants(), _sample_sieve_df(), _sample_meas_df())
    lab3.calculate()
    lab5 = HeatExchangerFinalReport(_lab5_constants(), _sample_trans_df(), _sample_steady_df())
    lab5.calculate()
    lab6 = _lab6_from_frames()
    lab7 = HeatTransferFinalReport(_lab7_constants(), _sample_lab7_df())
    lab7.calculate()
    return {
        "lab2": (lab2, [lab2.plot_boiling_curve, lab2.plot_htc_curve, lab2.plot_chf_vs_pressure, lab2.plot_saturation_curve]),
        "lab3": (lab3, [lab3.generate_plots]),
        "lab5": (lab5, [lab5.generate_plots]),
        "lab6": (
            lab6,
            [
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
            ],
        ),
        "lab7": (lab7, [lab7.generate_plots]),
    }


def _body_items(document: Document):
    items = []
    for child in document.element.body:
        if child.tag == qn("w:p"):
            text = "".join(node.text or "" for node in child.iter(qn("w:t")))
            has_drawing = any(node.tag == qn("w:drawing") for node in child.iter())
            items.append(("p", text, has_drawing))
        elif child.tag == qn("w:tbl"):
            items.append(("tbl", "", False))
    return items


def test_ui_files_have_no_emoji_or_arrows():
    paths = [ROOT / "app.py", *sorted((ROOT / "views").glob("*.py"))]
    offenders = []
    for path in paths:
        for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if _EMOJI.search(line):
                offenders.append(f"{path.name}:{line_no}")
    assert offenders == []


def test_chart_labels_use_mathtext_for_subscripts_and_exponents():
    for name, (report, plotters) in _sample_reports().items():
        for plotter in plotters:
            figure = plotter()
            for label in _axis_texts(figure):
                plain = _outside_mathtext(label)
                assert "_" not in plain and "^" not in plain, f"{name}: {label}"
            figures = figure if isinstance(figure, tuple) else (figure,)
            for item in figures:
                if item is not None:
                    plt.close(item)
        del report


def test_word_exports_caption_tables_above_and_figures_below_without_image_titles():
    recorded: list[str] = []
    original = matplotlib.axes.Axes.set_title

    def _record_title(self, label, *args, **kwargs):
        recorded.append(str(label))
        return original(self, label, *args, **kwargs)

    matplotlib.axes.Axes.set_title = _record_title
    try:
        table_total = 0
        figure_total = 0
        for name, (report, _) in _sample_reports().items():
            recorded.clear()
            document = Document(report.generate_docx())
            assert recorded == [], f"{name} drew a title on a Word chart: {recorded}"
            items = _body_items(document)
            tables = [text for kind, text, _ in items if kind == "p" and text.startswith("Πίνακας ")]
            figures = [text for kind, text, _ in items if kind == "p" and text.startswith("Διάγραμμα ")]
            assert tables and tables[0].startswith("Πίνακας 1:")
            assert figures and figures[0].startswith("Διάγραμμα 1:")
            assert [text.split(":", 1)[0] for text in tables] == [f"Πίνακας {i}" for i in range(1, len(tables) + 1)]
            assert [text.split(":", 1)[0] for text in figures] == [f"Διάγραμμα {i}" for i in range(1, len(figures) + 1)]
            for index, (kind, text, drawing) in enumerate(items):
                if text.startswith("Πίνακας "):
                    assert items[index + 1][0] == "tbl"
                if text.startswith("Διάγραμμα "):
                    assert items[index - 1][2] is True
            table_total += len(tables)
            figure_total += len(figures)
        assert table_total == 22
        assert figure_total == 19
    finally:
        matplotlib.axes.Axes.set_title = original
        plt.close("all")


def test_lab6_calculate_button_uses_a_stored_snapshot():
    source = inspect.getsource(__import__("views.lab6_ui", fromlist=["render"]).render)
    assert "Εκτέλεση Υπολογισμών (Άσκηση 6)" in source
    assert 'st.session_state["lab6_calc_inputs"]' in source
    data = _sample_datasets()
    snap = {
        "calib": data["calib"],
        "losses": data["losses"],
        "pump1": data["pump1"],
        "parallel": data["parallel"],
        "series": data["series"],
        "diaphragm": data["diaphragm"],
        "gear": data["gear"],
        "rot_ref": 31.0,
        "orifice_ref_ma": 10.6,
        "k_elbow_lit": 0.74,
        "p_cav_bar": -0.80,
        "q1_max_lmin": 16.0,
        "q2_max_lmin": 21.2,
        "z_tank_m": -1.07,
        "dz_pump_m": 0.59,
        "gear_q_max": 10.8,
        "gear_vd_in": 0.0,
        "t_amb_c": 20.0,
        "p_atm_pa": 101325.0,
        "pipe_d_mm": 12.7,
        "pipe_l_89_m": 1.87,
        "rho_water": 998.2,
        "mu_oil_pas": 0.40,
    }
    clicked = lab6_from_inputs(snap)
    direct = _lab6_from_frames()
    assert isinstance(clicked, Lab6FluidPumps)
    assert clicked.station_a_flow_check["Q_rep_Ls"] == pytest.approx(direct.station_a_flow_check["Q_rep_Ls"])
    assert clicked.darcy_summary["f_D_exp"] == pytest.approx(direct.darcy_summary["f_D_exp"])
    assert clicked.gear_vd_cm3_rev == pytest.approx(direct.gear_vd_cm3_rev)
    assert round(clicked.station_a_flow_check["Q_rep_Ls"], 6) == 1.239086
