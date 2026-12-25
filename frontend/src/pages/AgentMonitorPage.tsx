import { useCallback, useEffect, useState } from "react";
import { Bot, CheckCircle2, Play, ShieldAlert, XCircle } from "lucide-react";
import { AuthBar } from "../components/AuthBar";
import { apiClient } from "../services/api";
import type { AgentsListResponse } from "../types/api";

export function AgentMonitorPage() {
  const [agentsData, setAgentsData] = useState<AgentsListResponse | null>(null);
  const [providerStatus, setProviderStatus] = useState<{
    status: "nvidia_connected" | "ollama_connected" | "deterministic_fallback" | "unavailable";
    label: string;
    active_model: string | null;
    external_data_policy: string;
  } | null>(null);
  const [workflows, setWorkflows] = useState<Array<Record<string, unknown>>>([]);
  const [prompt, setPrompt] = useState("Analyze complaint intelligence and surface unverified leads for human review.");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [ag, prov, wf] = await Promise.all([
        apiClient.getAgents(),
        apiClient.getAiProviderStatus().catch(() => null),
        apiClient.listAgentWorkflows().catch(() => []),
      ]);
      setAgentsData(ag);
      setProviderStatus(prov);
      setWorkflows(wf);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load agent network.");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function handleRunWorkflow(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await apiClient.runAgentWorkflow({
        prompt: prompt.trim(),
        use_ollama: providerStatus?.status === "ollama_connected",
      });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run workflow.");
    } finally {
      setBusy(false);
    }
  }

  async function handleReview(
    reviewId: string,
    decision: "approved" | "rejected" | "revision_requested",
    verified: "verified" | "unverified"
  ) {
    setError(null);
    try {
      await apiClient.submitFindingReview(reviewId, {
        review_decision: decision,
        verification_status: verified,
        review_notes: `Reviewed via Agent Command Network (${decision}).`,
      });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Review submission failed.");
    }
  }

  return (
    <div className="space-y-6">
      <div className="aegis-panel rounded-lg p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h1 className="text-xl font-semibold text-white">Agent Command Network</h1>
            <p className="mt-1 text-sm text-slate-400">
              Coordinated six-agent workflow orchestration with isolated memory, handoff tracing, and mandatory human review checkpoints.
            </p>
          </div>
          <span
            className={`rounded border px-2.5 py-1 text-xs font-mono ${
              providerStatus?.status === "nvidia_connected"
                ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                : providerStatus?.status === "ollama_connected"
                ? "border-teal-500/40 bg-teal-500/10 text-teal-300"
                : "border-amber-500/40 bg-amber-500/10 text-amber-300"
            }`}
          >
            {providerStatus
              ? `${providerStatus.label}${providerStatus.active_model ? ` (${providerStatus.active_model})` : ""}`
              : "AI provider unavailable"}
          </span>
        </div>
        <AuthBar />
      </div>

      {error && (
        <div className="rounded border border-amber-500/40 bg-amber-500/10 p-3 text-xs font-mono text-amber-200">
          {error}
        </div>
      )}

      {/* 6-Agent Pipeline Visualization */}
      <div className="aegis-panel rounded-lg p-4 overflow-x-auto">
        <div className="mb-2 text-[11px] font-mono uppercase tracking-wider text-slate-400">
          Coordinated Six-Agent Handoff Pipeline
        </div>
        <div className="flex items-center gap-2 min-w-[680px]">
          {["Patrol", "Intelligence", "Investigation", "Correlation", "Risk", "Response"].map((label, idx) => (
            <div key={label} className="flex items-center gap-2 flex-1">
              <div className="flex-1 rounded border border-emerald-500/25 bg-obsidian-900 px-3 py-2 text-center">
                <div className="font-mono text-[10px] text-teal-400">0{idx + 1}</div>
                <div className="text-xs font-semibold text-white">{label}</div>
              </div>
              {idx < 5 && <span className="font-mono text-emerald-400/70">→</span>}
            </div>
          ))}
        </div>
      </div>

      {/* 6 Specialized Agents */}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
        {(agentsData?.agents ?? []).map((agent) => (
          <div key={agent.role} className="aegis-panel rounded-lg p-4 space-y-2">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-semibold text-white">
                <Bot className="h-4 w-4 text-emerald-400" />
                {agent.name}
              </div>
              <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] font-mono uppercase text-teal-300">
                {agent.role}
              </span>
            </div>
            <p className="text-xs text-slate-400">{agent.description}</p>
            <div className="flex items-center justify-between pt-1 font-mono text-[10px] text-slate-500">
              <span>timeout: {agent.timeout_seconds}s</span>
              {agent.requires_human_approval && (
                <span className="inline-flex items-center gap-1 text-amber-300">
                  <ShieldAlert className="h-3 w-3" /> Approval Gate
                </span>
              )}
            </div>
          </div>
        ))}
      </div>

      {/* Run Coordinated Workflow */}
      <form onSubmit={handleRunWorkflow} className="aegis-panel rounded-lg p-4 flex flex-wrap gap-3">
        <input
          type="text"
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          className="flex-1 min-w-[260px] rounded border border-slate-700 bg-obsidian-950 px-3 py-2 text-xs text-slate-200"
        />
        <button
          type="submit"
          disabled={busy || prompt.trim().length < 3}
          className="inline-flex items-center gap-2 rounded border border-emerald-500/40 bg-emerald-500/15 px-4 py-2 text-xs font-mono text-emerald-200 disabled:opacity-50"
        >
          <Play className="h-3.5 w-3.5" />
          {busy ? "Orchestrating..." : "Run 6-Agent Workflow"}
        </button>
      </form>

      {/* Workflow History & Human Review */}
      <div className="space-y-4">
        {workflows.map((wf) => {
          const reviews = (wf.reviews as Array<Record<string, unknown>>) ?? [];
          return (
            <div key={String(wf.id)} className="aegis-panel rounded-lg p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-2 text-xs font-mono">
                <span className="text-white font-semibold">
                  Workflow Run · {String(wf.inference_backend)}
                </span>
                <span className="text-amber-300">
                  status: {String(wf.status)} · handoffs: {((wf.handoffs as unknown[]) ?? []).length}
                </span>
              </div>
              <div className="space-y-2">
                {reviews.map((rev) => (
                  <div
                    key={String(rev.id)}
                    className="flex flex-wrap items-center justify-between gap-2 rounded border border-slate-800 bg-obsidian-900 px-3 py-2 text-xs"
                  >
                    <div className="max-w-2xl">
                      <span className="font-mono text-teal-300">{String(rev.agent_name)}: </span>
                      <span className="text-slate-300">{String(rev.finding_summary)}</span>
                      <div className="mt-0.5 font-mono text-[10px] text-slate-500">
                        decision: {String(rev.review_decision)} · verification: {String(rev.verification_status)}
                      </div>
                    </div>
                    <div className="flex items-center gap-1.5 font-mono text-[10px]">
                      <button
                        type="button"
                        onClick={() => handleReview(String(rev.id), "approved", "verified")}
                        className="inline-flex items-center gap-1 rounded border border-emerald-500/40 bg-emerald-500/10 px-2 py-1 text-emerald-300"
                      >
                        <CheckCircle2 className="h-3 w-3" /> Approve
                      </button>
                      <button
                        type="button"
                        onClick={() => handleReview(String(rev.id), "revision_requested", "unverified")}
                        className="rounded border border-amber-500/40 bg-amber-500/10 px-2 py-1 text-amber-300"
                      >
                        Revise
                      </button>
                      <button
                        type="button"
                        onClick={() => handleReview(String(rev.id), "rejected", "unverified")}
                        className="inline-flex items-center gap-1 rounded border border-slate-700 px-2 py-1 text-slate-300"
                      >
                        <XCircle className="h-3 w-3" /> Reject
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
