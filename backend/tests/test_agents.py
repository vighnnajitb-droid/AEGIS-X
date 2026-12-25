"""Unit tests for the six-agent AI architecture and LangGraph workflow foundation."""

import asyncio

import pytest

from app.agents.base import BaseAgent
from app.agents.orchestrator import AgentOrchestrator
from app.agents.schemas import AgentConfig, AgentInput, AgentOutput, AgentRole
from app.workflows.investigation_graph import run_phase0_investigation_workflow


class _SlowTimeoutAgent(BaseAgent):
    config = AgentConfig(
        name="Slow Test Agent",
        role=AgentRole.PATROL,
        description="Simulates timeout handling",
        timeout_seconds=0.05,
    )

    async def _run(self, agent_input: AgentInput) -> AgentOutput:
        await asyncio.sleep(0.2)
        return AgentOutput(
            task_id=agent_input.task_id,
            agent_name=self.config.name,
            role=self.config.role,
            summary="Should not reach",
        )


@pytest.mark.asyncio
async def test_orchestrator_runs_all_six_agents_in_demo_mode() -> None:
    orchestrator = AgentOrchestrator()
    configs = orchestrator.list_configs()
    assert len(configs) == 6

    for cfg in configs:
        output = await orchestrator.run_agent(
            cfg.role, AgentInput(prompt="Phase 0 unit test")
        )
        assert output.status == "completed"
        assert output.is_demonstration is True
        if cfg.role == AgentRole.RESPONSE:
            assert output.requires_human_approval is True


@pytest.mark.asyncio
async def test_agent_timeout_is_safely_contained() -> None:
    agent = _SlowTimeoutAgent()
    result = await agent.execute(AgentInput(prompt="Trigger timeout"))
    assert result.status == "timeout"
    assert result.is_demonstration is True


@pytest.mark.asyncio
async def test_investigation_workflow_executes_all_six_stages() -> None:
    state = await run_phase0_investigation_workflow("Phase 0 workflow test")
    assert len(state["outputs"]) == 6
    assert state["requires_human_approval"] is True
