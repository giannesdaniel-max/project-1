"""Shared Streamlit layout helpers for the five laboratory views."""

from __future__ import annotations

import io
import json
import math
import zipfile
from typing import Any

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from utils.security import enforce_dataframe_row_limit

_SESSION_FORMAT = "chemeng-lab-measurements"
_SESSION_VERSION = 1
_MAX_UPLOAD_BYTES = 1_000_000


class SessionLoadError(ValueError):
    """Raised when a saved measurement file cannot be restored."""


def lab_header(number: int | str, title: str, subtitle: str = "") -> None:
    """Consistent laboratory heading: number, title, and a short subtitle."""
    st.header(f"Άσκηση {number}: {title}")
    if subtitle:
        st.caption(subtitle)


def section_title(text: str) -> None:
    """Section heading used the same way in every laboratory."""
    st.subheader(text)


def sample_data_bar(button_key: str) -> bool:
    """Unified control that loads the indicative sample dataset."""
    with st.container(border=True):
        text_col, button_col = st.columns([3, 1])
        with text_col:
            st.markdown("**Δοκιμή με ενδεικτικά δεδομένα**")
            st.caption(
                "Φορτώστε ενδεικτικές μετρήσεις για να δείτε τη λειτουργία της άσκησης."
            )
        with button_col:
            return st.button(
                "Φόρτωση ενδεικτικών δεδομένων",
                key=button_key,
                use_container_width=True,
            )


def empty_state(message: str) -> None:
    """Quiet prompt shown before a calculation has been run."""
    st.caption(message)


def kpi_row(items: list[dict]) -> None:
    """KPI metrics in a bordered row. Comparison text is not colored as up/down."""
    if not items:
        return
    with st.container(border=True):
        row: list[dict] = []
        for item in items:
            row.append(item)
            if len(row) == 4:
                _render_kpi_cols(row)
                row = []
        if row:
            _render_kpi_cols(row)


def _render_kpi_cols(items: list[dict]) -> None:
    cols = st.columns(len(items))
    for col, item in zip(cols, items):
        delta = item.get("delta")
        if delta is None:
            col.metric(item["label"], item["value"])
        else:
            col.metric(item["label"], item["value"], delta, delta_color="off")


def warnings_block(warnings: list[str]) -> None:
    """One expander listing every data-quality warning, with the count in the title."""
    if not warnings:
        return
    with st.expander(
        f"Έλεγχοι ποιότητας και ανωμαλιών δεδομένων ({len(warnings)})",
        expanded=True,
    ):
        for warning in warnings:
            st.warning(str(warning))


def render_fig(fig_or_fn) -> None:
    """Show a Matplotlib figure and close it immediately to avoid RAM leaks."""
    fig = fig_or_fn() if callable(fig_or_fn) else fig_or_fn
    if fig is not None:
        st.pyplot(fig, use_container_width=True)
        plt.close(fig)


def _json_safe(value: Any) -> Any:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if hasattr(value, "item"):
        try:
            return _json_safe(value.item())
        except (ValueError, AttributeError):
            pass
    return value


def _table_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for row in df.to_dict(orient="records"):
        records.append({str(key): _json_safe(value) for key, value in row.items()})
    return records


def serialize_tables_json(lab_key: str, tables: dict[str, pd.DataFrame]) -> bytes:
    """Serialize measurement tables to UTF-8 JSON for download."""
    payload = {
        "format": _SESSION_FORMAT,
        "version": _SESSION_VERSION,
        "lab": lab_key,
        "tables": {name: _table_records(df) for name, df in tables.items()},
    }
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")


def serialize_tables_csv(tables: dict[str, pd.DataFrame]) -> tuple[bytes, str, str]:
    """Serialize one table as CSV, or several tables as a ZIP of CSV files.

    Returns `(payload, filename_suffix, mime_type)`.
    """
    if len(tables) == 1:
        df = next(iter(tables.values()))
        payload = df.to_csv(index=False).encode("utf-8-sig")
        return payload, "csv", "text/csv"

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, df in tables.items():
            archive.writestr(f"{name}.csv", df.to_csv(index=False).encode("utf-8-sig"))
    return buffer.getvalue(), "zip", "application/zip"


