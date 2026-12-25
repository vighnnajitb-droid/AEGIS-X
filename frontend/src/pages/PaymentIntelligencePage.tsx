import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Network, Search, ShieldAlert, Wallet } from "lucide-react";
import { apiClient } from "../services/api";
import type { IndicatorListResponse, RelatedComplaintsResponse } from "../types/api";

export function PaymentIntelligencePage() {
  const [data, setData] = useState<IndicatorListResponse | null>(null);
  const [typeFilter, setTypeFilter] = useState("");
  const [search, setSearch] = useState("");
  const [sharedOnly, setSharedOnly] = useState(false);
  const [related, setRelated] = useState<RelatedComplaintsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    try {
      const res = await apiClient.listPaymentIndicators({
        indicator_type: typeFilter || undefined,
        search: search || undefined,
        shared_only: sharedOnly,
      });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load payment indicators.");
    }
  }, [typeFilter, search, sharedOnly]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  async function inspect(id: string) {
    try {
      const res = await apiClient.getPaymentRelatedComplaints(id);
      setRelated(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load related complaints.");
    }
  }

  return (
    <div className="space-y-6">
      <div className="aegis-panel rounded-lg p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h1 className="text-xl font-semibold text-white flex items-center gap-2">
              <Wallet className="h-5 w-5 text-emerald-400" />
              Payment Intelligence
            </h1>
            <p className="mt-1 text-sm text-slate-400">
              Normalized UPI identifiers and payment references extracted from complaints. No banking connections or financial account access.
            </p>
          </div>
          <span className="inline-flex items-center gap-1 rounded border border-amber-500/30 bg-amber-500/10 px-2.5 py-1 text-xs font-mono text-amber-300">
            <ShieldAlert className="h-3.5 w-3.5" />
            Non-Attribution Policy
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="relative">
            <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-500" />
            <input
              type="text"
              placeholder="Search UPI ID or UTR/TXN ref..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-64 rounded border border-slate-700 bg-obsidian-950 py-1.5 pl-8 pr-3 text-xs text-slate-200 focus:border-emerald-500 focus:outline-none"
            />
          </div>
          {(["", "upi_id", "payment_reference"] as const).map((t) => (
            <button
              key={t || "all"}
              type="button"
              onClick={() => setTypeFilter(t)}
              className={`rounded px-2.5 py-1 text-xs font-mono ${
                typeFilter === t
                  ? "border border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                  : "border border-slate-800 bg-obsidian-900 text-slate-400"
              }`}
            >
              {t || "all payment types"}
            </button>
          ))}
          <label className="flex items-center gap-1.5 text-xs font-mono text-slate-300">
            <input
              type="checkbox"
              checked={sharedOnly}
              onChange={(e) => setSharedOnly(e.target.checked)}
            />
            Shared across 2+ complaints
          </label>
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
            No payment indicators extracted yet. Import complaints containing UPI IDs or UTR/TXN references.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 font-mono text-slate-400">
                <tr>
                  <th className="py-2 pr-3">Type</th>
                  <th className="py-2 pr-3">Normalized Identifier</th>
                  <th className="py-2 pr-3">Complaints</th>
                  <th className="py-2 pr-3">Verification</th>
                  <th className="py-2">Traceability</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {data.items.map((item) => (
                  <tr key={item.id}>
                    <td className="py-2 pr-3 font-mono text-teal-300">{item.indicator_type}</td>
                    <td className="py-2 pr-3 font-mono text-slate-200">{item.normalized_value}</td>
                    <td className="py-2 pr-3 font-mono text-emerald-300">
                      {item.related_complaint_count}
                    </td>
                    <td className="py-2 pr-3 font-mono text-amber-300/90">
                      {item.verification_status}
                    </td>
                    <td className="py-2">
                      <button
                        type="button"
                        onClick={() => inspect(item.id)}
                        className="inline-flex items-center gap-1 font-mono text-emerald-400 hover:text-emerald-300"
                      >
                        <Network className="h-3.5 w-3.5" /> Related Complaints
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
        <div className="aegis-panel-elevated rounded-lg p-5 space-y-2 text-xs">
          <div className="font-semibold text-white">
            Related Complaints for{" "}
            <span className="font-mono text-emerald-300">
              {related.indicator.normalized_value}
            </span>
          </div>
          <div className="text-amber-300/90">{related.disclaimer}</div>
          <div className="space-y-1.5 pt-2">
            {related.related_complaints.map((rc) => (
              <div
                key={`${rc.complaint_id}-${rc.source_field}`}
                className="flex justify-between rounded border border-slate-800 bg-obsidian-900 px-3 py-2"
              >
                <Link
                  to={`/ncrp-complaints/${rc.complaint_id}`}
                  className="font-mono text-emerald-400 underline"
                >
                  {rc.reference_number}
                </Link>
                <span className="font-mono text-slate-500">
                  {rc.category} · {rc.source_field}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
