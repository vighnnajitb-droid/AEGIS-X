export interface AppModuleDefinition {
  id: number;
  slug: string;
  path: string;
  name: string;
  group:
    | "Command"
    | "Investigations"
    | "Intelligence"
    | "Evidence & Risk"
    | "Operations & Admin";
  status: "foundation_active" | "phase0_placeholder";
  description: string;
  dependencies: string[];
}

export const AEGIS_MODULES: AppModuleDefinition[] = [
  {
    id: 1,
    slug: "command-centre",
    path: "/",
    name: "Command Centre",
    group: "Command",
    status: "foundation_active",
    description: "Unified real-data overview across complaints, indicators, agents, evidence, and audits.",
    dependencies: ["FastAPI /api/v1/dashboard/unified"],
  },
  {
    id: 2,
    slug: "ncrp-complaints",
    path: "/ncrp-complaints",
    name: "NCRP Complaint Management",
    group: "Investigations",
    status: "foundation_active",
    description: "CSV/XLSX intake, preview, column mapping, duplicate detection, and indicator extraction.",
    dependencies: ["CSV/XLSX Parser", "Deterministic Extractor"],
  },
  {
    id: 3,
    slug: "investigation-room",
    path: "/investigation-room",
    name: "Investigation Room",
    group: "Investigations",
    status: "foundation_active",
    description: "Case workspace with complaint summary, timeline, indicators, notes, and 6-agent analysis.",
    dependencies: ["Investigations API", "Timeline Service"],
  },
  {
    id: 4,
    slug: "website-investigation",
    path: "/website-investigation",
    name: "Website Intelligence",
    group: "Investigations",
    status: "foundation_active",
    description: "SSRF-protected passive URL validation and HTTP metadata inspection.",
    dependencies: ["Website Inspector"],
  },
  {
    id: 5,
    slug: "payment-intelligence",
    path: "/payment-intelligence",
    name: "Payment Intelligence",
    group: "Investigations",
    status: "foundation_active",
    description: "Normalized UPI IDs and payment references correlated across complaints.",
    dependencies: ["Payment Intelligence Engine"],
  },
  {
    id: 6,
    slug: "neural-threat-graph",
    path: "/neural-threat-graph",
    name: "Neural Threat Graph",
    group: "Intelligence",
    status: "foundation_active",
    description: "Interactive Cytoscape.js graph linking complaints, indicators, investigations, and evidence.",
    dependencies: ["Cytoscape.js", "Graph Service"],
  },
  {
    id: 7,
    slug: "intelligence-memory",
    path: "/intelligence-memory",
    name: "Intelligence Memory",
    group: "Intelligence",
    status: "foundation_active",
    description: "Searchable memory separating verified investigative records from unverified AI notes.",
    dependencies: ["IntelligenceMemoryEntry"],
  },
  {
    id: 8,
    slug: "evidence-vault",
    path: "/evidence-vault",
    name: "Evidence Vault",
    group: "Evidence & Risk",
    status: "foundation_active",
    description: "Immutable SHA-256 artifact repository with integrity verification and custody transfers.",
    dependencies: ["EvidenceRecord", "SHA-256 Verifier"],
  },
  {
    id: 9,
    slug: "risk-analytics",
    path: "/risk-analytics",
    name: "Risk Analytics",
    group: "Evidence & Risk",
    status: "foundation_active",
    description: "Deterministic explainable risk assessments with confidence limits and review labels.",
    dependencies: ["Risk Assessor"],
  },
  {
    id: 10,
    slug: "agent-monitor",
    path: "/agent-monitor",
    name: "Agent Command Network",
    group: "Intelligence",
    status: "foundation_active",
    description: "Coordinated 6-agent workflow runner, Ollama status, handoffs, and human review checkpoints.",
    dependencies: ["AgentOrchestrator", "OllamaAdapter"],
  },
  {
    id: 11,
    slug: "cyber-patrolling",
    path: "/cyber-patrolling",
    name: "Cyber Patrolling",
    group: "Operations & Admin",
    status: "foundation_active",
    description: "Approved public-source monitoring profiles and deduplicated defensive alert triage.",
    dependencies: ["MonitoringProfile", "SecurityAlert"],
  },
  {
    id: 12,
    slug: "predictive-intelligence",
    path: "/predictive-intelligence",
    name: "Predictive Intelligence",
    group: "Intelligence",
    status: "foundation_active",
    description: "Historical complaint trends and explainable moving-average statistical forecasting.",
    dependencies: ["Recharts", "Predictive Service"],
  },
  {
    id: 13,
    slug: "intelligence-reports",
    path: "/intelligence-reports",
    name: "Investigation Reports",
    group: "Evidence & Risk",
    status: "foundation_active",
    description: "Structured JSON and downloadable PDF investigation reports with draft/approval gates.",
    dependencies: ["ReportLab PDF", "Report Model"],
  },
  {
    id: 14,
    slug: "audit-activity",
    path: "/audit-activity",
    name: "Audit & Activity",
    group: "Operations & Admin",
    status: "foundation_active",
    description: "Paginated security audit trail and asynchronous background task tracker.",
    dependencies: ["AuditEvent", "BackgroundTaskRecord"],
  },
  {
    id: 15,
    slug: "system-settings",
    path: "/system-settings",
    name: "System Settings",
    group: "Operations & Admin",
    status: "foundation_active",
    description: "Live infrastructure probes, environment configuration status, and security posture.",
    dependencies: ["FastAPI /api/v1/system/status"],
  },
];
