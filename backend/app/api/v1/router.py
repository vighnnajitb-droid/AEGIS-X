"""Versioned API v1 endpoints for AEGIS-X Phase 0."""

from datetime import datetime, timezone
from urllib.parse import urlparse
import socket

import httpx
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.orchestrator import get_orchestrator
from app.agents.schemas import AgentInput, AgentOutput, AgentRole
from app.core.config import get_settings
from app.database.chroma_client import get_chroma_client
from app.database.neo4j_client import get_neo4j_client
from app.database.session import check_database_health, get_db_session
from app.models.intelligence import AgentExecution
from app.models.investigation import Complaint, Evidence, Indicator, Investigation
from app.schemas.system import (
    AgentsListResponse,
    DashboardOverviewResponse,
    DatabaseCounts,
    HealthResponse,
    ModuleSummary,
    ServiceProbe,
    SystemStatusResponse,
)

router = APIRouter()

APPLICATION_MODULES: list[ModuleSummary] = [
    ModuleSummary(id=1, slug="command-centre", name="Command Centre", group="Operations", status="foundation_active"),
    ModuleSummary(id=2, slug="ncrp-complaints", name="NCRP Complaint Management", group="Intake & Triage", status="foundation_active"),
    ModuleSummary(id=3, slug="live-cyber-radar", name="Live Cyber Radar", group="Operations", status="phase0_placeholder"),
    ModuleSummary(id=4, slug="agent-monitor", name="AI Agent Activity Monitor", group="Intelligence & AI", status="foundation_active"),
    ModuleSummary(id=5, slug="threat-intelligence", name="Threat Intelligence Centre", group="Intelligence & AI", status="foundation_active"),
    ModuleSummary(id=6, slug="website-investigation", name="Website Investigation", group="Investigations", status="foundation_active"),
    ModuleSummary(id=7, slug="payment-intelligence", name="Payment Intelligence", group="Investigations", status="foundation_active"),
    ModuleSummary(id=8, slug="neural-threat-graph", name="Neural Threat Graph", group="Intelligence & AI", status="phase0_placeholder"),
    ModuleSummary(id=9, slug="investigation-room", name="Investigation Room", group="Investigations", status="foundation_active"),
    ModuleSummary(id=10, slug="investigation-replay", name="Investigation Replay", group="Investigations", status="phase0_placeholder"),
    ModuleSummary(id=11, slug="threat-predictor", name="Threat Predictor", group="Analytics", status="phase0_placeholder"),
    ModuleSummary(id=12, slug="global-cyber-map", name="Global Cyber Map", group="Analytics", status="phase0_placeholder"),
    ModuleSummary(id=13, slug="attack-surface", name="Attack Surface Monitor", group="Operations", status="phase0_placeholder"),
    ModuleSummary(id=14, slug="risk-analytics", name="Risk Analytics", group="Analytics", status="foundation_active"),
    ModuleSummary(id=15, slug="incident-response", name="Incident Response Centre", group="Response & Evidence", status="phase0_placeholder"),
    ModuleSummary(id=16, slug="evidence-vault", name="Evidence Vault", group="Response & Evidence", status="foundation_active"),
    ModuleSummary(id=17, slug="intelligence-reports", name="Intelligence Reports", group="Response & Evidence", status="phase0_placeholder"),
    ModuleSummary(id=18, slug="historical-investigations", name="Historical Investigations", group="Investigations", status="phase0_placeholder"),
    ModuleSummary(id=19, slug="collaborative-workspace", name="Collaborative Workspace", group="Operations", status="phase0_placeholder"),
    ModuleSummary(id=20, slug="system-settings", name="System Settings", group="Administration", status="foundation_active"),
]


