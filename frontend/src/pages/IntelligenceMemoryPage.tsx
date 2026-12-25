import { useCallback, useEffect, useState } from "react";
import { Brain, CheckCircle2, Search } from "lucide-react";
import { AuthBar } from "../components/AuthBar";
import { apiClient } from "../services/api";

export function IntelligenceMemoryPage() {
  const [items, setItems] = useState<Array<Record<string, unknown>>>([]);
  const [search, setSearch] = useState("");
  const [verifiedOnly, setVerifiedOnly] = useState(false);
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [sourceRef, setSourceRef] = useState("");
  const [isVerified, setIsVerified] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const res = await apiClient.listMemory({
        search: search || undefined,
        verified_only: verifiedOnly,
      });
      setItems(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load memory entries.");
    }
  }, [search, verifiedOnly]);

  useEffect(() => {
    load();
  }, [load]);

  async function handleAdd(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await apiClient.createMemory({
        entry_type: "investigator_annotation",
        title,
        content,
        source_reference: sourceRef,
        is_verified: isVerified,
      });
      setTitle("");
      setContent("");
      setSourceRef("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to store memory entry.");
    }
  }

  return (
    <div className="space-y-6">
      <div className="aegis-panel rounded-lg p-5 space-y-3">
        <h1 className="text-xl font-semibold text-white flex items-center gap-2">
          <Brain className="h-5 w-5 text-emerald-400" />
          Intelligence Memory
        </h1>
        <p className="text-sm text-slate-400">
          Searchable institutional memory strictly separating verified investigative records from unverified AI notes.
        </p>
        <AuthBar />
      </div>

      {error && (
        <div className="rounded border border-amber-500/40 bg-amber-500/10 p-3 text-xs font-mono text-amber-200">
          {error}
        </div>
      )}

      <form onSubmit={handleAdd} className="aegis-panel rounded-lg p-4 grid grid-cols-1 gap-3 md:grid-cols-4">
        <input
          type="text"
          required
          placeholder="Title..."
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          className="rounded border border-slate-700 bg-obsidian-950 px-3 py-1.5 text-xs text-slate-200"
        />
        <input
          type="text"
          required
          placeholder="Source reference (e.g. CASE-001)"
          value={sourceRef}
          onChange={(e) => setSourceRef(e.target.value)}
          className="rounded border border-slate-700 bg-obsidian-950 px-3 py-1.5 text-xs text-slate-200"
        />
        <input
          type="text"
          required
          placeholder="Observed note or verified finding..."
          value={content}
          onChange={(e) => setContent(e.target.value)}
          className="rounded border border-slate-700 bg-obsidian-950 px-3 py-1.5 text-xs text-slate-200"
        />
        <div className="flex items-center gap-2">
          <label className="flex items-center gap-1 text-[11px] font-mono text-slate-300">
            <input
              type="checkbox"
              checked={isVerified}
              onChange={(e) => setIsVerified(e.target.checked)}
            />
            Verified
          </label>
          <button
            type="submit"
            className="flex-1 rounded border border-emerald-500/40 bg-emerald-500/15 py-1.5 text-xs font-mono text-emerald-200"
          >
            Save Entry
          </button>
        </div>
      </form>

      <div className="flex flex-wrap items-center gap-3">
        <div className="relative">
          <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-500" />
          <input
            type="text"
            placeholder="Search intelligence memory..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-64 rounded border border-slate-700 bg-obsidian-950 py-1.5 pl-8 pr-3 text-xs text-slate-200"
          />
        </div>
        <label className="flex items-center gap-1.5 text-xs font-mono text-slate-300">
          <input
            type="checkbox"
            checked={verifiedOnly}
            onChange={(e) => setVerifiedOnly(e.target.checked)}
          />
          Verified records only
        </label>
      </div>

      <div className="space-y-2.5">
        {items.length === 0 ? (
          <div className="aegis-panel rounded-lg py-10 text-center text-xs text-slate-400">
            No intelligence memory entries stored yet.
          </div>
        ) : (
          items.map((item) => (
            <div key={String(item.id)} className="aegis-panel rounded-lg p-4 space-y-1.5 text-xs">
              <div className="flex items-center justify-between">
                <div className="font-semibold text-white">{String(item.title)}</div>
                {item.is_verified ? (
                  <span className="inline-flex items-center gap-1 rounded bg-emerald-500/15 px-2 py-0.5 font-mono text-[10px] text-emerald-300">
                    <CheckCircle2 className="h-3 w-3" /> Verified
                  </span>
                ) : (
                  <span className="rounded bg-amber-500/15 px-2 py-0.5 font-mono text-[10px] text-amber-300">
                    Unverified Note
                  </span>
                )}
              </div>
              <p className="text-slate-300">{String(item.content)}</p>
              <div className="font-mono text-[10px] text-slate-500">
                Source: {String(item.source_reference)} · By: {String(item.created_by)}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
