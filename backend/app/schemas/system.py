"""Pydantic response schemas for Phase 0 system, agent, and dashboard endpoints."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.agents.schemas import AgentConfig


class HealthResponse(BaseModel):
    status: Literal["healthy", "degraded"]
    service: str
    version: str
    environment: str
    database_status: str
    database_dialect: str
    timestamp: datetime


class ServiceProbe(BaseModel):
    name: str
    status: Literal["connected", "unavailable", "not_configured"]
    source: Literal["real", "unavailable"]
    required_in_phase0: bool
    detail: str


class SystemStatusResponse(BaseModel):
    environment: str
    version: str
    phase: str = "Phase 0: Foundation & Architecture"
    services: list[ServiceProbe]
    osint_providers_configured: dict[str, bool]
    timestamp: datetime


class AgentsListResponse(BaseModel):
    total: int
    mode: str = "demonstration"
    disclaimer: str
    agents: list[AgentConfig]


class ModuleSummary(BaseModel):
    id: int
    slug: str
    name: str
    group: str
    status: Literal["foundation_active", "phase0_placeholder"]


class DatabaseCounts(BaseModel):
    source: Literal["real", "unavailable"]
    investigations: int | None = None
    complaints: int | None = None
    indicators: int | None = None
    evidence_items: int | None = None
    agent_executions: int | None = None


class DashboardOverviewResponse(BaseModel):
    platform_name: str
    tagline: str
    phase: str
    environment: str
    database_counts: DatabaseCounts
    registered_agents: int
    modules: list[ModuleSummary] = Field(default_factory=list)
    timestamp: datetime
