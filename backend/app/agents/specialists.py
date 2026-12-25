"""The six specialized AEGIS-X agents (Phase 0 demonstration implementations)."""

from app.agents.base import BaseAgent
from app.agents.schemas import AgentConfig, AgentInput, AgentOutput, AgentRole


class PatrolAgent(BaseAgent):
    config = AgentConfig(
        name="Patrol Agent",
        role=AgentRole.PATROL,
        description=(
            "Monitors incoming NCRP complaints and telemetry streams for triage, "
            "deduplication, and initial indicator extraction."
        ),
    )

    async def _run(self, agent_input: AgentInput) -> AgentOutput:
        return AgentOutput(
            task_id=agent_input.task_id,
            agent_name=self.config.name,
            role=self.config.role,
            is_demonstration=True,
            summary=(
                "Demonstration triage completed. Ready to parse complaints and "
                "route indicators once NLP and intake pipelines are enabled."
            ),
            findings=[
                {
                    "type": "demonstration_triage",
                    "prompt_excerpt": agent_input.prompt[:120],
                    "note": "No live complaint database queried in Phase 0.",
                }
            ],
            confidence=0.0,
            requires_human_approval=False,
        )


class IntelligenceAgent(BaseAgent):
    config = AgentConfig(
        name="Intelligence Agent",
        role=AgentRole.INTELLIGENCE,
        description=(
            "Enriches indicators (domains, IPs, hashes, payment handles) using "
            "configured server-side OSINT providers and local semantic memory."
        ),
    )

    async def _run(self, agent_input: AgentInput) -> AgentOutput:
        return AgentOutput(
            task_id=agent_input.task_id,
            agent_name=self.config.name,
            role=self.config.role,
            is_demonstration=True,
            summary=(
                "Demonstration enrichment response. External OSINT lookups are "
                "deferred until API keys and enrichment pipelines are activated."
            ),
            findings=[
                {
                    "type": "demonstration_enrichment",
                    "note": "No external VirusTotal/AbuseIPDB/OTX calls performed.",
                }
            ],
            confidence=0.0,
            requires_human_approval=False,
        )


class InvestigationAgent(BaseAgent):
    config = AgentConfig(
        name="Investigation Agent",
        role=AgentRole.INVESTIGATION,
        description=(
            "Conducts structured, isolated website and digital artifact inspection "
            "with evidence hashing and chain-of-custody logging."
        ),
    )

    async def _run(self, agent_input: AgentInput) -> AgentOutput:
        return AgentOutput(
            task_id=agent_input.task_id,
            agent_name=self.config.name,
            role=self.config.role,
            is_demonstration=True,
            summary=(
                "Demonstration investigation step. Isolated browser/sandbox "
                "inspection is architected for Phase 1+."
            ),
            findings=[
                {
                    "type": "demonstration_inspection",
                    "isolation_policy": "No untrusted downloads or binaries executed.",
                }
            ],
            confidence=0.0,
            requires_human_approval=False,
        )


class CorrelationAgent(BaseAgent):
    config = AgentConfig(
        name="Correlation Agent",
        role=AgentRole.CORRELATION,
        description=(
            "Discovers cross-case infrastructure, payment mule, and temporal "
            "relationships across PostgreSQL and Neo4j."
        ),
    )

    async def _run(self, agent_input: AgentInput) -> AgentOutput:
        return AgentOutput(
            task_id=agent_input.task_id,
            agent_name=self.config.name,
            role=self.config.role,
            is_demonstration=True,
            summary=(
                "Demonstration correlation check. Graph traversal requires Neo4j "
                "and populated case indicators."
            ),
            findings=[
                {
                    "type": "demonstration_correlation",
                    "graph_store": "optional_in_phase0",
                }
            ],
            confidence=0.0,
            requires_human_approval=False,
        )


class RiskAgent(BaseAgent):
    config = AgentConfig(
        name="Risk Agent",
        role=AgentRole.RISK,
        description=(
            "Computes explainable risk scores, severity bands, and confidence "
            "rationales from corroborated investigation evidence."
        ),
    )

    async def _run(self, agent_input: AgentInput) -> AgentOutput:
        return AgentOutput(
            task_id=agent_input.task_id,
            agent_name=self.config.name,
            role=self.config.role,
            is_demonstration=True,
            summary=(
                "Demonstration risk evaluation. Live scoring is withheld until "
                "verified indicators and evidence are attached."
            ),
            findings=[
                {
                    "type": "demonstration_risk",
                    "score_status": "not_evaluated_in_phase0",
                }
            ],
            confidence=0.0,
            requires_human_approval=False,
        )


class ResponseAgent(BaseAgent):
    config = AgentConfig(
        name="Response Agent",
        role=AgentRole.RESPONSE,
        description=(
            "Prepares containment recommendations, takedown drafts, and "
            "explainable reports subject to mandatory human approval."
        ),
        requires_human_approval=True,
    )

    async def _run(self, agent_input: AgentInput) -> AgentOutput:
        return AgentOutput(
            task_id=agent_input.task_id,
            agent_name=self.config.name,
            role=self.config.role,
            is_demonstration=True,
            summary=(
                "Demonstration response recommendation prepared. All consequential "
                "actions remain gated behind explicit human approval."
            ),
            findings=[
                {
                    "type": "demonstration_response_plan",
                    "approval_gate": "mandatory_human_review",
                }
            ],
            confidence=0.0,
            requires_human_approval=True,
        )
