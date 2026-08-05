# Measurement contract

Operational values in GROUND//RCA must be observed, reproducible and scoped. A label such as “latency” or “quality” is not a metric until its population, method and timestamp are defined.

## Live latency benchmark

- Endpoint: `POST https://ground-rca.vercel.app/api/v1/demo/investigate`
- Population: 25 sequential HTTPS requests from the user workstation network
- Timer: Node `performance.now()` around `fetch`, including full response-body consumption
- Percentiles: nearest-rank over successful request durations
- Discard policy: no observation is discarded
- Artifact: `frontend/src/data/live-benchmark.json`
- Generator: `cd frontend && pnpm benchmark:live -- --write --count=25`

Current versioned observation:

- 25/25 HTTP 200
- minimum 283.6 ms
- p50 307.8 ms
- mean 408.9 ms
- p95 515.6 ms
- maximum 2353.5 ms

The maximum remains in the dataset. It is not silently trimmed as a warm-up or outlier.

## Runtime quality assertions

The dashboard derives these values from the current API response:

- cited decision claims / total decision claims;
- included evidence record count;
- supported and contradicted hypothesis presence;
- quarantined source count and injection-canary identity;
- evidence level;
- audit-chain validity and event count.

These are assertions on the labelled demo case, not a claim of population-wide model quality.

## Cost contract

- External model calls: `0` in the deterministic deployed path.
- External model spend: `$0.00` because no external model provider is invoked.
- Infrastructure cost: `Not instrumented`.

External model spend and total system cost are different quantities. The dashboard must never convert the first into the second.

## Explicitly unmeasured

- retrieval-stage, agent-stage and verifier-stage server spans;
- OpenTelemetry export health;
- AgentOps run metrics;
- embedding or reranker cost;
- drift against a versioned reference window;
- SLO compliance;
- infrastructure cost;
- time-to-correct-diagnosis and MTTR impact.

Each remains `Not instrumented`, `Not configured` or `Not established` until an executable measurement supplies evidence.

## Business-outcome experiment

The first defensible business experiment compares GROUND//RCA with a non-agentic retrieval baseline on locked incidents. It measures:

1. time to select the correct diagnosis;
2. evidence-review interactions;
3. incorrect-action proposals;
4. abstention appropriateness.

No percentage improvement may be displayed until the dataset, baseline, sample size and scoring script are versioned.
