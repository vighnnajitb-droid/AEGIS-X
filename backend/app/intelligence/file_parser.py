"""Safe CSV/XLSX parsing, validation, storage, and spreadsheet sanitization utilities."""

from dataclasses import dataclass
import csv
import hashlib
import io
from pathlib import Path
import re
import uuid

from openpyxl import load_workbook

from app.core.config import get_settings

ALLOWED_EXTENSIONS = {".csv", ".xlsx"}
REQUIRED_CANONICAL_FIELDS = ("reference_number", "category", "summary")

COLUMN_SYNONYMS: dict[str, tuple[str, ...]] = {
    "reference_number": (
        "reference_number",
        "reference",
        "ref_no",
        "acknowledgement_no",
        "ack_no",
        "complaint_id",
        "complaint_no",
        "ncrp_id",
    ),
    "category": ("category", "crime_type", "fraud_type", "type", "sub_category"),
    "summary": (
        "summary",
        "description",
        "details",
        "complaint_details",
        "narrative",
        "incident_details",
    ),
    "reported_loss_amount": (
        "reported_loss_amount",
        "loss_amount",
        "amount",
        "fraud_amount",
        "disputed_amount",
    ),
    "currency": ("currency",),
    "incident_timestamp": (
        "incident_timestamp",
        "incident_date",
        "date",
        "reported_date",
        "timestamp",
    ),
    "contact_phone": (
        "contact_phone",
        "phone",
        "mobile",
        "phone_number",
        "suspect_phone",
    ),
    "contact_email": (
        "contact_email",
        "email",
        "email_address",
        "suspect_email",
    ),
    "source": ("source", "portal", "channel"),
    "status": ("status", "case_status"),
}

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
_PHONE_DIGITS_RE = re.compile(r"[^\d]")


@dataclass
class StoredUpload:
    """Non-path-leaking metadata for a securely stored upload."""

    original_filename: str
    stored_filename: str
    file_extension: str
    file_size_bytes: int
    file_sha256: str


def sanitize_filename(filename: str) -> str:
    """Strip directory components and unsafe characters from an uploaded filename."""
    base = Path(filename or "upload").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base).strip("._")
    return cleaned[:200] or "upload"


def sanitize_spreadsheet_cell(value: object) -> str:
    """Neutralize spreadsheet formula injection characters for safe CSV/XLSX exports."""
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def validate_upload_metadata(filename: str, size_bytes: int) -> str:
    """Validate allowed file extension and size limit; return normalized extension."""
    settings = get_settings()
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type '{ext or 'unknown'}'. Only CSV and XLSX files are accepted."
        )
    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    if size_bytes <= 0:
        raise ValueError("Uploaded file is empty.")
    if size_bytes > max_bytes:
        raise ValueError(
            f"File exceeds maximum allowed size of {settings.max_upload_size_mb} MB."
        )
    return ext


def store_uploaded_file(filename: str, content: bytes) -> StoredUpload:
    """Persist an uploaded file using a random UUID filename and return its SHA-256 hash."""
    settings = get_settings()
    ext = validate_upload_metadata(filename, len(content))
    safe_original = sanitize_filename(filename)
    stored_name = f"{uuid.uuid4().hex}{ext}"
    digest = hashlib.sha256(content).hexdigest()

    storage_dir = Path(settings.upload_storage_dir)
    storage_dir.mkdir(parents=True, exist_ok=True)
    target_path = (storage_dir / stored_name).resolve()
    if storage_dir.resolve() not in target_path.parents:
        raise ValueError("Invalid storage target path.")

    target_path.write_bytes(content)
    return StoredUpload(
        original_filename=safe_original,
        stored_filename=stored_name,
        file_extension=ext,
        file_size_bytes=len(content),
        file_sha256=digest,
    )


def read_stored_file(stored_filename: str) -> bytes:
    """Read a previously stored upload by its safe UUID filename."""
    settings = get_settings()
    if "/" in stored_filename or "\\" in stored_filename or ".." in stored_filename:
        raise ValueError("Invalid stored file identifier.")
    storage_dir = Path(settings.upload_storage_dir).resolve()
    target = (storage_dir / stored_filename).resolve()
    if storage_dir not in target.parents or not target.exists():
        raise FileNotFoundError("Stored import file not found.")
    return target.read_bytes()


def parse_tabular_bytes(
    content: bytes, extension: str
) -> tuple[list[str], list[dict[str, str]]]:
    """Safely parse CSV or XLSX bytes without executing macros or formulas."""
    ext = extension.lower()
    if ext == ".csv":
        return _parse_csv_bytes(content)
    if ext == ".xlsx":
        return _parse_xlsx_bytes(content)
    raise ValueError(f"Unsupported extension '{extension}'.")


def _parse_csv_bytes(content: bytes) -> tuple[list[str], list[dict[str, str]]]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("latin-1", errors="replace")

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV file contains no header row.")

    headers = [h.strip() for h in reader.fieldnames if h and h.strip()]
    if not headers:
        raise ValueError("CSV file headers are empty.")

    rows: list[dict[str, str]] = []
    for raw_row in reader:
        cleaned = {
            (k.strip() if k else ""): ("" if v is None else str(v).strip())
            for k, v in raw_row.items()
            if k and k.strip()
        }
        if any(cleaned.values()):
            rows.append(cleaned)
    return headers, rows


def _parse_xlsx_bytes(content: bytes) -> tuple[list[str], list[dict[str, str]]]:
    try:
        workbook = load_workbook(
            io.BytesIO(content),
            read_only=True,
            data_only=True,
        )
    except Exception as exc:
        raise ValueError(f"Unable to parse XLSX workbook safely: {exc}") from exc

    try:
        sheet = workbook.active
        if sheet is None:
            raise ValueError("XLSX workbook contains no active worksheet.")
        rows_iter = sheet.iter_rows(values_only=True)
        header_row = next(rows_iter, None)
        if not header_row:
            raise ValueError("XLSX worksheet contains no header row.")
        headers = [
            str(cell).strip() if cell is not None else ""
            for cell in header_row
        ]
        headers = [h for h in headers if h]
        if not headers:
            raise ValueError("XLSX header row is empty.")

        rows: list[dict[str, str]] = []
        for values in rows_iter:
            record: dict[str, str] = {}
            for idx, col_name in enumerate(headers):
                val = values[idx] if idx < len(values) else None
                record[col_name] = "" if val is None else str(val).strip()
            if any(record.values()):
                rows.append(record)
        return headers, rows
    finally:
        workbook.close()


def suggest_column_mapping(headers: list[str]) -> dict[str, str]:
    """Suggest mapping from canonical AEGIS-X fields to uploaded column names."""
    normalized_lookup = {
        re.sub(r"[^a-z0-9]+", "_", h.strip().lower()).strip("_"): h
        for h in headers
    }
    mapping: dict[str, str] = {}
    for canonical, synonyms in COLUMN_SYNONYMS.items():
        for syn in synonyms:
            if syn in normalized_lookup:
                mapping[canonical] = normalized_lookup[syn]
                break
    return mapping


def validate_email_syntax(value: str) -> bool:
    return bool(_EMAIL_RE.match(value.strip()))


def validate_phone_syntax(value: str) -> bool:
    digits = _PHONE_DIGITS_RE.sub("", value.strip())
    return 10 <= len(digits) <= 15
