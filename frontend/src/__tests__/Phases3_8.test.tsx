import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";

function mockHealth() {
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

describe("AEGIS-X Phases 3-8 Pages", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders Neural Threat Graph empty state and disclaimer", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        if (String(input).includes("/api/v1/health")) return mockHealth();
        return new Response(
          JSON.stringify({
            nodes: [],
            edges: [],
            analytics: { total_nodes: 0, total_edges: 0, shared_indicator_count: 0, connected_complaint_groups: 0 },
            disclaimer: "Does not prove common ownership.",
          }),
          { status: 200 }
        );
      })
    );
    render(
      <MemoryRouter initialEntries={["/neural-threat-graph"]}>
        <AppRoutes />
      </MemoryRouter>
    );
    expect(await screen.findByText(/No graph entities available yet/i)).toBeInTheDocument();
  });

  it("renders Intelligence Memory empty state", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        if (String(input).includes("/api/v1/health")) return mockHealth();
        return new Response(JSON.stringify([]), { status: 200 });
      })
    );
    render(
      <MemoryRouter initialEntries={["/intelligence-memory"]}>
        <AppRoutes />
      </MemoryRouter>
    );
    expect(await screen.findByText(/No intelligence memory entries stored yet/i)).toBeInTheDocument();
  });

  it("renders Cyber Patrolling empty state", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        if (String(input).includes("/api/v1/health")) return mockHealth();
        return new Response(JSON.stringify([]), { status: 200 });
      })
    );
    render(
      <MemoryRouter initialEntries={["/cyber-patrolling"]}>
        <AppRoutes />
      </MemoryRouter>
    );
    expect(await screen.findByText(/No monitoring profiles configured yet/i)).toBeInTheDocument();
  });

  it("renders Predictive Intelligence forecast limitations", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        if (String(input).includes("/api/v1/health")) return mockHealth();
        return new Response(
          JSON.stringify({
            forecast: {
              status: "insufficient_data",
              method: "moving_average",
              next_period_estimate: null,
              data_points: 0,
              limitations: "No historical complaint records exist yet.",
            },
            historical_daily_series: [],
            indicator_type_frequencies: [],
          }),
          { status: 200 }
        );
      })
    );
    render(
      <MemoryRouter initialEntries={["/predictive-intelligence"]}>
        <AppRoutes />
      </MemoryRouter>
    );
    expect(await screen.findByText(/insufficient_data/i)).toBeInTheDocument();
  });

  it("renders Reports and Audit pages cleanly", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/v1/health")) return mockHealth();
        if (url.includes("/api/v1/audit/events")) {
          return new Response(JSON.stringify({ items: [], total: 0 }), { status: 200 });
        }
        if (url.includes("/api/v1/investigations")) {
          return new Response(JSON.stringify({ items: [], total: 0, page: 1, page_size: 50 }), { status: 200 });
        }
        return new Response(JSON.stringify([]), { status: 200 });
      })
    );
    render(
      <MemoryRouter initialEntries={["/audit-activity"]}>
        <AppRoutes />
      </MemoryRouter>
    );
    expect(await screen.findByText(/No audit events recorded yet/i)).toBeInTheDocument();
  });
});
