"""Controlled, SSRF-safe passive website metadata inspection service."""

from collections import defaultdict, deque
from dataclasses import dataclass, field
import ipaddress
import re
import socket
import time
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx

from app.core.config import get_settings

_SAFE_HEADERS = (
    "content-type",
    "content-length",
    "server",
    "x-frame-options",
    "strict-transport-security",
    "content-security-policy",
    "x-content-type-options",
)
_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
_SUSPICIOUS_TLDS = (".xyz", ".top", ".club", ".shop", ".vip", ".click", ".buzz")
_LOGIN_KEYWORDS = ("login", "signin", "kyc", "verify", "update-bank", "otp", "refund", "account")
_BLOCKED_HOSTNAMES = {"localhost", "metadata.google.internal"}
_BLOCKED_SUFFIXES = (".localhost", ".local", ".internal", ".home.arpa")

_rate_buckets: dict[str, deque[float]] = defaultdict(deque)


class UnsafeDestinationError(ValueError):
    """Raised when a URL resolves to a blocked, private, or non-public destination."""


class InvalidUrlError(ValueError):
    """Raised when a submitted URL is malformed or uses a disallowed scheme."""


@dataclass
class WebsiteInspectionResult:
    submitted_url: str
    normalized_url: str | None
    hostname: str | None
    scheme: str | None
    status: str
    http_status_code: int | None = None
    final_url: str | None = None
    redirect_chain: list[dict[str, Any]] = field(default_factory=list)
    response_headers: dict[str, str] = field(default_factory=dict)
    response_size_bytes: int | None = None
    page_title: str | None = None
    observable_characteristics: dict[str, Any] = field(default_factory=dict)
    suspicious_patterns: list[dict[str, str]] = field(default_factory=list)
    error_detail: str | None = None


def reset_rate_limits() -> None:
    """Clear in-memory rate-limit buckets (useful in tests)."""
    _rate_buckets.clear()


def check_rate_limit(actor: str, limit_per_minute: int) -> bool:
    """Simple sliding-window per-actor rate limiter."""
    now = time.monotonic()
    bucket = _rate_buckets[actor]
    while bucket and now - bucket[0] > 60.0:
        bucket.popleft()
    if len(bucket) >= limit_per_minute:
        return False
    bucket.append(now)
    return True


def normalize_and_validate_url(raw_url: str) -> tuple[str, str, str]:
    """Validate scheme and syntax; return (normalized_url, scheme, hostname)."""
    cleaned = (raw_url or "").strip()
    if not cleaned:
        raise InvalidUrlError("URL cannot be empty.")
    if "://" not in cleaned:
        cleaned = f"https://{cleaned}"

    parsed = urlparse(cleaned)
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        raise InvalidUrlError(
            f"Unsupported URL scheme '{scheme}'. Only HTTP and HTTPS are allowed."
        )
    if parsed.username or parsed.password:
        raise InvalidUrlError("URLs with embedded credentials are not permitted.")
    if not parsed.hostname:
        raise InvalidUrlError("URL does not contain a valid hostname.")

    hostname = parsed.hostname.lower().rstrip(".")
    port = parsed.port
    if port and port not in (80, 443):
        raise UnsafeDestinationError(
            f"Non-standard port '{port}' is blocked by website inspection policy."
        )

    netloc = f"{hostname}:{port}" if port else hostname
    path = parsed.path or "/"
    normalized = f"{scheme}://{netloc}{path}"
    if parsed.query:
        normalized = f"{normalized}?{parsed.query}"
    return normalized, scheme, hostname