def _require_mapping_specs(specs: dict[str, dict]) -> None:
    if not specs:
        raise SessionLoadError("Δεν ορίστηκαν πίνακες μετρήσεων για αυτή την άσκηση.")
    for name, spec in specs.items():
        columns = spec.get("columns")
        if not name or not isinstance(columns, list) or not columns:
            raise SessionLoadError("Μη έγκυρη περιγραφή πινάκων μετρήσεων.")


def _coerce_loaded_table(
    raw_df: pd.DataFrame,
    *,
    spec: dict,
    table_name: str,
) -> pd.DataFrame:
    expected = [str(col) for col in spec["columns"]]
    text_columns = {str(col) for col in spec.get("text_columns", [])}
    missing = [col for col in expected if col not in raw_df.columns]
    if missing:
        shown = ", ".join(missing)
        raise SessionLoadError(f"{table_name}: λείπουν στήλες ({shown}).")

    df = raw_df.loc[:, expected].copy()
    for col in expected:
        if col in text_columns:
            df[col] = df[col].map(lambda value: "" if pd.isna(value) else str(value))
        else:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    try:
        enforce_dataframe_row_limit(df, table_name=table_name)
    except ValueError as exc:
        raise SessionLoadError(str(exc)) from exc
    if len(df.columns) > 20:
        raise SessionLoadError(f"{table_name}: Υπέρβαση ορίου στηλών ({len(df.columns)} > 20).")
    return df.reset_index(drop=True)


def _tables_from_json(
    raw: bytes,
    *,
    lab_key: str,
    specs: dict[str, dict],
) -> dict[str, pd.DataFrame]:
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SessionLoadError("Το αρχείο JSON δεν είναι έγκυρο.") from exc

    if not isinstance(payload, dict):
        raise SessionLoadError("Το αρχείο JSON πρέπει να είναι αντικείμενο με πίνακες μετρήσεων.")
    if payload.get("format") not in (None, _SESSION_FORMAT):
        raise SessionLoadError("Το αρχείο JSON δεν αντιστοιχεί σε μετρήσεις εργαστηρίου.")
    file_lab = payload.get("lab")
    if file_lab not in (None, lab_key):
        raise SessionLoadError("Το αρχείο ανήκει σε άλλη εργαστηριακή άσκηση.")

    tables_raw = payload.get("tables", payload)
    if not isinstance(tables_raw, dict):
        raise SessionLoadError("Το αρχείο JSON δεν περιέχει πίνακες μετρήσεων.")

    loaded: dict[str, pd.DataFrame] = {}
    for name, spec in specs.items():
        label = str(spec.get("label") or name)
        if name not in tables_raw:
            raise SessionLoadError(f"{label}: ο πίνακας λείπει από το αρχείο.")
        rows = tables_raw[name]
        if not isinstance(rows, list):
            raise SessionLoadError(f"{label}: ο πίνακας πρέπει να είναι λίστα γραμμών.")
        if any(not isinstance(row, dict) for row in rows):
            raise SessionLoadError(f"{label}: κάθε γραμμή πρέπει να είναι αντικείμενο τιμών.")
        loaded[name] = _coerce_loaded_table(pd.DataFrame(rows), spec=spec, table_name=label)
    return loaded


def _read_csv_bytes(raw: bytes) -> pd.DataFrame:
    for encoding in ("utf-8-sig", "utf-8"):
        try:
            return pd.read_csv(io.BytesIO(raw), encoding=encoding)
        except UnicodeDecodeError:
            continue
        except pd.errors.EmptyDataError as exc:
            raise SessionLoadError("Το αρχείο CSV είναι κενό.") from exc
        except pd.errors.ParserError as exc:
            raise SessionLoadError("Το αρχείο CSV δεν είναι έγκυρο.") from exc
    raise SessionLoadError("Το αρχείο CSV δεν είναι έγκυρο UTF-8.")


def _tables_from_csv(
    raw: bytes,
    *,
    specs: dict[str, dict],
) -> dict[str, pd.DataFrame]:
    if len(specs) != 1:
        raise SessionLoadError(
            "Για ασκήσεις με περισσότερους από έναν πίνακες χρησιμοποιήστε αρχείο JSON ή ZIP."
        )
    name, spec = next(iter(specs.items()))
    label = str(spec.get("label") or name)
    return {name: _coerce_loaded_table(_read_csv_bytes(raw), spec=spec, table_name=label)}


