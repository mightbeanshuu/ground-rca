# Technical stack and skill boundaries

GROUND//RCA uses one production path per concern. JD alternatives are represented as working knowledge, comparison adapters or planned portability work—not as framework duplication.

## Implemented runtime

| Concern | Selected technology | Evidence |
|---|---|---|
| API and domain contracts | Python 3.11+, FastAPI, Pydantic | Typed incident, decision, evidence and audit APIs under `backend/app` |
| Frontend | TypeScript, React, TanStack Query, Vite | Live Incident, AI Ops and Architecture views under `frontend/src` |
| Relational persistence | SQLAlchemy + SQLite | Durable local API; public Vercel demo is explicitly stateless |
| Retrieval | lexical scoring + deterministic feature-hash vectors + reciprocal-rank fusion | Temporal, tenant, role and service-graph filtering occurs before scoring |
| Agent workflow | Investigator → Challenger → Evidence Verifier | Typed deterministic baseline with supported, contradicted and insufficient verdicts |
| Governance | source quarantine, read-only decisions, abstention, hash-linked audit | Live demo and backend tests |
| Delivery | Git, GitHub Actions, Docker/Compose, Vercel | API at `ground-rca.vercel.app`; console at `ground-rca-console.vercel.app` |
| Measurement | browser round-trip and versioned 25-request live benchmark | `frontend/scripts/benchmark-live.mjs` and `frontend/src/data/live-benchmark.json` |

## Intentional technology boundaries

- **FastAPI and Streamlit:** both use Python, typing and data models. FastAPI serves production contracts and APIs; Streamlit rapidly assembles data-app POCs. React is selected for this operations console, so adding Streamlit would duplicate the UI without proving deeper API engineering.
- **React and Angular:** component design, forms, routing, accessibility and browser performance transfer. React is implemented deeply; Angular remains awareness-level until a client environment requires it.
- **LangGraph, CrewAI and AutoGen:** state, tool contracts, retries, termination and agent evaluation transfer. LangGraph is the primary orchestrator candidate. CrewAI and AutoGen belong in a controlled comparison lab, not in the same production request path.
- **AWS, Azure and GCP:** IAM, networking, containers, secrets, observability and cost controls transfer. A fresher should learn one cloud deeply, then map the primitives; a diagram is not deployment evidence.
- **OpenTelemetry and AgentOps:** both expose run, latency, quality and cost signals. OpenTelemetry should define the portable instrumentation contract; AgentOps can be an optional specialized adapter.
- **SQL and vector databases:** schema design, filters, indexes and query plans still matter. Vector retrieval additionally requires embedding quality, distance metrics, ANN indexes and retrieval evaluation.

## Planned enterprise depth

The following items remain non-verified until the repository contains executable evidence:

1. PostgreSQL with FTS, pgvector and tenant row-level security.
2. OIDC/JWT authentication and human approval identities.
3. Provider-backed embeddings, reranking and LLM reasoning behind typed interfaces.
4. LangGraph checkpoints, retry policy and asynchronous work queue.
5. OpenTelemetry traces for retrieval, agent and verifier stages; AgentOps adapter after the portable contract.
6. Versioned evaluation cases for correctness, grounding, safety, latency, cost and business outcome.
7. Event-driven evidence ingestion with replay-safe consumers.
8. Kubernetes manifests with probes, resource limits and deployment smoke tests.
9. One actually deployed cloud profile before claiming AWS, Azure or GCP depth.

## Credentials and keys

The deployed deterministic demo and dashboard require **no model-provider keys**.

Future provider adapters use credentials only after their evaluation and failure boundaries exist:

- Azure AI Foundry: project endpoint plus Microsoft Entra workload identity is preferred; any development secret must live in the deployment secret store.
- Vertex AI: Application Default Credentials or workload identity is preferred; local credential paths stay outside Git.
- AWS: workload roles are preferred; local profiles remain outside the repository.
- AgentOps: an API key is needed only if the optional adapter is selected.

The application must show `Not configured` when credentials or provider resources are absent. No secret belongs in source code, screenshots, benchmark artifacts or client-side Vite variables.

## Fresher-level depth target

- **Deep:** Python/FastAPI, TypeScript/React, REST, SQL, RAG foundations, structured outputs, bounded agents, tests, Git, CI/CD, containers and measurement reasoning.
- **Working:** PostgreSQL/pgvector, LangGraph, one cloud, OpenTelemetry, Kubernetes basics, event-driven design and evaluation design.
- **Awareness:** Angular, Java/.NET clients, CrewAI, AutoGen, Streamlit, AgentOps, Azure AI Foundry and Vertex AI until a real requirement activates them.

This depth model is stricter and more defensible than claiming equal mastery of every tool listed in the JD.
