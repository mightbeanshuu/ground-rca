import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import axe from "axe-core";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";
import benchmark from "../data/live-benchmark.json";
import { demoPayload } from "../test/fixture";

function renderApp() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <App />
    </QueryClientProvider>,
  );
}

describe("GROUND//RCA console", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        new Response(JSON.stringify(demoPayload), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );
  });

  afterEach(() => {
    cleanup();
    window.history.replaceState({}, "", "/");
    vi.unstubAllGlobals();
  });

  it("renders causal evidence, challenged hypotheses and proof lineage", async () => {
    renderApp();

    const homeLink = screen.getByRole("link", { name: "GROUND RCA home" });
    expect(homeLink).toHaveTextContent("GROUND//RCA");
    expect(homeLink.querySelector(".brand-mark")).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "Incident Time Machine" })).toBeInTheDocument();
    expect(screen.getAllByText(/payment:8080/).length).toBeGreaterThan(0);
    expect(screen.getAllByText("Supported").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Contradicted").length).toBeGreaterThan(0);
    expect(screen.getByText("2/2 decision claims cited")).toBeInTheDocument();
    expect(screen.getByText("Infrastructure cost")).toBeInTheDocument();
    expect(screen.getByText("Not instrumented")).toBeInTheDocument();
  });

  it("exposes measured AI Ops without inventing an SLO", async () => {
    renderApp();
    await screen.findByText("Live API response");
    fireEvent.click(screen.getByRole("button", { name: "AI Ops" }));

    expect(screen.getByRole("heading", { name: "AI Evaluation & Operations" })).toBeInTheDocument();
    expect(screen.getByText(`${benchmark.p50_ms.toFixed(1)} ms`)).toBeInTheDocument();
    expect(screen.getByText(`${benchmark.p95_ms.toFixed(1)} ms`)).toBeInTheDocument();
    expect(screen.getByText("Business outcome baseline not established")).toBeInTheDocument();
  });

  it("classifies JD technologies by evidence rather than keyword presence", async () => {
    renderApp();
    await screen.findByText("Live API response");
    fireEvent.click(screen.getByRole("button", { name: "Architecture" }));

    expect(screen.getByRole("heading", { name: "Architecture & capability evidence" })).toBeInTheDocument();
    expect(screen.getByRole("rowheader", { name: /FastAPI/ })).toBeInTheDocument();
    expect(screen.getByRole("rowheader", { name: /Streamlit/ })).toBeInTheDocument();
    expect(screen.getByRole("rowheader", { name: /Azure AI Foundry/ })).toBeInTheDocument();

    fireEvent.change(screen.getByPlaceholderText("Filter stack, status or evidence"), {
      target: { value: "OpenTelemetry" },
    });
    await waitFor(() => expect(screen.getByRole("rowheader", { name: /OpenTelemetry/ })).toBeInTheDocument());
    expect(screen.queryByRole("rowheader", { name: /FastAPI/ })).not.toBeInTheDocument();
  });

  it("has no automatically detectable accessibility violations in the incident view", async () => {
    const { container } = renderApp();
    await screen.findByRole("heading", { name: "Incident Time Machine" });
    const results = await axe.run(container, {
      rules: {
        // JSDOM has no layout engine; contrast is verified in the browser audit.
        "color-contrast": { enabled: false },
      },
    });
    expect(results.violations).toEqual([]);
  });
});
