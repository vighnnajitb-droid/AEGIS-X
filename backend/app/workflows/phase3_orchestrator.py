"""Phase 3 multi-agent orchestrator with isolated memory, handoffs, persistence, and human review."""

from datetime import datetime, timezone
from typing import Any
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.ollama_client import OllamaAdapter
from app.agents.orchestrator import get_orchestrator
from app.agents.provider import NvidiaNimAdapter, select_provider_name
from app.agents.schemas import AgentInput, AgentRole
from app.core.config import get_settings
from app.models.audit import AuditEvent
from app.models.investigation import (
    Complaint,
    ComplaintIndicator,
    Indicator,
    Investigation,
)
from app.models.phase2 import EvidenceRecord, ExplainableRiskAssessment
from app.models.phases3_8 import AgentFindingReview, AgentWorkflowRun

ORDERED_PIPELINE: list[AgentRole] = [
    AgentRole.PATROL,
    AgentRole.INTELLIGENCE,
    AgentRole.INVESTIGATION,
    AgentRole.CORRELATION,
    AgentRole.RISK,
    AgentRole.RESPONSE,
]


async def build_isolated_investigation_memory(
    db: AsyncSession,
    investigation_id: uuid.UUID | None,
) -> dict[str, Any]:
    """Assemble strictly scoped contextual memory for a single investigation."""
    if investigation_id is None:
        return {
            "scope": "global_unscoped",
            "investigation_id": None,
            "complaint_ref": None,
            "indicator_count": 0,
            "evidence_count": 0,
            "risk_assessment_count": 0,
            "note_count": 0,
        }

    inv = (
        await db.execute(
            select(Investigation).where(Investigation.id == investigation_id)
        )
    ).scalars().first()
    if inv is None:
        return {"scope": "missing", "investigation_id": str(investigation_id)}

    complaint_ref: str | None = None
    indicator_count = 0
    if inv.complaint_id:
        comp = (
            await db.execute(
                select(Complaint).where(Complaint.id == inv.complaint_id)
            )
        ).scalars().first()
        if comp:
            complaint_ref = comp.reference_number
            links = (
                await db.execute(
                    select(Indicator.id)
                    .join(ComplaintIndicator, ComplaintIndicator.indicator_id == Indicator.id)
                    .where(ComplaintIndicator.complaint_id == comp.id)
                )
            ).scalars().all()
            indicator_count = len(set(links))

    ev_count = len(
        (
            await db.execute(
                select(EvidenceRecord.id).where(
                    EvidenceRecord.investigation_id == inv.id
                )
            )
        ).scalars().all()
    )
    ra_count = len(
        (
            await db.execute(
                select(ExplainableRiskAssessment.id).where(
                    ExplainableRiskAssessment.investigation_id == inv.id
                )
            )
        ).scalars().all()
    )

    return {
        "scope": "investigation_isolated",
        "investigation_id": str(inv.id),
        "case_number": inv.case_number,
        "complaint_ref": complaint_ref,
        "indicator_count": indicator_count,
        "evidence_count": ev_count,
        "risk_assessment_count": ra_count,
        "note_count": len(inv.notes_json or []),
    }


