"""Optional AI technical reviewer using the Google GenAI SDK."""

import json
import os
from typing import Any

import numpy as np
from dotenv import load_dotenv
from google import genai

from utils.security import (
    check_ai_rate_limit,
    record_ai_call,
    sanitize_ai_payload,
    sanitize_api_key,
)


def _json_default(obj: Any) -> Any:
    """Convert NumPy types to native Python types for JSON serialization."""
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, np.floating):
        return float(obj)
    if isinstance(obj, np.integer):
        return int(obj)
    return str(obj)


def _get_api_key() -> str | None:
    """Read GEMINI_API_KEY from environment (.env) with fallback to st.secrets."""
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY")
    if api_key and api_key.strip():
        return api_key.strip()

    try:
        import streamlit as st

        secret_val = st.secrets.get("GEMINI_API_KEY")
        if secret_val and str(secret_val).strip():
            return str(secret_val).strip()
    except Exception:  # noqa: S110, BLE001
        pass

    return None


def review_lab_results(
    lab_name: str,
    summary: dict,
    custom_api_key: str | None = None,
) -> tuple[bool, str]:
    """Request a concise, strict Chemical Engineering technical review in Greek."""
    has_custom_key = False
    if custom_api_key and custom_api_key.strip():
        api_key = sanitize_api_key(custom_api_key)
        if not api_key:
            return False, "Μη έγκυρη μορφή προαιρετικού Gemini API Key."
        has_custom_key = True
    else:
        api_key = _get_api_key()
        if not api_key:
            return (
                False,
                "Δεν βρέθηκε έγκυρο `GEMINI_API_KEY` (ούτε στο `.env` ούτε στα `st.secrets`).",
            )

    allowed, rate_msg = check_ai_rate_limit(has_custom_key=has_custom_key)
    if not allowed:
        return False, rate_msg

    safe_lab_name = sanitize_ai_payload(lab_name)
    safe_summary = sanitize_ai_payload(summary)
    summary_json = json.dumps(
        safe_summary, default=_json_default, ensure_ascii=False, indent=2
    )
    prompt = (
        f"Είσαι αυστηρός επιβλέπων Χημικός Μηχανικός σε εργαστήριο ΑΠΘ.\n"
        f"Αξιολόγησε τα παρακάτω συνοπτικά αποτελέσματα για το εργαστήριο «{safe_lab_name}»:\n\n"
        f"```json\n{summary_json}\n```\n\n"
        f"Δώσε σύντομο, αυστηρό τεχνικό σχολιασμό στα ελληνικά (έως ~180 λέξεις) σε 3 bullet points:\n"
        f"1. **Φυσική λογική τιμών:** Αν τα μεγέθη, οι μονάδες και η τάξη μεγέθους είναι φυσικά ρεαλιστικά.\n"
        f"2. **Θεωρία vs Πείραμα:** Σχολιασμός των αποκλίσεων μεταξύ πειραματικών και θεωρητικών τιμών.\n"
        f"3. **Πηγές σφάλματος:** Πιθανές πειραματικές ή συσκευαστικές αιτίες απόκλισης.\n"
        f"Μην γράψεις εισαγωγή ή ευχαριστίες, μπες κατευθείαν στα σημεία."
    )

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        text = (response.text or "").strip()
        if not text:
            return False, "Το Gemini API δεν επέστρεψε κείμενο σχολιασμού."
        record_ai_call()
        return True, text
    except Exception as exc:  # noqa: BLE001
        err_msg = str(exc)
        err_lower = err_msg.lower()
        if (
            "429" in err_msg
            or "resource_exhausted" in err_lower
            or "quota" in err_lower
        ):
            return (
                False,
                "Εξαντλήθηκε το quota του Gemini API (429 / Resource Exhausted). Δοκιμάστε ξανά αργότερα.",
            )
        if (
            "401" in err_msg
            or "403" in err_msg
            or "api_key_invalid" in err_lower
            or "api key" in err_lower
        ):
            return False, "Μη έγκυρο `GEMINI_API_KEY` ή σφάλμα αυθεντικοποίησης."
        return False, f"Σφάλμα επικοινωνίας με το Gemini API: {err_msg}"
