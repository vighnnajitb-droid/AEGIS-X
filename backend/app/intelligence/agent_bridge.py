"""Bridge connecting the 6-agent architecture to real complaint intelligence data."""

from typing import Any

import httpx

from app.agents.orchestrator import get_orchestrator
from app.agents.schemas import AgentInput, AgentRole
from app.core.config import get_settings


async def _check_ollama_available() -> bool:
    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=0.5) as client:
            resp = await client.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags")
            return resp.status_code == 200
    except Exception:
        return False


async def analyze_investigation_with_agents(
    investigation_id: str,
    complaint_summary: str,
    extracted_indicators: list[dict[str, Any]],
    shared_indicators: list[dict[str, Any]],
) -> dict[str, Any]:
    """Run the 6-agent workflow over real extracted facts with explicit epistemic separation."""
    ollama_available = await _check_ollama_available()
    orchestrator = get_orchestrator()

    role_prompts = {
        AgentRole.PATROL: (
            f"Identify monitoring requirements for {len(extracted_indicators)} extracted indicators."
        ),
        AgentRole.INTELLIGENCE: (
            f"Organize available intelligence for complaint summary: {complaint_summary[:300]}"
        ),
        AgentRole.INVESTIGATION: (
            f"Analyze structured complaint facts with {len(extracted_indicators)} indicators."
        ),
        AgentRole.CORRELATION: (
            f"Evaluate {len(shared_indicators)} indicator(s) shared across multiple complaints. "
            "Do not assume common ownership."
        ),
        AgentRole.RISK: (
            "Explain evidence-based risk factors using only verified facts without confirming criminality."
        ),
        AgentRole.RESPONSE: (
            "Prepare draft investigation summary and human-reviewed recommendations."
        ),
    }

    ai_observations: list[dict[str, Any]] = []
    for role, prompt in role_prompts.items():
        output = await orchestrator.run_agent(
            role,
            AgentInput(
                investigation_id=investigation_id,
                prompt=prompt,
                context={
                    "indicator_count": len(extracted_indicators),
                    "shared_indicator_count": len(shared_indicators),
                    "ollama_available": ollama_available,
                },
                requested_by="investigation-room",
            ),
        )
        ai_observations.append(
            {
                "agent_name": output.agent_name,
                "role": output.role.value,
                "status": output.status,
                "is_demonstration": output.is_demonstration,
                "summary": output.summary,
                "requires_human_approval": output.requires_human_approval,
                "verification_status": "unverified_lead",
            }
        )

    return {
        "inference_backend": "ollama_available" if ollama_available else "deterministic_baseline",
        "extracted_facts": {
            "indicator_count": len(extracted_indicators),
            "shared_indicator_count": len(shared_indicators),
            "indicators_preview": extracted_indicators[:15],
        },
        "observed_website_information": {
            "status": "passive_metadata_only",
            "note": "Website inspection is SSRF-protected and disabled by default unless explicitly enabled.",
        },
        "external_intelligence": {
            "status": "not_queried",
            "note": "No external complaint data transmitted. OSINT enrichment requires explicit approval and API keys.",
        },
        "ai_observations": ai_observations,
        "human_verified_conclusions": [],
        "requires_human_review": True,
        "disclaimer": (
            "Shared indicators do not imply common ownership, attribution, or criminal activity. "
            "AI observations are unverified leads requiring human investigator review."
        ),
    }
