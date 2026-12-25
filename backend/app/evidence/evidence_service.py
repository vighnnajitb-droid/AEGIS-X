"""Immutable evidence storage, SHA-256 hashing, and integrity verification."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import uuid

from app.core.config import get_settings

ALLOWED_EVIDENCE_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".pdf",
    ".txt",
    ".json",
    ".csv",
}
MAX_EVIDENCE_BYTES = 15 * 1024 * 1024


@dataclass
class StoredEvidenceFile:
    original_filename: str
    stored_filename: str
    file_size_bytes: int
    sha256_hash: str


def _sanitize_name(filename: str) -> str:
    base = Path(filename or "evidence").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base).strip("._")
    return cleaned[:200] or "evidence"


def compute_sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def compute_sha256_json(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def store_evidence_file(filename: str, content: bytes) -> StoredEvidenceFile:
    """Store an evidence artifact with a UUID filename and return its SHA-256 hash."""
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_EVIDENCE_EXTENSIONS:
        raise ValueError(
            f"Unsupported evidence file type '{ext or 'unknown'}'. "
            f"Allowed: {', '.join(sorted(ALLOWED_EVIDENCE_EXTENSIONS))}."
        )
    if len(content) <= 0:
        raise ValueError("Evidence file is empty.")
    if len(content) > MAX_EVIDENCE_BYTES:
        raise ValueError("Evidence file exceeds 15 MB limit.")

    settings = get_settings()
    storage_dir = Path(settings.evidence_storage_dir)
    storage_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{ext}"
    target = (storage_dir / stored_name).resolve()
    if storage_dir.resolve() not in target.parents:
        raise ValueError("Invalid evidence storage path.")

    target.write_bytes(content)
    return StoredEvidenceFile(
        original_filename=_sanitize_name(filename),
        stored_filename=stored_name,
        file_size_bytes=len(content),
        sha256_hash=compute_sha256_bytes(content),
    )


def verify_stored_evidence_file(stored_filename: str, expected_sha256: str) -> tuple[bool, str]:
    """Recompute SHA-256 for a stored evidence file and compare with expected hash."""
    if "/" in stored_filename or "\\" in stored_filename or ".." in stored_filename:
        return False, "invalid_identifier"
    settings = get_settings()
    storage_dir = Path(settings.evidence_storage_dir).resolve()
    target = (storage_dir / stored_filename).resolve()
    if storage_dir not in target.parents or not target.exists():
        return False, "file_missing"
    actual = compute_sha256_bytes(target.read_bytes())
    return (actual == expected_sha256), actual
