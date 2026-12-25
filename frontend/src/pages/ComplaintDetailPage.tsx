import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, FolderPlus, ShieldAlert } from "lucide-react";
import { apiClient } from "../services/api";
import type { ComplaintDetailResponse, IndicatorSummary } from "../types/api";

export function ComplaintDetailPage() {
  const { complaintId } = useParams<{ complaintId: string }>();
  const navigate = useNavigate();
  const [detail, setDetail] = useState<ComplaintDetailResponse | null>(null);
  const [indicators, setIndicators] = useState<IndicatorSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    if (!complaintId) return;
    Promise.all([
      apiClient.getComplaintDetail(complaintId),
      apiClient.getComplaintIndicators(complaintId),
    ])
      .then(([d, i]) => {
        setDetail(d);
        setIndicators(i);
      })
      .catch((err: Error) => setError(err.message));
  }, [complaintId]);

  async function handleOpenInvestigation() {
    if (!detail) return;
    setCreating(true);
    setError(null);
    try {
      const inv = await apiClient.createInvestigation({
        title: `Case for ${detail.reference_number} (${detail.category})`,
        description: detail.summary,
        priority: "medium",
        complaint_id: detail.id,
      });
      navigate(`/investigation-room/${inv.id}`);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Sign in as an authorized analyst to open an investigation."
      );
    } finally {
      setCreating(false);
    }
  }

  if (error && !detail) {
    return (
      <div className="aegis-panel rounded-lg p-6 text-sm text-amber-300">{error}</div>
    );
  }

  if (!detail) {
    return <div className="text-xs font-mono text-slate-400">Loading complaint...</div>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/ncrp-complaints"
          className="inline-flex items-center gap-1.5 text-xs font-mono text-slate-400 hover:text-emerald-300"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Complaints
        </Link>
        <button
          type="button"
          disabled={creating}
          onClick={handleOpenInvestigation}
          className="inline-flex items-center gap-2 rounded border border-emerald-500/40 bg-emerald-500/15 px-3 py-1.5 text-xs font-mono text-emerald-200 hover:bg-emerald-500/25 disabled:opacity-50"
        >
          <FolderPlus className="h-3.5 w-3.5" />
          {creating ? "Creating..." : "Open Investigation"}
        </button>
      </div>

      {error && (
        <div className="rounded border border-amber-500/40 bg-amber-500/10 p-3 text-xs font-mono text-amber-200">
          {error}
        </div>
      )}

      <div className="aegis-panel rounded-lg p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="text-xs font-mono text-emerald-400">{detail.reference_number}</div>
            <h1 className="mt-1 text-xl font-semibold text-white">{detail.category}</h1>
            <p className="mt-2 text-sm leading-relaxed text-slate-300">{detail.summary}</p>
          </div>
          <div className="text-right font-mono text-xs text-slate-400 space-y-1">
            <div>Source: {detail.source}</div>
            <div>Status: {detail.status}</div>
            {detail.source_filename && <div>File: {detail.source_filename}</div>}
          </div>
        </div>
      </div>

      {/* Extracted Indicators */}
      <div className="aegis-panel rounded-lg p-5">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-white">
            Extracted Indicators ({indicators.length})
          </h2>
          <span className="inline-flex items-center gap-1 text-[11px] font-mono text-amber-300">
            <ShieldAlert className="h-3.5 w-3.5" />
            Unverified leads — syntactic extraction only
          </span>
        </div>

        {indicators.length === 0 ? (
          <div className="py-6 text-center text-xs text-slate-400">
            No indicators were extracted from this complaint record.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 font-mono text-slate-400">
                <tr>
                  <th className="py-2 pr-3">Type</th>
                  <th className="py-2 pr-3">Original</th>
                  <th className="py-2 pr-3">Normalized</th>
                  <th className="py-2 pr-3">Field</th>
                  <th className="py-2 pr-3">Validation</th>
                  <th className="py-2">Shared Complaints</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {indicators.map((ind) => (
                  <tr key={`${ind.id}-${ind.source_field}`}>
                    <td className="py-2 pr-3 font-mono text-teal-300">{ind.indicator_type}</td>
                    <td className="py-2 pr-3 font-mono text-slate-300">{ind.original_value}</td>
                    <td className="py-2 pr-3 font-mono text-slate-400">{ind.normalized_value}</td>
                    <td className="py-2 pr-3 text-slate-500">{ind.source_field}</td>
                    <td className="py-2 pr-3 font-mono text-slate-400">{ind.validation_status}</td>
                    <td className="py-2 font-mono text-emerald-300">
                      {ind.related_complaint_count}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Original Raw Record & History */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="aegis-panel rounded-lg p-5">
          <h2 className="mb-3 text-sm font-semibold text-white">Original Source Record</h2>
          <pre className="max-h-64 overflow-auto rounded bg-obsidian-950 p-3 font-mono text-[11px] text-slate-300">
            {JSON.stringify(detail.raw_record_json, null, 2)}
          </pre>
        </div>

        <div className="aegis-panel rounded-lg p-5">
          <h2 className="mb-3 text-sm font-semibold text-white">Processing & Audit History</h2>
          {detail.processing_history.length === 0 ? (
            <div className="text-xs text-slate-500">No audit entries linked yet.</div>
          ) : (
            <div className="space-y-2 text-xs font-mono">
              {detail.processing_history.map((ev) => (
                <div key={ev.id} className="rounded border border-slate-800 bg-obsidian-900 p-2.5">
                  <div className="text-emerald-300">{ev.action}</div>
                  {ev.details && <div className="mt-0.5 text-slate-400">{ev.details}</div>}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
