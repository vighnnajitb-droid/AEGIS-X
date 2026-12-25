import { useEffect, useState } from "react";
import { KeyRound, Server } from "lucide-react";
import { apiClient } from "../services/api";
import type { SystemStatusResponse } from "../types/api";

export function SystemSettingsPage() {
  const [status, setStatus] = useState<SystemStatusResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiClient
      .getSystemStatus()
      .then(setStatus)
      .catch((err: Error) => setError(err.message));
  }, []);

  return (
    <div className="space-y-6">
      <div className="aegis-panel rounded-lg p-5">
        <h1 className="text-xl font-semibold text-white">System Settings & Probes</h1>
        <p className="mt-1 text-sm text-slate-400">
          Live infrastructure connectivity checks. Optional services remain safely
          decoupled during Phase 0 startup.
        </p>
      </div>

      {error && (
        <div className="rounded border border-amber-500/40 bg-amber-500/10 p-3 text-xs font-mono text-amber-200">
          {error}
        </div>
      )}

      <div className="aegis-panel rounded-lg p-5">
        <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
          <Server className="h-4 w-4 text-emerald-400" />
          Infrastructure Services
        </div>
        <div className="space-y-2.5">
          {(status?.services ?? []).map((svc) => (
            <div
              key={svc.name}
              className="flex flex-wrap items-center justify-between gap-2 rounded border border-slate-800 bg-obsidian-900/70 px-4 py-3 text-xs"
            >
              <div>
                <div className="font-medium text-slate-200">{svc.name}</div>
                <div className="mt-0.5 font-mono text-[11px] text-slate-500">
                  {svc.detail}
                </div>
              </div>
              <div className="flex items-center gap-2 font-mono">
                <span className="text-[11px] text-slate-500">
                  source: {svc.source}
                </span>
                <span
                  className={`rounded px-2 py-0.5 text-[11px] uppercase ${
                    svc.status === "connected"
                      ? "bg-emerald-500/15 text-emerald-300"
                      : "bg-slate-800 text-slate-400"
                  }`}
                >
                  {svc.status}
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="aegis-panel rounded-lg p-5">
        <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
          <KeyRound className="h-4 w-4 text-teal-400" />
          Server-Side OSINT Provider Configuration (Keys Never Exposed)
        </div>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {Object.entries(status?.osint_providers_configured ?? {}).map(
            ([provider, configured]) => (
              <div
                key={provider}
                className="flex items-center justify-between rounded border border-slate-800 bg-obsidian-900/70 px-3 py-2 text-xs font-mono"
              >
                <span className="text-slate-300">{provider}</span>
                <span className={configured ? "text-emerald-400" : "text-slate-500"}>
                  {configured ? "configured" : "not set"}
                </span>
              </div>
            )
          )}
        </div>
      </div>
    </div>
  );
}
