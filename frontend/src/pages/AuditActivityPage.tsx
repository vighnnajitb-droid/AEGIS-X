import { useEffect, useState } from "react";
import { Activity } from "lucide-react";
import { apiClient } from "../services/api";

export function AuditActivityPage() {
  const [events, setEvents] = useState<Array<Record<string, unknown>>>([]);
  const [tasks, setTasks] = useState<Array<Record<string, unknown>>>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([apiClient.listAuditEvents(1), apiClient.listTasks()])
      .then(([ev, tk]) => {
        setEvents(ev.items);
        setTotal(ev.total);
        setTasks(tk);
      })
      .catch((err: Error) => setError(err.message));
  }, []);

  return (
    <div className="space-y-6">
      <div className="aegis-panel rounded-lg p-5">
        <h1 className="text-xl font-semibold text-white flex items-center gap-2">
          <Activity className="h-5 w-5 text-emerald-400" />
          Audit & Activity Log
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Immutable security audit trail ({total} events) and asynchronous background task monitor.
        </p>
      </div>

      {error && (
        <div className="rounded border border-amber-500/40 bg-amber-500/10 p-3 text-xs font-mono text-amber-200">
          {error}
        </div>
      )}

      <div className="aegis-panel rounded-lg p-5">
        <h2 className="mb-3 text-sm font-semibold text-white">Recent Audit Events</h2>
        {events.length === 0 ? (
          <div className="py-6 text-center text-xs text-slate-500">
            No audit events recorded yet.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs font-mono">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="py-2 pr-3">Action</th>
                  <th className="py-2 pr-3">Resource</th>
                  <th className="py-2 pr-3">Outcome</th>
                  <th className="py-2 pr-3">Details</th>
                  <th className="py-2">Time</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {events.map((e) => (
                  <tr key={String(e.id)}>
                    <td className="py-2 pr-3 text-emerald-300">{String(e.action)}</td>
                    <td className="py-2 pr-3 text-slate-400">{String(e.resource_type)}</td>
                    <td className="py-2 pr-3 text-teal-300">{String(e.outcome)}</td>
                    <td className="py-2 pr-3 text-slate-300 max-w-md truncate">{String(e.details ?? "")}</td>
                    <td className="py-2 text-slate-500">
                      {new Date(String(e.occurred_at)).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="aegis-panel rounded-lg p-5">
        <h2 className="mb-3 text-sm font-semibold text-white">
          Background Tasks ({tasks.length})
        </h2>
        {tasks.length === 0 ? (
          <div className="py-4 text-xs text-slate-500">
            No background tasks queued (local async execution mode ready).
          </div>
        ) : (
          <div className="space-y-2 text-xs font-mono">
            {tasks.map((t) => (
              <div key={String(t.id)} className="flex justify-between rounded border border-slate-800 bg-obsidian-900 px-3 py-2">
                <span className="text-slate-200">{String(t.task_type)}</span>
                <span className="text-emerald-300">
                  {String(t.status)} ({String(t.execution_mode)})
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