async def execute_phase3_workflow(
    db: AsyncSession,
    prompt: str,
    started_by: str,
    investigation_id: uuid.UUID | None = None,
    use_ollama: bool = False,
    use_ai: bool = True,
) -> AgentWorkflowRun:
    """Execute the 6-agent coordinated workflow with provider selection, privacy guards, and human review."""
    settings = get_settings()
    selected_policy = select_provider_name()
    nvidia = NvidiaNimAdapter()
    ollama = OllamaAdapter()

    backend_label = "deterministic_baseline"
    if use_ai:
        if selected_policy == "nvidia" and nvidia.is_configured():
            backend_label = "nvidia_nim"
        elif selected_policy == "ollama" and use_ollama:
            ollama_health = await ollama.check_health()
            if ollama_health.get("available"):
                backend_label = "ollama"
        elif use_ollama:
            ollama_health = await ollama.check_health()
            if ollama_health.get("available"):
                backend_label = "ollama"

    memory = await build_isolated_investigation_memory(db, investigation_id)
    safe_external_context = (
        memory
        if settings.allow_external_ai_data_transmission
        else {
            "scope": memory.get("scope"),
            "indicator_count": memory.get("indicator_count", 0),
            "evidence_count": memory.get("evidence_count", 0),
            "risk_assessment_count": memory.get("risk_assessment_count", 0),
        }
    )
    run = AgentWorkflowRun(
        investigation_id=investigation_id,
        status="running",
        inference_backend=backend_label,
        prompt=prompt,
        state_json={"memory": memory, "outputs": []},
        handoffs_json=[],
        errors_json=[],
        started_by=started_by,
        started_at=datetime.now(timezone.utc),
    )
    db.add(run)
    await db.flush()

    orchestrator = get_orchestrator()
    handoffs: list[dict[str, Any]] = []
    outputs: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    previous_role: str | None = None

    for role in ORDERED_PIPELINE:
        try:
            agent_input = AgentInput(
                investigation_id=str(investigation_id) if investigation_id else None,
                prompt=prompt,
                context={"memory": memory, "previous_agent": previous_role},
                requested_by=started_by,
            )
            output = await orchestrator.run_agent(
                role, agent_input, db_session=None, workflow_run_id=str(run.id)
            )
            out_dict = output.model_dump(mode="json")

            if backend_label == "nvidia_nim":
                llm_json, llm_err = await nvidia.generate_structured_json(
                    system_prompt=(
                        f"You are the {output.agent_name} inside AEGIS-X. "
                        "Provide only unverified investigative observations without claiming guilt or attribution."
                    ),
                    user_prompt=f"Authorized metadata context: {safe_external_context}\nTask: {prompt[:600]}",
                )
                if llm_json and isinstance(llm_json.get("summary"), str):
                    out_dict["summary"] = llm_json["summary"][:1000]
                    out_dict["is_demonstration"] = False
                elif llm_err:
                    errors.append({"agent_role": role.value, "fallback": "deterministic_baseline", "error": llm_err})
            elif backend_label == "ollama":
                llm_json = await ollama.generate_structured_json(
                    system_prompt=(
                        f"You are the {output.agent_name} inside AEGIS-X. "
                        "Provide only unverified investigative observations without claiming guilt."
                    ),
                    user_prompt=f"Context: {memory}\nTask: {prompt}",
                )
                if llm_json and isinstance(llm_json.get("summary"), str):
                    out_dict["summary"] = llm_json["summary"][:1000]
                    out_dict["is_demonstration"] = False

            outputs.append(out_dict)
            if previous_role is not None:
                handoffs.append(
                    {
                        "from_agent": previous_role,
                        "to_agent": role.value,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "status": "handed_off",
                    }
                )
            previous_role = role.value

            db.add(
                AgentFindingReview(
                    workflow_run_id=run.id,
                    investigation_id=investigation_id,
                    agent_role=role.value,
                    agent_name=output.agent_name,
                    finding_summary=out_dict["summary"],
                    finding_payload_json=out_dict,
                    verification_status="unverified",
                    review_decision="pending",
                )
            )
        except Exception as exc:
            errors.append({"agent_role": role.value, "error": str(exc)})

    run.state_json = {"memory": memory, "outputs": outputs}
    run.handoffs_json = handoffs
    run.errors_json = errors
    run.status = "awaiting_approval" if not errors else "failed"
    run.completed_at = datetime.now(timezone.utc)

    db.add(
        AuditEvent(
            action="agent_workflow.completed",
            resource_type="agent_workflow_run",
            resource_id=str(run.id),
            outcome="success" if not errors else "partial_failure",
            details=f"6-agent run completed via {backend_label} (status: {run.status}).",
            metadata_json={"started_by": started_by},
        )
    )
    await db.commit()
    await db.refresh(run)
    return run
