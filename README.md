# AEGIS-X

### Agentic Cyber Investigation & Digital Intelligence Ecosystem
**Detect. Investigate. Correlate. Remember. Predict. Protect.**

AEGIS-X is a human-supervised cybercrime investigation and digital intelligence platform covering Phases 0–9: complaint intake (CSV/XLSX), deterministic indicator extraction, shared-indicator correlation, SSRF-protected passive website inspection, payment intelligence, immutable SHA-256 evidence vault, explainable risk assessment, coordinated six-agent workflows with human review, Cytoscape.js Neural Threat Graph, Intelligence Memory, Cyber Patrolling & Alerts, Predictive Intelligence, PDF/JSON reports, and full audit logging.

> **Important:** Use synthetic data for demonstrations. AI observations and shared indicators are unverified leads requiring authorized human review.

---

## Quick Start (Windows PowerShell)

### 1. Environment Configuration
```powershell
Copy-Item .env.example .env
```
All optional services (`NEO4J_*`, `REDIS_URL`, `OLLAMA_*`, OSINT API keys) are non-blocking. Local development runs out of the box with SQLite.

### 2. Backend Setup & Seed Synthetic Demo
```powershell
cd "C:\Users\vighn_kfsx28q\.gemini\antigravity\scratch\aegis-x\backend"
.\.venv\Scripts\python.exe scripts/seed_demo.py
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
API docs: `http://127.0.0.1:8000/docs`

### 3. Frontend Setup
```powershell
cd "C:\Users\vighn_kfsx28q\.gemini\antigravity\scratch\aegis-x\frontend"
npm run dev
```
Open `http://localhost:5173`.

### 4. Automated Testing & Build
```powershell
# Backend (from backend/)
.\.venv\Scripts\python.exe -m pytest -v

# Frontend (from frontend/)
npm test
npm run build
```

---

## Documentation
- [ARCHITECTURE.md](./ARCHITECTURE.md) — System layers, data flow, and optional adapters
- [DEMO_GUIDE.md](./DEMO_GUIDE.md) — End-to-end hackathon demonstration walkthrough
- [SECURITY.md](./SECURITY.md) — RBAC, SSRF protection, evidence integrity, and limitations
- [docs/api/endpoints.md](./docs/api/endpoints.md) — API endpoint summary
- [docs/PRESENTATION_OUTLINE.md](./docs/PRESENTATION_OUTLINE.md) — Live demo / pitch outline
