# AEGIS-X API Documentation (Phase 0)

Interactive OpenAPI documentation is served automatically by FastAPI when running:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- OpenAPI JSON: `http://localhost:8000/openapi.json`

## Phase 0 Endpoints (`/api/v1`)

| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Liveness and database connectivity check |
| `GET` | `/api/v1/system/status` | Real vs. unavailable status of PostgreSQL, Neo4j, ChromaDB, Redis, Ollama, and OSINT keys |
| `GET` | `/api/v1/agents` | Roster, configuration, and status of the 6 specialized agents |
| `GET` | `/api/v1/dashboard/overview` | Honest Phase 0 overview of modules, database counts, and agent readiness |
