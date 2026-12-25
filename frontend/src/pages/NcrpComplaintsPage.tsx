import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  CheckCircle2,
  FileSpreadsheet,
  Search,
  Upload,
} from "lucide-react";
import { AuthBar } from "../components/AuthBar";
import { apiClient } from "../services/api";
import type {
  ComplaintListResponse,
  ImportPreviewResponse,
  ImportSummaryResponse,
} from "../types/api";

const CANONICAL_FIELDS = [
  "reference_number",
  "category",
  "summary",
  "reported_loss_amount",
  "currency",
  "incident_timestamp",
  "contact_phone",
  "contact_email",
  "source",
  "status",
];

export function NcrpComplaintsPage() {
  const [complaints, setComplaints] = useState<ComplaintListResponse | null>(null);
  const [imports, setImports] = useState<ImportSummaryResponse[]>([]);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);

  const [dragging, setDragging] = useState(false);
  const [preview, setPreview] = useState<ImportPreviewResponse | null>(null);
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [skipDuplicates, setSkipDuplicates] = useState(true);
  const [lastImport, setLastImport] = useState<ImportSummaryResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    try {
      const [compData, impData] = await Promise.all([
        apiClient.listComplaints({ page, page_size: 15, search: search || undefined }),
        apiClient.listImports(),
      ]);
      setComplaints(compData);
      setImports(impData);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load complaints.");
    }
  }, [page, search]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  async function handleFileSelected(file: File | undefined) {
    if (!file) return;
    setBusy(true);
    setError(null);
    setLastImport(null);
    try {
      const data = await apiClient.previewImport(file);
      setPreview(data);
      setMapping(data.suggested_mapping);
    } catch (err) {
      setPreview(null);
      setError(err instanceof Error ? err.message : "Failed to preview file.");
    } finally {
      setBusy(false);
    }
  }

  async function handleConfirmImport() {
    if (!preview) return;
    setBusy(true);
    setError(null);
    try {
      const summary = await apiClient.confirmImport({
        import_id: preview.import_id,
        column_mapping: mapping,
        skip_duplicates: skipDuplicates,
      });
      setLastImport(summary);
      setPreview(null);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to confirm import.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="aegis-panel rounded-lg p-5">
        <h1 className="text-xl font-semibold text-white">
          NCRP Complaint Management
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Upload synthetic or authorized CSV/XLSX complaint exports, preview and
          map columns, detect duplicates, and extract traceable cyber indicators.
        </p>
        <div className="mt-4">
          <AuthBar />
        </div>
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded border border-amber-500/40 bg-amber-500/10 p-3 text-xs font-mono text-amber-200">
          <AlertTriangle className="h-4 w-4 shrink-0 text-amber-400" />
          <span>{error}</span>
        </div>
      )}

      {lastImport && (
        <div className="flex items-center gap-2 rounded border border-emerald-500/40 bg-emerald-500/10 p-3 text-xs font-mono text-emerald-200">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
          <span>
            Import completed for <strong>{lastImport.original_filename}</strong>:{" "}
            {lastImport.imported_rows} imported, {lastImport.duplicate_rows} duplicates,{" "}
            {lastImport.skipped_rows} skipped, {lastImport.indicators_extracted} indicator links extracted.
          </span>
        </div>
      )}

      {/* Upload Zone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          handleFileSelected(e.dataTransfer.files[0]);
        }}
        className={`aegis-panel flex flex-col items-center justify-center rounded-lg border-2 border-dashed p-8 text-center transition ${
          dragging
            ? "border-emerald-400 bg-emerald-500/10"
            : "border-slate-700 hover:border-slate-500"
        }`}
      >
        <FileSpreadsheet className="h-8 w-8 text-emerald-400" />
        <p className="mt-2 text-sm text-slate-200">
          Drag and drop a <strong>.csv</strong> or <strong>.xlsx</strong> complaint file here
        </p>
        <p className="mt-1 text-xs font-mono text-slate-500">
          Max 10 MB · Parsed safely without executing macros or formulas
        </p>
        <label className="mt-4 inline-flex cursor-pointer items-center gap-2 rounded border border-emerald-500/40 bg-emerald-500/10 px-4 py-1.5 text-xs font-mono text-emerald-300 hover:bg-emerald-500/20">
          <Upload className="h-3.5 w-3.5" />
          {busy ? "Processing..." : "Select File"}
          <input
            type="file"
            accept=".csv,.xlsx"
            className="sr-only"
            disabled={busy}
            onChange={(e) => handleFileSelected(e.target.files?.[0])}
          />
        </label>
      </div>

      {/* Preview & Column Mapping */}
      {preview && (
        <div className="aegis-panel-elevated rounded-lg p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-3">
            <div>
              <h2 className="text-sm font-semibold text-white">
                Import Preview — {preview.original_filename}
              </h2>
              <div className="text-xs font-mono text-slate-400">
                {preview.total_rows} rows · {preview.duplicate_rows} duplicate(s) ·{" "}
                {preview.warning_count} warning(s) · SHA-256: {preview.file_sha256.slice(0, 12)}...
              </div>
            </div>
            <div className="flex items-center gap-3">
              <label className="flex items-center gap-1.5 text-xs font-mono text-slate-300">
                <input
                  type="checkbox"
                  checked={skipDuplicates}
                  onChange={(e) => setSkipDuplicates(e.target.checked)}
                />
                Skip duplicates
              </label>
              <button
                type="button"
                disabled={busy}
                onClick={handleConfirmImport}
                className="rounded border border-emerald-500/40 bg-emerald-500/20 px-4 py-1.5 text-xs font-mono text-emerald-200 hover:bg-emerald-500/30 disabled:opacity-50"
              >
                {busy ? "Importing..." : "Confirm Import"}
              </button>
            </div>
          </div>

          {/* Column Mapping */}
          <div>
            <div className="mb-2 text-xs font-mono uppercase text-slate-400">
              Column Mapping (required: reference_number, category, summary)
            </div>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {CANONICAL_FIELDS.map((field) => (
                <div key={field} className="flex items-center justify-between gap-2 rounded border border-slate-800 bg-obsidian-900 px-2.5 py-1.5 text-xs">
                  <span className="font-mono text-slate-300">{field}</span>
                  <select
                    aria-label={`Map ${field}`}
                    value={mapping[field] ?? ""}
                    onChange={(e) =>
                      setMapping((prev) => ({ ...prev, [field]: e.target.value }))
                    }
                    className="rounded border border-slate-700 bg-obsidian-950 px-1.5 py-0.5 text-xs text-slate-200"
                  >
                    <option value="">-- unmapped --</option>
                    {preview.detected_columns.map((col) => (
                      <option key={col} value={col}>
                        {col}
                      </option>
                    ))}
                  </select>
                </div>
              ))}
            </div>
          </div>

          {preview.validation_warnings.length > 0 && (
            <div className="rounded border border-amber-500/30 bg-amber-500/10 p-3 text-xs font-mono text-amber-200">
              <div className="mb-1 font-semibold">Validation Warnings:</div>
              <ul className="list-disc pl-4 space-y-0.5">
                {preview.validation_warnings.slice(0, 8).map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Preview Rows */}
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 font-mono text-slate-400">
                <tr>
                  <th className="py-2 pr-3">#</th>
                  {preview.detected_columns.slice(0, 6).map((col) => (
                    <th key={col} className="py-2 pr-3">
                      {col}
                    </th>
                  ))}
                  <th className="py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {preview.preview_rows.slice(0, 10).map((row) => (
                  <tr key={row.row_number}>
                    <td className="py-2 pr-3 font-mono text-slate-500">{row.row_number}</td>
                    {preview.detected_columns.slice(0, 6).map((col) => (
                      <td key={col} className="py-2 pr-3 max-w-[200px] truncate text-slate-300">
                        {row.data[col]}
                      </td>
                    ))}
                    <td className="py-2 font-mono">
                      {row.is_duplicate ? (
                        <span className="rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] text-amber-300">
                          duplicate
                        </span>
                      ) : row.warnings.length > 0 ? (
                        <span className="rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] text-amber-300">
                          warning
                        </span>
                      ) : (
                        <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 text-[10px] text-emerald-300">
                          ready
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Complaints Table */}
      <div className="aegis-panel rounded-lg p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-sm font-semibold text-white">
            Ingested Complaints ({complaints?.total ?? 0})
          </h2>
          <div className="relative">
            <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-500" />
            <input
              type="text"
              placeholder="Search reference, category, summary..."
              value={search}
              onChange={(e) => {
                setPage(1);
                setSearch(e.target.value);
              }}
              className="w-64 rounded border border-slate-700 bg-obsidian-950 py-1.5 pl-8 pr-3 text-xs text-slate-200 focus:border-emerald-500 focus:outline-none"
            />
          </div>
        </div>

        {!complaints || complaints.items.length === 0 ? (
          <div className="rounded border border-slate-800 bg-obsidian-900/50 py-10 text-center text-xs text-slate-400">
            No complaints imported yet. Upload a CSV or XLSX file above to begin.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 font-mono text-slate-400">
                <tr>
                  <th className="py-2 pr-3">Reference</th>
                  <th className="py-2 pr-3">Category</th>
                  <th className="py-2 pr-3">Summary</th>
                  <th className="py-2 pr-3">Indicators</th>
                  <th className="py-2">Extraction</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {complaints.items.map((c) => (
                  <tr key={c.id} className="hover:bg-obsidian-800/40">
                    <td className="py-2.5 pr-3 font-mono">
                      <Link
                        to={`/ncrp-complaints/${c.id}`}
                        className="text-emerald-400 hover:text-emerald-300 underline"
                      >
                        {c.reference_number}
                      </Link>
                    </td>
                    <td className="py-2.5 pr-3 text-slate-300">{c.category}</td>
                    <td className="py-2.5 pr-3 max-w-md truncate text-slate-400">
                      {c.summary}
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-teal-300">
                      {c.indicator_count}
                    </td>
                    <td className="py-2.5 font-mono text-slate-400">
                      {c.extraction_status}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Import History */}
      {imports.length > 0 && (
        <div className="aegis-panel rounded-lg p-5">
          <h2 className="mb-3 text-sm font-semibold text-white">Import History</h2>
          <div className="space-y-2 text-xs font-mono">
            {imports.map((imp) => (
              <div
                key={imp.import_id}
                className="flex flex-wrap items-center justify-between gap-2 rounded border border-slate-800 bg-obsidian-900/70 px-3 py-2"
              >
                <span className="text-slate-200">{imp.original_filename}</span>
                <span className="text-slate-400">
                  {imp.status} · {imp.imported_rows}/{imp.total_rows} imported ·{" "}
                  {imp.indicators_extracted} indicators
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
