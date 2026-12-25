import { useCallback, useEffect, useState } from "react";
import { ShieldAlert } from "lucide-react";
import { AuthBar } from "../components/AuthBar";
import { apiClient } from "../services/api";
import type { RiskAssessmentListResponse } from "../types/api";

export function RiskAssessmentPage() {
  const [list, setList] = useState<RiskAssessmentListResponse | null>(null);
  const [category, setCategory] = useState("general_cyber_fraud");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const loadList = useCallback(async () => {
    try {
      const res = await apiClient.listRiskAssessments(1, 25);
      setList(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load risk assessments.");
    }
  }, []);

  useEffect(() => {
    loadList();
  }, [loadList]);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await apiClient.createRiskAssessment({ risk_category: category.trim() });
      await loadList();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create assessment.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="aegis-panel rounded-lg p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h1 className="text-xl font-semibold text-white">Risk Assessments</h1>
            <p className="mt-1 text-sm text-slate-400">
              Deterministic, explainable rule-based risk prioritization. Never presented as proof of fraud or criminality.
            </p>
          </div>
          <span className="inline-flex items-center gap-1 rounded border border-amber-500/30 bg-amber-500/10 px-2.5 py-1 text-xs font-mono text-amber-300">
            <ShieldAlert className="h-3.5 w-3.5" />
            Human Review Required
          </span>
        </div>
        <AuthBar />
      </div>

      {error && (
        <div className="rounded border border-amber-500/40 bg-amber-500/10 p-3 text-xs font-mono text-amber-200">
          {error}
        </div>
      )}

      <form onSubmit={handleCreate} className="aegis-panel rounded-lg p-4 flex flex-wrap gap-3">
        <input
          type="text"
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          placeholder="Risk category (e.g. upi_fraud, phishing)"
          className="flex-1 min-w-[220px] rounded border border-slate-700 bg-obsidian-950 px-3 py-1.5 text-xs font-mono text-slate-200"
        />
        <button
          type="submit"
          disabled={busy || !category.trim()}
          className="rounded border border-emerald-500/40 bg-emerald-500/15 px-4 py-1.5 text-xs font-mono text-emerald-200 hover:bg-emerald-500/25 disabled:opacity-50"
        >
          Run Deterministic Assessment
        </button>
      </form>

      <div className="space-y-3">
        {!list || list.items.length === 0 ? (
          <div className="aegis-panel rounded-lg py-10 text-center text-xs text-slate-400">
            No risk assessments recorded yet.
          </div>
        ) : (
          list.items.map((ra) => (
            <div key={ra.id} className="aegis-panel rounded-lg p-5 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="text-sm font-semibold text-white">
                  {ra.risk_category}
                </div>
                <div className="flex items-center gap-2 font-mono text-xs">
                  <span className="rounded bg-emerald-500/15 px-2 py-0.5 text-emerald-300 uppercase">
                    level: {ra.risk_level}
                  </span>
                  <span className="rounded bg-slate-800 px-2 py-0.5 text-amber-300">
                    {ra.verification_status}
                  </span>
                </div>
              </div>
              <p className="text-xs text-slate-300">{ra.explanation}</p>
              <p className="text-[11px] font-mono text-slate-500">
                Limitations: {ra.confidence_limitations}
              </p>
              {ra.triggered_rules.length > 0 && (
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {ra.triggered_rules.map((rule) => (
                    <span
                      key={rule.rule}
                      className="rounded border border-slate-800 bg-obsidian-900 px-2 py-0.5 text-[10px] font-mono text-teal-300"
                    >
                      {rule.rule}
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
}
