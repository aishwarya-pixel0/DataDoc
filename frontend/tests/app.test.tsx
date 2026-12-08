import React from "react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { AppProvider } from "@/context/AppContext";
import { AppRoutes } from "@/App";
import { datasetApi, profilingApi, qualityApi, recommendationsApi } from "@/services/api";

describe("DataDoctor Frontend Integration", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("renders the Landing Page with tagline and action buttons", () => {
    render(
      <AppProvider>
        <MemoryRouter initialEntries={["/"]}>
          <AppRoutes />
        </MemoryRouter>
      </AppProvider>
    );

    expect(screen.getByRole("heading", { name: "DataDoctor" })).toBeInTheDocument();
    expect(screen.getByText("Diagnose. Clean. Transform. Learn.")).toBeInTheDocument();
    expect(screen.getAllByText("Get Started").length).toBeGreaterThan(0);
    expect(screen.getByText("Try Demo Dataset")).toBeInTheDocument();
  });

  it("loads demo dataset on button click and navigates to Overview dashboard", async () => {
    const fakeSession = {
      session_id: "sess_12345678",
      filename: "student_performance.csv",
      file_type: "csv",
      rows: 255,
      columns: 13,
      original_rows: 255,
      original_columns: 13,
      current_version: 0,
      history_length: 0,
      can_undo: false,
      can_redo: false,
      created_at: new Date().toISOString(),
      last_accessed: new Date().toISOString(),
      expires_at: new Date().toISOString(),
    };

    vi.spyOn(datasetApi, "loadDemo").mockResolvedValue({
      session: fakeSession,
      columns: ["Student_ID", "Final_Score"],
      dtypes: { Student_ID: "object", Final_Score: "float64" },
      records: [{ Student_ID: "STU-1000", Final_Score: 84.5 }],
      page: 1,
      page_size: 20,
      total_rows: 255,
      total_pages: 13,
    });

    vi.spyOn(profilingApi, "getProfile").mockResolvedValue({
      summary: {
        row_count: 255,
        column_count: 13,
        numerical_count: 6,
        categorical_count: 5,
        boolean_count: 1,
        datetime_count: 1,
        missing_values_total: 33,
        missing_cells_pct: 1.0,
        duplicate_rows: 5,
        duplicate_rows_pct: 1.96,
        constant_columns: ["Campus_Code"],
        potential_identifier_columns: ["Student_ID"],
        unique_value_columns: [],
      },
      columns: [{ column: "Student_ID", inferred_type: "categorical" }],
      missing_distribution: [{ column: "Attendance_Pct", missing_count: 10, missing_pct: 3.92 }],
    });

    vi.spyOn(qualityApi, "getAssessment").mockResolvedValue({
      overall_score: 94.2,
      dimensions: [],
      issues: [],
    });

    vi.spyOn(recommendationsApi, "getAll").mockResolvedValue({
      total: 1,
      active_count: 1,
      dismissed_count: 0,
      applied_count: 0,
      filtered_recommendations: [
        {
          id: "rec_duplicates_exact",
          category: "duplicates",
          severity: "medium",
          affected_columns: [],
          recommended_action: "Inspect duplicate groups and remove redundant copies",
          evidence: "Found 5 exact duplicate rows.",
          explanation: "Duplicate rows distort summary statistics.",
          alternative_actions: ["Keep last"],
          limitations: "Verify repeated measurements.",
          status: "active",
        },
      ],
    });

    const user = userEvent.setup();
    render(
      <AppProvider>
        <MemoryRouter initialEntries={["/"]}>
          <AppRoutes />
        </MemoryRouter>
      </AppProvider>
    );

    await user.click(screen.getByText("Try Demo Dataset"));

    await waitFor(() => {
      expect(screen.getByText("Dataset Overview & Recommendations")).toBeInTheDocument();
    });

    expect(screen.getByText("94.2 / 100")).toBeInTheDocument();
    expect(screen.getByText("Inspect duplicate groups and remove redundant copies")).toBeInTheDocument();
  });

  it("navigates Learning Hub topics and displays mathematical formulas", async () => {
    const user = userEvent.setup();
    render(
      <AppProvider>
        <MemoryRouter initialEntries={["/app/learning"]}>
          <AppRoutes />
        </MemoryRouter>
      </AppProvider>
    );

    expect(screen.getByText("Data Science & ML Learning Hub")).toBeInTheDocument();
    await user.click(screen.getByText("Data Leakage"));
    expect(screen.getByText(/Rule: fit\(X_train, y_train\)/)).toBeInTheDocument();
  });
});
