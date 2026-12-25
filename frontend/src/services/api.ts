import type {
  AgentAnalysisResult,
  AgentOutput,
  AgentRole,
  AgentsListResponse,
  AuthSession,
  ComplaintDetailResponse,
  ComplaintIntelligenceStats,
  ComplaintListResponse,
  DashboardOverviewResponse,
  HealthResponse,
  ImportPreviewResponse,
  ImportSummaryResponse,
  IndicatorListResponse,
  IndicatorSummary,
  InvestigationDetailResponse,
  InvestigationListResponse,
  InvestigationSummary,
  RelatedComplaintsResponse,
  SystemStatusResponse,
} from "../types/api";

const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") ?? "";

const TOKEN_STORAGE_KEY = "aegis_x_auth_session";

export function getStoredSession(): AuthSession | null {
  try {
    const raw = localStorage.getItem(TOKEN_STORAGE_KEY);
    return raw ? (JSON.parse(raw) as AuthSession) : null;
  } catch {
    return null;
  }
}

export function setStoredSession(session: AuthSession | null): void {
  try {
    if (session) {
      localStorage.setItem(TOKEN_STORAGE_KEY, JSON.stringify(session));
    } else {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // ignore storage errors
  }
}

function authHeader(): Record<string, string> {
  const session = getStoredSession();
  return session?.access_token
    ? { Authorization: `Bearer ${session.access_token}` }
    : {};
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const isFormData = init?.body instanceof FormData;
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(isFormData ? {} : { "Content-Type": "application/json" }),
      ...authHeader(),
      ...(init?.headers ?? {}),
    },
  });

  if (!response.ok) {
    let message = `API ${path} failed with status ${response.status}`;
    try {
      const errBody = await response.json();
      if (errBody?.error?.message) {
        message = errBody.error.message;
      } else if (errBody?.detail) {
        message = String(errBody.detail);
      }
    } catch {
      // keep default message
    }
    throw new Error(message);
  }
  return (await response.json()) as T;
}

