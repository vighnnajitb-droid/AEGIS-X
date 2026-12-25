import React, { useEffect, useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import {
  Activity,
  Bot,
  Brain,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Database,
  FileText,
  Globe,
  LayoutDashboard,
  Lock,
  Network,
  Radar,
  Search,
  Settings,
  Shield,
  TrendingUp,
  Wallet,
} from "lucide-react";
import { AEGIS_MODULES, type AppModuleDefinition } from "../config/modules";
import { apiClient } from "../services/api";
import type { HealthResponse } from "../types/api";

const ICON_MAP: Record<string, React.ComponentType<{ className?: string }>> = {
  "command-centre": LayoutDashboard,
  "ncrp-complaints": FileText,
  "investigation-room": Search,
  "website-investigation": Globe,
  "payment-intelligence": Wallet,
  "neural-threat-graph": Network,
  "intelligence-memory": Brain,
  "evidence-vault": Lock,
  "risk-analytics": Cpu,
  "agent-monitor": Bot,
  "cyber-patrolling": Radar,
  "predictive-intelligence": TrendingUp,
  "intelligence-reports": FileText,
  "audit-activity": Activity,
  "system-settings": Settings,
};

const GROUP_ORDER: AppModuleDefinition["group"][] = [
  "Command",
  "Investigations",
  "Intelligence",
  "Evidence & Risk",
  "Operations & Admin",
];

export function CommandCentreLayout() {
  const [collapsed, setCollapsed] = useState(false);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState(false);

  useEffect(() => {
    let active = true;
    apiClient
      .getHealth()
      .then((data) => {
        if (active) {
          setHealth(data);
          setHealthError(false);
        }
      })
      .catch(() => {
        if (active) setHealthError(true);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="flex h-screen w-full overflow-hidden bg-obsidian-950 text-slate-200 aegis-grid-bg">
      <aside
        className={`flex flex-col border-r border-slate-800/80 bg-obsidian-900/90 backdrop-blur-md transition-all duration-200 ${
          collapsed ? "w-16" : "w-68 min-w-[16rem]"
        }`}
      >
        <div className="flex h-14 items-center justify-between border-b border-slate-800/80 px-3.5">
          {!collapsed && (
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded border border-emerald-500/40 bg-emerald-500/10 text-emerald-400">
                <Shield className="h-4 w-4" />
              </div>
              <div>
                <div className="text-sm font-semibold tracking-wider text-white">
                  AEGIS-X
                </div>
                <div className="text-[10px] font-mono uppercase tracking-widest text-emerald-400/80">
                  Command Centre
                </div>
              </div>
            </div>
          )}
          <button
            type="button"
            onClick={() => setCollapsed((v) => !v)}
            aria-label={collapsed ? "Expand navigation" : "Collapse navigation"}
            className="rounded p-1.5 text-slate-400 hover:bg-slate-800/70 hover:text-slate-100"
          >
            {collapsed ? (
              <ChevronRight className="h-4 w-4" />
            ) : (
              <ChevronLeft className="h-4 w-4" />
            )}
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-2 py-3 space-y-4">
          {GROUP_ORDER.map((groupName) => {
            const items = AEGIS_MODULES.filter((m) => m.group === groupName);
            return (
              <div key={groupName}>
                {!collapsed && (
                  <div className="px-2.5 pb-1.5 text-[10px] font-mono uppercase tracking-widest text-slate-500">
                    {groupName}
                  </div>
                )}
                <div className="space-y-0.5">
                  {items.map((mod) => {
                    const Icon = ICON_MAP[mod.slug] ?? Shield;
                    return (
                      <NavLink
                        key={mod.slug}
                        to={mod.path}
                        end={mod.path === "/"}
                        title={mod.name}
                        className={({ isActive }) =>
                          `flex items-center justify-between rounded-md px-2.5 py-2 text-xs transition-colors ${
                            isActive
                              ? "bg-emerald-500/12 text-emerald-300 border border-emerald-500/30"
                              : "text-slate-400 hover:bg-slate-800/50 hover:text-slate-100 border border-transparent"
                          }`
                        }
                      >
                        <span className="flex items-center gap-2.5 truncate">
                          <Icon className="h-4 w-4 shrink-0" />
                          {!collapsed && <span className="truncate">{mod.name}</span>}
                        </span>
                        {!collapsed && (
                          <span className="h-1.5 w-1.5 rounded-full bg-emerald-400/80 shrink-0" />
                        )}
                      </NavLink>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </nav>
      </aside>

      <div className="flex flex-1 flex-col overflow-hidden">
        <header className="flex h-14 items-center justify-between border-b border-slate-800/80 bg-obsidian-900/75 px-6 backdrop-blur-md">
          <div className="text-xs font-mono uppercase tracking-widest text-slate-400 truncate">
            Detect. Investigate. Correlate. Remember. Predict. Protect.
          </div>
          <div className="flex items-center gap-3 text-xs font-mono shrink-0">
            <div className="flex items-center gap-2 rounded border border-slate-800 bg-obsidian-850 px-2.5 py-1">
              <Database className="h-3.5 w-3.5 text-teal-400" />
              <span className="text-slate-300">
                DB:{" "}
                {health
                  ? `${health.database_dialect} (${health.database_status})`
                  : healthError
                  ? "unreachable"
                  : "checking..."}
              </span>
            </div>
            <div
              className={`flex items-center gap-2 rounded border px-2.5 py-1 ${
                health?.status === "healthy"
                  ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                  : "border-amber-500/30 bg-amber-500/10 text-amber-300"
              }`}
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  health?.status === "healthy" ? "bg-emerald-400" : "bg-amber-400"
                }`}
              />
              <span>
                API: {health ? health.status.toUpperCase() : healthError ? "OFFLINE" : "PROBING"}
              </span>
            </div>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
