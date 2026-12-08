import "@testing-library/jest-dom";
import { vi } from "vitest";

// Mock Plotly.js in jsdom test environment (canvas/WebGL not needed for unit/integration UI tests)
vi.mock("plotly.js-dist-min", () => ({
  default: {
    react: vi.fn(),
    Plots: { resize: vi.fn() },
  },
}));