def _is_non_public_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def validate_public_destination(hostname: str, resolve_dns: bool = True) -> None:
    """Reject localhost, private, link-local, metadata, and non-public IP destinations."""
    lower = hostname.lower().rstrip(".")
    if lower in _BLOCKED_HOSTNAMES or lower.endswith(_BLOCKED_SUFFIXES):
        raise UnsafeDestinationError(
            f"Destination '{hostname}' is blocked (local/internal hostname)."
        )

    try:
        ip_obj = ipaddress.ip_address(lower)
    except ValueError:
        ip_obj = None
    if ip_obj is not None:
        if _is_non_public_ip(ip_obj):
            raise UnsafeDestinationError(
                f"Destination IP '{hostname}' is non-public and blocked (SSRF protection)."
            )
        return

    if not resolve_dns:
        return

    try:
        infos = socket.getaddrinfo(lower, None, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise ConnectionError(f"DNS resolution failed for '{hostname}': {exc}") from exc

    if not infos:
        raise ConnectionError(f"No IP addresses resolved for '{hostname}'.")

    for info in infos:
        addr_str = info[4][0]
        try:
            ip_obj = ipaddress.ip_address(addr_str)
            if _is_non_public_ip(ip_obj):
                raise UnsafeDestinationError(
                    f"Hostname '{hostname}' resolves to non-public IP '{addr_str}' (blocked)."
                )
        except ValueError:
            continue


def evaluate_observable_rules(
    normalized_url: str,
    scheme: str,
    hostname: str,
    redirect_chain: list[dict[str, Any]],
    response_headers: dict[str, str],
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Classify observable characteristics and deterministic suspicious pattern rules."""
    try:
        ipaddress.ip_address(hostname)
        ip_literal = True
    except ValueError:
        ip_literal = False

    punycode = hostname.startswith("xn--") or ".xn--" in hostname
    suspicious_tld = any(hostname.endswith(tld) for tld in _SUSPICIOUS_TLDS)
    lower_url = normalized_url.lower()
    matched_keywords = [kw for kw in _LOGIN_KEYWORDS if kw in lower_url]
    sec_headers_present = [
        h
        for h in (
            "strict-transport-security",
            "content-security-policy",
            "x-frame-options",
            "x-content-type-options",
        )
        if h in response_headers
    ]

    characteristics = {
        "uses_https": scheme == "https",
        "redirect_count": len(redirect_chain),
        "ip_literal_host": ip_literal,
        "punycode_host": punycode,
        "suspicious_tld": suspicious_tld,
        "keyword_matches": matched_keywords,
        "security_headers_present": sec_headers_present,
    }

    patterns: list[dict[str, str]] = []
    if scheme != "https":
        patterns.append(
            {
                "rule_id": "HTTP_WITHOUT_TLS",
                "severity": "medium",
                "detail": "Destination uses unencrypted HTTP rather than HTTPS.",
            }
        )
    if ip_literal:
        patterns.append(
            {
                "rule_id": "IP_LITERAL_HOST",
                "severity": "medium",
                "detail": "URL references a raw IP address instead of a domain name.",
            }
        )
    if punycode:
        patterns.append(
            {
                "rule_id": "PUNYCODE_HOSTNAME",
                "severity": "medium",
                "detail": "Hostname contains punycode ('xn--'), which may indicate homograph lookalikes.",
            }
        )
    if suspicious_tld:
        patterns.append(
            {
                "rule_id": "COMMON_ABUSE_TLD",
                "severity": "low",
                "detail": f"Hostname uses a TLD ({hostname.rsplit('.', 1)[-1]}) frequently seen in disposable domains.",
            }
        )
    if matched_keywords:
        patterns.append(
            {
                "rule_id": "CREDENTIAL_OR_PAYMENT_KEYWORDS",
                "severity": "low",
                "detail": f"URL contains sensitive keywords: {', '.join(matched_keywords)}.",
            }
        )
    if len(redirect_chain) >= 2:
        patterns.append(
            {
                "rule_id": "MULTIPLE_REDIRECTS",
                "severity": "low",
                "detail": f"Observed {len(redirect_chain)} HTTP redirects before final destination.",
            }
        )
    if response_headers and not sec_headers_present:
        patterns.append(
            {
                "rule_id": "MISSING_SECURITY_HEADERS",
                "severity": "informational",
                "detail": "Common HTTP security headers (HSTS/CSP/X-Frame-Options) were not observed.",
            }
        )
    return characteristics, patterns


async def inspect_website_safely(
    raw_url: str,
    actor: str = "system",
    enabled_override: bool | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
    resolve_dns: bool = True,
) -> WebsiteInspectionResult:
    """Perform passive, SSRF-protected, rate-limited HTTP metadata inspection."""
    settings = get_settings()
    enabled = (
        settings.website_inspection_enabled
        if enabled_override is None
        else enabled_override
    )

    try:
        normalized_url, scheme, hostname = normalize_and_validate_url(raw_url)
    except InvalidUrlError as exc:
        return WebsiteInspectionResult(
            submitted_url=raw_url,
            normalized_url=None,
            hostname=None,
            scheme=None,
            status="invalid_url",
            error_detail=str(exc),
        )
    except UnsafeDestinationError as exc:
        return WebsiteInspectionResult(
            submitted_url=raw_url,
            normalized_url=None,
            hostname=None,
            scheme=None,
            status="blocked_unsafe",
            error_detail=str(exc),
        )

    # Always enforce destination safety before checking enabled flag
    try:
        validate_public_destination(hostname, resolve_dns=resolve_dns)
    except UnsafeDestinationError as exc:
        return WebsiteInspectionResult(
            submitted_url=raw_url,
            normalized_url=normalized_url,
            hostname=hostname,
            scheme=scheme,
            status="blocked_unsafe",
            error_detail=str(exc),
        )
    except ConnectionError as exc:
        if enabled:
            return WebsiteInspectionResult(
                submitted_url=raw_url,
                normalized_url=normalized_url,
                hostname=hostname,
                scheme=scheme,
                status="unreachable",
                error_detail=str(exc),
            )

    characteristics, patterns = evaluate_observable_rules(
        normalized_url, scheme, hostname, [], {}
    )

    if not enabled:
        return WebsiteInspectionResult(
            submitted_url=raw_url,
            normalized_url=normalized_url,
            hostname=hostname,
            scheme=scheme,
            status="disabled",
            observable_characteristics=characteristics,
            suspicious_patterns=patterns,
            error_detail=(
                "Live website inspection is disabled by default "
                "(WEBSITE_INSPECTION_ENABLED=false). Static URL validation completed."
            ),
        )

    if not check_rate_limit(actor, settings.website_inspection_rate_limit_per_minute):
        return WebsiteInspectionResult(
            submitted_url=raw_url,
            normalized_url=normalized_url,
            hostname=hostname,
            scheme=scheme,
            status="rate_limited",
            error_detail="Website inspection rate limit exceeded. Try again shortly.",
        )

    redirect_chain: list[dict[str, Any]] = []
    current_url = normalized_url
    max_redirects = settings.website_inspection_max_redirects
    max_bytes = settings.website_inspection_max_bytes
    timeout = settings.website_inspection_timeout_seconds

    try:
        async with httpx.AsyncClient(
            follow_redirects=False,
            timeout=timeout,
            transport=transport,
            headers={"User-Agent": "AEGIS-X-Passive-Inspector/0.2 (+authorized-research)"},
        ) as client:
            for _ in range(max_redirects + 1):
                async with client.stream("GET", current_url) as resp:
                    status_code = resp.status_code
                    if status_code in (301, 302, 303, 307, 308):
                        location = resp.headers.get("location")
                        if not location:
                            break
                        next_url = urljoin(current_url, location)
                        redirect_chain.append(
                            {"from_url": current_url, "to_url": next_url, "status_code": status_code}
                        )
                        try:
                            next_norm, next_scheme, next_host = normalize_and_validate_url(next_url)
                            validate_public_destination(next_host, resolve_dns=resolve_dns)
                        except (InvalidUrlError, UnsafeDestinationError) as exc:
                            return WebsiteInspectionResult(
                                submitted_url=raw_url,
                                normalized_url=normalized_url,
                                hostname=hostname,
                                scheme=scheme,
                                status="blocked_unsafe",
                                final_url=next_url,
                                redirect_chain=redirect_chain,
                                error_detail=f"Redirect target blocked: {exc}",
                            )
                        current_url = next_norm
                        scheme = next_scheme
                        hostname = next_host
                        continue

                    safe_headers = {
                        k.lower(): v[:255]
                        for k, v in resp.headers.items()
                        if k.lower() in _SAFE_HEADERS
                    }
                    chunks: list[bytes] = []
                    total_bytes = 0
                    async for chunk in resp.aiter_bytes():
                        remaining = max_bytes - total_bytes
                        if remaining <= 0:
                            break
                        chunks.append(chunk[:remaining])
                        total_bytes += min(len(chunk), remaining)

                    body_bytes = b"".join(chunks)
                    title: str | None = None
                    content_type = safe_headers.get("content-type", "")
                    if "text/html" in content_type.lower():
                        decoded = body_bytes.decode("utf-8", errors="ignore")
                        match = _TITLE_RE.search(decoded)
                        if match:
                            title = re.sub(r"\s+", " ", match.group(1)).strip()[:255]

                    chars, pats = evaluate_observable_rules(
                        current_url, scheme, hostname, redirect_chain, safe_headers
                    )
                    return WebsiteInspectionResult(
                        submitted_url=raw_url,
                        normalized_url=normalized_url,
                        hostname=hostname,
                        scheme=scheme,
                        status="completed",
                        http_status_code=status_code,
                        final_url=current_url,
                        redirect_chain=redirect_chain,
                        response_headers=safe_headers,
                        response_size_bytes=total_bytes,
                        page_title=title,
                        observable_characteristics=chars,
                        suspicious_patterns=pats,
                    )

            return WebsiteInspectionResult(
                submitted_url=raw_url,
                normalized_url=normalized_url,
                hostname=hostname,
                scheme=scheme,
                status="unreachable",
                final_url=current_url,
                redirect_chain=redirect_chain,
                error_detail=f"Exceeded maximum redirect hops ({max_redirects}).",
            )
    except httpx.TimeoutException:
        return WebsiteInspectionResult(
            submitted_url=raw_url,
            normalized_url=normalized_url,
            hostname=hostname,
            scheme=scheme,
            status="timeout",
            redirect_chain=redirect_chain,
            error_detail=f"Inspection timed out after {timeout}s.",
        )
    except httpx.HTTPError as exc:
        return WebsiteInspectionResult(
            submitted_url=raw_url,
            normalized_url=normalized_url,
            hostname=hostname,
            scheme=scheme,
            status="unreachable",
            redirect_chain=redirect_chain,
            error_detail=f"Website unreachable: {exc}",
        )
