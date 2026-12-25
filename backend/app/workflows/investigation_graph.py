"""LangGraph workflow foundation for multi-agent cyber investigations."""

from typing import Any, TypedDict
import uuid

from app.agents.orchestrator import get_orchestrator
from app.agents.schemas import AgentInput, AgentOutput, AgentRole
from app.core.logging import get_logger

logger = get_logger(__name__)


class InvestigationWorkflowState(TypedDict):
    """Shared state passed across the six-agent investigation graph."""

    workflow_run_id: str
    prompt: str
    investigation_id: str | None
    outputs: list[dict[str, Any]]
    requires_human_approval: bool


async def run_phase0_investigation_workflow(
    prompt: str,
    investigation_id: str | None = None,
) -> InvestigationWorkflowState:
    """Execute the 6-agent pipeline using LangGraph if available, else sequential fallback."""
    orchestrator = get_orchestrator()
    run_id = str(uuid.uuid4())
    ordered_roles = [
        AgentRole.PATROL,
        AgentRole.INTELLIGENCE,
        AgentRole.INVESTIGATION,
        AgentRole.CORRELATION,
        AgentRole.RISK,
        AgentRole.RESPONSE,
    ]

    try:
        from langgraph.graph import END, START, StateGraph  # type: ignore[import-not-found]

        graph = StateGraph(InvestigationWorkflowState)

        for role in ordered_roles:

            async def _node(
                state: InvestigationWorkflowState, _role: AgentRole = role
            ) -> dict[str, Any]:
                result: AgentOutput = await orchestrator.run_agent(
                    _role,
                    AgentInput(
                        prompt=state["prompt"],
                        investigation_id=state["investigation_id"],
                    ),
                    workflow_run_id=state["workflow_run_id"],
                )
                updated_outputs = [*state["outputs"], result.model_dump(mode="json")]
                return {
                    "outputs": updated_outputs,
                    "requires_human_approval": state["requires_human_approval"]
                    or result.requires_human_approval,
                }

            graph.add_node(role.value, _node)

        graph.add_edge(START, ordered_roles[0].value)
        for idx in range(len(ordered_roles) - 1):
            graph.add_edge(ordered_roles[idx].value, ordered_roles[idx + 1].value)
        graph.add_edge(ordered_roles[-1].value, END)

        compiled = graph.compile()
        initial_state: InvestigationWorkflowState = {
            "workflow_run_id": run_id,
            "prompt": prompt,
            "investigation_id": investigation_id,
            "outputs": [],
            "requires_human_approval": False,
        }
        return await compiled.ainvoke(initial_state)

    except ImportError:
        logger.info("langgraph not installed; running sequential workflow fallback.")
        outputs: list[dict[str, Any]] = []
        requires_approval = False
        for role in ordered_roles:
            res = await orchestrator.run_agent(
                role,
                AgentInput(prompt=prompt, investigation_id=investigation_id),
                workflow_run_id=run_id,
            )
            outputs.append(res.model_dump(mode="json"))
            requires_approval = requires_approval or res.requires_human_approval
        return {
            "workflow_run_id": run_id,
            "prompt": prompt,
            "investigation_id": investigation_id,
            "outputs": outputs,
            "requires_human_approval": requires_approval,
        }
