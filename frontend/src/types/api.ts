export interface HealthResponse {
  status: "healthy" | "degraded";
  service: string;
  version: string;
  environment: string;
  database_status: string;
  database_dialect: string;
  timestamp: string;
}

export interface ServiceProbe {
  name: string;
  status: "connected" | "unavailable" | "not_configured";
  source: "real" | "unavailable";
  required_in_phase0: boolean;
  detail: string;
}

export interface SystemStatusResponse {
  environment: string;
  version: string;
  phase: string;
  services: ServiceProbe[];
  osint_providers_configured: Record<string, boolean>;
  timestamp: string;
}

export type AgentRole =
  | "patrol"
  | "intelligence"
  | "investigation"
  | "correlation"
  | "risk"
  | "response";

export interface AgentConfig {
  name: string;
  role: AgentRole;
  description: string;
  timeout_seconds: number;
  requires_human_approval: boolean;
  model_provider: string;
  enabled: boolean;
  phase0_mode: string;
}

export interface AgentsListResponse {
  total: number;
  mode: string;
  disclaimer: string;
  agents: AgentConfig[];
}

export interface AgentOutput {
  task_id: string;
  agent_name: string;
  role: AgentRole;
  status: string;
  is_demonstration: boolean;
  summary: string;
  findings: Record<string, unknown>[];
  confidence: number;
  requires_human_approval: boolean;
  execution_ms: number;
  disclaimer: string;
  timestamp: string;
}

export interface ModuleSummary {
  id: number;
  slug: string;
  name: string;
  group: string;
  status: "foundation_active" | "phase0_placeholder";
}

export interface DatabaseCounts {
  source: "real" | "unavailable";
  investigations: number | null;
  complaints: number | null;
  indicators: number | null;
  evidence_items: number | null;
  agent_executions: number | null;
}

export interface DashboardOverviewResponse {
  platform_name: string;
  tagline: string;
  phase: string;
  environment: string;
  database_counts: DatabaseCounts;
  registered_agents: number;
  modules: ModuleSummary[];
  timestamp: string;
}

// --- Phase 1 Types ---
export interface AuthSession {
  access_token: string;
  token_type: string;
  role: string;
  email: string;
  full_name: string;
}

export interface ImportPreviewRow {
  row_number: number;
  data: Record<string, string>;
  warnings: string[];
  is_duplicate: boolean;
}

export interface ImportPreviewResponse {
  import_id: string;
  original_filename: string;
  file_extension: string;
  file_size_bytes: number;
  file_sha256: string;
  detected_columns: string[];
  suggested_mapping: Record<string, string>;
  required_fields: string[];
  missing_required_fields: string[];
  total_rows: number;
  duplicate_rows: number;
  warning_count: number;
  validation_warnings: string[];
  preview_rows: ImportPreviewRow[];
}

export interface ImportSummaryResponse {
  import_id: string;
  original_filename: string;
  file_extension: string;
  file_size_bytes: number;
  file_sha256: string;
  status: string;
  total_rows: number;
  imported_rows: number;
  duplicate_rows: number;
  skipped_rows: number;
  indicators_extracted: number;
  validation_warnings: string[];
  imported_by: string;
  created_at: string;
  completed_at: string | null;
}

export interface ComplaintSummary {
  id: string;
  reference_number: string;
  source: string;
  category: string;
  summary: string;
  status: string;
  reported_loss_amount: number | null;
  currency: string;
  contact_phone: string | null;
  contact_email: string | null;
  extraction_status: string;
  indicator_count: number;
  created_at: string;
}

export interface ComplaintListResponse {
  items: ComplaintSummary[];
  total: number;
  page: number;
  page_size: number;
}

export interface LinkedInvestigationBrief {
  id: string;
  case_number: string;
  title: string;
  status: string;
  priority: string;
}

export interface AuditEventBrief {
  id: string;
  action: string;
  outcome: string;
  details: string | null;
  occurred_at: string;
}

export interface ComplaintDetailResponse {
  id: string;
  reference_number: string;
  source: string;
  category: string;
  summary: string;
  status: string;
  reported_loss_amount: number | null;
  currency: string;
  incident_timestamp: string | null;
  contact_phone: string | null;
  contact_email: string | null;
  source_row_number: number | null;
  extraction_status: string;
  raw_record_json: Record<string, unknown>;
  source_import_id: string | null;
  source_filename: string | null;
  linked_investigations: LinkedInvestigationBrief[];
  processing_history: AuditEventBrief[];
  created_at: string;
  updated_at: string;
}

export interface IndicatorSummary {
  id: string;
  indicator_type: string;
  original_value: string;
  normalized_value: string;
  validation_status: string;
  verification_status: string;
  extraction_method: string;
  confidence_score: number;
  related_complaint_count: number;
  source_field: string | null;
  evidence_excerpt: string | null;
  extracted_at: string;
}

export interface IndicatorListResponse {
  items: IndicatorSummary[];
  total: number;
  page: number;
  page_size: number;
}

