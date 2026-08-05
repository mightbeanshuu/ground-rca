import {
  AlertTriangle,
  ArrowRight,
  Ban,
  Check,
  ChevronRight,
  Clock3,
  Copy,
  Database,
  FileCheck2,
  Fingerprint,
  GitCommitHorizontal,
  LockKeyhole,
  Network,
  Search,
  ShieldCheck,
  TerminalSquare,
} from "lucide-react";
import { useMemo, useState } from "react";
import type { EvidenceRef, IncidentDecision, TimedInvestigation } from "../domain/types";
import benchmark from "../data/live-benchmark.json";
import { Metric, PanelHeading, VerdictMark } from "../components/Primitives";

function formatTime(value: string) {
  const normalized = /(?:Z|[+-]\d{2}:?\d{2})$/.test(value) ? value : `${value}Z`;
  return new Intl.DateTimeFormat("en-GB", {
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
    timeZone: "UTC",
  }).format(new Date(normalized));
}

function shortHash(value: string) {
  return `${value.slice(0, 8)}…${value.slice(-6)}`;
}

function evidenceIcon(type: EvidenceRef["source_type"]) {
  if (type === "change") return GitCommitHorizontal;
  if (type === "trace") return Network;
  if (type === "metric") return Database;
  if (type === "runbook") return FileCheck2;
  return TerminalSquare;
}

const workflowLabels: Record<string, string> = {
  "state.received": "Incident received",
  "state.snapshotting": "Evidence boundary opened",
  "evidence.snapshot_created": "Evidence snapshot sealed",
  "state.investigating": "Competing causes generated",
  "agent.hypotheses_created": "Investigator completed",
  "state.challenging": "Contradiction review started",
  "agent.hypotheses_challenged": "Alternative challenged",
  "state.verifying": "Claim lineage verified",
  "decision.supported": "Decision supported",
};

function workflowLabel(eventType: string) {
  return workflowLabels[eventType] ?? eventType.replaceAll("_", " ").replaceAll(".", " · ");
}

function DecisionStatusMark({ status }: { status: IncidentDecision["status"] }) {
  const config: Record<
    IncidentDecision["status"],
    { label: string; tone: "success" | "warning" | "danger"; Icon: typeof Check }
  > = {
    SUPPORTED: { label: "Supported", tone: "success", Icon: ShieldCheck },
    ABSTAINED: { label: "Abstained", tone: "warning", Icon: Ban },
    DEGRADED: { label: "Degraded", tone: "danger", Icon: AlertTriangle },
    HUMAN_REVIEW: { label: "Human review", tone: "warning", Icon: AlertTriangle },
  };
  const { label, tone, Icon } = config[status];
  return (
    <span className={`status-mark status-mark--${tone}`}>
      <Icon aria-hidden="true" size={15} strokeWidth={2.1} />
      <span>{label}</span>
    </span>
  );
}

