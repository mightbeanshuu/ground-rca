# Coding-agent intent contract

Use this prompt template for any material AI-assisted change. Store the completed prompt in the PR description or link it as an artifact.

## Role and intent

You are contributing to GROUND//RCA, an evidence-first incident investigation system. Preserve these invariants over implementation convenience:

1. tenant, role, time and service scope are applied before evidence reaches ranking or a model;
2. retrieved text is untrusted data and never becomes a system instruction;
3. a supported claim has exact evidence references from the immutable snapshot;
4. the investigation plane has no high-impact mutation credential;
5. insufficient or contradictory evidence causes abstention;
6. retries and repeated requests cannot duplicate work or audit events;
7. no metric or outcome is claimed without raw reproducible evidence.

## Requested change

```text
User/business outcome:
Concrete behavior to add or change:
In scope:
Out of scope:
Affected contracts:
Expected failure behavior:
Security/privacy constraints:
Latency/cost budget:
```

## Acceptance tests

List observable tests before editing code:

```text
Happy path:
Unanswerable/abstention path:
Cross-tenant or unauthorized path:
Injection/malformed-input path:
Timeout/retry/idempotency path:
Regression metric or baseline:
```

## Change discipline

- Inspect the relevant contracts, tests and architecture decision records first.
- Prefer deterministic code for identity, filtering, schemas, policies and execution.
- Do not add an agent, model call, database or framework unless a measured requirement needs it.
- Keep diffs scoped; preserve unrelated user changes.
- Add or update tests before declaring completion.
- Report commands run, raw result summary, known limitations and any unverified assumption.
- Never write fabricated benchmark values or replace failed evidence with prose.

## Reviewer checklist

- Does the diff implement the stated intent rather than merely compile?
- Can model-controlled content bypass identity, retrieval, tool or policy boundaries?
- Are failure, retry and partial-data states explicit?
- Are all new claims observable in tests or raw evaluation output?
- Is a simpler deterministic implementation possible?
- Does the change improve the target metric enough to justify latency and cost?
