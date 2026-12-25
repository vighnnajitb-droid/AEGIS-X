# AEGIS-X Hackathon Demonstration Guide

All seeded records are explicitly prefixed with `[SIMULATED]` and use reserved `.example` domains.

## 1. Seed the Idempotent Demo Dataset
You **must** explicitly set `AEGIS_DEMO_PASSWORD` (minimum 12 characters). No default password is stored in the codebase.

```powershell
cd "C:\Users\vighn_kfsx28q\.gemini\antigravity\scratch\aegis-x\backend"
$env:AEGIS_DEMO_PASSWORD = "<YOUR_STRONG_PASSWORD_MIN_12_CHARS>"
.\.venv\Scripts\python.exe scripts/seed_demo.py
```
Running this script multiple times will not create duplicates.

## 2. Demo Accounts (Seeded Only When You Run `seed_demo.py`)
- **Lead Investigator:** `lead@aegis-demo.example`
- **Analyst:** `analyst@aegis-demo.example`
- **Password:** the exact value you supplied in `AEGIS_DEMO_PASSWORD`.

## 3. Recommended Live Walkthrough (5–7 Minutes)
1. **Command Centre (`/`)** — Real DB-backed complaint, indicator, evidence, and risk counts.
2. **NCRP Complaint Management (`/ncrp-complaints`)** — Open `SIM-NCRP-2026-001` to show raw record preservation and `unverified_lead` indicators.
3. **Payment Intelligence (`/payment-intelligence`)** — Filter `Shared across 2+ complaints` to highlight `demo-merchant@ybl` and explain the non-attribution policy.
4. **Neural Threat Graph (`/neural-threat-graph`)** — Pan/zoom the Cytoscape.js graph, filter by entity type, and inspect `SHARES_INDICATOR` edges.
5. **Website Intelligence (`/website-investigation`)** — Submit `http://127.0.0.1/admin` to demonstrate real SSRF blocking (`blocked_unsafe`).
6. **Evidence Vault (`/evidence-vault`)** — Click **Verify SHA-256** to verify live integrity.
7. **Agent Command Network (`/agent-monitor`)** — Show the 6-agent pipeline, deterministic fallback status, and **Approve / Revise / Reject** controls.
8. **Investigation Room (`/investigation-room`)** — Open `CASE-SIM-2026-001` to show the unified chronological timeline.
9. **Predictive Intelligence (`/predictive-intelligence`)** — Show real historical volume and confidence-interval limitations.
10. **Investigation Reports (`/intelligence-reports`)** — Download the generated PDF/JSON draft report and approve as Lead Investigator.
11. **Audit & Activity (`/audit-activity`)** — Show the immutable audit trail.
