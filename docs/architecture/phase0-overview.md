# AEGIS-X Phase 0 Architecture Overview

## System Layers

1. **Presentation Layer (`frontend/`)**
   - React + TypeScript + Vite + Tailwind CSS
   - 20-module Command Centre shell with explicit Phase 0 operational boundaries
   - Visualization libraries prepared: Three.js, Recharts, Cytoscape.js

2. **API & Orchestration Layer (`backend/app/api/`, `backend/app/core/`)**
   - FastAPI with `/api/v1` versioned routing
   - Pydantic v2 request/response validation
   - Structured JSON/console logging & standard error handlers

3. **Agentic Intelligence Layer (`backend/app/agents/`, `backend/app/workflows/`)**
   - Six specialized agents: Patrol, Intelligence, Investigation, Correlation, Risk, Response
   - Typed `AgentInput` / `AgentOutput` Pydantic contracts
   - Central `AgentOrchestrator` with timeout management & LangGraph workflow foundation
   - Phase 0 returns clearly labeled `demonstration` outputs without fabricating threat findings

4. **Data & Persistence Layer (`backend/app/database/`, `backend/app/models/`)**
   - PostgreSQL primary source of truth via SQLAlchemy 2.0 + Alembic migrations
   - Optional Neo4j (`neo4j_client.py`) and ChromaDB (`chroma_client.py`) interfaces
   - Redis / Celery coordination ready for background tasks
