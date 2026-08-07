# GROUND//RCA

**From noisy signals to an evidence-backed root cause.**

GROUND//RCA is a temporal incident-investigation system for on-call engineers. It retrieves the evidence that was authorized and valid when an incident happened, proposes competing hypotheses, challenges them, verifies every surviving claim, and emits either a cited decision or an explicit abstention.

- **Public API/docs:** https://ground-rca.vercel.app/docs
- **Health:** https://ground-rca.vercel.app/health
- **Working public demo:** `POST https://ground-rca.vercel.app/api/v1/demo/investigate`
- **Operations dashboard:** https://ground-rca-console.vercel.app

The Vercel endpoint is intentionally stateless because serverless scratch storage is not durable. It runs one complete labelled investigation per request. Durable local incident persistence remains available through the regular incident endpoints; production persistence moves to PostgreSQL in the next milestone.

## Current implementation status

This repository is at **vertical slice 0.2**, not at the portfolio's 97-point acceptance gate.

Implemented now:

- typed FastAPI incident and investigation APIs;
- persisted incident state and an append-only hash-linked audit chain;
- idempotent incident creation;
- incident-time, tenant and role filtering applied **in SQL, before any scoring**;
- **PostgreSQL retrieval**: native full-text search (`to_tsquery` + `ts_rank_cd`, GIN-indexed) and **pgvector** cosine ANN (HNSW, `vector_cosine_ops`) fused with weighted RRF in a single statement;
- **a real embedding layer** with two interchangeable providers — a deterministic offline hash baseline and OpenAI `text-embedding-3-*` — where every stored vector records the model that produced it, and vectors from a different model are never cross-compared;
- **LangGraph orchestration** of the three agents with typed state, explicit edges, a doubly-bounded Challenger widen loop, and durable `PostgresSaver` checkpoints;
- three bounded typed stages: Investigator, Challenger and Evidence Verifier;
- claim-level evidence references and `SUPPORTED` / `CONTRADICTED` / `INSUFFICIENT` verdicts;
- a deterministic terminal decision policy that no agent can write;
- a labelled payment-endpoint regression fixture, including a stale runbook, quarantined injection and cross-tenant canary;
- 40 tests covering the happy path, stale evidence, tenant isolation, ACL denial, idempotency, abstention, audit integrity, bounded-loop termination, checkpoint durability, and **explicit non-vacuity checks that fail if either retrieval channel stops contributing**;
- a React/TypeScript Incident Observatory that consumes the live API;
- recruiter-visible Incident, AI Ops and Architecture evidence views;
- a versioned live latency benchmark with raw samples and an executable generator;
- explicit `Not instrumented`, `Not configured` and `Not established` states for unsupported operational claims;
- frontend lint, strict TypeScript build, component tests and automated accessibility assertions.

Not implemented yet:

- database row-level security (filters are enforced in SQL predicates, not by RLS policies);
- Keycloak/OIDC JWT verification — identity is still `X-Demo-*` headers;
- asynchronous workers and the outbox pattern;
- real OpenTelemetry Astronomy Shop adapters;
- a cross-encoder reranking stage;
- **LLM-backed agent reasoning** — the three agents remain deterministic (see below);
- replay service, load/chaos suite and full 36-case locked evaluation.

The current technical score is therefore **not yet scored**. See the strict ledger in the project research artifacts; do not describe this slice as production-ready.

### Why the agents are still deterministic

The orchestration, retrieval, security boundary and audit chain are now real. The agents' reasoning is not: `InvestigatorAgent`, `ChallengerAgent` and `EvidenceVerifierAgent` decide by matching evidence spans, not by calling a model.

That is deliberate sequencing, not an oversight. It fixes the contracts, the typed state, the citation rules and the adversarial fixtures first, so that an LLM implementation has to satisfy the same signatures and **beat this baseline on the locked evaluation** rather than quietly replace it and be graded on vibes. Do not describe this system as using an LLM for root-cause reasoning today.

The complete role-to-proof backlog is tracked in [`docs/JD_TRACEABILITY.md`](docs/JD_TRACEABILITY.md). It covers every responsibility in the supplied Cognizant Ace Frontier Engineer JD and labels each row `Verified`, `Partial` or `Planned`.

The selected technologies, transferable skill groups and credential boundaries are documented in [`docs/TECH_STACK.md`](docs/TECH_STACK.md). Exact metric definitions and current raw benchmark evidence are documented in [`docs/MEASUREMENT_CONTRACT.md`](docs/MEASUREMENT_CONTRACT.md).

## Run the API

### With PostgreSQL + pgvector (full retrieval stack)

```bash
docker compose up -d db
cd backend
uv sync --extra dev --extra postgres
export GROUND_RCA_DATABASE_URL='postgresql+psycopg://ground_rca:ground_rca@localhost:5432/ground_rca'
uv run uvicorn app.main:app --reload --port 8000
```

The `vector` and `pg_trgm` extensions, the GIN full-text index, the JSONB ACL index and the
HNSW vector index are created on startup. Or run the whole stack:

