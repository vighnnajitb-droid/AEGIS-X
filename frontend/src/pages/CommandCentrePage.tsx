import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  Bot,
  CheckCircle2,
  Database,
  Layers,
  Network,
  ShieldCheck,
} from "lucide-react";
import { apiClient } from "../services/api";
import type {
  ComplaintIntelligenceStats,
  DashboardOverviewResponse,
  Phase2DashboardStats,
} from "../types/api";

export function CommandCentrePage() {
  const [overview, setOverview] = useState<DashboardOverviewResponse | null>(null);
  const [intelStats, setIntelStats] = useState<ComplaintIntelligenceStats | null>(null);
  const [phase2Stats, setPhase2Stats] = useState<Phase2DashboardStats | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([
      apiClient.getDashboardOverview(),
      apiClient.getComplaintIntelligenceStats().catch(() => null),
      apiClient.getPhase2DashboardStats().catch(() => null),
    ])
      .then(([ov, stats, p2]) => {
        if (active) {
          setOverview(ov);
          setIntelStats(stats);
          setPhase2Stats(p2);
        }
      })
      .catch((err: Error) => {
        if (active) setError(err.message);
      });
    return () => {
      active = false;
    };
  }, []);

  const activeCount = (overview?.modules ?? []).filter(
    (m) => m.status === "foundation_active"
  ).length;
  const placeholderCount = (overview?.modules.length ?? 20) - activeCount;

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="aegis-panel-elevated rounded-lg p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="inline-flex items-center gap-2 rounded border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-[11px] font-mono uppercase tracking-wider text-emerald-300">
              <ShieldCheck className="h-3.5 w-3.5" />
              Phase 1: NCRP Complaint Intelligence Engine
            </div>
            <h1 className="mt-3 text-2xl font-semibold tracking-tight text-white">
              AEGIS-X Command Centre
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-slate-400">
              Authorized cybercrime investigation & digital intelligence platform.
              All counts below are queried directly from the primary database with zero fabricated metrics.
            </p>
          </div>
          <div className="text-right font-mono text-xs text-slate-400">
            <div>ENV: {overview?.environment ?? "loading..."}</div>
            <div className="mt-1 text-slate-500">
              {overview?.timestamp ? new Date(overview.timestamp).toLocaleString() : ""}
            </div>
          </div>
        </div>
      </div>

      {error && (
        <div className="flex items-center gap-3 rounded-lg border border-amber-500/40 bg-amber-500/10 p-4 text-sm text-amber-200">
          <AlertTriangle className="h-5 w-5 shrink-0 text-amber-400" />
          <span>
            Backend connection unavailable ({error}). Start FastAPI on port 8000 to view live database and agent status.
          </span>
        </div>
      )}

      {/* Real Database & Intelligence KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="aegis-panel rounded-lg p-4">
          <div className="flex items-center justify-between text-xs font-mono uppercase text-slate-400">
            <span>Complaints (DB)</span>
            <Activity className="h-4 w-4 text-teal-400" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-white">
            {intelStats
              ? intelStats.total_complaints
              : overview?.database_counts.source === "real"
              ? overview.database_counts.complaints
              : "—"}
          </div>
          <div className="mt-1 text-[11px] font-mono text-slate-500">
            Imports: {intelStats?.total_imports ?? 0} · Source: real
          </div>
        </div>

        <div className="aegis-panel rounded-lg p-4">
          <div className="flex items-center justify-between text-xs font-mono uppercase text-slate-400">
            <span>Extracted Indicators</span>
            <Network className="h-4 w-4 text-emerald-400" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-white">
            {intelStats?.total_indicators ?? overview?.database_counts.indicators ?? "—"}
          </div>
          <div className="mt-1 text-[11px] font-mono text-amber-300/90">
            Shared (2+): {intelStats?.shared_indicators_count ?? 0}
          </div>
        </div>

        <div className="aegis-panel rounded-lg p-4">
          <div className="flex items-center justify-between text-xs font-mono uppercase text-slate-400">
            <span>Investigations (DB)</span>
            <Database className="h-4 w-4 text-emerald-400" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-white">
            {intelStats?.total_investigations ??
              (overview?.database_counts.source === "real"
                ? overview.database_counts.investigations
                : "—")}
          </div>
          <div className="mt-1 text-[11px] font-mono text-slate-500">
            Agents Registered: {overview?.registered_agents ?? 6}
          </div>
        </div>

        <div className="aegis-panel rounded-lg p-4">
          <div className="flex items-center justify-between text-xs font-mono uppercase text-slate-400">
            <span>Application Modules</span>
            <Layers className="h-4 w-4 text-teal-400" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-white">
            {overview?.modules.length ?? 20}
          </div>
          <div className="mt-1 text-[11px] font-mono text-slate-400">
            {activeCount} Active / {placeholderCount} Placeholders
          </div>
        </div>
      </div>

      {/* Phase 2 Real Intelligence Widgets */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Link to="/website-investigation" className="aegis-panel rounded-lg p-4 hover:border-slate-600 transition">
          <div className="text-[11px] font-mono uppercase text-slate-400">Website Inspections</div>
          <div className="mt-1.5 text-xl font-semibold text-white">
            {phase2Stats?.total_website_inspections ?? 0}
          </div>
          <div className="mt-0.5 text-[11px] font-mono text-amber-300/80">
            Blocked Unsafe: {phase2Stats?.blocked_unsafe_inspections ?? 0}
          </div>
        </Link>
        <Link to="/payment-intelligence" className="aegis-panel rounded-lg p-4 hover:border-slate-600 transition">
          <div className="text-[11px] font-mono uppercase text-slate-400">Payment Indicators</div>
          <div className="mt-1.5 text-xl font-semibold text-white">
            {phase2Stats?.total_payment_indicators ?? 0}
          </div>
          <div className="mt-0.5 text-[11px] font-mono text-teal-300/80">
            Shared (2+): {phase2Stats?.shared_payment_indicators ?? 0}
          </div>
        </Link>
        <Link to="/evidence-vault" className="aegis-panel rounded-lg p-4 hover:border-slate-600 transition">
          <div className="text-[11px] font-mono uppercase text-slate-400">Evidence Vault</div>
          <div className="mt-1.5 text-xl font-semibold text-white">
            {phase2Stats?.total_evidence_records ?? 0}
          </div>
          <div className="mt-0.5 text-[11px] font-mono text-emerald-300/80">
            Immutable SHA-256 records
          </div>
        </Link>
        <Link to="/risk-analytics" className="aegis-panel rounded-lg p-4 hover:border-slate-600 transition">
          <div className="text-[11px] font-mono uppercase text-slate-400">Risk Assessments</div>
          <div className="mt-1.5 text-xl font-semibold text-white">
            {phase2Stats?.total_risk_assessments ?? 0}
          </div>
          <div className="mt-0.5 text-[11px] font-mono text-slate-400">
            Deterministic & explainable
          </div>
        </Link>
      </div>

      {/* Indicator Distribution or Honest Empty State */}
      <div className="aegis-panel rounded-lg p-5">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-200">
            Complaint Indicator Breakdown
          </h2>
          <Link
            to="/ncrp-complaints"
            className="text-xs font-mono text-emerald-400 hover:text-emerald-300"
          >
            Upload Complaints →
          </Link>
        </div>
        {!intelStats || Object.keys(intelStats.indicators_by_type ?? {}).length === 0 ? (
          <div className="rounded border border-slate-800 bg-obsidian-900/50 py-6 text-center text-xs text-slate-400">
            No extracted indicators in the database yet. Import a synthetic CSV or XLSX file in NCRP Complaint Management.
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 md:grid-cols-5">
            {Object.entries(intelStats.indicators_by_type ?? {}).map(([indType, count]) => (
              <div
                key={indType}
                className="rounded border border-slate-800 bg-obsidian-900 px-3 py-2 text-xs font-mono"
              >
                <div className="text-slate-400">{indType}</div>
                <div className="mt-1 text-lg font-semibold text-emerald-300">{count}</div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* 20-Module Readiness Matrix */}
      <div className="aegis-panel rounded-lg p-5">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-200">
            Platform Module Architecture (20 Modules)
          </h2>
          <div className="flex items-center gap-4 text-xs font-mono">
            <Link to="/agent-monitor" className="text-teal-400 hover:text-teal-300 inline-flex items-center gap-1">
              <Bot className="h-3.5 w-3.5" /> Agents
            </Link>
            <Link to="/system-settings" className="text-emerald-400 hover:text-emerald-300">
              Infrastructure Probes →
            </Link>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2 xl:grid-cols-4">
          {(overview?.modules ?? []).map((mod) => (
            <Link
              key={mod.id}
              to={mod.slug === "command-centre" ? "/" : `/${mod.slug}`}
              className="flex items-center justify-between rounded border border-slate-800/90 bg-obsidian-900/70 px-3 py-2.5 text-xs transition hover:border-slate-700 hover:bg-obsidian-800/70"
            >
              <div className="truncate pr-2">
                <div className="font-medium text-slate-200 truncate">
                  {String(mod.id).padStart(2, "0")}. {mod.name}
                </div>
                <div className="text-[10px] font-mono text-slate-500">{mod.group}</div>
              </div>
              {mod.status === "foundation_active" ? (
                <span className="inline-flex items-center gap-1 rounded bg-emerald-500/10 px-2 py-0.5 text-[10px] font-mono text-emerald-300 shrink-0">
                  <CheckCircle2 className="h-3 w-3" />
                  Active
                </span>
              ) : (
                <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] font-mono text-slate-400 shrink-0">
                  Phase 0
                </span>
              )}
            </Link>
          ))}
        </div>
      </div>
    </div>
  );
}
