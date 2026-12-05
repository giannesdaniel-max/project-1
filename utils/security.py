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
