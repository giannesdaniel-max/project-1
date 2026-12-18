"""Shared Streamlit layout helpers for the five laboratory views."""

from __future__ import annotations

import streamlit as st


def lab_header(number: str, title: str, subtitle: str = "") -> None:
    st.header(f"Άσκηση {number}")
    st.subheader(title)
    if subtitle:
        st.caption(subtitle)


def section_title(text: str) -> None:
    st.subheader(text)


def sample_data_bar(button_key: str) -> bool:
    with st.container(border=True):
        note, action = st.columns([3, 1])
        with note:
            st.caption(
                "Φόρτωση ενδεικτικών μετρήσεων για προεπισκόπηση των υπολογισμών."
            )
        with action:
            return st.button(
                "Φόρτωση ενδεικτικών δεδομένων",
                key=button_key,
                use_container_width=True,
            )


def empty_state(message: str) -> None:
    st.caption(message)


def kpi_row(items: list[tuple]) -> None:
    """KPI metrics. Comparison text uses delta_color='off' (no green/red arrows)."""
    if not items:
        return
    with st.container(border=True):
        cols = st.columns(len(items))
        for col, item in zip(cols, items):
            label, value = item[0], item[1]
            delta = item[2] if len(item) > 2 else None
            col.metric(label, value, delta=delta, delta_color="off")


def warnings_block(warnings: list[str]) -> None:
    if not warnings:
        return
    with st.expander(
        f"Έλεγχοι ποιότητας και ανωμαλιών δεδομένων ({len(warnings)})",
        expanded=True,
    ):
        for message in warnings:
            st.warning(message)
