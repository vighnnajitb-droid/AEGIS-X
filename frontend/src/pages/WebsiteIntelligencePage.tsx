import { useCallback, useEffect, useState } from "react";
import { AlertTriangle, Globe, Lock, ShieldCheck } from "lucide-react";
import { AuthBar } from "../components/AuthBar";
import { apiClient } from "../services/api";
import type {
  WebsiteHistoryResponse,
  WebsiteInspectionResponse,
} from "../types/api";

export function WebsiteIntelligencePage() {
  const [urlInput, setUrlInput] = useState("");
  const [history, setHistory] = useState<WebsiteHistoryResponse | null>(null);
  const [latest, setLatest] = useState<WebsiteInspectionResponse | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const loadHistory = useCallback(async () => {
    try {
      const data = await apiClient.getWebsiteHistory(1, 25);
      setHistory(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load inspection history.");
    }
  }, []);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  async function handleInspect(e: React.FormEvent) {
    e.preventDefault();
    if (!urlInput.trim()) return;
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const res = await apiClient.inspectWebsite(urlInput.trim());
      setLatest(res);
      setUrlInput("");
      await loadHistory();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Inspection request failed.");
    } finally {
      setBusy(false);
    }
  }

  async function handlePreserve(inspectionId: string) {
    setBusy(true);
    setError(null);
    try {
      const ev = await apiClient.preserveInspectionEvidence(inspectionId);
      setMessage(`Preserved as immutable evidence (${ev.sha256_hash.slice(0, 12)}...).`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to preserve evidence.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="aegis-panel rounded-lg p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h1 className="text-xl font-semibold text-white">Website Intelligence</h1>
            <p className="mt-1 text-sm text-slate-400">
              SSRF-protected passive URL validation and HTTP metadata inspection. No code execution, no form submission, no port scanning.
            </p>
          </div>
          <span
            className={`rounded border px-2.5 py-1 text-xs font-mono ${
              history?.live_inspection_enabled
                ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                : "border-amber-500/40 bg-amber-500/10 text-amber-300"
            }`}
          >
            {history?.live_inspection_enabled
              ? "Live Inspection Enabled"
              : "Live Inspection Disabled (Static Check Only)"}
          </span>
        </div>
        <AuthBar />
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded border border-amber-500/40 bg-amber-500/10 p-3 text-xs font-mono text-amber-200">
          <AlertTriangle className="h-4 w-4 shrink-0 text-amber-400" />
          <span>{error}</span>
        </div>
      )}
      {message && (
        <div className="flex items-center gap-2 rounded border border-emerald-500/40 bg-emerald-500/10 p-3 text-xs font-mono text-emerald-200">
          <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-400" />
          <span>{message}</span>
        </div>
      )}

      <form onSubmit={handleInspect} className="aegis-panel rounded-lg p-5 flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[260px]">
          <Globe className="absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
          <input
            type="text"
            placeholder="https://example.com/suspicious-path"
            value={urlInput}
            onChange={(e) => setUrlInput(e.target.value)}
            className="w-full rounded border border-slate-700 bg-obsidian-950 py-2 pl-9 pr-3 text-xs font-mono text-slate-200 focus:border-emerald-500 focus:outline-none"
          />
        </div>
        <button
          type="submit"
          disabled={busy || !urlInput.trim()}
          className="rounded border border-emerald-500/40 bg-emerald-500/15 px-4 py-2 text-xs font-mono text-emerald-200 hover:bg-emerald-500/25 disabled:opacity-50"
        >
          {busy ? "Checking..." : "Inspect Destination"}
        </button>
      </form>

      {latest && (
        <div className="aegis-panel-elevated rounded-lg p-5 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-3">
            <div className="text-sm font-semibold text-white">
              Latest Result:{" "}
              <span className="font-mono text-emerald-300">
                {latest.normalized_url ?? latest.submitted_url}
              </span>
            </div>
            <div className="flex items-center gap-2">
              <span className="rounded bg-slate-800 px-2 py-0.5 text-xs font-mono text-amber-300">
                {latest.status}
              </span>
              <button
                type="button"
                onClick={() => handlePreserve(latest.id)}
                className="inline-flex items-center gap-1 rounded border border-teal-500/40 bg-teal-500/10 px-2.5 py-1 text-xs font-mono text-teal-300 hover:bg-teal-500/20"
              >
                <Lock className="h-3 w-3" /> Preserve Evidence
              </button>
            </div>
          </div>
          {latest.error_detail && (
            <div className="text-xs font-mono text-amber-200">{latest.error_detail}</div>
          )}
          {latest.suspicious_patterns.length > 0 && (
            <div className="space-y-1.5 text-xs">
              <div className="font-mono uppercase text-slate-400">
                Triggered Deterministic Rules
              </div>
              {latest.suspicious_patterns.map((p) => (
                <div
                  key={p.rule_id}
                  className="rounded border border-slate-800 bg-obsidian-900 px-3 py-2 font-mono"
                >
                  <span className="text-amber-300">{p.rule_id}</span> ({p.severity}):{" "}
                  <span className="text-slate-300">{p.detail}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      <div className="aegis-panel rounded-lg p-5">
        <h2 className="mb-3 text-sm font-semibold text-white">
          Inspection History ({history?.total ?? 0})
        </h2>
        {!history || history.items.length === 0 ? (
          <div className="py-8 text-center text-xs text-slate-400">
            No website inspections recorded yet.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 font-mono text-slate-400">
                <tr>
                  <th className="py-2 pr-3">URL / Host</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 pr-3">Rules</th>
                  <th className="py-2 pr-3">Verification</th>
                  <th className="py-2">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {history.items.map((item) => (
                  <tr key={item.id}>
                    <td className="py-2 pr-3 font-mono text-slate-200 max-w-xs truncate">
                      {item.normalized_url ?? item.submitted_url}
                    </td>
                    <td className="py-2 pr-3 font-mono text-amber-300">{item.status}</td>
                    <td className="py-2 pr-3 font-mono text-slate-400">
                      {item.suspicious_patterns.length}
                    </td>
                    <td className="py-2 pr-3 font-mono text-slate-500">
                      {item.verification_status}
                    </td>
                    <td className="py-2">
                      <button
                        type="button"
                        onClick={() => handlePreserve(item.id)}
                        className="font-mono text-teal-400 hover:text-teal-300"
                      >
                        Save to Vault
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