def _tcp_probe(host: str, port: int, timeout: float = 0.5) -> bool:
    """Perform a non-blocking short TCP check for optional local services."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


async def _probe_ollama(base_url: str) -> ServiceProbe:
    """Check whether local Ollama inference server is reachable."""
    try:
        async with httpx.AsyncClient(timeout=0.8) as client:
            resp = await client.get(f"{base_url.rstrip('/')}/api/tags")
            if resp.status_code == 200:
                return ServiceProbe(
                    name="Ollama Local LLM",
                    status="connected",
                    source="real",
                    required_in_phase0=False,
                    detail=f"Reachable at {base_url}",
                )
    except Exception:
        pass
    return ServiceProbe(
        name="Ollama Local LLM",
        status="unavailable",
        source="unavailable",
        required_in_phase0=False,
        detail=f"Not reachable at {base_url} (optional in Phase 0).",
    )


@router.get("/health", response_model=HealthResponse, tags=["System"])
async def get_health() -> HealthResponse:
    """Return service liveness and real database connectivity status."""
    settings = get_settings()
    db_health = await check_database_health()
    overall = "healthy" if db_health["status"] == "connected" else "degraded"
    return HealthResponse(
        status=overall,
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        database_status=db_health["status"],
        database_dialect=db_health["dialect"],
        timestamp=datetime.now(timezone.utc),
    )


@router.get("/system/status", response_model=SystemStatusResponse, tags=["System"])
async def get_system_status() -> SystemStatusResponse:
    """Return honest connection status for core and optional infrastructure."""
    settings = get_settings()
    db_health = await check_database_health()
    neo4j_status = await get_neo4j_client().check_status()
    chroma_status = await get_chroma_client().check_status()
    ollama_probe = await _probe_ollama(settings.ollama_base_url)

    parsed_redis = urlparse(settings.redis_url)
    redis_host = parsed_redis.hostname or "localhost"
    redis_port = parsed_redis.port or 6379
    redis_ok = _tcp_probe(redis_host, redis_port)

    services = [
        ServiceProbe(
            name=f"Primary Database ({db_health['dialect']})",
            status="connected" if db_health["status"] == "connected" else "unavailable",
            source="real" if db_health["status"] == "connected" else "unavailable",
            required_in_phase0=True,
            detail=db_health.get("detail", "Connected and responding to SELECT 1."),
        ),
        ServiceProbe(
            name="Redis Cache & Broker",
            status="connected" if redis_ok else "unavailable",
            source="real" if redis_ok else "unavailable",
            required_in_phase0=False,
            detail=(
                f"Reachable at {redis_host}:{redis_port}"
                if redis_ok
                else f"Not reachable at {redis_host}:{redis_port} (optional in Phase 0)."
            ),
        ),
        ServiceProbe(
            name="Neo4j Graph Store",
            status=(
                "connected"
                if neo4j_status.connected
                else ("not_configured" if not neo4j_status.configured else "unavailable")
            ),
            source="real" if neo4j_status.connected else "unavailable",
            required_in_phase0=False,
            detail=neo4j_status.detail,
        ),
        ServiceProbe(
            name="ChromaDB Vector Store",
            status="connected" if chroma_status.connected else "unavailable",
            source="real" if chroma_status.connected else "unavailable",
            required_in_phase0=False,
            detail=chroma_status.detail,
        ),
        ollama_probe,
    ]

    return SystemStatusResponse(
        environment=settings.environment,
        version=settings.app_version,
        services=services,
        osint_providers_configured=settings.osint_key_status(),
        timestamp=datetime.now(timezone.utc),
    )


@router.get("/agents", response_model=AgentsListResponse, tags=["Agents"])
async def list_agents() -> AgentsListResponse:
    """Return the six specialized AEGIS-X agents and their Phase 0 configuration."""
    configs = get_orchestrator().list_configs()
    return AgentsListResponse(
        total=len(configs),
        mode="demonstration",
        disclaimer=(
            "Phase 0 agent architecture is active in demonstration mode. "
            "Outputs are structural previews and not live threat intelligence."
        ),
        agents=configs,
    )


@router.post("/agents/{role}/demo-run", response_model=AgentOutput, tags=["Agents"])
async def run_agent_demo(
    role: AgentRole,
    agent_input: AgentInput,
    db: AsyncSession = Depends(get_db_session),
) -> AgentOutput:
    """Execute a clearly labeled Phase 0 demonstration run for a specialized agent."""
    return await get_orchestrator().run_agent(role, agent_input, db_session=db)


@router.get("/dashboard/overview", response_model=DashboardOverviewResponse, tags=["Dashboard"])
async def get_dashboard_overview(
    db: AsyncSession = Depends(get_db_session),
) -> DashboardOverviewResponse:
    """Return Phase 0 platform overview with real database row counts."""
    settings = get_settings()
    orchestrator = get_orchestrator()

    try:
        inv_count = (await db.execute(select(func.count()).select_from(Investigation))).scalar_one()
        comp_count = (await db.execute(select(func.count()).select_from(Complaint))).scalar_one()
        ind_count = (await db.execute(select(func.count()).select_from(Indicator))).scalar_one()
        ev_count = (await db.execute(select(func.count()).select_from(Evidence))).scalar_one()
        exec_count = (await db.execute(select(func.count()).select_from(AgentExecution))).scalar_one()
        counts = DatabaseCounts(
            source="real",
            investigations=inv_count,
            complaints=comp_count,
            indicators=ind_count,
            evidence_items=ev_count,
            agent_executions=exec_count,
        )
    except Exception:
        counts = DatabaseCounts(source="unavailable")

    return DashboardOverviewResponse(
        platform_name=settings.app_name,
        tagline="Detect. Investigate. Correlate. Remember. Predict. Protect.",
        phase="Phase 0: Foundation & Architecture",
        environment=settings.environment,
        database_counts=counts,
        registered_agents=len(orchestrator.list_configs()),
        modules=APPLICATION_MODULES,
        timestamp=datetime.now(timezone.utc),
    )
