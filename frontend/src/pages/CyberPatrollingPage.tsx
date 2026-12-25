import { useCallback, useEffect, useState } from "react";
import { Radar, ShieldAlert } from "lucide-react";
import { AuthBar } from "../components/AuthBar";
import { apiClient } from "../services/api";

export function CyberPatrollingPage() {
  const [profiles, setProfiles] = useState<Array<Record<string, unknown>>>([]);
  const [alerts, setAlerts] = useState<Array<Record<string, unknown>>>([]);
  const [name, setName] = useState("");
  const [source, setSource] = useState("");
  const [alertTitle, setAlertTitle] = useState("");
  const [alertDesc, setAlertDesc] = useState("");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [p, a] = await Promise.all([
        apiClient.listMonitoringProfiles(),
        apiClient.listAlerts(),
      ]);
      setProfiles(p);
      setAlerts(a);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load patrolling data.");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function handleCreateProfile(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await apiClient.createMonitoringProfile({
        name,
        approved_source: source,
        source_type: "approved_domain",
        reliability_rating: "medium",
      });
      setName("");
      setSource("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create profile.");
    }
  }

  async function handleCreateAlert(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await apiClient.createAlert({
        title: alertTitle,
        description: alertDesc,
        severity: "medium",
        source_reference: "analyst_patrol",
      });
      setAlertTitle("");
      setAlertDesc("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create alert.");
    }
  }

  return (
    <div className="space-y-6">
      <div className="aegis-panel rounded-lg p-5 space-y-3">
        <h1 className="text-xl font-semibold text-white flex items-center gap-2">
          <Radar className="h-5 w-5 text-emerald-400" />
          Cyber Patrolling & Alerts
        </h1>
        <p className="text-sm text-slate-400">
          Authorized defensive monitoring profiles for approved public sources and deduplicated alert triage.
        </p>
        <AuthBar />
      </div>

      {error && (
        <div className="rounded border border-amber-500/40 bg-amber-500/10 p-3 text-xs font-mono text-amber-200">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        {/* Monitoring Profiles */}
        <div className="aegis-panel rounded-lg p-5 space-y-4">
          <h2 className="text-sm font-semibold text-white">Approved Monitoring Profiles</h2>
          <form onSubmit={handleCreateProfile} className="grid grid-cols-1 gap-2">
            <input
              type="text"
              required
              placeholder="Profile name..."
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="rounded border border-slate-700 bg-obsidian-950 px-3 py-1.5 text-xs text-slate-200"
            />
            <input
              type="text"
              required
              placeholder="Approved public URL or advisory feed..."
              value={source}
              onChange={(e) => setSource(e.target.value)}
              className="rounded border border-slate-700 bg-obsidian-950 px-3 py-1.5 text-xs text-slate-200"
            />
            <button
              type="submit"
              className="rounded border border-emerald-500/40 bg-emerald-500/15 py-1.5 text-xs font-mono text-emerald-200"
            >
              Add Monitoring Profile
            </button>
          </form>

          {profiles.length === 0 ? (
            <div className="py-6 text-center text-xs text-slate-500">
              No monitoring profiles configured yet.
            </div>
          ) : (
            <div className="space-y-2 text-xs">
              {profiles.map((p) => (
                <div key={String(p.id)} className="rounded border border-slate-800 bg-obsidian-900 p-3 flex flex-wrap justify-between gap-2">
                  <div>
                    <div className="font-semibold text-slate-200">{String(p.name)}</div>
                    <div className="font-mono text-[11px] text-slate-500">{String(p.approved_source)}</div>
                  </div>
                  <div className="flex items-center gap-1.5 font-mono">
                    <span className="text-emerald-300">{String(p.status)}</span>
                    <button
                      type="button"
                      onClick={() => apiClient.setMonitoringStatus(String(p.id), p.status === "active" ? "paused" : "active").then(load)}
                      className="rounded border border-slate-700 px-2 py-0.5 text-[10px] text-slate-300"
                    >
                      {p.status === "active" ? "Pause" : "Resume"}
                    </button>
                    <button
                      type="button"
                      onClick={() => apiClient.setMonitoringStatus(String(p.id), "stopped").then(load)}
                      className="rounded border border-slate-700 px-2 py-0.5 text-[10px] text-amber-300"
                    >
                      Stop
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Alerts */}
        <div className="aegis-panel rounded-lg p-5 space-y-4">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <ShieldAlert className="h-4 w-4 text-amber-400" />
            Security Alerts
          </h2>
          <form onSubmit={handleCreateAlert} className="grid grid-cols-1 gap-2">
            <input
              type="text"
              required
              placeholder="Alert title..."
              value={alertTitle}
              onChange={(e) => setAlertTitle(e.target.value)}
              className="rounded border border-slate-700 bg-obsidian-950 px-3 py-1.5 text-xs text-slate-200"
            />
            <input
              type="text"
              required
              placeholder="Supporting details..."
              value={alertDesc}
              onChange={(e) => setAlertDesc(e.target.value)}
              className="rounded border border-slate-700 bg-obsidian-950 px-3 py-1.5 text-xs text-slate-200"
            />
            <button
              type="submit"
              className="rounded border border-amber-500/40 bg-amber-500/15 py-1.5 text-xs font-mono text-amber-200"
            >
              Create Alert
            </button>
          </form>

          {alerts.length === 0 ? (
            <div className="py-6 text-center text-xs text-slate-500">
              No active security alerts.
            </div>
          ) : (
            <div className="space-y-2 text-xs">
              {alerts.map((a) => (
                <div key={String(a.id)} className="rounded border border-slate-800 bg-obsidian-900 p-3 space-y-1">
                  <div className="flex justify-between">
                    <span className="font-semibold text-slate-200">{String(a.title)}</span>
                    <span className="font-mono text-[10px] text-amber-300">{String(a.status)}</span>
                  </div>
                  <div className="text-slate-400">{String(a.description)}</div>
                  <div className="flex gap-2 pt-1 font-mono text-[10px]">
                    {a.status === "open" && (
                      <button
                        type="button"
                        onClick={() => apiClient.transitionAlert(String(a.id), "acknowledge").then(load)}
                        className="rounded border border-teal-500/40 px-2 py-0.5 text-teal-300"
                      >
                        Acknowledge
                      </button>
                    )}
                    {a.status !== "resolved" && (
                      <button
                        type="button"
                        onClick={() => apiClient.transitionAlert(String(a.id), "resolve").then(load)}
                        className="rounded border border-emerald-500/40 px-2 py-0.5 text-emerald-300"
                      >
                        Resolve
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
