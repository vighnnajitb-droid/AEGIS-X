# AEGIS-X Security Posture & Controls

## Implemented Controls
- **Authentication & RBAC**: PBKDF2-HMAC-SHA256 salted password hashing (310,000 iterations), HS256 JWT tokens, least-privilege roles (`admin`, `lead_investigator`, `analyst`, `viewer`). Report approval requires `lead_investigator` or `admin`.
- **SSRF & Network Safety**: `website_inspector.py` blocks non-HTTP/HTTPS schemes, embedded credentials, non-standard ports, `localhost`, `.local`, `.internal`, RFC1918 private networks, link-local/metadata IPs (`169.254.169.254`), loopback, and redirect-hop SSRF bypasses (`follow_redirects=False`). Live inspection defaults to **disabled** (`WEBSITE_INSPECTION_ENABLED=false`).
- **Safe File Handling**: Strict extension and size validation on CSV/XLSX and evidence uploads, macro-free XLSX parsing (`read_only=True, data_only=True`), UUID server-side filenames (internal paths never returned in API responses), and spreadsheet formula-injection sanitization.
- **Evidence Integrity**: SHA-256 hashing on uploaded files and metadata snapshots, append-only custody transfer log, live `/verify` recomputation, and `X-Content-Type-Options: nosniff` on evidence viewing.
- **Human-in-the-Loop**: AI outputs and shared indicators are explicitly labeled as unverified leads; reports remain `draft` until authorized human approval.
- **Audit Logging**: Security-relevant operations persist to `audit_events`.

## Known Limitations & Render Storage Warning
- **Ephemeral Filesystem on Render:** Standard Render web service storage is **ephemeral** — uploaded complaint CSV/XLSX files (`./data/uploads`) and evidence files (`./data/evidence`) are **not persistent** across deploys/restarts unless a Render Persistent Disk or S3-compatible object storage is configured.
- **Public Registration:** Disabled by default (`ALLOW_PUBLIC_REGISTRATION=false`); privileged roles cannot be self-assigned in production.
- **Local Dev:** Defaults to SQLite locally; production enforces PostgreSQL (`DATABASE_URL`), non-default `JWT_SECRET_KEY` (≥ 32 chars), and non-wildcard `CORS_ORIGINS`.
- External OSINT API calls remain disabled (`not_queried`) unless explicitly configured.
- Rate limiting for website inspection is in-memory per process; multi-worker production deployments should back it with Redis.
