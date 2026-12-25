# AEGIS-X Security Architecture & Controls

## Core Principles (Phase 0)
- **Zero Hardcoded Secrets**: All credentials, API keys, and JWT secrets are loaded from environment variables via `pydantic-settings`.
- **Server-Side OSINT Isolation**: External threat intelligence API keys (`VIRUSTOTAL_API_KEY`, `ABUSEIPDB_API_KEY`, `OTX_API_KEY`, `SHODAN_API_KEY`, `GOOGLE_SAFE_BROWSING_API_KEY`) are never exposed to the frontend.
- **Authentication & RBAC**: JWT token handling (`HS256`), password hashing (`bcrypt`/`passlib`), and `Role`/`User` models with `AuditEvent` logging are established in `backend/app/security/` and `backend/app/core/security.py`.
- **Safe Website Inspection Design**: Website investigation is architected to run in isolated environments without executing untrusted downloads or unknown binaries.
- **Human-in-the-Loop**: Consequential response actions require explicit human approval (`requires_human_approval` flag in agent contracts).
