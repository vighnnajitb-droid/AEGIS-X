import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Network, Search, ShieldAlert } from "lucide-react";
import { apiClient } from "../services/api";
import type { IndicatorListResponse, RelatedComplaintsResponse } from "../types/api";

const INDICATOR_TYPES = [
  "",
  "url",
  "domain",
  "ip_address",
  "email",
  "phone_number",
  "upi_id",
  "social_media",
  "telegram",
  "whatsapp",
  "payment_reference",
];

export function IndicatorIntelligencePage() {
  const [data, setData] = useState<IndicatorListResponse | null>(null);
  const [selectedType, setSelectedType] = useState("");
  const [search, setSearch] = useState("");
  const [sharedOnly, setSharedOnly] = useState(false);
  const [related, setRelated] = useState<RelatedComplaintsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadIndicators = useCallback(async () => {
    try {
      const res = await apiClient.listIndicators({
        page: 1,
        page_size: 50,
        indicator_type: selectedType || undefined,
        search: search || undefined,
        shared_only: sharedOnly,
      });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load indicators.");
    }
  }, [selectedType, search, sharedOnly]);

  useEffect(() => {
    loadIndicators();
  }, [loadIndicators]);

  async function inspectIndicator(id: string) {
    try {
      const res = await apiClient.getRelatedComplaints(id);
      setRelated(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load related complaints.");
    }
  }

  return (
    <div className="space-y-6">
      <div className="aegis-panel rounded-lg p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-semibold text-white">
              Indicator Intelligence
            </h1>
            <p className="mt-1 text-sm text-slate-400">
              Deterministically extracted indicators from ingested complaints. Shared
              indicators surface correlation leads without implying attribution.
            </p>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded border border-amber-500/30 bg-amber-500/10 px-2.5 py-1 text-xs font-mono text-amber-300">
            <ShieldAlert className="h-3.5 w-3.5" />
            Unverified Leads
          </span>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-3">
          <div className="relative">
            <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-500" />
            <input
              type="text"
              placeholder="Search normalized value..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-64 rounded border border-slate-700 bg-obsidian-950 py-1.5 pl-8 pr-3 text-xs text-slate-200 focus:border-emerald-500 focus:outline-none"
            />
          </div>
          <label className="flex items-center gap-1.5 text-xs font-mono text-slate-300">
            <input
              type="checkbox"
              checked={sharedOnly}
              onChange={(e) => setSharedOnly(e.target.checked)}
            />
            Shared across 2+ complaints only
          </label>
        </div>

        <div className="mt-3 flex flex-wrap gap-1.5">
          {INDICATOR_TYPES.map((t) => (
            <button
              key={t || "all"}
              type="button"
              onClick={() => setSelectedType(t)}
              className={`rounded px-2.5 py-1 text-[11px] font-mono transition ${
                selectedType === t
                  ? "border border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                  : "border border-slate-800 bg-obsidian-900 text-slate-400 hover:text-slate-200"
              }`}
            >
              {t || "all types"}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="rounded border border-amber-500/40 bg-amber-500/10 p-3 text-xs font-mono text-amber-200">
          {error}
        </div>
      )}

      <div className="aegis-panel rounded-lg p-5">
        {!data || data.items.length === 0 ? (
          <div className="py-10 text-center text-xs text-slate-400">
            No indicators found matching current filters. Import complaint records to populate indicator intelligence.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 font-mono text-slate-400">
                <tr>
                  <th className="py-2 pr-3">Type</th>
                  <th className="py-2 pr-3">Normalized Value</th>
                  <th className="py-2 pr-3">Validation</th>
                  <th className="py-2 pr-3">Verification</th>
                  <th className="py-2 pr-3">Complaints</th>
                  <th className="py-2">Traceability</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {data.items.map((ind) => (
                  <tr key={ind.id} className="hover:bg-obsidian-800/40">
                    <td className="py-2.5 pr-3 font-mono text-teal-300">{ind.indicator_type}</td>
                    <td className="py-2.5 pr-3 font-mono text-slate-200">{ind.normalized_value}</td>
                    <td className="py-2.5 pr-3 font-mono text-slate-400">{ind.validation_status}</td>
                    <td className="py-2.5 pr-3 font-mono text-amber-300/90">{ind.verification_status}</td>
                    <td className="py-2.5 pr-3 font-mono">
                      <span
                        className={
                          ind.related_complaint_count > 1
                            ? "rounded bg-emerald-500/15 px-2 py-0.5 text-emerald-300"
                            : "text-slate-400"
                        }
                      >
                        {ind.related_complaint_count}
                      </span>
                    </td>
                    <td className="py-2.5">
                      <button
                        type="button"
                        onClick={() => inspectIndicator(ind.id)}
                        className="inline-flex items-center gap-1 font-mono text-emerald-400 hover:text-emerald-300"
                      >
                        <Network className="h-3.5 w-3.5" />
                        View Sources
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {related && (
        <div className="aegis-panel-elevated rounded-lg p-5 space-y-3">
          <div className="flex items-center justify-between border-b border-slate-800 pb-3">
            <div>
              <div className="text-sm font-semibold text-white">
                Source Complaints for{" "}
                <span className="font-mono text-emerald-300">
                  {related.indicator.normalized_value}
                </span>
              </div>
              <div className="mt-0.5 text-xs text-amber-300/90">{related.disclaimer}</div>
            </div>
          </div>
          <div className="space-y-2 text-xs">
            {related.related_complaints.map((rc) => (
              <div
                key={`${rc.complaint_id}-${rc.source_field}`}
                className="flex flex-wrap items-center justify-between gap-2 rounded border border-slate-800 bg-obsidian-900 px-3 py-2"
              >
                <div>
                  <Link
                    to={`/ncrp-complaints/${rc.complaint_id}`}
                    className="font-mono text-emerald-400 underline hover:text-emerald-300"
                  >
                    {rc.reference_number}
                  </Link>
                  <span className="ml-2 text-slate-400">({rc.category})</span>
                </div>
                <div className="font-mono text-[11px] text-slate-500">
                  field: {rc.source_field} · raw: {rc.original_value}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
