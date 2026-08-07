# Cognizant Ace Frontier Engineer — Project Traceability

This matrix makes the supplied job description an implementation backlog. A responsibility is considered covered only when the named proof artifact exists and passes. `Designed` and `in progress` are not résumé claims.

## Status legend

- **Verified:** code exists and its named automated check currently passes
- **Partial:** a working slice exists, but the full JD-level proof is incomplete
- **Planned:** specification only; zero implementation credit

## Frontier engineering

| JD responsibility | GROUND//RCA implementation | Required proof | Status |
|---|---|---|---|
| Build and orchestrate multi-agent AI systems | LangGraph `StateGraph` over Investigator → Challenger → Evidence Verifier: typed checkpointed state, explicit edges, one bounded widen loop, durable `PostgresSaver` checkpoints, deterministic terminal policy | Trajectory tests, single-agent ablation and LLM-backed agent comparison | **Partial** — `tests/test_graph.py` proves topology, bounded termination, checkpoint durability and decision provenance; agent reasoning is still deterministic, not model-backed |
| Specify intent prompts for AI coding agents | Repository intent-prompt contract in `docs/prompts/CODING_AGENT_INTENT_PROMPT.md` | One AI-assisted PR links prompt, diff review and validation report | **Partial** — contract exists; audited PR pending |
| Validate AI-generated code for quality and correctness | CI runs backend/frontend lint, tests, coverage and builds; PR template requires AI disclosure and evidence | CI failure-injection record for contract, security and evaluation regressions | **Partial** — repository-wide validation passes |
| Design and build RAG pipelines, vector stores and knowledge bases | PostgreSQL FTS (`to_tsquery` + `ts_rank_cd`, GIN) and pgvector cosine ANN (HNSW) fused with weighted RRF in one statement, behind hard tenant/time/ACL filters; swappable embedding providers with per-row model provenance | Reranker stage plus a locked report against vector-only, keyword-only and long-context baselines | **Partial** — `tests/test_postgres_retrieval.py` proves both channels contribute, fusion reorders, and cross-model vectors are never compared; no reranker and no locked baseline report yet |
| Deploy and operate LLMs, agents and AI-native applications | Public FastAPI service, React operations console, Docker image, `docker compose` Postgres+pgvector stack and CI with a live Postgres service | OTel operations telemetry and a provider-backed model path in production | **Partial** — API and console are deployed; durable Postgres runs locally and in CI but not in the public deployment; LLM provider is not integrated |

## Solution design and architecture

| JD responsibility | GROUND//RCA implementation | Required proof | Status |
|---|---|---|---|
| Adapt to unfamiliar client environments, domains and complex problem spaces | Adapter boundaries for telemetry, identity, knowledge and model providers; OpenTelemetry demo is the first environment | Second adapter or documented environment swap with contract suite unchanged | **Planned** |
| Design AI-native solutions, agentic workflows and enterprise-scale architectures | Persisted incident state machine, immutable evidence snapshots, policy boundary and separate replay plane | Architecture decision records, failure drills and reference-load report | **Partial** |
| Optimize model, reasoning, latency, cost and business-outcome trade-offs | Deterministic baseline, versioned p50/p95 benchmark, explicit model-call/spend ledger and missing-outcome state | Locked quality/cost/latency report, provider comparison and business baseline | **Partial** — real latency/cost posture exists; provider and outcome trade-offs remain untested |
| Establish governance, escalation and human–AI collaboration | Read-only investigation, abstention contract and planned signed replay approval | E2E approval/bypass tests and reviewer audit record | **Partial** — abstention works; approval service pending |
| Design context engineering, retrieval and grounding strategies | Incident-time filtering, service scope, quarantined evidence and claim references | Correct-version, ACL, citation, abstention and baseline metrics | **Partial** |

## Quality and governance

| JD responsibility | GROUND//RCA implementation | Required proof | Status |
|---|---|---|---|
| Validate AI-generated code and outputs for correctness, safety, quality and relevance | Typed contracts, supported/contradicted/insufficient verdicts and deterministic tests | 36-case locked evaluation plus calibrated human review | **Partial** |
| Integrate AI validation, testing and quality gates into CI/CD | GitHub Actions lint/test/coverage job | Retrieval, citation, trajectory, adversarial and deployment gates in CI | **Partial** |
| Implement observability, drift monitoring, guardrails and reliability controls | Health checks, audit events, idempotency and explicit safe terminal states | OpenTelemetry spans, SLO dashboard, drift monitor, chaos/load reports | **Partial** |
| Promote Responsible AI through secure, explainable, scalable and auditable solutions | Tenant-scoped access, quarantined injection, citations and hash-linked audit chain | Keycloak JWT, PostgreSQL RLS, exfiltration suite, audit replay and tamper test | **Partial** |
| Monitor agent/model cost, latency, quality and operational health | Deployed AI Ops view shows raw-backed p50/p95, browser round trip, claim grounding, audit health, model calls/spend and explicit gaps | Server-stage OTel spans, infrastructure cost, retries, drift reference window and SLO | **Partial** — live measured slice exists; full production instrumentation is pending |

## Delivery and client impact

| JD responsibility | GROUND//RCA implementation | Required proof | Status |
|---|---|---|---|
| Ship AI-native features and production-grade systems at accelerated pace | Day-one typed vertical slice with tests, container and deployment contract | Git history proves seven-day slice and 28-day interview pack | **Partial** |
| Deliver rapid POCs, prototypes and client demos | Fixed labelled checkout regression, public API and deployed recruiter-facing console | Two-/five-minute recordings and independent usability feedback | **Partial** — both public URLs pass smoke tests |
| Own solutions end-to-end from build through production support | API, data, retrieval, workflow, safety, tests, CI, deployment and operational backlog in one repo | Clean-clone run, operations guide, incident drill and postmortem | **Partial** |
| Drive measurable customer outcomes | Controlled time-to-correct-diagnosis experiment is preregistered | Raw crossover-study results; no invented MTTR claim | **Planned** |

## Communication and collaboration

| JD responsibility | GROUND//RCA implementation | Required proof | Status |
|---|---|---|---|
| Communicate technical concepts to technical and business stakeholders | Recruiter one-pager plus deployed Incident, AI Ops and Architecture evidence views | README usability review plus two audience-specific demo recordings | **Partial** |
| Collaborate across applications, data, infrastructure and operations | One incident connects React/FastAPI, knowledge data, telemetry infrastructure and on-call workflow | Component ownership map and cross-layer integration tests | **Partial** |
| Validate AI outputs using business and domain context | Incident decisions require current runbook, deployment and live telemetry context | Domain-label manifest and human-reviewed sample | **Partial** |

## Release rule

The project is not described as “fully aligned” until every row is `Verified`. The technical score is computed separately by the strict validation ledger and remains `NOT_YET_SCORED` during this build.
