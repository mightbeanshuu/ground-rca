import type { DemoInvestigation, TimedInvestigation } from "../domain/types";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "") ?? "";

export async function runDemoInvestigation(): Promise<TimedInvestigation> {
  const startedAt = performance.now();
  const response = await fetch(`${API_BASE_URL}/api/v1/demo/investigate`, {
    method: "POST",
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  const roundTripMs = performance.now() - startedAt;

  if (!response.ok) {
    const detail = await response.text();
    throw new Error(`Investigation API returned ${response.status}: ${detail || "no body"}`);
  }

  return {
    payload: (await response.json()) as DemoInvestigation,
    roundTripMs,
    observedAtUtc: new Date().toISOString(),
  };
}
