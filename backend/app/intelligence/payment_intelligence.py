"""Payment intelligence normalization and query helpers (no banking connections)."""

import re

PAYMENT_INDICATOR_TYPES = ("upi_id", "payment_reference")
_PREFIX_RE = re.compile(r"^(?:UTR|TXN|RRN|IMPS|NEFT|RTGS|REF)[\s:#/-]*", re.IGNORECASE)


def normalize_payment_identifier(indicator_type: str, raw_value: str) -> str:
    """Normalize supported payment identifiers deterministically."""
    cleaned = (raw_value or "").strip()
    if indicator_type == "upi_id":
        return cleaned.lower()
    if indicator_type == "payment_reference":
        stripped = _PREFIX_RE.sub("", cleaned)
        return re.sub(r"[^A-Za-z0-9]", "", stripped).upper()
    return cleaned.lower()
