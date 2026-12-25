"""Export all SQLAlchemy ORM models so Alembic and metadata.create_all discover them."""

from app.models.audit import AuditEvent
from app.models.identity import Role, User
from app.models.intelligence import (
    AgentExecution,
    IntelligenceSource,
    RiskAssessment,
    ThreatRelationship,
)
from app.models.investigation import (
    Complaint,
    ComplaintImport,
    ComplaintIndicator,
    Evidence,
    Indicator,
    Investigation,
    Report,
)
from app.models.phase2 import (
    EvidenceRecord,
    ExplainableRiskAssessment,
    WebsiteInspection,
)
from app.models.phases3_8 import (
    AgentFindingReview,
    AgentWorkflowRun,
    BackgroundTaskRecord,
    IntelligenceMemoryEntry,
    MonitoringProfile,
    SecurityAlert,
)

__all__ = [
    "AgentExecution",
    "AgentFindingReview",
    "AgentWorkflowRun",
    "AuditEvent",
    "BackgroundTaskRecord",
    "Complaint",
    "ComplaintImport",
    "ComplaintIndicator",
    "Evidence",
    "EvidenceRecord",
    "ExplainableRiskAssessment",
    "Indicator",
    "IntelligenceMemoryEntry",
    "IntelligenceSource",
    "Investigation",
    "MonitoringProfile",
    "Report",
    "RiskAssessment",
    "Role",
    "SecurityAlert",
    "ThreatRelationship",
    "User",
    "WebsiteInspection",
]
