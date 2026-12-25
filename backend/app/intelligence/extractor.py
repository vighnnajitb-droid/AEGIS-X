"""Deterministic, explainable Cyber Indicator Extraction Engine."""

from dataclasses import dataclass
import ipaddress
import re
from urllib.parse import urlparse

_URL_RE = re.compile(r"\bhttps?://[^\s<>\"'()]+", re.IGNORECASE)
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_UPI_HANDLES = (
    "upi|ybl|ibl|axl|okaxis|okicici|oksbi|okhdfcbank|paytm|apl|fbl|"
    "barodampay|sbi|icici|hdfcbank|axisbank|kotak|indus|idfcbank|pnb|boi|federal"
)
_UPI_RE = re.compile(
    rf"\b[A-Za-z0-9._-]{{2,64}}@(?:{_UPI_HANDLES})\b",
    re.IGNORECASE,
)
_IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_DOMAIN_RE = re.compile(
    r"\b(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
    r"(?:com|in|org|net|co|io|info|biz|xyz|top|online|site|club|shop|app|vip|cc|me|gov|edu|bank)\b",
    re.IGNORECASE,
)
_PHONE_RE = re.compile(
    r"(?<!\w)(?:\+?\d{1,3}[\s-]?)?(?:\d[\s-]?){9,12}\d(?!\w)"
)
_TELEGRAM_URL_RE = re.compile(
    r"\b(?:https?://)?(?:t\.me|telegram\.me)/([A-Za-z0-9_]{4,32})\b",
    re.IGNORECASE,
)
_TELEGRAM_HANDLE_RE = re.compile(
    r"(?:telegram|tg)\s*(?:id|handle|channel|user|username|:)?\s*@?([A-Za-z][A-Za-z0-9_]{4,31})\b",
    re.IGNORECASE,
)
_WHATSAPP_URL_RE = re.compile(
    r"\b(?:https?://)?(?:wa\.me/(\+?\d{10,15})|chat\.whatsapp\.com/([A-Za-z0-9]{10,32}))\b",
    re.IGNORECASE,
)
_SOCIAL_URL_RE = re.compile(
    r"\bhttps?://(?:www\.)?(?:instagram\.com|facebook\.com|fb\.com|x\.com|twitter\.com|linkedin\.com|youtube\.com)/[^\s<>\"'()]+",
    re.IGNORECASE,
)
_PAYMENT_REF_RE = re.compile(
    r"\b(?:UTR|TXN|RRN|IMPS|NEFT|RTGS|REF)[\s:#/-]*([A-Z0-9]{8,22})\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ExtractedIndicator:
    """Single deterministically extracted digital indicator with traceability."""

    indicator_type: str
    original_value: str
    normalized_value: str
    source_field: str
    evidence_excerpt: str
    extraction_method: str
    validation_status: str
    verification_status: str
    confidence_score: int


def _excerpt(text: str, start: int, end: int, radius: int = 32) -> str:
    left = max(0, start - radius)
    right = min(len(text), end + radius)
    return text[left:right].strip()[:255]


def _normalize_phone(raw: str) -> tuple[str, str]:
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 10 and digits[0] in "6789":
        return f"+91{digits}", "syntactically_valid"
    if 10 <= len(digits) <= 15:
        return f"+{digits}" if raw.strip().startswith("+") or len(digits) > 10 else digits, "syntactically_valid"
    return digits or raw.strip(), "invalid_syntax"


def extract_indicators_from_text(
    text: str,
    source_field: str = "summary",
) -> list[ExtractedIndicator]:
    """Extract and categorize indicators deterministically from a single text field."""
    if not text or not text.strip():
        return []

    found: list[ExtractedIndicator] = []
    seen_keys: set[tuple[str, str, str]] = set()

    def _add(
        ind_type: str,
        original: str,
        normalized: str,
        start: int,
        end: int,
        validation: str = "syntactically_valid",
        confidence: int = 85,
        method: str = "deterministic_regex",
    ) -> None:
        key = (ind_type, normalized, source_field)
        if not normalized or key in seen_keys:
            return
        seen_keys.add(key)
        found.append(
            ExtractedIndicator(
                indicator_type=ind_type,
                original_value=original[:512],
                normalized_value=normalized[:512],
                source_field=source_field,
                evidence_excerpt=_excerpt(text, start, end),
                extraction_method=method,
                validation_status=validation,
                verification_status="unverified_lead",
                confidence_score=confidence,
            )
        )

    # 1. Social Media URLs
    for m in _SOCIAL_URL_RE.finditer(text):
        raw = m.group(0).rstrip(".,;:")
        _add("social_media", raw, raw.lower(), m.start(), m.end(), confidence=90)

    # 2. Telegram URLs and explicit Telegram handles
    for m in _TELEGRAM_URL_RE.finditer(text):
        handle = m.group(1).lower()
        _add("telegram", m.group(0), f"t.me/{handle}", m.start(), m.end(), confidence=90)
    for m in _TELEGRAM_HANDLE_RE.finditer(text):
        handle = m.group(1).lower()
        _add("telegram", m.group(0), f"@{handle}", m.start(), m.end(), confidence=75)

    # 3. WhatsApp links/references
    for m in _WHATSAPP_URL_RE.finditer(text):
        raw = m.group(0)
        norm = raw.lower().rstrip(".,;:")
        _add("whatsapp", raw, norm, m.start(), m.end(), confidence=90)

    # 4. General URLs (and extract host domain)
    url_hosts: set[str] = set()
    for m in _URL_RE.finditer(text):
        raw = m.group(0).rstrip(".,;:")
        parsed = urlparse(raw)
        if parsed.netloc:
            host = parsed.netloc.lower().split(":")[0]
            if host.startswith("www."):
                host = host[4:]
            url_hosts.add(host)
            _add("url", raw, f"{parsed.scheme.lower()}://{parsed.netloc.lower()}{parsed.path}", m.start(), m.end(), confidence=92)
            _add("domain", host, host, m.start(), m.end(), confidence=88, method="url_host_parse")

    # 5. UPI IDs (checked before generic email regex)
    upi_spans: list[tuple[int, int]] = []
    for m in _UPI_RE.finditer(text):
        raw = m.group(0)
        upi_spans.append((m.start(), m.end()))
        _add("upi_id", raw, raw.lower(), m.start(), m.end(), confidence=92)

    # 6. Email addresses (skip spans already matched as UPI)
    email_domains: set[str] = set()
    for m in _EMAIL_RE.finditer(text):
        if any(s <= m.start() < e for s, e in upi_spans):
            continue
        raw = m.group(0)
        _add("email", raw, raw.lower(), m.start(), m.end(), confidence=95)
        email_domains.add(raw.split("@", 1)[1].lower())

    # 7. IPv4 addresses (strictly validated with ipaddress)
    for m in _IPV4_RE.finditer(text):
        raw = m.group(0)
        try:
            ip_obj = ipaddress.ip_address(raw)
            _add("ip_address", raw, str(ip_obj), m.start(), m.end(), validation="syntactically_valid", confidence=95)
        except ValueError:
            _add("ip_address", raw, raw, m.start(), m.end(), validation="invalid_syntax", confidence=30)

    # 8. Standalone Domains (skip hosts already extracted from emails/URLs)
    for m in _DOMAIN_RE.finditer(text):
        raw = m.group(0)
        norm = raw.lower()
        if norm.startswith("www."):
            norm = norm[4:]
        if norm in email_domains or norm in url_hosts:
            continue
        if norm in {"t.me", "wa.me", "telegram.me"}:
            continue
        _add("domain", raw, norm, m.start(), m.end(), confidence=80)

    # 9. Payment References (UTR / TXN / RRN / IMPS / NEFT / RTGS)
    pay_digits: set[str] = set()
    for m in _PAYMENT_REF_RE.finditer(text):
        token = m.group(1).upper()
        pay_digits.add(token)
        _add("payment_reference", m.group(0), token, m.start(), m.end(), confidence=88)

    # 10. Phone Numbers (skip numeric strings matched as payment references or IPs)
    for m in _PHONE_RE.finditer(text):
        raw = m.group(0).strip()
        digits = re.sub(r"\D", "", raw)
        if len(digits) < 10 or len(digits) > 13:
            continue
        if digits in pay_digits:
            continue
        # Avoid confusing decimal amounts or timestamps with phone numbers
        norm, validation = _normalize_phone(raw)
        if validation == "syntactically_valid":
            _add("phone_number", raw, norm, m.start(), m.end(), validation=validation, confidence=80)

    return found


def extract_indicators_from_fields(
    fields: dict[str, str],
) -> list[ExtractedIndicator]:
    """Run deterministic extraction across all relevant text fields of a complaint."""
    extracted: list[ExtractedIndicator] = []
    for field_name, value in fields.items():
        if not value or not isinstance(value, str):
            continue
        if field_name.lower() in {"reference_number", "currency", "status", "reported_loss_amount"}:
            continue
        extracted.extend(extract_indicators_from_text(value, source_field=field_name))
    return extracted
