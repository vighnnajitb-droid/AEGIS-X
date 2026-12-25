"""Central agent orchestrator for AEGIS-X."""

from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.agents.schemas import AgentConfig, AgentInput, AgentOutput, AgentRole
from app.agents.specialists import (
    CorrelationAgent,
    IntelligenceAgent,
    InvestigationAgent,
    PatrolAgent,
    ResponseAgent,
    RiskAgent,
)
from app.models.intelligence import AgentExecution


class AgentOrchestrator:
    """Registry and execution coordinator for the six specialized AEGIS-X agents."""

    def __init__(self) -> None:
        agents: list[BaseAgent] = [
            PatrolAgent(),
            IntelligenceAgent(),
            InvestigationAgent(),
            CorrelationAgent(),
            RiskAgent(),
            ResponseAgent(),
        ]
        self._registry: dict[AgentRole, BaseAgent] = {
            agent.config.role: agent for agent in agents
        }

    def list_configs(self) -> list[AgentConfig]:
        """Return configuration metadata for all registered agents."""
        return [agent.config for agent in self._registry.values()]

    def get_agent(self, role: AgentRole) -> BaseAgent:
        """Retrieve an agent by role."""
        return self._registry[role]

    async def run_agent(
        self,
        role: AgentRole,
        agent_input: AgentInput,
        db_session: AsyncSession | None = None,
        workflow_run_id: str | None = None,
    ) -> AgentOutput:
        """Execute a single agent and optionally persist an AgentExecution record."""
        agent = self.get_agent(role)
        started_at = datetime.now(timezone.utc)
        output = await agent.execute(agent_input)
        completed_at = datetime.now(timezone.utc)

        if db_session is not None:
            record = AgentExecution(
                agent_name=agent.config.name,
                workflow_run_id=workflow_run_id,
                status=output.status,
                is_demonstration=output.is_demonstration,
                input_payload=agent_input.model_dump(mode="json"),
                output_payload=output.model_dump(mode="json"),
                started_at=started_at,
                completed_at=completed_at,
            )
            db_session.add(record)
            await db_session.commit()

        return output


_orchestrator: AgentOrchestrator | None = None


def get_orchestrator() -> AgentOrchestrator:
    """Return singleton AgentOrchestrator instance."""
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = AgentOrchestrator()
    return _orchestrator