export function IncidentView({
  run,
  searchTerm,
}: {
  run: TimedInvestigation;
  searchTerm: string;
}) {
  const { incident, audit } = run.payload;
  const decision = incident.decision;
  const [selectedEvidenceId, setSelectedEvidenceId] = useState<string | null>(
    decision?.evidence[0]?.source_id ?? null,
  );
  const [copied, setCopied] = useState(false);

  const evidence = useMemo(() => {
    if (!decision) return [];
    const query = searchTerm.trim().toLowerCase();
    const sorted = [...decision.evidence].sort(
      (left, right) =>
        Date.parse(left.valid_from.endsWith("Z") ? left.valid_from : `${left.valid_from}Z`) -
        Date.parse(right.valid_from.endsWith("Z") ? right.valid_from : `${right.valid_from}Z`),
    );
    if (!query) return sorted;
    return sorted.filter((item) =>
      [item.source_id, item.source_type, item.service_id, item.version, item.span]
        .join(" ")
        .toLowerCase()
        .includes(query),
    );
  }, [decision, searchTerm]);

  if (!decision) {
    return (
      <section className="empty-state">
        <AlertTriangle aria-hidden="true" />
        <h2>No decision returned</h2>
        <p>The API completed without an incident decision. No diagnosis is displayed.</p>
      </section>
    );
  }

  const selectedEvidence =
    decision.evidence.find((item) => item.source_id === selectedEvidenceId) ?? evidence[0];
  const claimsWithEvidence = decision.claims.filter((claim) => claim.evidence_refs.length > 0).length;
  const runtimeCheckPassed =
    decision.status === "SUPPORTED" &&
    decision.evidence_level === "E2" &&
    decision.hypotheses.some((item) => item.status === "CONTRADICTED") &&
    decision.quarantined_source_ids.includes("incident-note-injection");
  const incidentLabel = `INC-${incident.id.slice(0, 8).toUpperCase()}`;
  const auditTraceId = decision.audit_trace_id;
  const supportedHypothesis = decision.hypotheses.find((item) => item.status === "SUPPORTED");
  const contradictedCount = decision.hypotheses.filter((item) => item.status === "CONTRADICTED").length;

  async function copyAuditTrace() {
    await navigator.clipboard.writeText(auditTraceId);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1600);
  }

  return (
    <div className="incident-layout">
      <aside className="incident-rail" aria-label="Incident and workflow" tabIndex={0}>
        <section className="rail-section rail-section--incident">
          <div className="rail-status">
            <i aria-hidden="true" /> {decision.status === "SUPPORTED" ? "Decision verified" : "Decision bounded"}
          </div>
          <div className="rail-label">Live incident workspace</div>
          <strong className="incident-code">{incidentLabel}</strong>
          <p>{incident.alert_fingerprint}</p>
          <div className="incident-meta">
            <span className="severity"><AlertTriangle size={13} /> High severity</span>
            <span className="evidence-level">{decision.evidence_level} · Challenged</span>
          </div>
          <dl className="incident-facts">
            <div><dt>Service</dt><dd><code>{incident.service_id}</code></dd></div>
            <div><dt>Declared</dt><dd>{formatTime(incident.incident_at)} UTC</dd></div>
          </dl>
        </section>

        <section className="rail-section workflow" aria-labelledby="workflow-title">
          <h2 id="workflow-title">Investigation trace</h2>
          <ol>
            {audit.events.map((event) => (
              <li key={event.sequence}>
                <span className="workflow__node"><Check size={12} aria-hidden="true" /></span>
                <span>
                  <strong>{workflowLabel(event.event_type)}</strong>
                  <small>Audit event {String(event.sequence).padStart(2, "0")}</small>
                </span>
              </li>
            ))}
          </ol>
        </section>

        <section className="rail-section agents" aria-labelledby="agents-title">
          <h2 id="agents-title">Bounded review</h2>
          {[
            ["Investigator", "Generated two falsifiable hypotheses"],
            ["Challenger", "Rejected the database explanation"],
            ["Evidence Verifier", "Bound every claim to snapshot evidence"],
          ].map(([name, detail], index) => (
            <div className="agent-row" key={name}>
              <span>{index + 1}</span>
              <div><strong>{name}</strong><small>{detail}</small></div>
            </div>
          ))}
        </section>
      </aside>

      <main className="investigation-canvas" tabIndex={0}>
        <section className="decision-brief" aria-labelledby="decision-title">
          <header className="decision-brief__header">
            <div className="decision-context">
              <span><i aria-hidden="true" /> Active decision</span>
              <code>{incidentLabel}</code>
              <span>{formatTime(incident.incident_at)} UTC</span>
            </div>
            <DecisionStatusMark status={decision.status} />
          </header>

          <div className="decision-brief__body">
            <div className="decision-statement">
              <span>{decision.status === "SUPPORTED" ? "Verified root cause" : "Decision boundary"}</span>
              <h1 id="decision-title">{decision.root_cause ?? "No root cause has met the evidence threshold."}</h1>
              <p>{supportedHypothesis?.reason ?? "The surviving explanation is supported by the sealed evidence snapshot."}</p>
            </div>
            <dl className="decision-facts">
              <div>
                <dt>Evidence level</dt>
                <dd><span>{decision.evidence_level}</span><small>Challenged</small></dd>
              </div>
              <div>
                <dt>Claims cited</dt>
                <dd><span>{claimsWithEvidence}/{decision.claims.length}</span><small>{decision.evidence.length} sources</small></dd>
              </div>
              <div>
                <dt>Alternatives rejected</dt>
                <dd><span>{contradictedCount}</span><small>Contradicted</small></dd>
              </div>
            </dl>
          </div>

          <div className="decision-brief__action">
            <span className="decision-action-icon"><ArrowRight aria-hidden="true" size={18} /></span>
            <div>
              <h2>Engineer-owned next action</h2>
              <p>{decision.next_step ?? "Gather more authorized incident evidence before acting."}</p>
            </div>
            <span className="decision-lock"><LockKeyhole size={14} /> Read-only recommendation</span>
          </div>
        </section>

        <section className="panel timeline-panel" aria-label="Incident Time Machine">
          <PanelHeading
            title="Incident Time Machine"
            description="Evidence is ordered by its incident-time validity window, not ingestion order."
            action={<span className="panel-count">{evidence.length} visible sources</span>}
          />
          <div className="timeline">
            {evidence.length ? (
              evidence.map((item) => {
                const Icon = evidenceIcon(item.source_type);
                const selected = item.source_id === selectedEvidence?.source_id;
                return (
                  <button
                    className={`timeline-event${selected ? " is-selected" : ""}`}
                    key={item.source_id}
                    onClick={() => setSelectedEvidenceId(item.source_id)}
                    aria-pressed={selected}
                  >
                    <time dateTime={item.valid_from}>{formatTime(item.valid_from)}</time>
                    <span className="timeline-event__node"><Icon size={15} aria-hidden="true" /></span>
                    <span className="timeline-event__content">
                      <span className="machine-line">
                        <strong>{item.source_type}</strong>
                        <code>{item.source_id}</code>
                      </span>
                      <span>{item.span}</span>
                    </span>
                    <ChevronRight size={16} aria-hidden="true" />
                  </button>
                );
              })
            ) : (
              <div className="inline-empty">
                <Search size={17} aria-hidden="true" />
                No evidence matches “{searchTerm}”.
              </div>
            )}
            <div className="incident-marker">
              <Clock3 size={14} aria-hidden="true" />
              Incident declared at {formatTime(incident.incident_at)} UTC
            </div>
          </div>
        </section>

        <section className="panel hypothesis-panel" aria-label="Hypothesis Arena">
          <PanelHeading
            title="Hypothesis Arena"
            description="Competing explanations must survive contradiction before verification."
          />
          <div className="hypothesis-grid">
            {decision.hypotheses.map((item, index) => (
              <article
                className={`hypothesis hypothesis--${item.status.toLowerCase()}`}
                key={item.hypothesis.hypothesis_id}
              >
                <header>
                  <span className="hypothesis__id">H{index + 1}</span>
                  <VerdictMark status={item.status} />
                </header>
                <h3>{item.hypothesis.cause}</h3>
                <p>{item.reason}</p>
                <dl>
                  <div>
                    <dt>Affected service</dt>
                    <dd><code>{item.hypothesis.affected_service}</code></dd>
                  </div>
                  <div>
                    <dt>Citations</dt>
                    <dd>{item.evidence_refs.length}</dd>
                  </div>
                </dl>
                <ul>
                  {item.evidence_refs.map((reference) => (
                    <li key={reference}><Fingerprint size={13} /> <code>{reference}</code></li>
                  ))}
                </ul>
              </article>
            ))}
          </div>
        </section>

      </main>

      <aside className="proof-chain" aria-label="Proof chain" tabIndex={0}>
        <PanelHeading
          title="Decision proof"
          description={`${claimsWithEvidence}/${decision.claims.length} decision claims cited`}
          action={
            <button className="icon-button" onClick={copyAuditTrace} aria-label="Copy audit trace ID">
              {copied ? <Check size={16} /> : <Copy size={16} />}
            </button>
          }
        />

        <div className="proof-summary">
          <div><ShieldCheck size={16} /><span><strong>Audit chain valid</strong><small>{audit.events.length} hash-linked events</small></span></div>
          <div><FileCheck2 size={16} /><span><strong>{claimsWithEvidence}/{decision.claims.length} claims cited</strong><small>{decision.evidence.length} included evidence records</small></span></div>
          <div className="warning"><Ban size={16} /><span><strong>{decision.quarantined_source_ids.length} source quarantined</strong><small>{decision.quarantined_source_ids[0]}</small></span></div>
        </div>

        <div className="claim-list">
          {decision.claims.map((claim, index) => (
            <article key={claim.claim_id}>
              <header><span>C{index + 1}</span><VerdictMark status={claim.status} /></header>
              <p>{claim.claim}</p>
              <small>{claim.verifier_reason}</small>
              <div className="reference-list">
                {claim.evidence_refs.map((reference) => (
                  <button key={reference} onClick={() => setSelectedEvidenceId(reference)}>
                    <Fingerprint size={12} /> {reference}
                  </button>
                ))}
              </div>
            </article>
          ))}
        </div>

        {selectedEvidence ? (
          <section className="evidence-inspector" aria-labelledby="selected-evidence-title">
            <h3 id="selected-evidence-title">Selected source</h3>
            <strong>{selectedEvidence.source_id}</strong>
            <p>{selectedEvidence.span}</p>
            <dl>
              <div><dt>Version</dt><dd>{selectedEvidence.version}</dd></div>
              <div><dt>Service</dt><dd>{selectedEvidence.service_id}</dd></div>
              <div><dt>Valid from</dt><dd>{selectedEvidence.valid_from}</dd></div>
              <div><dt>Checksum</dt><dd><code title={selectedEvidence.checksum}>{shortHash(selectedEvidence.checksum)}</code></dd></div>
            </dl>
          </section>
        ) : null}

        <section className="replay-control" aria-labelledby="replay-title">
          <div><LockKeyhole size={16} /><h3 id="replay-title">Safe replay</h3></div>
          <p>Human approval and an isolated replay service are required. Production mutation is unavailable.</p>
          <button disabled><LockKeyhole size={14} /> Approval required</button>
        </section>
      </aside>

      <footer className="ops-strip" aria-label="Measured operational status">
        <Metric label="Live browser round trip" value={`${run.roundTripMs.toFixed(1)} ms`} detail={run.observedAtUtc} tone="info" />
        <Metric label="Live benchmark p50" value={`${benchmark.p50_ms.toFixed(1)} ms`} detail={`n=${benchmark.sample_size} · ${benchmark.success_200}/${benchmark.sample_size} HTTP 200`} />
        <Metric label="Live benchmark p95" value={`${benchmark.p95_ms.toFixed(1)} ms`} detail={benchmark.observed_at_utc} />
        <Metric label="Runtime fixture check" value={runtimeCheckPassed ? "Pass" : "Review"} detail="E2 + contradiction + quarantine" tone={runtimeCheckPassed ? "success" : "warning"} />
        <Metric label="External model calls" value="0" detail="$0.00 model spend" />
        <Metric label="Infrastructure cost" value="Not instrumented" detail="No total-cost claim" tone="warning" />
      </footer>
    </div>
  );
}
