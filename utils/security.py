"""Security, rate-limiting, and input-sanitization helpers for the ChemEng Lab app."""

from __future__ import annotations

import math
import re
import time
from typing import Any

import numpy as np
import pandas as pd
import streamlit as st

# Επιτρέπονται μόνο αλφαριθμητικά και βασικά σύμβολα μονάδων στα κλειδιά/ετικέτες προς το LLM
_SAFE_LABEL_RE = re.compile(r"^[A-Za-zΑ-Ωα-ωάέήίόύώϊϋΐΰ0-9_.\- /()%°²³]+$")
_API_KEY_RE = re.compile(r"^[A-Za-z0-9_\-]{30,65}$")

_SESSION_CALLS_KEY = "_sec_ai_call_timestamps"


def sanitize_api_key(raw_key: str | None) -> str | None:
    """Καθαρίζει και επαληθεύει τη μορφή ενός προαιρετικού user-supplied Gemini API key."""
    if not raw_key:
        return None
    cleaned = raw_key.strip()
    if not _API_KEY_RE.match(cleaned):
        return None
    return cleaned


def check_ai_rate_limit(
    *,
    has_custom_key: bool = False,
    cooldown_sec: int = 45,
    max_calls_per_session: int = 3,
) -> tuple[bool, str]:
    """
    Ελέγχει αν επιτρέπεται νέα κλήση στο Gemini API στην τρέχουσα συνεδρία.

    Αν ο φοιτητής έχει βάλει δικό του API key (BYOK), εφαρμόζεται μόνο
    προστασία 5s από διπλό κλικ. Αν χρησιμοποιείται το κοινό key του server,
    επιβάλλονται cooldown και μέγιστο όριο κλήσεων ανά συνεδρία.
    """
    now = time.monotonic()
    timestamps: list[float] = st.session_state.get(_SESSION_CALLS_KEY, [])

    if has_custom_key:
        if timestamps and (now - timestamps[-1]) < 5.0:
            return False, "Περίμενε 5 δευτερόλεπτα πριν από νέο αίτημα."
        return True, ""

    if len(timestamps) >= max_calls_per_session:
        return (
            False,
            (
                f"Έφτασες το όριο των {max_calls_per_session} AI σχολιασμών ανά συνεδρία. "
                "Μπορείς να εισαγάγεις δικό σου δωρεάν Gemini API Key για απεριόριστη χρήση."
            ),
        )

    if timestamps:
        elapsed = now - timestamps[-1]
        if elapsed < cooldown_sec:
            remaining = math.ceil(cooldown_sec - elapsed)
            return (
                False,
                f"Περίμενε {remaining} δευτερόλεπτα πριν ζητήσεις νέο AI σχολιασμό.",
            )

    return True, ""


def record_ai_call() -> None:
    """Καταγράφει τη χρονική στιγμή μιας επιτυχημένης κλήσης AI στο session_state."""
    timestamps: list[float] = list(st.session_state.get(_SESSION_CALLS_KEY, []))
    timestamps.append(time.monotonic())
    st.session_state[_SESSION_CALLS_KEY] = timestamps


def sanitize_ai_payload(
    payload: Any,
    *,
    max_depth: int = 4,
    max_items: int = 60,
) -> Any:
    """
    Αποτρέπει prompt injection καθαρίζοντας το dictionary πριν σταλεί στο Gemini.

    Διατηρεί αποκλειστικά πεπερασμένους αριθμούς (int/float), booleans, None
    και αυστηρά επικυρωμένες τεχνικές ετικέτες (ονόματα μεταβλητών/μονάδων).
    Οποιοδήποτε ελεύθερο κείμενο χρήστη απορρίπτεται.
    """
    if max_depth < 0:
        return None

    if payload is None or isinstance(payload, bool):
        return payload

    if isinstance(payload, (int, float, np.number)):
        val = float(payload)
        return round(val, 6) if math.isfinite(val) else None

    if isinstance(payload, str):
        stripped = payload.strip()
        if len(stripped) <= 64 and _SAFE_LABEL_RE.match(stripped):
            return stripped
        return "[filtered_text]"

    if isinstance(payload, dict):
        clean_dict: dict[str, Any] = {}
        for idx, (k, v) in enumerate(payload.items()):
            if idx >= max_items:
                break
            key_str = str(k).strip()
            if len(key_str) <= 64 and _SAFE_LABEL_RE.match(key_str):
                clean_dict[key_str] = sanitize_ai_payload(
                    v,
                    max_depth=max_depth - 1,
                    max_items=max_items,
                )
        return clean_dict

    if isinstance(payload, (list, tuple, np.ndarray)):
        clean_list: list[Any] = []
        for idx, item in enumerate(payload):
            if idx >= max_items:
                break
            clean_list.append(
                sanitize_ai_payload(
                    item,
                    max_depth=max_depth - 1,
                    max_items=max_items,
                )
            )
        return clean_list

    return None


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


def enforce_dataframe_row_limit(
    df: pd.DataFrame | None,
    *,
    table_name: str = "Πίνακας",
    max_rows: int = 50,
) -> None:
    """Διακόπτει τον υπολογισμό όταν ένας πίνακας ξεπερνά το όριο γραμμών.

    Το `validate_dataframe_bounds` μόνο αναφέρει την υπέρβαση. Αυτή η συνάρτηση
    την μετατρέπει σε σφάλμα πριν εκτελεστούν οι υπολογισμοί, ώστε υπερμεγέθη
    δεδομένα να μην καταναλώνουν τη RAM του Streamlit Cloud.
    """
    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        return
    n_rows = len(df)
    if n_rows > max_rows:
        raise ValueError(
            f"{table_name}: Υπέρβαση ορίου γραμμών ({n_rows} > {max_rows}). "
            "Οι υπολογισμοί δεν εκτελέστηκαν."
        )
