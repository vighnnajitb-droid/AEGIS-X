import { useCallback, useEffect, useRef, useState } from "react";
import cytoscape, { type Core } from "cytoscape";
import { Network, Search, ShieldAlert } from "lucide-react";
import { apiClient } from "../services/api";

export function NeuralThreatGraphPage() {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const cyRef = useRef<Core | null>(null);

  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [analytics, setAnalytics] = useState<Record<string, unknown>>({});
  const [disclaimer, setDisclaimer] = useState("");
  const [selectedNode, setSelectedNode] = useState<Record<string, unknown> | null>(null);
  const [nodeCount, setNodeCount] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const loadGraph = useCallback(async () => {
    try {
      const data = await apiClient.getThreatGraph({
        search: search || undefined,
        node_types: categoryFilter || undefined,
      });
      setAnalytics(data.analytics ?? {});
      setDisclaimer(data.disclaimer ?? "");
      setNodeCount(data.nodes.length);

      if (!containerRef.current) return;
      if (cyRef.current) {
        cyRef.current.destroy();
      }
      if (data.nodes.length === 0) return;

      const cy = cytoscape({
        container: containerRef.current,
        elements: [...data.nodes, ...data.edges] as cytoscape.ElementDefinition[],
        style: [
          {
            selector: "node",
            style: {
              "background-color": "#10b981",
              label: "data(label)",
              color: "#e2e8f0",
              "font-size": "10px",
              "text-valign": "bottom",
              "text-margin-y": 5,
              width: 24,
              height: 24,
            },
          },
          {
            selector: 'node[category="complaint"]',
            style: { "background-color": "#f59e0b" },
          },
          {
            selector: 'node[category="investigation"]',
            style: { "background-color": "#ffffff", shape: "diamond" },
          },
          {
            selector: 'node[category="evidence"]',
            style: { "background-color": "#14b8a6", shape: "round-rectangle" },
          },
          {
            selector: "edge",
            style: {
              width: 1.5,
              label: "data(relationship)",
              color: "#64748b",
              "font-size": "8px",
              "text-rotation": "autorotate",
              "line-color": "#334155",
              "target-arrow-color": "#334155",
              "target-arrow-shape": "triangle",
              "curve-style": "bezier",
            },
          },
          {
            selector: 'edge[relationship="SHARES_INDICATOR"]',
            style: { "line-color": "#f59e0b", "line-style": "dashed", width: 2 },
          },
        ],
        layout: { name: "cose", animate: false },
      });

      cy.on("tap", "node", (evt) => {
        setSelectedNode(evt.target.data());
      });
      cyRef.current = cy;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load threat graph.");
    }
  }, [search, categoryFilter]);

  useEffect(() => {
    loadGraph();
    return () => {
      if (cyRef.current) {
        cyRef.current.destroy();
        cyRef.current = null;
      }
    };
  }, [loadGraph]);

  return (
    <div className="space-y-6">
      <div className="aegis-panel rounded-lg p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h1 className="text-xl font-semibold text-white flex items-center gap-2">
              <Network className="h-5 w-5 text-emerald-400" />
              Neural Threat Graph
            </h1>
            <p className="mt-1 text-sm text-slate-400">
              Interactive Cytoscape.js relationship graph built from real complaints, indicators, investigations, and evidence.
            </p>
          </div>
          <span className="inline-flex items-center gap-1 rounded border border-amber-500/30 bg-amber-500/10 px-2.5 py-1 text-xs font-mono text-amber-300">
            <ShieldAlert className="h-3.5 w-3.5" />
            No Ownership Inference
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="relative">
            <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-500" />
            <input
              type="text"
              placeholder="Search nodes..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-64 rounded border border-slate-700 bg-obsidian-950 py-1.5 pl-8 pr-3 text-xs text-slate-200"
            />
          </div>
          <div className="flex gap-3 text-xs font-mono text-slate-400">
            <span>Nodes: {String(analytics.total_nodes ?? 0)}</span>
            <span>Edges: {String(analytics.total_edges ?? 0)}</span>
            <span>Shared: {String(analytics.shared_indicator_count ?? 0)}</span>
            <span>Clusters: {String(analytics.connected_complaint_groups ?? 0)}</span>
          </div>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {["", "complaint", "investigation", "upi_id", "url", "domain", "evidence"].map((cat) => (
            <button
              key={cat || "all"}
              type="button"
              onClick={() => setCategoryFilter(cat)}
              className={`rounded px-2.5 py-1 text-[11px] font-mono ${
                categoryFilter === cat
                  ? "border border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                  : "border border-slate-800 bg-obsidian-900 text-slate-400 hover:text-slate-200"
              }`}
            >
              {cat || "all entities"}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="rounded border border-amber-500/40 bg-amber-500/10 p-3 text-xs font-mono text-amber-200">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-4">
        <div className="aegis-panel lg:col-span-3 rounded-lg p-3 min-h-[460px] relative">
          {nodeCount === 0 ? (
            <div className="flex h-[440px] items-center justify-center text-xs text-slate-400">
              No graph entities available yet. Import complaints or register evidence to populate the threat graph.
            </div>
          ) : (
            <div ref={containerRef} className="h-[440px] w-full" />
          )}
        </div>

        <div className="aegis-panel rounded-lg p-4 space-y-3 text-xs">
          <div className="font-mono uppercase text-slate-400">Selected Entity</div>
          {!selectedNode ? (
            <div className="text-slate-500">Click any graph node to inspect its source metadata.</div>
          ) : (
            <pre className="max-h-72 overflow-auto rounded bg-obsidian-950 p-2.5 font-mono text-[11px] text-emerald-300">
              {JSON.stringify(selectedNode, null, 2)}
            </pre>
          )}
          {disclaimer && (
            <div className="border-t border-slate-800 pt-3 text-[11px] text-amber-300/80">
              {disclaimer}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
