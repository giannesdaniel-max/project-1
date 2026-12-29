"""Round-trip and validation checks for saved laboratory measurement tables."""

from __future__ import annotations

import io
import json
import zipfile

import pandas as pd
import pytest

from pathlib import Path

from views.lab2_ui import _LAB2_TABLE_SPECS, _sample_boil_df, _sample_sat_df
from views.lab3_ui import _LAB3_TABLE_SPECS, _sample_meas_df, _sample_sieve_df
from views.lab6_ui import _LAB6_TABLE_SPECS, _sample_datasets
from views.lab7_ui import _LAB7_TABLE_SPECS, _sample_lab7_df
from views.ui_common import (
    SessionLoadError,
    parse_measurement_file,
    serialize_tables_csv,
    serialize_tables_json,
)


def _assert_tables_equal(actual: dict[str, pd.DataFrame], expected: dict[str, pd.DataFrame]) -> None:
    assert set(actual) == set(expected)
    for name, expected_df in expected.items():
        got = actual[name].reset_index(drop=True)
        want = expected_df.reset_index(drop=True)
        pd.testing.assert_frame_equal(got, want, check_dtype=False)


def test_json_roundtrip_preserves_lab2_tables_and_lab_key():
    tables = {"boil": _sample_boil_df(), "sat": _sample_sat_df()}
    raw = serialize_tables_json("lab2", tables)
    payload = json.loads(raw.decode("utf-8"))
    assert payload["lab"] == "lab2"
    loaded = parse_measurement_file(raw, "lab2_metriseis.json", lab_key="lab2", specs=_LAB2_TABLE_SPECS)
    _assert_tables_equal(loaded, tables)


def test_json_roundtrip_keeps_greek_headers_and_text_labels():
    tables = {"sieve": _sample_sieve_df(), "meas": _sample_meas_df()}
    raw = serialize_tables_json("lab3", tables)
    loaded = parse_measurement_file(raw, "lab3.json", lab_key="lab3", specs=_LAB3_TABLE_SPECS)
    _assert_tables_equal(loaded, tables)

    lab7 = {"meas": _sample_lab7_df()}
    loaded7 = parse_measurement_file(
        serialize_tables_json("lab7", lab7),
        "lab7.json",
        lab_key="lab7",
        specs=_LAB7_TABLE_SPECS,
    )
    _assert_tables_equal(loaded7, lab7)
    assert list(loaded7["meas"]["Σειρά Πειράματος"]) == list(lab7["meas"]["Σειρά Πειράματος"])


def test_csv_roundtrip_for_single_table_lab():
    tables = {"meas": _sample_lab7_df()}
    payload, suffix, mime = serialize_tables_csv(tables)
    assert suffix == "csv"
    assert mime == "text/csv"
    loaded = parse_measurement_file(payload, "lab7.csv", lab_key="lab7", specs=_LAB7_TABLE_SPECS)
    _assert_tables_equal(loaded, tables)


def test_zip_csv_roundtrip_preserves_lab6_nan_cells():
    tables = _sample_datasets()
    payload, suffix, mime = serialize_tables_csv(tables)
    assert suffix == "zip"
    assert mime == "application/zip"
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        assert set(archive.namelist()) == {f"{name}.csv" for name in tables}

    loaded = parse_measurement_file(payload, "lab6.zip", lab_key="lab6", specs=_LAB6_TABLE_SPECS)
    _assert_tables_equal(loaded, tables)
    assert pd.isna(loaded["calib"].loc[3, "rotameter_E"])
    assert pd.isna(loaded["diaphragm"].loc[0, "V2_lit"])


def test_json_roundtrip_preserves_lab6_nan_cells():
    tables = _sample_datasets()
    loaded = parse_measurement_file(
        serialize_tables_json("lab6", tables),
        "lab6.json",
        lab_key="lab6",
        specs=_LAB6_TABLE_SPECS,
    )
    _assert_tables_equal(loaded, tables)
    assert pd.isna(loaded["parallel"].loc[0, "P_in2_bar"])


def test_rejects_wrong_lab_missing_columns_and_oversized_tables():
    tables = {"boil": _sample_boil_df(), "sat": _sample_sat_df()}
    raw = serialize_tables_json("lab2", tables)
    with pytest.raises(SessionLoadError, match="άλλη εργαστηριακή άσκηση"):
        parse_measurement_file(raw, "lab2.json", lab_key="lab3", specs=_LAB3_TABLE_SPECS)

    broken = json.loads(raw.decode("utf-8"))
    broken["tables"]["boil"] = [{"Q_W": 1.0}]
    with pytest.raises(SessionLoadError, match="λείπουν στήλες"):
        parse_measurement_file(
            json.dumps(broken).encode("utf-8"),
            "lab2.json",
            lab_key="lab2",
            specs=_LAB2_TABLE_SPECS,
        )

    oversized = _sample_boil_df()
    oversized = pd.concat([oversized.iloc[[0]]] * 51, ignore_index=True)
    payload = serialize_tables_json("lab2", {"boil": oversized, "sat": _sample_sat_df()})
    with pytest.raises(SessionLoadError, match="Υπέρβαση ορίου γραμμών"):
        parse_measurement_file(payload, "lab2.json", lab_key="lab2", specs=_LAB2_TABLE_SPECS)


def test_rejects_invalid_json_csv_for_multi_table_and_unknown_suffix():
    with pytest.raises(SessionLoadError, match="JSON δεν είναι έγκυρο"):
        parse_measurement_file(b"{not-json", "lab2.json", lab_key="lab2", specs=_LAB2_TABLE_SPECS)

    csv_bytes, _, _ = serialize_tables_csv({"meas": _sample_lab7_df()})
    with pytest.raises(SessionLoadError, match="JSON ή ZIP"):
        parse_measurement_file(csv_bytes, "lab2.csv", lab_key="lab2", specs=_LAB2_TABLE_SPECS)

    with pytest.raises(SessionLoadError, match="JSON, CSV ή ZIP"):
        parse_measurement_file(b"abc", "notes.txt", lab_key="lab7", specs=_LAB7_TABLE_SPECS)

    with pytest.raises(SessionLoadError, match="κενό"):
        parse_measurement_file(b"", "lab7.json", lab_key="lab7", specs=_LAB7_TABLE_SPECS)


def test_lab2_json_load_replaces_editor_tables_after_sample_run():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=60)
    at.run()
    next(b for b in at.button if b.label == "Άνοιγμα άσκησης 2").click().run()
    next(b for b in at.button if "ενδεικτικών" in b.label).click().run()

    payload = serialize_tables_json("lab2", {"boil": _sample_boil_df(), "sat": _sample_sat_df()})
    at.file_uploader[0].upload("lab2_metriseis.json", payload, "application/json").run()
    next(b for b in at.button if b.label == "Φόρτωση μετρήσεων από αρχείο").click().run()

    assert not at.exception
    assert at.session_state["lab2_editor_nonce"] >= 2
    pd.testing.assert_frame_equal(
        at.data_editor[0].value.reset_index(drop=True),
        _sample_boil_df().reset_index(drop=True),
        check_dtype=False,
    )
