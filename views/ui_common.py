"""Shared Streamlit layout helpers for the five laboratory views."""

from __future__ import annotations

import streamlit as st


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