def _tables_from_zip(
    raw: bytes,
    *,
    specs: dict[str, dict],
) -> dict[str, pd.DataFrame]:
    try:
        archive = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile as exc:
        raise SessionLoadError("Το αρχείο ZIP δεν είναι έγκυρο.") from exc

    names = set(archive.namelist())
    loaded: dict[str, pd.DataFrame] = {}
    with archive:
        for name, spec in specs.items():
            label = str(spec.get("label") or name)
            member = f"{name}.csv"
            if member not in names:
                raise SessionLoadError(f"{label}: λείπει το αρχείο {member} από το ZIP.")
            info = archive.getinfo(member)
            if info.file_size > _MAX_UPLOAD_BYTES:
                raise SessionLoadError(f"{label}: το αρχείο CSV υπερβαίνει το επιτρεπόμενο μέγεθος.")
            loaded[name] = _coerce_loaded_table(
                _read_csv_bytes(archive.read(member)),
                spec=spec,
                table_name=label,
            )
    return loaded


def parse_measurement_file(
    raw: bytes,
    filename: str,
    *,
    lab_key: str,
    specs: dict[str, dict],
) -> dict[str, pd.DataFrame]:
    """Validate and restore measurement tables from a JSON, CSV, or ZIP upload."""
    _require_mapping_specs(specs)
    if not raw:
        raise SessionLoadError("Το αρχείο είναι κενό.")
    if len(raw) > _MAX_UPLOAD_BYTES:
        raise SessionLoadError("Το αρχείο υπερβαίνει το επιτρεπόμενο μέγεθος.")

    suffix = str(filename or "").rsplit(".", 1)[-1].lower()
    if suffix == "json":
        return _tables_from_json(raw, lab_key=lab_key, specs=specs)
    if suffix == "csv":
        return _tables_from_csv(raw, specs=specs)
    if suffix == "zip":
        return _tables_from_zip(raw, specs=specs)
    raise SessionLoadError("Επιτρέπονται μόνο αρχεία JSON, CSV ή ZIP.")


def measurement_session_bar(
    *,
    lab_key: str,
    tables: dict[str, pd.DataFrame],
    specs: dict[str, dict],
) -> dict[str, pd.DataFrame] | None:
    """Download or reload the current measurement tables after a refresh."""
    loaded: dict[str, pd.DataFrame] | None = None
    csv_bytes, csv_suffix, csv_mime = serialize_tables_csv(tables)
    csv_label = "Λήψη CSV" if csv_suffix == "csv" else "Λήψη CSV (ZIP)"

    with st.expander("Αποθήκευση και φόρτωση μετρήσεων"):
        st.caption(
            "Κατεβάστε τους πίνακες μετρήσεων για να τους επαναφέρετε μετά από ανανέωση της σελίδας."
        )
        down_json, down_csv = st.columns(2)
        with down_json:
            st.download_button(
                "Λήψη JSON",
                data=serialize_tables_json(lab_key, tables),
                file_name=f"{lab_key}_metriseis.json",
                mime="application/json",
                key=f"{lab_key}_save_json",
                use_container_width=True,
            )
        with down_csv:
            st.download_button(
                csv_label,
                data=csv_bytes,
                file_name=f"{lab_key}_metriseis.{csv_suffix}",
                mime=csv_mime,
                key=f"{lab_key}_save_csv",
                use_container_width=True,
            )

        uploaded = st.file_uploader(
            "Επιλογή αρχείου μετρήσεων (JSON, CSV ή ZIP)",
            type=["json", "csv", "zip"],
            key=f"{lab_key}_load_file",
        )
        if st.button(
            "Φόρτωση μετρήσεων από αρχείο",
            key=f"{lab_key}_load_btn",
            use_container_width=True,
        ):
            if uploaded is None:
                st.warning("Επιλέξτε πρώτα ένα αρχείο μετρήσεων.")
            else:
                try:
                    loaded = parse_measurement_file(
                        uploaded.getvalue(),
                        uploaded.name,
                        lab_key=lab_key,
                        specs=specs,
                    )
                except (SessionLoadError, ValueError) as exc:
                    st.error(str(exc))
                    loaded = None
    return loaded
