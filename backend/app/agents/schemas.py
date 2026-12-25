"""Typed Pydantic contracts for AEGIS-X specialized agents."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any
import uuid

from pydantic import BaseModel, Field


class AgentRole(str, Enum):
    """The six specialized agent roles in AEGIS-X."""

    PATROL = "patrol"
    INTELLIGENCE = "intelligence"
    INVESTIGATION = "investigation"
    CORRELATION = "correlation"
    RISK = "risk"
    RESPONSE = "response"


class AgentConfig(BaseModel):
    """Configuration metadata for an AEGIS-X agent."""

    name: str
    role: AgentRole
    description: str
    timeout_seconds: float = 15.0
    requires_human_approval: bool = False
    model_provider: str = "ollama"
    enabled: bool = True
    phase0_mode: str = "demonstration"


class AgentInput(BaseModel):
    """Structured input passed to an agent execution."""

    task_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    investigation_id: str | None = None
    prompt: str = Field(..., min_length=1, max_length=4000)
    context: dict[str, Any] = Field(default_factory=dict)
    requested_by: str = "system"


class AgentOutput(BaseModel):
    """Structured, explainable output returned by an agent."""

    task_id: str
    agent_name: str
    role: AgentRole
    status: str = "completed"
    is_demonstration: bool = True
    summary: str
    findings: list[dict[str, Any]] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0, default=0.0)
    requires_human_approval: bool = False
    execution_ms: float = 0.0
    disclaimer: str = (
        "Phase 0 demonstration output. Not derived from live threat intelligence."
    )
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
