import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Lock, ShieldCheck, Upload } from "lucide-react";
import { AuthBar } from "../components/AuthBar";
import { apiClient } from "../services/api";
import type { EvidenceListResponse, EvidenceVerifyResponse } from "../types/api";

export function EvidenceVaultPage() {
  const [list, setList] = useState<EvidenceListResponse | null>(null);
  const [title, setTitle] = useState("");
  const [sourceRef, setSourceRef] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [verifyResult, setVerifyResult] = useState<EvidenceVerifyResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const loadList = useCallback(async () => {
    try {
      const res = await apiClient.listEvidence(1, 30);
      setList(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load evidence records.");
    }
  }, []);

  useEffect(() => {
    loadList();
  }, [loadList]);

  async function handleUpload(e: React.FormEvent) {
    e.preventDefault();
    if (!file || !title.trim() || !sourceRef.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const fd = new FormData();
      fd.append("title", title.trim());
      fd.append("source_reference", sourceRef.trim());
      fd.append("evidence_type", file.type.startsWith("image/") ? "screenshot" : "document");
      fd.append("collection_method", "authorized_upload");
      fd.append("file", file);
      await apiClient.uploadEvidence(fd);
      setTitle("");
      setSourceRef("");
      setFile(null);
      await loadList();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to register evidence.");
    } finally {
      setBusy(false);
    }
  }

  async function handleVerify(id: string) {
    setError(null);
    try {
      const res = await apiClient.verifyEvidence(id);
      setVerifyResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Integrity verification failed.");
    }
  }

  return (
    <div className="space-y-6">
      <div className="aegis-panel rounded-lg p-5 space-y-3">
        <h1 className="text-xl font-semibold text-white flex items-center gap-2">
          <Lock className="h-5 w-5 text-emerald-400" />
          Evidence Vault
        </h1>
        <p className="text-sm text-slate-400">
          Immutable SHA-256 hashed evidence attachments and website metadata snapshots with chain-of-custody verification.
        </p>
        <AuthBar />
      </div>

      {error && (
        <div className="rounded border border-amber-500/40 bg-amber-500/10 p-3 text-xs font-mono text-amber-200">
          {error}
        </div>
      )}

      {verifyResult && (
        <div
          className={`flex items-center gap-2 rounded border p-3 text-xs font-mono ${
            verifyResult.integrity_verified
              ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-200"
              : "border-amber-500/40 bg-amber-500/10 text-amber-200"
          }`}
        >
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>
            Integrity {verifyResult.integrity_verified ? "VERIFIED" : "MISMATCH"} (
            {verifyResult.verification_mode}) — SHA-256: {verifyResult.actual_sha256.slice(0, 16)}...
          </span>
        </div>
      )}

      <form onSubmit={handleUpload} className="aegis-panel rounded-lg p-5 grid grid-cols-1 gap-3 md:grid-cols-4">
        <input
          type="text"
          required
          placeholder="Evidence title..."
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          className="rounded border border-slate-700 bg-obsidian-950 px-3 py-1.5 text-xs text-slate-200"
        />
        <input
          type="text"
          required
          placeholder="Source reference (e.g. NCRP-001)"
          value={sourceRef}
          onChange={(e) => setSourceRef(e.target.value)}
          className="rounded border border-slate-700 bg-obsidian-950 px-3 py-1.5 text-xs text-slate-200"
        />
        <input
          type="file"
          required
          accept=".png,.jpg,.jpeg,.webp,.pdf,.txt,.json,.csv"
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          className="text-xs text-slate-400"
        />
        <button
          type="submit"
          disabled={busy}
          className="inline-flex items-center justify-center gap-1.5 rounded border border-emerald-500/40 bg-emerald-500/15 px-3 py-1.5 text-xs font-mono text-emerald-200 hover:bg-emerald-500/25 disabled:opacity-50"
        >
          <Upload className="h-3.5 w-3.5" /> Register Evidence
        </button>
      </form>

      <div className="aegis-panel rounded-lg p-5">
        <h2 className="mb-3 text-sm font-semibold text-white">
          Preserved Records ({list?.total ?? 0})
        </h2>
        {!list || list.items.length === 0 ? (
          <div className="py-8 text-center text-xs text-slate-400">
            No evidence artifacts registered yet.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 font-mono text-slate-400">
                <tr>
                  <th className="py-2 pr-3">Title</th>
                  <th className="py-2 pr-3">Type</th>
                  <th className="py-2 pr-3">SHA-256</th>
                  <th className="py-2 pr-3">Source</th>
                  <th className="py-2">Integrity</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {list.items.map((ev) => (
                  <tr key={ev.id}>
                    <td className="py-2 pr-3 text-slate-200 font-medium">{ev.title}</td>
                    <td className="py-2 pr-3 font-mono text-teal-300">{ev.evidence_type}</td>
                    <td className="py-2 pr-3 font-mono text-slate-400">
                      {ev.sha256_hash.slice(0, 14)}...
                    </td>
                    <td className="py-2 pr-3 font-mono text-slate-500">{ev.source_reference}</td>
                    <td className="py-2">
                      <button
                        type="button"
                        onClick={() => handleVerify(ev.id)}
                        className="inline-flex items-center gap-1 font-mono text-emerald-400 hover:text-emerald-300"
                      >
                        <ShieldCheck className="h-3.5 w-3.5" /> Verify SHA-256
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
