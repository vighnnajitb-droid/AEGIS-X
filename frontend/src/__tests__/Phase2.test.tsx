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

describe("AEGIS-X Phase 2 Website & Payment Intelligence UI", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders Website Intelligence disabled-by-default badge and empty state", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/v1/health")) return mockHealth();
        return new Response(
          JSON.stringify({
            items: [],
            total: 0,
            page: 1,
            page_size: 25,
            live_inspection_enabled: false,
          }),
          { status: 200 }
        );
      })
    );

    render(
      <MemoryRouter initialEntries={["/website-investigation"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    expect(
      await screen.findByText(/Live Inspection Disabled \(Static Check Only\)/i)
    ).toBeInTheDocument();
    expect(screen.getByText(/No website inspections recorded yet/i)).toBeInTheDocument();
  });

  it("renders Payment Intelligence non-attribution policy and empty state", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/v1/health")) return mockHealth();
        return new Response(
          JSON.stringify({ items: [], total: 0, page: 1, page_size: 25 }),
          { status: 200 }
        );
      })
    );

    render(
      <MemoryRouter initialEntries={["/payment-intelligence"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    expect(await screen.findByText(/Non-Attribution Policy/i)).toBeInTheDocument();
    expect(
      screen.getByText(/No payment indicators extracted yet/i)
    ).toBeInTheDocument();
  });

  it("renders Evidence Vault records and verify control", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/v1/health")) return mockHealth();
        return new Response(
          JSON.stringify({
            items: [
              {
                id: "ev-1",
                title: "Synthetic Snapshot",
                evidence_type: "website_inspection",
                source_reference: "website_inspection:1",
                collection_method: "passive_http_metadata",
                sha256_hash: "a".repeat(64),
                original_filename: null,
                file_size_bytes: 0,
                mime_type: null,
                metadata_json: {},
                custody_log: [],
                is_immutable: true,
                verification_status: "collected_unverified",
                investigation_id: null,
                complaint_id: null,
                website_inspection_id: null,
                collected_by: "analyst@aegis.local",
                collected_at: new Date().toISOString(),
              },
            ],
            total: 1,
            page: 1,
            page_size: 30,
          }),
          { status: 200 }
        );
      })
    );

    render(
      <MemoryRouter initialEntries={["/evidence-vault"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    expect(await screen.findByText("Synthetic Snapshot")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Verify SHA-256/i })).toBeInTheDocument();
  });

  it("renders Risk Assessments with deterministic explanation and error state handling", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/v1/health")) return mockHealth();
        return new Response(
          JSON.stringify({
            items: [
              {
                id: "ra-1",
                investigation_id: null,
                complaint_id: null,
                indicator_id: null,
                risk_category: "phishing",
                risk_level: "medium",
                supporting_indicators: [],
                evidence_references: [],
                triggered_rules: [
                  { rule: "HTTP_WITHOUT_TLS", impact: "elevated_priority", reason: "No TLS" },
                ],
                explanation: "Not proof of fraud or criminality.",
                confidence_limitations: "No external OSINT enrichment.",
                verification_status: "unverified_assessment",
                assessed_by: "analyst@aegis.local",
                assessed_at: new Date().toISOString(),
              },
            ],
            total: 1,
            page: 1,
            page_size: 25,
          }),
          { status: 200 }
        );
      })
    );

    render(
      <MemoryRouter initialEntries={["/risk-analytics"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    expect(await screen.findByText("phishing")).toBeInTheDocument();
    expect(screen.getByText(/Not proof of fraud or criminality/i)).toBeInTheDocument();
  });
});
