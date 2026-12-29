"""Input validation and bounds-checking helpers for the ChemEng Lab app."""

from __future__ import annotations

import numpy as np
import pandas as pd


def validate_dataframe_bounds(
    df: pd.DataFrame,
    *,
    table_name: str = "Πίνακας",
    max_rows: int = 50,
    max_cols: int = 20,
    max_abs_value: float = 1e12,
) -> list[str]:
    """
    Ελέγχει όρια μεγέθους και αριθμητικής ευστάθειας ενός DataFrame πριν τους υπολογισμούς,
    ώστε να προστατεύεται η RAM του Streamlit Cloud (1 GB) από υπερμεγέθη inputs ή NaN/Inf.
    """
    errors: list[str] = []

    if df.empty:
        errors.append(f"{table_name}: Ο πίνακας δεδομένων είναι κενός.")
        return errors

    if len(df) > max_rows:
        errors.append(f"{table_name}: Υπέρβαση ορίου γραμμών ({len(df)} > {max_rows}).")

    if len(df.columns) > max_cols:
        errors.append(
            f"{table_name}: Υπέρβαση ορίου στηλών ({len(df.columns)} > {max_cols})."
        )

    numeric_df = df.select_dtypes(include=[np.number])
    if not numeric_df.empty:
        arr = numeric_df.to_numpy(dtype=float)
        if not np.all(np.isfinite(arr)):
            errors.append(f"{table_name}: Περιέχει κενά (NaN) ή άπειρες (Inf) τιμές.")
        elif np.any(np.abs(arr) > max_abs_value):
            errors.append(
                f"{table_name}: Εντοπίστηκε εξωπραγματική τιμή (> {max_abs_value:.0e})."
            )

    return errors


def dataframe_row_limit_errors(
    frames: list[tuple[pd.DataFrame | None, str]],
    *,
    max_rows: int = 50,
) -> list[str]:
    """Επιστρέφει σφάλματα όταν κάποιος πίνακας ξεπερνά το όριο γραμμών."""
    errors: list[str] = []
    for df, table_name in frames:
        if df is None:
            continue
        n_rows = len(df)
        if n_rows > max_rows:
            errors.append(
                f"{table_name}: Υπέρβαση ορίου γραμμών ({n_rows} > {max_rows}). "
                "Οι υπολογισμοί δεν εκτελέστηκαν."
            )
    return errors


def enforce_dataframe_row_limits(
    frames: list[tuple[pd.DataFrame | None, str]],
    *,
    max_rows: int = 50,
) -> None:
    """Διακόπτει τον υπολογισμό πριν εκτελεστεί, όταν ξεπεραστεί το όριο γραμμών."""
    errors = dataframe_row_limit_errors(frames, max_rows=max_rows)
    if errors:
        raise ValueError(" ".join(errors))


def enforce_dataframe_row_limit(
    df: pd.DataFrame | None,
    *,
    table_name: str = "Πίνακας",
    max_rows: int = 50,
) -> None:
    """Διακόπτει τη φόρτωση όταν ένας πίνακας ξεπερνά το όριο γραμμών."""
    errors = dataframe_row_limit_errors([(df, table_name)], max_rows=max_rows)
    if errors:
        raise ValueError(errors[0])
