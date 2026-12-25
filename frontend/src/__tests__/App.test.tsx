import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";
import { AEGIS_MODULES } from "../config/modules";

describe("AEGIS-X Unified 15-Module Command Centre", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/v1/health")) {
          return new Response(
            JSON.stringify({
              status: "healthy",
              service: "AEGIS-X",
              version: "0.1.0",
              environment: "test",
              database_status: "connected",
              database_dialect: "sqlite",
              timestamp: new Date().toISOString(),
            }),
            { status: 200 }
          );
        }
        return new Response(
          JSON.stringify({
            platform_name: "AEGIS-X",
            tagline: "Detect. Investigate. Correlate. Remember. Predict. Protect.",
            phase: "Phases 0-8 Complete",
            environment: "test",
            database_counts: {
              source: "real",
              investigations: 0,
              complaints: 0,
              indicators: 0,
              evidence_items: 0,
              agent_executions: 0,
            },
            registered_agents: 6,
            modules: AEGIS_MODULES.map((m) => ({
              id: m.id,
              slug: m.slug,
              name: m.name,
              group: m.group,
              status: m.status,
            })),
            timestamp: new Date().toISOString(),
          }),
          { status: 200 }
        );
      })
    );
  });

  it("renders all 15 unified modules in the command centre navigation", async () => {
    render(
      <MemoryRouter initialEntries={["/"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    expect(await screen.findByText("AEGIS-X Command Centre")).toBeInTheDocument();
    expect(AEGIS_MODULES).toHaveLength(15);
    for (const mod of AEGIS_MODULES) {
      expect(screen.getAllByText(mod.name).length).toBeGreaterThan(0);
    }
  });

  it("renders System Settings probes route cleanly", async () => {
    render(
      <MemoryRouter initialEntries={["/system-settings"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    expect(await screen.findByText("System Settings & Probes")).toBeInTheDocument();
  });
});