```bash
docker compose up --build
```

Without Docker, a local server works the same way:

```bash
brew install postgresql@17 pgvector && brew services start postgresql@17
createdb ground_rca
export GROUND_RCA_DATABASE_URL="postgresql+psycopg://$USER@localhost:5432/ground_rca"
```

### Without PostgreSQL (SQLite fallback)

```bash
cd backend
uv sync --extra dev
uv run uvicorn app.main:app --reload --port 8000
```

This is what the test suite and the stateless serverless demo run. Retrieval falls back to
an in-process lexical + vector ranking with the same fusion and the same hard filters, and
reports itself as `portable_lexical_vector_rrf` in the audit trail. It is **not** full-text
search and **not** an ANN index.

Open `http://localhost:8000/docs`.

## Embeddings

| Provider | Value | Dimensions | Needs credentials | Purpose |
|---|---|---|---|---|
| Hash baseline | `hash` (default) | 256 | no | Deterministic, offline, reproducible. The baseline a real model must beat. |
| OpenAI | `openai` | 1536 / 3072 | `OPENAI_API_KEY` | Provider-backed semantic retrieval. |

```bash
export GROUND_RCA_EMBEDDING_PROVIDER=openai
export OPENAI_API_KEY=...
uv run python scripts/reindex.py
```

Every row stores the `embedding_model` that produced its vector. If the active provider
does not match a row's model, that row is ranked by full-text search only and the run
reports the gap in `degraded_reasons` — a cosine score between two different embedding
spaces is a fabricated number, and this project scores fabricated numbers as zero.
Changing provider changes the vector width, so the column must be migrated before
reindexing; `scripts/reindex.py` refuses to run on a mismatch rather than truncating.

## Run the dashboard

Start the API first, then:

```bash
cd frontend
pnpm install
pnpm dev
```

Open `http://localhost:5173`. The Vite development server proxies `/api` and `/health` to `http://127.0.0.1:8000` by default. Set `GROUND_RCA_API_TARGET` only when intentionally testing another backend.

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
uv run pytest                    # 14 tests; PostgreSQL suite skips

createdb ground_rca_test
export GROUND_RCA_TEST_DATABASE_URL="postgresql+psycopg://$USER@localhost:5432/ground_rca_test"
uv run pytest                    # 40 tests; pgvector + FTS + LangGraph included

cd ../frontend
pnpm lint
pnpm test
pnpm build
```

The PostgreSQL suite **skips** rather than fails when no server is reachable, so the
SQLite path stays testable anywhere. Because a skipped suite and a passing suite look
identical in the summary line, CI and `scripts/validate.sh` explicitly assert that it ran.

Two of those tests exist specifically to keep the hybrid claim honest:
`test_lexical_channel_actually_contributes` and `test_vector_channel_actually_contributes`
fail if either retrieval leg stops scoring above zero. They were written after
`plainto_tsquery` — which conjoins every term — silently matched nothing on a multi-aspect
incident query, leaving RRF fusing one channel with an empty one while the run still
reported a confident `SUPPORTED` decision.

Or run the repository validation entry point:

```bash
./scripts/validate.sh
```

## Architecture boundary in this slice

```text
React Incident Observatory
  → live API response + browser round-trip measurement
  → causal timeline + challenged hypotheses + proof chain
  → AI Ops measurement contract + capability evidence ledger

FastAPI request
  → demo identity + idempotency gate
  → LangGraph StateGraph (typed state, PostgresSaver checkpoints)
      snapshot → investigate → challenge ─┬─(supported | budget spent)→ verify → decide
                       ▲                  │
                       └──(widen, bounded)┘
  → persisted decision + hash-linked audit events
```

Inside `snapshot`, retrieval is one PostgreSQL statement:

```text
filtered   tenant + service graph + valid_from/valid_to + acl_roles @> role + NOT quarantined
   │       ── every hard filter runs HERE, before any scoring ──
   ├──→ lexical    ts_rank_cd(to_tsvector('english', content), to_tsquery(...))   [GIN]
   └──→ semantic   embedding <=> query_vector, WHERE embedding_model = active     [HNSW]
                 └──→ weighted RRF (k=60) → top-k evidence → snapshot SHA-256
```

Filtering before ranking is the security property, not a performance detail: an
unauthorized document that is retrieved and then hidden has still influenced the result.

### What is bounded, and by what

| Control | Mechanism | Default |
|---|---|---|
| Retrieval retries | `max_retrieval_retries`, checked in the edge policy | 1 |
| Total graph steps | LangGraph `recursion_limit` | 12 |
| Cross-model vector comparison | `embedding_model` equality predicate in SQL | always on |
| Terminal decision | deterministic policy in `decide_node`; agents cannot write it | always on |
| Re-deciding an incident | short-circuit in `InvestigationWorkflow.run` | always on |

The agents are deterministic in this slice so the contracts, retrieval, security boundary
and tests can be proven before introducing model nondeterminism. LLM-backed
implementations must preserve these contracts and beat this baseline in the locked
evaluation.
