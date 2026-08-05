# GROUND//RCA

**From noisy signals to an evidence-backed root cause.**

GROUND//RCA is a temporal incident-investigation system for on-call engineers. It retrieves the evidence that was authorized and valid when an incident happened, proposes competing hypotheses, challenges them, verifies every surviving claim, and emits either a cited decision or an explicit abstention.

- **Public API/docs:** https://ground-rca.vercel.app/docs
- **Health:** https://ground-rca.vercel.app/health
- **Working public demo:** `POST https://ground-rca.vercel.app/api/v1/demo/investigate`

The Vercel endpoint is intentionally stateless because serverless scratch storage is not durable. It runs one complete labelled investigation per request. Durable local incident persistence remains available through the regular incident endpoints; production persistence moves to PostgreSQL in the next milestone.

## Current implementation status

This repository is at **vertical slice 0.1**, not at the portfolio's 97-point acceptance gate.

Implemented now:

- typed FastAPI incident and investigation APIs;
- persisted incident state and an append-only hash-linked audit chain;
- idempotent incident creation;
- incident-time, tenant and role filtering before retrieval;
- deterministic lexical + feature-hash vector retrieval fused with RRF;
- three bounded typed stages: Investigator, Challenger and Evidence Verifier;
- claim-level evidence references and `SUPPORTED` / `CONTRADICTED` / `INSUFFICIENT` verdicts;
- a labelled payment-endpoint regression fixture, including a stale runbook, quarantined injection and cross-tenant canary;
- tests for the happy path, stale evidence, tenant isolation, idempotency, abstention and audit integrity.

Not implemented yet:

- PostgreSQL/pgvector/FTS and database row-level security;
- Keycloak/OIDC JWT verification;
- LangGraph checkpoints and asynchronous workers/outbox;
- real OpenTelemetry Astronomy Shop adapters;
- provider-backed embeddings/reranking and LLM reasoning;
- React command center—the design workflow is awaiting the product-style answers documented in `docs/UI_DECISIONS_REQUIRED.md`;
- replay service, load/chaos suite and full 36-case locked evaluation.

The current technical score is therefore **not yet scored**. See the strict ledger in the project research artifacts; do not describe this slice as production-ready.

The complete role-to-proof backlog is tracked in [`docs/JD_TRACEABILITY.md`](docs/JD_TRACEABILITY.md). It covers every responsibility in the supplied Cognizant Ace Frontier Engineer JD and labels each row `Verified`, `Partial` or `Planned`.

## Run the API

```bash
cd backend
uv sync --extra dev
uv run uvicorn app.main:app --reload --port 8000
```

Open `http://localhost:8000/docs`.

Demo requests require explicit MVP identity headers:

```text
X-Demo-Tenant: acme
X-Demo-Role: oncall
```

These headers are deliberately named `X-Demo-*`: they are a development boundary, not a claim of production authentication. Keycloak JWT verification and PostgreSQL RLS replace them in the security milestone.

## Exercise the vertical slice

Create the labelled checkout incident:

```bash
curl -X POST http://localhost:8000/api/v1/incidents \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: demo-checkout-001' \
  -H 'X-Demo-Tenant: acme' \
  -H 'X-Demo-Role: oncall' \
  -d '{"service_id":"checkout","incident_at":"2026-08-05T10:00:00Z","alert_fingerprint":"checkout payment connection refused after deployment","severity":"high"}'
```

Then call `POST /api/v1/incidents/{incident_id}/investigate` and inspect `/api/v1/incidents/{incident_id}/audit`.

For a serverless-safe public demonstration, call `POST /api/v1/demo/investigate`. It runs the complete labelled workflow and audit chain within one request and explicitly reports that it is stateless. This avoids misrepresenting Vercel's ephemeral filesystem as durable storage.

## Tests

```bash
cd backend
uv run pytest
```

Or run the repository validation entry point:

```bash
./scripts/validate.sh
```

## Architecture boundary in this slice

```text
FastAPI request
  → demo identity + idempotency gate
  → immutable time/tenant/role-filtered evidence snapshot
  → lexical + feature-hash retrieval → RRF
  → Investigator → Challenger → Evidence Verifier
  → deterministic decision policy
  → persisted decision + hash-linked audit events
```

The agents are deterministic in v0.1 so the contracts, retrieval, security boundary and tests can be proven before introducing model nondeterminism. LLM-backed implementations must preserve these contracts and beat this baseline in the locked evaluation.