export interface RelatedComplaintItem {
  complaint_id: string;
  reference_number: string;
  category: string;
  status: string;
  source_field: string;
  original_value: string;
  evidence_excerpt: string | null;
  created_at: string;
}

export interface RelatedComplaintsResponse {
  indicator: IndicatorSummary;
  related_complaints: RelatedComplaintItem[];
  disclaimer: string;
}

export interface InvestigationSummary {
  id: string;
  case_number: string;
  title: string;
  status: string;
  priority: string;
  complaint_id: string | null;
  complaint_reference: string | null;
  note_count: number;
  created_at: string;
  updated_at: string;
}

export interface InvestigationListResponse {
  items: InvestigationSummary[];
  total: number;
  page: number;
  page_size: number;
}

export interface InvestigationNote {
  id: string;
  author: string;
  content: string;
  created_at: string;
}

export interface InvestigationActivity {
  timestamp: string;
  actor: string;
  action: string;
  detail: string;
}

export interface InvestigationDetailResponse {
  id: string;
  case_number: string;
  title: string;
  description: string | null;
  status: string;
  priority: string;
  complaint: ComplaintSummary | null;
  indicators: IndicatorSummary[];
  related_complaints: RelatedComplaintItem[];
  notes: InvestigationNote[];
  activity_history: InvestigationActivity[];
  created_at: string;
  updated_at: string;
}

export interface AgentAnalysisResult {
  inference_backend: string;
  extracted_facts: {
    indicator_count: number;
    shared_indicator_count: number;
    indicators_preview: IndicatorSummary[];
  };
  external_intelligence: {
    status: string;
    note: string;
  };
  ai_observations: {
    agent_name: string;
    role: string;
    status: string;
    is_demonstration: boolean;
    summary: string;
    requires_human_approval: boolean;
    verification_status: string;
  }[];
  human_verified_conclusions: string[];
  requires_human_review: boolean;
  disclaimer: string;
}

export interface ComplaintIntelligenceStats {
  source: string;
  total_complaints: number;
  total_imports: number;
  total_indicators: number;
  shared_indicators_count: number;
  total_investigations: number;
  indicators_by_type: Record<string, number>;
  complaints_by_category: Record<string, number>;
  recent_imports: ImportSummaryResponse[];
  disclaimer: string;
  timestamp: string;
}


// --- Phase 2 Types ---
export interface WebsiteInspectionResponse {
  id: string;
  indicator_id: string | null;
  investigation_id: string | null;
  submitted_url: string;
  normalized_url: string | null;
  hostname: string | null;
  scheme: string | null;
  status: string;
  http_status_code: number | null;
  final_url: string | null;
  redirect_chain: { from_url: string; to_url: string; status_code: number }[];
  response_headers: Record<string, string>;
  response_size_bytes: number | null;
  page_title: string | null;
  observable_characteristics: Record<string, unknown>;
  suspicious_patterns: { rule_id: string; severity: string; detail: string }[];
  verification_status: string;
  error_detail: string | null;
  requested_by: string;
  inspected_at: string;
}

export interface WebsiteHistoryResponse {
  items: WebsiteInspectionResponse[];
  total: number;
  page: number;
  page_size: number;
  live_inspection_enabled: boolean;
}

export interface EvidenceRecordResponse {
  id: string;
  title: string;
  evidence_type: string;
  source_reference: string;
  collection_method: string;
  sha256_hash: string;
  original_filename: string | null;
  file_size_bytes: number;
  mime_type: string | null;
  metadata_json: Record<string, unknown>;
  custody_log: { timestamp: string; actor: string; action: string; sha256_hash: string }[];
  is_immutable: boolean;
  verification_status: string;
  investigation_id: string | null;
  complaint_id: string | null;
  website_inspection_id: string | null;
  collected_by: string;
  collected_at: string;
}

export interface EvidenceListResponse {
  items: EvidenceRecordResponse[];
  total: number;
  page: number;
  page_size: number;
}

export interface EvidenceVerifyResponse {
  evidence_id: string;
  expected_sha256: string;
  actual_sha256: string;
  integrity_verified: boolean;
  verification_mode: string;
}

export interface RiskAssessmentResponse {
  id: string;
  investigation_id: string | null;
  complaint_id: string | null;
  indicator_id: string | null;
  risk_category: string;
  risk_level: string;
  supporting_indicators: Record<string, unknown>[];
  evidence_references: { evidence_id: string; title: string; sha256_prefix: string }[];
  triggered_rules: { rule: string; impact: string; reason: string }[];
  explanation: string;
  confidence_limitations: string;
  verification_status: string;
  assessed_by: string;
  assessed_at: string;
}

export interface RiskAssessmentListResponse {
  items: RiskAssessmentResponse[];
  total: number;
  page: number;
  page_size: number;
}

export interface Phase2DashboardStats {
  source: string;
  website_inspection_enabled: boolean;
  total_website_inspections: number;
  blocked_unsafe_inspections: number;
  total_payment_indicators: number;
  shared_payment_indicators: number;
  total_evidence_records: number;
  total_risk_assessments: number;
  risk_levels_breakdown: Record<string, number>;
  timestamp: string;
}
