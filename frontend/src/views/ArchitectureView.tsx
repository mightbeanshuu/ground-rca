import { ExternalLink, KeyRound, Layers3, Route, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { StatusMark } from "../components/Primitives";
import { capabilities, skillGroups } from "../data/capabilities";
import type { CapabilityStatus } from "../domain/types";

const groupOrder = [
  "Languages & APIs",
  "Data & Retrieval",
  "Agentic AI",
  "Cloud & Delivery",
  "AI Evaluation & Ops",
  "Solution Design",
];

export function ArchitectureView() {
  const [filter, setFilter] = useState("");
  const visibleCapabilities = useMemo(() => {
    const query = filter.trim().toLowerCase();
    if (!query) return capabilities;
    return capabilities.filter((capability) =>
      [capability.name, capability.status, capability.evidence, capability.group, capability.tier]
        .join(" ")
        .toLowerCase()
        .includes(query),
    );
  }, [filter]);

  const statusCounts = capabilities.reduce<Record<CapabilityStatus, number>>(
    (counts, capability) => {
      counts[capability.status] += 1;
      return counts;
    },
    { verified: 0, measured: 0, partial: 0, planned: 0, "not-configured": 0, "not-selected": 0 },
  );

  return (
    <main className="page-shell architecture-page">
      <section className="page-intro">
        <div>
          <h1>Architecture & capability evidence</h1>
          <p>
            Every JD technology is classified by executable evidence. Alternatives are grouped by
            transferable concepts; they are not all forced into one runtime.
          </p>
        </div>
        <a
          className="secondary-button"
          href="https://github.com/mightbeanshuu/ground-rca/blob/main/docs/JD_TRACEABILITY.md"
          target="_blank"
          rel="noreferrer"
        >
          JD traceability <ExternalLink size={14} />
        </a>
      </section>

      <section className="architecture-flow" aria-label="Runtime architecture">
        <div><span>01</span><strong>Context boundary</strong><small>tenant · role · incident time · service graph</small></div>
        <Route aria-hidden="true" />
        <div><span>02</span><strong>Hybrid retrieval</strong><small>lexical · vector baseline · reciprocal-rank fusion</small></div>
        <Route aria-hidden="true" />
        <div><span>03</span><strong>Bounded agents</strong><small>investigate · challenge · verify</small></div>
        <Route aria-hidden="true" />
        <div><span>04</span><strong>Governed decision</strong><small>citations · abstention · audit · human action</small></div>
      </section>

      <section className="capability-summary" aria-label="Capability status totals">
        <div><StatusMark status="verified" /><strong>{statusCounts.verified}</strong><small>Executable or deployed</small></div>
        <div><StatusMark status="measured" /><strong>{statusCounts.measured}</strong><small>Observed benchmark</small></div>
        <div><StatusMark status="partial" /><strong>{statusCounts.partial}</strong><small>Baseline, not production depth</small></div>
        <div><StatusMark status="planned" /><strong>{statusCounts.planned}</strong><small>No verified claim yet</small></div>
        <div><StatusMark status="not-configured" /><strong>{statusCounts["not-configured"]}</strong><small>Credentials or resources required</small></div>
        <div><StatusMark status="not-selected" /><strong>{statusCounts["not-selected"]}</strong><small>Alternative intentionally excluded</small></div>
      </section>

      <section className="capability-section">
        <header className="section-toolbar">
          <div>
            <h2>JD stack ledger</h2>
            <p>Verified means a reviewer can open the linked implementation or measurement.</p>
          </div>
          <label className="table-search">
            <Search aria-hidden="true" size={15} />
            <span className="sr-only">Filter capability ledger</span>
            <input value={filter} onChange={(event) => setFilter(event.target.value)} placeholder="Filter stack, status or evidence" />
          </label>
        </header>

        <p className="table-scroll-hint">Swipe horizontally to inspect status, depth and evidence.</p>
        <div
          className="capability-table-wrap"
          role="region"
          aria-label="Scrollable capability ledger"
          tabIndex={0}
        >
          <table className="capability-table">
            <thead>
              <tr><th>Capability</th><th>Status</th><th>Depth</th><th>Evidence boundary</th></tr>
            </thead>
            <tbody>
              {groupOrder.map((group) => {
                const rows = visibleCapabilities.filter((capability) => capability.group === group);
                if (!rows.length) return null;
                return [
                  <tr className="group-row" key={`${group}-heading`}><th colSpan={4}>{group}</th></tr>,
                  ...rows.map((capability) => (
                    <tr key={capability.name}>
                      <th scope="row">
                        {capability.href ? <a href={capability.href} target="_blank" rel="noreferrer">{capability.name}<ExternalLink size={12} /></a> : capability.name}
                      </th>
                      <td><StatusMark status={capability.status} compact /></td>
                      <td><span className={`depth depth--${capability.tier}`}>{capability.tier}</span></td>
                      <td>{capability.evidence}</td>
                    </tr>
                  )),
                ];
              })}
            </tbody>
          </table>
          {!visibleCapabilities.length ? <div className="table-empty">No capability matches “{filter}”.</div> : null}
        </div>
      </section>

      <section className="skill-transfer-section">
        <header>
          <div><Layers3 aria-hidden="true" /><h2>What groups together—and what does not</h2></div>
          <p>A fresher should learn shared primitives deeply, then prove one representative tool per family.</p>
        </header>
        <div className="skill-transfer-list">
          {skillGroups.map((group) => (
            <article key={group.title}>
              <h3>{group.title}</h3>
              <p><strong>Transfers:</strong> {group.transfer}</p>
              <p><strong>Boundary:</strong> {group.boundary}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="credential-note">
        <KeyRound aria-hidden="true" />
        <div>
          <h2>No cloud model keys are required for the current deployment</h2>
          <p>
            Azure AI Foundry and Vertex AI will remain <strong>Not configured</strong> until provider
            resources and credentials are supplied. The repository must use local environment files or
            workload identity; credentials will never be committed or shown in the dashboard.
          </p>
        </div>
      </section>
    </main>
  );
}
