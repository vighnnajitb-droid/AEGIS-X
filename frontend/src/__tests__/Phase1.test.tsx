import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";

describe("AEGIS-X Phase 1 Complaint Intelligence UI", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders empty state on NCRP Complaint Management when no complaints exist", async () => {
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
        if (url.includes("/api/v1/complaints/imports")) {
          return new Response(JSON.stringify([]), { status: 200 });
        }
        return new Response(
          JSON.stringify({ items: [], total: 0, page: 1, page_size: 15 }),
          { status: 200 }
        );
      })
    );

    render(
      <MemoryRouter initialEntries={["/ncrp-complaints"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    expect(
      await screen.findByText(/No complaints imported yet/i)
    ).toBeInTheDocument();
  });

  it("handles CSV upload preview, validation warning, and confirm import", async () => {
    let confirmed = false;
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
        if (url.includes("/api/v1/complaints/import/preview")) {
          return new Response(
            JSON.stringify({
              import_id: "imp-1",
              original_filename: "synthetic.csv",
              file_extension: ".csv",
              file_size_bytes: 120,
              file_sha256: "abcdef1234567890",
              detected_columns: ["reference_number", "category", "summary"],
              suggested_mapping: {
                reference_number: "reference_number",
                category: "category",
                summary: "summary",
              },
              required_fields: ["reference_number", "category", "summary"],
              missing_required_fields: [],
              total_rows: 1,
              duplicate_rows: 0,
              warning_count: 1,
              validation_warnings: ["Row 1: Invalid phone syntax."],
              preview_rows: [
                {
                  row_number: 1,
                  data: {
                    reference_number: "NCRP-UI-1",
                    category: "UPI Fraud",
                    summary: "Paid to scammer@ybl",
                  },
                  warnings: ["Invalid phone syntax."],
                  is_duplicate: false,
                },
              ],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/complaints/import/confirm")) {
          confirmed = true;
          return new Response(
            JSON.stringify({
              import_id: "imp-1",
              original_filename: "synthetic.csv",
              file_extension: ".csv",
              file_size_bytes: 120,
              file_sha256: "abcdef1234567890",
              status: "completed",
              total_rows: 1,
              imported_rows: 1,
              duplicate_rows: 0,
              skipped_rows: 0,
              indicators_extracted: 1,
              validation_warnings: [],
              imported_by: "analyst@aegis.local",
              created_at: new Date().toISOString(),
              completed_at: new Date().toISOString(),
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/complaints/imports")) {
          return new Response(JSON.stringify([]), { status: 200 });
        }
        return new Response(
          JSON.stringify({
            items: confirmed
              ? [
                  {
                    id: "comp-1",
                    reference_number: "NCRP-UI-1",
                    source: "NCRP",
                    category: "UPI Fraud",
                    summary: "Paid to scammer@ybl",
                    status: "intake",
                    reported_loss_amount: null,
                    currency: "INR",
                    contact_phone: null,
                    contact_email: null,
                    extraction_status: "completed",
                    indicator_count: 1,
                    created_at: new Date().toISOString(),
                  },
                ]
              : [],
            total: confirmed ? 1 : 0,
            page: 1,
            page_size: 15,
          }),
          { status: 200 }
        );
      })
    );

    const { container } = render(
      <MemoryRouter initialEntries={["/ncrp-complaints"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    const fileInput = container.querySelector('input[type="file"]') as HTMLInputElement;
    const file = new File(["reference_number,category,summary\nNCRP-UI-1,UPI Fraud,Paid"], "synthetic.csv", {
      type: "text/csv",
    });
    fireEvent.change(fileInput, { target: { files: [file] } });

    expect(await screen.findByText(/Import Preview — synthetic\.csv/i)).toBeInTheDocument();
    expect(screen.getByText(/Row 1: Invalid phone syntax/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Confirm Import/i }));
    await waitFor(() => {
      expect(screen.getByText(/Import completed for/i)).toBeInTheDocument();
      expect(screen.getByText("NCRP-UI-1")).toBeInTheDocument();
    });
  });

  it("renders Complaint Details with extracted indicators and unverified badge", async () => {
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
        if (url.includes("/indicators")) {
          return new Response(
            JSON.stringify([
              {
                id: "ind-1",
                indicator_type: "upi_id",
                original_value: "Scammer@YBL",
                normalized_value: "scammer@ybl",
                validation_status: "syntactically_valid",
                verification_status: "unverified_lead",
                extraction_method: "deterministic_regex",
                confidence_score: 92,
                related_complaint_count: 2,
                source_field: "summary",
                evidence_excerpt: "Paid to Scammer@YBL",
                extracted_at: new Date().toISOString(),
              },
            ]),
            { status: 200 }
          );
        }
        return new Response(
          JSON.stringify({
            id: "comp-1",
            reference_number: "NCRP-DET-1",
            source: "NCRP",
            category: "UPI Fraud",
            summary: "Paid to Scammer@YBL",
            status: "intake",
            reported_loss_amount: null,
            currency: "INR",
            incident_timestamp: null,
            contact_phone: null,
            contact_email: null,
            source_row_number: 1,
            extraction_status: "completed",
            raw_record_json: { reference_number: "NCRP-DET-1" },
            source_import_id: null,
            source_filename: "synthetic.csv",
            linked_investigations: [],
            processing_history: [],
            created_at: new Date().toISOString(),
            updated_at: new Date().toISOString(),
          }),
          { status: 200 }
        );
      })
    );

    render(
      <MemoryRouter initialEntries={["/ncrp-complaints/comp-1"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    expect(await screen.findByText("NCRP-DET-1")).toBeInTheDocument();
    expect(screen.getByText("scammer@ybl")).toBeInTheDocument();
    expect(screen.getByText(/Unverified leads/i)).toBeInTheDocument();
  });

  it("renders Indicator Intelligence empty state cleanly", async () => {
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
          JSON.stringify({ items: [], total: 0, page: 1, page_size: 50 }),
          { status: 200 }
        );
      })
    );

    render(
      <MemoryRouter initialEntries={["/threat-intelligence"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    expect(
      await screen.findByText(/No indicators found matching current filters/i)
    ).toBeInTheDocument();
  });
});
