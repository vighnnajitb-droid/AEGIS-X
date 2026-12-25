"""Deterministic, explainable risk assessment engine (never proof of criminality)."""

from dataclasses import dataclass
from typing import Any


@dataclass
class DeterministicRiskResult:
    risk_category: str
    risk_level: str
    triggered_rules: list[dict[str, str]]
    explanation: str
    confidence_limitations: str


def assess_risk_deterministically(
    risk_category: str,
    indicator_count: int,
    shared_indicator_count: int,
    website_patterns: list[dict[str, Any]],
    evidence_count: int,
) -> DeterministicRiskResult:
    """Evaluate transparent, reproducible risk factors without fabricating scores."""
    triggered: list[dict[str, str]] = []
    weight = 0

    if shared_indicator_count > 0:
        weight += 2
        triggered.append(
            {
                "rule": "SHARED_INDICATOR_ACROSS_COMPLAINTS",
                "impact": "elevated_priority",
                "reason": (
                    f"{shared_indicator_count} indicator(s) appear across multiple complaints. "
                    "Shared appearance warrants analyst review but does not prove common ownership."
                ),
            }
        )

    if indicator_count >= 5:
        weight += 1
        triggered.append(
            {
                "rule": "MULTIPLE_INDICATORS_PRESENT",
                "impact": "moderate_context",
                "reason": f"{indicator_count} distinct extracted indicators attached for review.",
            }
        )

    medium_web = [p for p in website_patterns if p.get("severity") in ("medium", "high")]
    if medium_web:
        weight += 2
        names = ", ".join(str(p.get("rule_id", "RULE")) for p in medium_web)
        triggered.append(
            {
                "rule": "OBSERVABLE_WEBSITE_PATTERNS",
                "impact": "elevated_priority",
                "reason": f"Passive website metadata triggered: {names}.",
            }
        )
    elif website_patterns:
        weight += 1
        triggered.append(
            {
                "rule": "MINOR_WEBSITE_OBSERVATIONS",
                "impact": "low_context",
                "reason": f"{len(website_patterns)} informational/low website observation(s) recorded.",
            }
        )

    if evidence_count == 0:
        triggered.append(
            {
                "rule": "NO_PRESERVED_EVIDENCE_ATTACHED",
                "impact": "confidence_limit",
                "reason": "No hashed evidence artifact is attached yet; assessment relies only on intake text.",
            }
        )

    if weight >= 4:
        risk_level = "high"
    elif weight >= 2:
        risk_level = "medium"
    elif weight == 1:
        risk_level = "low"
    else:
        risk_level = "informational"

    explanation = (
        f"Deterministic assessment classified '{risk_category}' as '{risk_level}' "
        f"based on {len(triggered)} transparent rule(s). "
        "This assessment prioritizes human investigation review and is not proof of fraud or criminality."
    )
    confidence_limitations = (
        "No external threat-intelligence enrichment or banking verification was performed. "
        "Extracted indicators and passive HTTP metadata remain unverified leads requiring human review."
    )
    return DeterministicRiskResult(
        risk_category=risk_category,
        risk_level=risk_level,
        triggered_rules=triggered,
        explanation=explanation,
        confidence_limitations=confidence_limitations,
    )