export const apiClient = {
  // Phase 0
  getHealth: () => requestJson<HealthResponse>("/api/v1/health"),
  getSystemStatus: () => requestJson<SystemStatusResponse>("/api/v1/system/status"),
  getAgents: () => requestJson<AgentsListResponse>("/api/v1/agents"),
  getDashboardOverview: () =>
    requestJson<DashboardOverviewResponse>("/api/v1/dashboard/overview"),
  runAgentDemo: (role: AgentRole, prompt: string) =>
    requestJson<AgentOutput>(`/api/v1/agents/${role}/demo-run`, {
      method: "POST",
      body: JSON.stringify({ prompt, requested_by: "command-centre-ui" }),
    }),

  // Auth
  register: (payload: {
    email: string;
    full_name: string;
    password: string;
    role?: string;
  }) =>
    requestJson<AuthSession>("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  login: (payload: { email: string; password: string }) =>
    requestJson<AuthSession>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Phase 1 Complaints
  previewImport: (file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return requestJson<ImportPreviewResponse>("/api/v1/complaints/import/preview", {
      method: "POST",
      body: formData,
    });
  },
  confirmImport: (payload: {
    import_id: string;
    column_mapping: Record<string, string>;
    skip_duplicates: boolean;
  }) =>
    requestJson<ImportSummaryResponse>("/api/v1/complaints/import/confirm", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listImports: () => requestJson<ImportSummaryResponse[]>("/api/v1/complaints/imports"),
  listComplaints: (params?: {
    page?: number;
    page_size?: number;
    search?: string;
    category?: string;
    status?: string;
  }) => {
    const q = new URLSearchParams();
    if (params?.page) q.set("page", String(params.page));
    if (params?.page_size) q.set("page_size", String(params.page_size));
    if (params?.search) q.set("search", params.search);
    if (params?.category) q.set("category", params.category);
    if (params?.status) q.set("status", params.status);
    const qs = q.toString();
    return requestJson<ComplaintListResponse>(`/api/v1/complaints${qs ? `?${qs}` : ""}`);
  },
  getComplaintDetail: (id: string) =>
    requestJson<ComplaintDetailResponse>(`/api/v1/complaints/${id}`),
  getComplaintIndicators: (id: string) =>
    requestJson<IndicatorSummary[]>(`/api/v1/complaints/${id}/indicators`),

  // Phase 1 Indicators
  listIndicators: (params?: {
    page?: number;
    page_size?: number;
    indicator_type?: string;
    search?: string;
    shared_only?: boolean;
  }) => {
    const q = new URLSearchParams();
    if (params?.page) q.set("page", String(params.page));
    if (params?.page_size) q.set("page_size", String(params.page_size));
    if (params?.indicator_type) q.set("indicator_type", params.indicator_type);
    if (params?.search) q.set("search", params.search);
    if (params?.shared_only) q.set("shared_only", "true");
    const qs = q.toString();
    return requestJson<IndicatorListResponse>(`/api/v1/indicators${qs ? `?${qs}` : ""}`);
  },
  getRelatedComplaints: (indicatorId: string) =>
    requestJson<RelatedComplaintsResponse>(
      `/api/v1/indicators/${indicatorId}/related-complaints`
    ),

  // Phase 1 Investigations
  createInvestigation: (payload: {
    title: string;
    description?: string;
    priority?: string;
    complaint_id?: string;
  }) =>
    requestJson<InvestigationSummary>("/api/v1/investigations", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listInvestigations: (page = 1, pageSize = 20) =>
    requestJson<InvestigationListResponse>(
      `/api/v1/investigations?page=${page}&page_size=${pageSize}`
    ),
  getInvestigationDetail: (id: string) =>
    requestJson<InvestigationDetailResponse>(`/api/v1/investigations/${id}`),
  addInvestigationNote: (id: string, content: string) =>
    requestJson<InvestigationDetailResponse>(`/api/v1/investigations/${id}/notes`, {
      method: "POST",
      body: JSON.stringify({ content }),
    }),
  analyzeInvestigation: (id: string) =>
    requestJson<AgentAnalysisResult>(`/api/v1/investigations/${id}/analyze`, {
      method: "POST",
    }),

  // Dashboard
  getComplaintIntelligenceStats: () =>
    requestJson<ComplaintIntelligenceStats>("/api/v1/dashboard/complaint-intelligence"),

  // Phase 2 Website Intelligence
  inspectWebsite: (url: string, indicator_id?: string, investigation_id?: string) =>
    requestJson<import("../types/api").WebsiteInspectionResponse>(
      "/api/v1/website-intelligence/inspect",
      {
        method: "POST",
        body: JSON.stringify({ url, indicator_id, investigation_id }),
      }
    ),
  getWebsiteHistory: (page = 1, pageSize = 20) =>
    requestJson<import("../types/api").WebsiteHistoryResponse>(
      `/api/v1/website-intelligence/history?page=${page}&page_size=${pageSize}`
    ),

  // Phase 2 Payment Intelligence
  listPaymentIndicators: (params?: {
    indicator_type?: string;
    search?: string;
    shared_only?: boolean;
  }) => {
    const q = new URLSearchParams();
    if (params?.indicator_type) q.set("indicator_type", params.indicator_type);
    if (params?.search) q.set("search", params.search);
    if (params?.shared_only) q.set("shared_only", "true");
    const qs = q.toString();
    return requestJson<IndicatorListResponse>(
      `/api/v1/payment-intelligence/indicators${qs ? `?${qs}` : ""}`
    );
  },
  getPaymentRelatedComplaints: (indicatorId: string) =>
    requestJson<RelatedComplaintsResponse>(
      `/api/v1/payment-intelligence/indicators/${indicatorId}/related-complaints`
    ),

  // Phase 2 Evidence Vault
  uploadEvidence: (formData: FormData) =>
    requestJson<import("../types/api").EvidenceRecordResponse>("/api/v1/evidence", {
      method: "POST",
      body: formData,
    }),
  preserveInspectionEvidence: (inspectionId: string) =>
    requestJson<import("../types/api").EvidenceRecordResponse>(
      `/api/v1/evidence/from-inspection/${inspectionId}`,
      { method: "POST" }
    ),
  listEvidence: (page = 1, pageSize = 20) =>
    requestJson<import("../types/api").EvidenceListResponse>(
      `/api/v1/evidence?page=${page}&page_size=${pageSize}`
    ),
  verifyEvidence: (evidenceId: string) =>
    requestJson<import("../types/api").EvidenceVerifyResponse>(
      `/api/v1/evidence/${evidenceId}/verify`
    ),

  // Phase 2 Risk Assessments
  createRiskAssessment: (payload: {
    risk_category: string;
    complaint_id?: string;
    investigation_id?: string;
    website_inspection_id?: string;
  }) =>
    requestJson<import("../types/api").RiskAssessmentResponse>(
      "/api/v1/risk-assessments",
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    ),
  listRiskAssessments: (page = 1, pageSize = 20) =>
    requestJson<import("../types/api").RiskAssessmentListResponse>(
      `/api/v1/risk-assessments?page=${page}&page_size=${pageSize}`
    ),

  // Phase 2 Dashboard
  getPhase2DashboardStats: () =>
    requestJson<import("../types/api").Phase2DashboardStats>("/api/v1/dashboard/phase2"),

  // Phases 3-8 APIs
  getAiProviderStatus: () =>
    requestJson<{
      selected_policy: string;
      active_provider: string;
      status: "nvidia_connected" | "ollama_connected" | "deterministic_fallback" | "unavailable";
      label: string;
      active_model: string | null;
      external_data_policy: string;
    }>("/api/v1/agents/provider/status"),
  getOllamaStatus: () =>
    requestJson<{ available: boolean; base_url: string; configured_model: string; installed_models: string[] }>(
      "/api/v1/agents/ollama/status"
    ),
  runAgentWorkflow: (payload: { prompt: string; investigation_id?: string; use_ollama?: boolean }) =>
    requestJson<Record<string, unknown>>("/api/v1/agents/workflows/run", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listAgentWorkflows: () =>
    requestJson<Array<Record<string, unknown>>>("/api/v1/agents/workflows"),
  submitFindingReview: (
    reviewId: string,
    payload: { review_decision: string; verification_status: string; review_notes: string }
  ) =>
    requestJson<Record<string, unknown>>(`/api/v1/agents/reviews/${reviewId}/decision`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getThreatGraph: (params?: { search?: string; node_types?: string; investigation_id?: string }) => {
    const q = new URLSearchParams();
    if (params?.search) q.set("search", params.search);
    if (params?.node_types) q.set("node_types", params.node_types);
    if (params?.investigation_id) q.set("investigation_id", params.investigation_id);
    const qs = q.toString();
    return requestJson<{
      nodes: Array<{ data: Record<string, unknown> }>;
      edges: Array<{ data: Record<string, unknown> }>;
      analytics: Record<string, unknown>;
      disclaimer: string;
    }>(`/api/v1/threat-graph${qs ? `?${qs}` : ""}`);
  },

  listMemory: (params?: { search?: string; verified_only?: boolean }) => {
    const q = new URLSearchParams();
    if (params?.search) q.set("search", params.search);
    if (params?.verified_only) q.set("verified_only", "true");
    const qs = q.toString();
    return requestJson<Array<Record<string, unknown>>>(`/api/v1/intelligence-memory${qs ? `?${qs}` : ""}`);
  },
  createMemory: (payload: {
    entry_type: string;
    title: string;
    content: string;
    source_reference: string;
    is_verified: boolean;
  }) =>
    requestJson<Record<string, unknown>>("/api/v1/intelligence-memory", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getInvestigationTimeline: (investigationId: string) =>
    requestJson<Array<{ timestamp: string; event_type: string; source: string; summary: string }>>(
      `/api/v1/investigations/${investigationId}/timeline`
    ),
  transferEvidenceCustody: (evidenceId: string, recipient: string, reason: string) =>
    requestJson<Record<string, unknown>>(`/api/v1/evidence/${evidenceId}/transfer`, {
      method: "POST",
      body: JSON.stringify({ recipient, reason }),
    }),

  listReports: () => requestJson<Array<Record<string, unknown>>>("/api/v1/reports"),
  generateReport: (investigation_id: string, title?: string) =>
    requestJson<Record<string, unknown>>("/api/v1/reports/generate", {
      method: "POST",
      body: JSON.stringify({ investigation_id, title }),
    }),
  approveReport: (reportId: string) =>
    requestJson<Record<string, unknown>>(`/api/v1/reports/${reportId}/approve`, {
      method: "POST",
    }),

  listMonitoringProfiles: () =>
    requestJson<Array<Record<string, unknown>>>("/api/v1/monitoring/profiles"),
  createMonitoringProfile: (payload: {
    name: string;
    approved_source: string;
    source_type: string;
    reliability_rating: string;
  }) =>
    requestJson<Record<string, unknown>>("/api/v1/monitoring/profiles", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  setMonitoringStatus: (profileId: string, status: string) =>
    requestJson<Record<string, unknown>>(`/api/v1/monitoring/profiles/${profileId}/status`, {
      method: "POST",
      body: JSON.stringify({ status }),
    }),

  listAlerts: () => requestJson<Array<Record<string, unknown>>>("/api/v1/alerts"),
  createAlert: (payload: { title: string; description: string; severity: string; source_reference: string }) =>
    requestJson<Record<string, unknown>>("/api/v1/alerts", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  transitionAlert: (alertId: string, action: "acknowledge" | "resolve") =>
    requestJson<Record<string, unknown>>(`/api/v1/alerts/${alertId}/transition`, {
      method: "POST",
      body: JSON.stringify({ action }),
    }),

  getPredictiveTrends: () =>
    requestJson<Record<string, unknown>>("/api/v1/predictive/trends"),

  getUnifiedDashboard: () =>
    requestJson<{
      source: string;
      metrics: Record<string, number>;
      recent_audit_events: Array<Record<string, unknown>>;
      timestamp: string;
    }>("/api/v1/dashboard/unified"),

  listAuditEvents: (page = 1, action?: string) => {
    const q = new URLSearchParams({ page: String(page), page_size: "25" });
    if (action) q.set("action", action);
    return requestJson<{ items: Array<Record<string, unknown>>; total: number }>(
      `/api/v1/audit/events?${q.toString()}`
    );
  },
  listTasks: () => requestJson<Array<Record<string, unknown>>>("/api/v1/tasks"),
};
