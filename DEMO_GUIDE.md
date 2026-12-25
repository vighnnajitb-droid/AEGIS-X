# AEGIS-X Hackathon Demonstration Guide

All seeded records are explicitly prefixed with `[SIMULATED]` and use reserved `.example` domains.

## 1. Seed the Idempotent Demo Dataset
```powershell
cd "C:\Users\vighn_kfsx28q\.gemini\antigravity\scratch\aegis-x\backend"
.\.venv\Scripts\python.exe scripts/seed_demo.py
```
Running this script multiple times will not create duplicates.

## 2. Demo Accounts (Seeded Locally Only)
- **Lead Investigator:** `lead@aegis-demo.example`
- **Analyst:** `analyst@aegis-demo.example`
- **Default dev password:** `DemoOnly!2026` (override with `$env:AEGIS_DEMO_PASSWORD`)

## 3. Recommended Live Walkthrough (5–7 Minutes)
1. **Command Centre (`/`)** — Show real DB-backed complaint, indicator, evidence, and risk counts.
2. **NCRP Complaint Management (`/ncrp-complaints`)** — Open `SIM-NCRP-2026-001` to show raw record preservation, extracted indicators, and `unverified_lead` labels.
3. **Payment Intelligence (`/payment-intelligence`)** — Filter `Shared across 2+ complaints` to highlight `demo-merchant@ybl` and explain the non-attribution policy.
4. **Neural Threat Graph (`/neural-threat-graph`)** — Pan/zoom the Cytoscape.js graph, filter by entity type, and click a node to show its source metadata and `SHARES_INDICATOR` edges.
5. **Website Intelligence (`/website-investigation`)** — Attempt `http://127.0.0.1/admin` to demonstrate real SSRF blocking (`blocked_unsafe`).
6. **Evidence Vault (`/evidence-vault`)** — Click **Verify SHA-256** on `[SIMULATED] Static Metadata: kyc-update.example.com` to demonstrate live integrity verification.
7. **Agent Command Network (`/agent-monitor`)** — Show the 6-agent pipeline, handoffs, deterministic fallback badge, and click **Approve / Revise / Reject** on a pending finding.
8. **Investigation Room (`/investigation-room`)** — Open `CASE-SIM-2026-001` to show the unified chronological timeline, linked indicators, related complaints, and notes.
9. **Predictive Intelligence (`/predictive-intelligence`)** — Show real Recharts historical volume and honest confidence-interval limitations.
10. **Investigation Reports (`/intelligence-reports`)** — Download the generated **PDF** and **JSON** draft report, then approve as Lead Investigator.
11. **Audit & Activity (`/audit-activity`)** — Show the complete immutable audit trail of every action taken during the demo.
