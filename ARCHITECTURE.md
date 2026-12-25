# AEGIS-X System Architecture

## 1. Layers
- **Frontend (`frontend/`)**: React 18, TypeScript, Vite, Tailwind CSS, React Router, Cytoscape.js, Recharts. Unified 15-module Obsidian/Emerald Command Centre shell.
- **API & Security (`backend/app/api/v1/`, `backend/app/core/`)**: FastAPI versioned `/api/v1` routers with Pydantic v2 validation, JWT + PBKDF2-HMAC-SHA256 authentication, least-privilege RBAC (`admin`, `lead_investigator`, `analyst`, `viewer`), and structured JSON logging.
- **Intelligence & Processing (`backend/app/intelligence/`, `backend/app/evidence/`, `backend/app/services/`)**:
  - Safe CSV/XLSX parser (`file_parser.py`) & formula-injection sanitizer.
  - Deterministic 10-type Cyber Indicator Extraction Engine (`extractor.py`).
  - Deduplication & shared-indicator correlation (`processor.py`).
  - SSRF-protected passive HTTP metadata inspector (`website_inspector.py`).
  - Immutable SHA-256 Evidence Vault (`evidence_service.py`).
  - Explainable deterministic risk assessor (`risk_assessor.py`).
  - Relational Neural Threat Graph builder (`graph_service.py`).
  - ReportLab PDF & structured JSON report generator (`report_service.py`).
  - Statistical moving-average forecasting (`predictive_service.py`).
- **Multi-Agent Layer (`backend/app/agents/`, `backend/app/workflows/`)**:
  - Six agents: `Patrol → Intelligence → Investigation → Correlation → Risk → Response`.
  - Optional local Ollama adapter (`ollama_client.py`) with automatic deterministic fallback.
  - Strictly scoped `investigation_isolated` memory, persisted `AgentWorkflowRun`, `AgentFindingReview`, and SSE snapshot streaming.
- **Persistence (`backend/app/models/`, `backend/alembic/versions/`)**:
  - Migrations `0001` through `0004` supporting both SQLite (local dev/tests) and PostgreSQL (production via Docker Compose).
  - Optional non-blocking probes for Neo4j, ChromaDB, Redis, and Ollama.
