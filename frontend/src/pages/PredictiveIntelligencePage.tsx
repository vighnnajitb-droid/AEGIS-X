import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { TrendingUp } from "lucide-react";
import { apiClient } from "../services/api";

export function PredictiveIntelligencePage() {
  const [data, setData] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiClient
      .getPredictiveTrends()
      .then(setData)
      .catch((err: Error) => setError(err.message));
  }, []);

  const forecast = (data?.forecast as Record<string, unknown>) ?? {};
  const series = (data?.historical_daily_series as Array<Record<string, unknown>>) ?? [];
  const indFreq = (data?.indicator_type_frequencies as Array<Record<string, unknown>>) ?? [];

  return (
    <div className="space-y-6">
      <div className="aegis-panel rounded-lg p-5">
        <h1 className="text-xl font-semibold text-white flex items-center gap-2">
          <TrendingUp className="h-5 w-5 text-emerald-400" />
          Predictive Intelligence & Trend Analysis
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Explainable statistical forecasting over real historical database records. Predictions are never presented as verified future events.
        </p>
      </div>

      {error && (
        <div className="rounded border border-amber-500/40 bg-amber-500/10 p-3 text-xs font-mono text-amber-200">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <div className="aegis-panel rounded-lg p-4">
          <div className="text-xs font-mono uppercase text-slate-400">Forecast Status</div>
          <div className="mt-1.5 text-lg font-semibold text-emerald-300 font-mono">
            {String(forecast.status ?? "loading")}
          </div>
          <div className="text-[11px] font-mono text-slate-500">
            Method: {String(forecast.method ?? "—")}
          </div>
        </div>
        <div className="aegis-panel rounded-lg p-4">
          <div className="text-xs font-mono uppercase text-slate-400">Next Period Estimate</div>
          <div className="mt-1.5 text-lg font-semibold text-white">
            {forecast.next_period_estimate != null ? String(forecast.next_period_estimate) : "—"}
          </div>
          <div className="text-[11px] font-mono text-slate-500">
            Data points: {String(forecast.data_points ?? 0)}
          </div>
        </div>
        <div className="aegis-panel rounded-lg p-4">
          <div className="text-xs font-mono uppercase text-slate-400">95% Confidence Interval</div>
          <div className="mt-1.5 text-lg font-semibold text-teal-300 font-mono">
            {forecast.confidence_interval_low != null
              ? `${String(forecast.confidence_interval_low)} – ${String(forecast.confidence_interval_high)}`
              : "Withheld"}
          </div>
          <div className="text-[11px] font-mono text-slate-500">Requires ≥ 3 time buckets</div>
        </div>
      </div>

      {Boolean(forecast.limitations) && (
        <div className="rounded border border-amber-500/30 bg-amber-500/5 p-3 text-xs font-mono text-amber-200">
          Limitations: {String(forecast.limitations)}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="aegis-panel rounded-lg p-5">
          <h2 className="mb-3 text-sm font-semibold text-white">Historical Complaint Volume</h2>
          {series.length === 0 ? (
            <div className="py-12 text-center text-xs text-slate-500">
              No historical complaint records available yet.
            </div>
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={series}>
                  <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
                  <XAxis dataKey="date" stroke="#94a3b8" fontSize={11} />
                  <YAxis stroke="#94a3b8" fontSize={11} />
                  <Tooltip contentStyle={{ backgroundColor: "#0b0e13", borderColor: "#334155" }} />
                  <Bar dataKey="count" fill="#10b981" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="aegis-panel rounded-lg p-5">
          <h2 className="mb-3 text-sm font-semibold text-white">Indicator Frequency Breakdown</h2>
          {indFreq.length === 0 ? (
            <div className="py-12 text-center text-xs text-slate-500">
              No extracted indicators available yet.
            </div>
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={indFreq}>
                  <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
                  <XAxis dataKey="indicator_type" stroke="#94a3b8" fontSize={10} />
                  <YAxis stroke="#94a3b8" fontSize={11} />
                  <Tooltip contentStyle={{ backgroundColor: "#0b0e13", borderColor: "#334155" }} />
                  <Bar dataKey="count" fill="#14b8a6" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
