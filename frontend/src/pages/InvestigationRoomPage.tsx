import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Bot, MessageSquarePlus, ShieldAlert } from "lucide-react";
import { AuthBar } from "../components/AuthBar";
import { apiClient } from "../services/api";
import type {
  AgentAnalysisResult,
  InvestigationDetailResponse,
  InvestigationListResponse,
} from "../types/api";

export function InvestigationRoomPage() {
  const { investigationId } = useParams<{ investigationId: string }>();
  const navigate = useNavigate();

  const [list, setList] = useState<InvestigationListResponse | null>(null);
  const [detail, setDetail] = useState<InvestigationDetailResponse | null>(null);
  const [timeline, setTimeline] = useState<Array<{ timestamp: string; event_type: string; source: string; summary: string }>>([]);
  const [analysis, setAnalysis] = useState<AgentAnalysisResult | null>(null);

  const [newTitle, setNewTitle] = useState("");
  const [noteText, setNoteText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadList = useCallback(async () => {
    try {
      const res = await apiClient.listInvestigations(1, 30);
      setList(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load investigations.");
    }
  }, []);

  useEffect(() => {
    loadList();
  }, [loadList]);

  useEffect(() => {
    setAnalysis(null);
    if (!investigationId) {
      setDetail(null);
      setTimeline([]);
      return;
    }
    apiClient
      .getInvestigationDetail(investigationId)
      .then(setDetail)
      .catch((err: Error) => setError(err.message));
    apiClient
      .getInvestigationTimeline(investigationId)
      .then(setTimeline)
      .catch(() => setTimeline([]));
  }, [investigationId]);

  async function handleCreateCase(e: React.FormEvent) {
    e.preventDefault();
    if (!newTitle.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const created = await apiClient.createInvestigation({ title: newTitle.trim() });
      setNewTitle("");
      await loadList();
      navigate(`/investigation-room/${created.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create case.");
    } finally {
      setBusy(false);
    }
  }

  async function handleAddNote(e: React.FormEvent) {
    e.preventDefault();
    if (!detail || !noteText.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const updated = await apiClient.addInvestigationNote(detail.id, noteText.trim());
      setDetail(updated);
      setNoteText("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save note.");
    } finally {
      setBusy(false);
    }
  }

  async function handleRunAgents() {
    if (!detail) return;
    setBusy(true);
    setError(null);
    try {
      const res = await apiClient.analyzeInvestigation(detail.id);
      setAnalysis(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run 6-agent analysis.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="aegis-panel rounded-lg p-5 space-y-3">
        <h1 className="text-xl font-semibold text-white">Investigation Room</h1>
        <p className="text-sm text-slate-400">
          Review complaint summaries, extracted indicators, related complaints,
          investigator notes, and structured 6-agent analysis.
        </p>
        <AuthBar />
      </div>

      {error && (
        <div className="rounded border border-amber-500/40 bg-amber-500/10 p-3 text-xs font-mono text-amber-200">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        {/* Case List Sidebar */}
        <div className="aegis-panel rounded-lg p-4 space-y-4">
          <form onSubmit={handleCreateCase} className="space-y-2">
            <div className="text-xs font-mono uppercase text-slate-400">New Case</div>
            <input
              type="text"
              placeholder="Investigation title..."
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              className="w-full rounded border border-slate-700 bg-obsidian-950 px-2.5 py-1.5 text-xs text-slate-200 focus:border-emerald-500 focus:outline-none"
            />
            <button
              type="submit"
              disabled={busy || newTitle.trim().length < 3}
              className="w-full rounded border border-emerald-500/40 bg-emerald-500/15 py-1.5 text-xs font-mono text-emerald-300 hover:bg-emerald-500/25 disabled:opacity-50"
            >
              Create Investigation
            </button>
          </form>

          <div className="border-t border-slate-800 pt-3 space-y-2">
            <div className="text-xs font-mono uppercase text-slate-400">
              Cases ({list?.total ?? 0})
            </div>
            {!list || list.items.length === 0 ? (
              <div className="text-xs text-slate-500">
                No investigations created yet.
              </div>
            ) : (
              <div className="space-y-1.5">
                {list.items.map((item) => (
                  <Link
                    key={item.id}
                    to={`/investigation-room/${item.id}`}
                    className={`block rounded border px-3 py-2 text-xs transition ${
                      item.id === investigationId
                        ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-200"
                        : "border-slate-800 bg-obsidian-900/70 text-slate-300 hover:border-slate-700"
                    }`}
                  >
                    <div className="font-mono text-[10px] text-slate-400">
                      {item.case_number} · {item.status}
                    </div>
                    <div className="truncate font-medium">{item.title}</div>
                  </Link>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Workspace Detail */}
        <div className="lg:col-span-2 space-y-4">
          {!detail ? (
            <div className="aegis-panel rounded-lg p-10 text-center text-xs text-slate-400">
              Select an investigation from the left panel or create a new case.
            </div>
          ) : (
            <>
              <div className="aegis-panel rounded-lg p-5 space-y-3">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="font-mono text-xs text-emerald-400">
                      {detail.case_number} · {detail.status} · priority: {detail.priority}
                    </div>
                    <h2 className="mt-1 text-lg font-semibold text-white">{detail.title}</h2>
                    {detail.complaint && (
                      <p className="mt-2 text-sm text-slate-300">
                        {detail.complaint.summary}
                      </p>
                    )}
                  </div>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={handleRunAgents}
                    className="inline-flex items-center gap-2 rounded border border-teal-500/40 bg-teal-500/15 px-3 py-1.5 text-xs font-mono text-teal-200 hover:bg-teal-500/25 disabled:opacity-50"
                  >
                    <Bot className="h-3.5 w-3.5" />
                    Run 6-Agent Analysis
                  </button>
                </div>
              </div>

              {analysis && (
                <div className="aegis-panel-elevated rounded-lg p-5 space-y-3">
                  <div className="flex items-center justify-between text-xs font-mono">
                    <span className="text-white font-semibold">
                      6-Agent Structured Analysis ({analysis.inference_backend})
                    </span>
                    <span className="inline-flex items-center gap-1 text-amber-300">
                      <ShieldAlert className="h-3.5 w-3.5" />
                      Requires Human Review
                    </span>
                  </div>
                  <div className="grid grid-cols-1 gap-2 md:grid-cols-2 text-xs">
                    <div className="rounded border border-slate-800 bg-obsidian-950 p-3">
                      <div className="font-mono text-emerald-400">1. Extracted Facts</div>
                      <div className="mt-1 text-slate-300">
                        {analysis.extracted_facts.indicator_count} indicators (
                        {analysis.extracted_facts.shared_indicator_count} shared)
                      </div>
                    </div>
                    <div className="rounded border border-slate-800 bg-obsidian-950 p-3">
                      <div className="font-mono text-teal-400">2. External Intelligence</div>
                      <div className="mt-1 text-slate-400">
                        {analysis.external_intelligence.note}
                      </div>
                    </div>
                  </div>
                  <div className="space-y-1.5 text-xs">
                    <div className="font-mono text-amber-300">
                      3. AI Observations (Unverified Leads)
                    </div>
                    {analysis.ai_observations.map((obs) => (
                      <div
                        key={obs.role}
                        className="rounded border border-slate-800 bg-obsidian-900 px-3 py-2"
                      >
                        <span className="font-mono text-slate-200">{obs.agent_name}: </span>
                        <span className="text-slate-400">{obs.summary}</span>
                      </div>
                    ))}
                  </div>
                  <div className="text-[11px] font-mono text-slate-500">
                    4. Human-Verified Conclusions: {analysis.human_verified_conclusions.length} recorded.{" "}
                    {analysis.disclaimer}
                  </div>
                </div>
              )}

              {/* Indicators & Related Complaints */}
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div className="aegis-panel rounded-lg p-4">
                  <div className="mb-2 text-xs font-mono uppercase text-slate-400">
                    Linked Indicators ({detail.indicators.length})
                  </div>
                  {detail.indicators.length === 0 ? (
                    <div className="text-xs text-slate-500">No indicators linked.</div>
                  ) : (
                    <div className="space-y-1.5 text-xs font-mono">
                      {detail.indicators.map((ind) => (
                        <div key={`${ind.id}-${ind.source_field}`} className="flex justify-between gap-2 rounded bg-obsidian-900 px-2.5 py-1.5">
                          <span className="truncate text-slate-200">{ind.normalized_value}</span>
                          <span className="text-teal-300 shrink-0">{ind.indicator_type}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div className="aegis-panel rounded-lg p-4">
                  <div className="mb-2 text-xs font-mono uppercase text-slate-400">
                    Related Complaints ({detail.related_complaints.length})
                  </div>
                  {detail.related_complaints.length === 0 ? (
                    <div className="text-xs text-slate-500">
                      No other complaints share indicators with this case.
                    </div>
                  ) : (
                    <div className="space-y-1.5 text-xs">
                      {detail.related_complaints.map((rc) => (
                        <Link
                          key={`${rc.complaint_id}-${rc.original_value}`}
                          to={`/ncrp-complaints/${rc.complaint_id}`}
                          className="block rounded bg-obsidian-900 px-2.5 py-1.5 hover:bg-obsidian-800"
                        >
                          <span className="font-mono text-emerald-400">{rc.reference_number}</span>
                          <span className="ml-2 text-slate-500">via {rc.original_value}</span>
                        </Link>
                      ))}
                    </div>
                  )}
                </div>
              </div>

              {/* Investigation Timeline */}
              <div className="aegis-panel rounded-lg p-4 space-y-2">
                <div className="text-xs font-mono uppercase text-slate-400">
                  Chronological Timeline ({timeline.length})
                </div>
                {timeline.length === 0 ? (
                  <div className="text-xs text-slate-500">No timeline events recorded.</div>
                ) : (
                  <div className="space-y-1.5 text-xs">
                    {timeline.map((ev, i) => (
                      <div key={`${ev.timestamp}-${i}`} className="flex flex-wrap justify-between gap-2 rounded bg-obsidian-900 px-3 py-1.5">
                        <div>
                          <span className="font-mono text-teal-300">{ev.event_type}</span>
                          <span className="ml-2 text-slate-300">{ev.summary}</span>
                        </div>
                        <span className="font-mono text-[10px] text-slate-500">
                          {new Date(ev.timestamp).toLocaleString()}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Investigator Notes */}
              <div className="aegis-panel rounded-lg p-4 space-y-3">
                <div className="text-xs font-mono uppercase text-slate-400">
                  Investigator Notes ({detail.notes.length})
                </div>
                <form onSubmit={handleAddNote} className="flex gap-2">
                  <input
                    type="text"
                    placeholder="Record verified observation or next action..."
                    value={noteText}
                    onChange={(e) => setNoteText(e.target.value)}
                    className="flex-1 rounded border border-slate-700 bg-obsidian-950 px-3 py-1.5 text-xs text-slate-200 focus:border-emerald-500 focus:outline-none"
                  />
                  <button
                    type="submit"
                    disabled={busy || !noteText.trim()}
                    className="inline-flex items-center gap-1.5 rounded border border-emerald-500/40 bg-emerald-500/15 px-3 py-1.5 text-xs font-mono text-emerald-200 hover:bg-emerald-500/25 disabled:opacity-50"
                  >
                    <MessageSquarePlus className="h-3.5 w-3.5" />
                    Add Note
                  </button>
                </form>
                <div className="space-y-2">
                  {detail.notes.map((n) => (
                    <div key={n.id} className="rounded border border-slate-800 bg-obsidian-900 p-2.5 text-xs">
                      <div className="font-mono text-[10px] text-slate-500">
                        {n.author} · {new Date(n.created_at).toLocaleString()}
                      </div>
                      <div className="mt-1 text-slate-300">{n.content}</div>
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
