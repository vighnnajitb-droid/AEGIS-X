import { Clock, Layers } from "lucide-react";
import type { AppModuleDefinition } from "../config/modules";

interface ModulePlaceholderPageProps {
  module: AppModuleDefinition;
}

export function ModulePlaceholderPage({ module }: ModulePlaceholderPageProps) {
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="aegis-panel rounded-lg p-6">
        <div className="flex items-center justify-between gap-4">
          <span className="inline-flex items-center gap-1.5 rounded border border-amber-500/30 bg-amber-500/10 px-2.5 py-0.5 text-[11px] font-mono uppercase tracking-wider text-amber-300">
            <Clock className="h-3.5 w-3.5" />
            Phase 0 Placeholder — Not Yet Operational
          </span>
          <span className="text-xs font-mono text-slate-500">
            Module #{String(module.id).padStart(2, "0")} · {module.group}
          </span>
        </div>

        <h1 className="mt-4 text-2xl font-semibold text-white">{module.name}</h1>
        <p className="mt-2 text-sm leading-relaxed text-slate-400">
          {module.description}
        </p>

        <div className="mt-6 border-t border-slate-800/80 pt-4">
          <div className="flex items-center gap-2 text-xs font-mono uppercase tracking-wider text-slate-400">
            <Layers className="h-3.5 w-3.5 text-teal-400" />
            Planned Architectural Dependencies
          </div>
          <div className="mt-2.5 flex flex-wrap gap-2">
            {module.dependencies.map((dep) => (
              <span
                key={dep}
                className="rounded border border-slate-800 bg-obsidian-900 px-2.5 py-1 text-xs font-mono text-slate-300"
              >
                {dep}
              </span>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
