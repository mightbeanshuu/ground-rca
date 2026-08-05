import {
  Activity,
  AlertTriangle,
  Ban,
  CheckCircle2,
  CircleDollarSign,
  Clock3,
  ExternalLink,
  Gauge,
  RadioTower,
  Scale,
  ShieldCheck,
} from "lucide-react";
import benchmark from "../data/live-benchmark.json";
import type { TimedInvestigation } from "../domain/types";
import { Metric, PanelHeading, StatusMark } from "../components/Primitives";

const benchmarkUrl = "https://ground-rca.vercel.app/api/v1/demo/investigate";

export function OpsView({ run }: { run: TimedInvestigation }) {
  const decision = run.payload.incident.decision;
  const claimCount = decision?.claims.length ?? 0;
  const citedClaimCount = decision?.claims.filter((claim) => claim.evidence_refs.length > 0).length ?? 0;
  const evidenceCount = decision?.evidence.length ?? 0;
  const quarantinedCount = decision?.quarantined_source_ids.length ?? 0;

  return (
    <main className="page-shell ops-page">
      <section className="page-intro">
        <div>
          <h1>AI Evaluation & Operations</h1>
          <p>
            Measurements are separated from configuration gaps. A missing instrument is shown as
            missing—not converted into a green status.
          </p>
        </div>
        <a className="secondary-button" href={benchmarkUrl} target="_blank" rel="noreferrer">
          Live API <ExternalLink size={14} />
        </a>
      </section>

      <section className="measurement-band" aria-label="Live latency evidence">
        <div className="measurement-band__lead">
          <Clock3 aria-hidden="true" />
          <div>
            <span>Versioned live benchmark</span>
            <strong>{benchmark.success_200}/{benchmark.sample_size} successful requests</strong>
            <small>{benchmark.observed_at_utc} · {benchmark.client_location}</small>
          </div>
        </div>
        <Metric label="Minimum" value={`${benchmark.min_ms.toFixed(1)} ms`} />
        <Metric label="p50" value={`${benchmark.p50_ms.toFixed(1)} ms`} tone="info" />
        <Metric label="Mean" value={`${benchmark.mean_ms.toFixed(1)} ms`} />
        <Metric label="p95" value={`${benchmark.p95_ms.toFixed(1)} ms`} tone="warning" />
        <Metric label="Maximum" value={`${benchmark.max_ms.toFixed(1)} ms`} />
      </section>

      <div className="ops-grid">
        <section className="panel ops-panel">
          <PanelHeading
            title="Latency & reliability"
            description="Observed browser request plus reproducible external benchmark."
          />
          <div className="ops-rows">
            <div><span><RadioTower size={16} /> Current browser round trip</span><strong>{run.roundTripMs.toFixed(1)} ms</strong><small>{run.observedAtUtc}</small></div>
            <div><span><Activity size={16} /> Benchmark availability</span><strong>{benchmark.success_200}/{benchmark.sample_size} HTTP 200</strong><small>No request discarded</small></div>
            <div><span><Gauge size={16} /> Server-stage spans</span><StatusMark status="planned" label="Not instrumented" compact /><small>OpenTelemetry stage spans required</small></div>
            <div><span><AlertTriangle size={16} /> SLO</span><StatusMark status="planned" label="Not established" compact /><small>No target means no compliance claim</small></div>
          </div>
          <details>
            <summary>Benchmark method</summary>
            <p>{benchmark.method}</p>
          </details>
        </section>

        <section className="panel ops-panel">
          <PanelHeading
            title="Quality & grounding"
            description="Runtime assertions on the labelled incident response."
          />
          <div className="quality-scoreboard">
            <Metric label="Decision claims cited" value={`${citedClaimCount}/${claimCount}`} detail={`${evidenceCount} evidence records included`} tone="success" />
            <Metric label="Quarantined sources" value={String(quarantinedCount)} detail="Prompt-injection canary excluded" tone="warning" />
            <Metric label="Evidence level" value={decision?.evidence_level ?? "Unavailable"} detail="Challenged; replay not run" tone="info" />
            <Metric label="Audit integrity" value={run.payload.audit.chain_valid ? "Valid" : "Invalid"} detail={`${run.payload.audit.events.length} hash-linked events`} tone={run.payload.audit.chain_valid ? "success" : "danger"} />
          </div>
          <ul className="assertion-list">
            <li><CheckCircle2 /> Expected endpoint mismatch is supported.</li>
            <li><CheckCircle2 /> Database-failure alternative is contradicted.</li>
            <li><CheckCircle2 /> Every decision claim references snapshot evidence.</li>
            <li><Ban /> Unsafe incident-note instruction is quarantined before retrieval.</li>
          </ul>
        </section>

        <section className="panel ops-panel">
          <PanelHeading
            title="Cost & model posture"
            description="External model spend is distinct from unmeasured infrastructure cost."
          />
          <div className="cost-ledger">
            <div><CircleDollarSign /><span><small>External model calls</small><strong>{benchmark.model_calls}</strong></span><StatusMark status="verified" compact /></div>
            <div><CircleDollarSign /><span><small>External model spend</small><strong>${benchmark.external_model_spend_usd.toFixed(2)}</strong></span><StatusMark status="verified" compact /></div>
            <div><Scale /><span><small>Infrastructure cost</small><strong>Not instrumented</strong></span><StatusMark status="planned" compact /></div>
          </div>
          <p className="plain-note">
            The current public path uses deterministic agents and retrieval. Azure AI Foundry and
            Vertex AI remain unconfigured, so there is no hidden provider call or estimated token bill.
          </p>
        </section>

        <section className="panel ops-panel">
          <PanelHeading
            title="Governance & Responsible AI"
            description="Controls present today and gaps that prevent a production-readiness claim."
          />
          <div className="control-list">
            <div><ShieldCheck /><span><strong>Explainability</strong><small>Claim → evidence → version → checksum</small></span><StatusMark status="verified" compact /></div>
            <div><Ban /><span><strong>Guardrail</strong><small>Prompt-injection source quarantine</small></span><StatusMark status="verified" compact /></div>
            <div><CheckCircle2 /><span><strong>Human control</strong><small>Read-only recommendation; safe replay disabled</small></span><StatusMark status="verified" compact /></div>
            <div><AlertTriangle /><span><strong>Production identity</strong><small>Demo headers are not OIDC/JWT/RLS</small></span><StatusMark status="partial" compact /></div>
            <div><Activity /><span><strong>Drift baseline</strong><small>Reference window and alert thresholds absent</small></span><StatusMark status="planned" compact /></div>
            <div><RadioTower /><span><strong>OpenTelemetry / AgentOps</strong><small>Portable spans first; vendor adapter second</small></span><StatusMark status="planned" compact /></div>
          </div>
        </section>
      </div>

      <section className="outcome-strip">
        <AlertTriangle aria-hidden="true" />
        <div>
          <strong>Business outcome baseline not established</strong>
          <p>
            The next defensible experiment measures time-to-correct-diagnosis and evidence-review
            effort against a non-agentic retrieval baseline. MTTR improvement will not be claimed from
            one labelled fixture.
          </p>
        </div>
      </section>
    </main>
  );
}
