"""Base agent interface with timeout management and structured error handling."""

from abc import ABC, abstractmethod
import asyncio
import time

from app.agents.schemas import AgentConfig, AgentInput, AgentOutput
from app.core.logging import get_logger

logger = get_logger(__name__)


class BaseAgent(ABC):
    """Abstract base class for all AEGIS-X specialized agents."""

    config: AgentConfig

    @abstractmethod
    async def _run(self, agent_input: AgentInput) -> AgentOutput:
        """Execute agent-specific reasoning logic."""

    async def execute(self, agent_input: AgentInput) -> AgentOutput:
        """Run the agent with timeout enforcement and safe error containment."""
        started = time.perf_counter()
        try:
            output = await asyncio.wait_for(
                self._run(agent_input),
                timeout=self.config.timeout_seconds,
            )
            output.execution_ms = round((time.perf_counter() - started) * 1000, 2)
            return output
        except asyncio.TimeoutError:
            elapsed = round((time.perf_counter() - started) * 1000, 2)
            logger.warning(
                "Agent %s timed out after %.2fs",
                self.config.name,
                self.config.timeout_seconds,
            )
            return AgentOutput(
                task_id=agent_input.task_id,
                agent_name=self.config.name,
                role=self.config.role,
                status="timeout",
                is_demonstration=True,
                summary=(
                    f"{self.config.name} exceeded timeout of "
                    f"{self.config.timeout_seconds}s."
                ),
                confidence=0.0,
                requires_human_approval=self.config.requires_human_approval,
                execution_ms=elapsed,
            )
        except Exception as exc:
            elapsed = round((time.perf_counter() - started) * 1000, 2)
            logger.exception("Agent %s failed: %s", self.config.name, exc)
            return AgentOutput(
                task_id=agent_input.task_id,
                agent_name=self.config.name,
                role=self.config.role,
                status="error",
                is_demonstration=True,
                summary=f"{self.config.name} encountered an execution error.",
                findings=[{"error": str(exc)}],
                confidence=0.0,
                requires_human_approval=self.config.requires_human_approval,
                execution_ms=elapsed,
            )
