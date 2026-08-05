import { writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";

const args = new Set(process.argv.slice(2));
const countArgument = [...args].find((argument) => argument.startsWith("--count="));
const count = countArgument ? Number(countArgument.split("=")[1]) : 25;
const endpoint =
  process.env.GROUND_RCA_BENCHMARK_URL ||
  "https://ground-rca.vercel.app/api/v1/demo/investigate";

if (!Number.isInteger(count) || count < 1 || count > 200) {
  throw new Error("--count must be an integer between 1 and 200");
}

const observations = [];
for (let index = 0; index < count; index += 1) {
  const startedAt = performance.now();
  try {
    const response = await fetch(endpoint, {
      method: "POST",
      headers: { Accept: "application/json" },
      cache: "no-store",
    });
    await response.arrayBuffer();
    observations.push({ status: response.status, ms: performance.now() - startedAt });
  } catch (error) {
    observations.push({
      status: 0,
      ms: performance.now() - startedAt,
      error: error instanceof Error ? error.message : String(error),
    });
  }
}

const successful = observations.filter((observation) => observation.status === 200);
const samples = successful.map((observation) => observation.ms).sort((a, b) => a - b);
if (!samples.length) {
  throw new Error(`No successful responses. Observations: ${JSON.stringify(observations)}`);
}

const nearestRank = (percentile) => samples[Math.max(0, Math.ceil(samples.length * percentile) - 1)];
const rounded = (value) => Number(value.toFixed(1));
const report = {
  schema_version: "1.0",
  endpoint: `POST ${endpoint}`,
  observed_at_utc: new Date().toISOString(),
  client_location: "User workstation network, Asia/Kolkata",
  method: `${count} sequential HTTPS requests; Node fetch full-body duration; nearest-rank percentiles; no request discarded`,
  sample_size: observations.length,
  success_200: successful.length,
  min_ms: rounded(samples[0]),
  p50_ms: rounded(nearestRank(0.5)),
  mean_ms: rounded(samples.reduce((total, value) => total + value, 0) / samples.length),
  p95_ms: rounded(nearestRank(0.95)),
  max_ms: rounded(samples.at(-1)),
  model_calls: 0,
  external_model_spend_usd: 0,
  infrastructure_cost_status: "not_instrumented",
  raw_samples_ms: observations.map((observation) => rounded(observation.ms)),
  response_statuses: observations.map((observation) => observation.status),
};

const json = `${JSON.stringify(report, null, 2)}\n`;
if (args.has("--write")) {
  const outputPath = fileURLToPath(new URL("../src/data/live-benchmark.json", import.meta.url));
  await writeFile(outputPath, json, "utf8");
  process.stdout.write(`Wrote ${outputPath}\n`);
}
process.stdout.write(json);
