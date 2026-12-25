# AEGIS-X Hackathon Presentation Outline

1. **Problem Statement** — Cybercrime complaints contain rich digital indicators buried in unstructured CSV/XLSX exports. Analysts need correlation, explainability, and evidence integrity without black-box AI hallucinations.
2. **Solution Overview** — AEGIS-X converts complaint records into structured, traceable intelligence under mandatory human supervision.
3. **Key Differentiators**
   - Zero fabricated metrics — every count, graph edge, and chart comes from the live database.
   - Deterministic extraction & SSRF-protected passive inspection as a safe baseline.
   - Six-agent workflow with isolated per-case memory and explicit approval gates.
   - Immutable SHA-256 evidence vault with custody transfer tracking and draft PDF/JSON reports.
4. **Live Demonstration** — Follow [DEMO_GUIDE.md](../DEMO_GUIDE.md) using the idempotent `[SIMULATED]` scenario.
5. **Security & Ethics** — Non-attribution disclaimers, RBAC, human-in-the-loop review, no offensive capabilities.
6. **Production Roadmap** — Docker Compose with PostgreSQL, Redis/Celery workers, Neo4j, ChromaDB, and local Ollama LLM inference.
