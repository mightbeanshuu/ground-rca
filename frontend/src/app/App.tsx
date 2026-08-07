import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  Boxes,
  Command,
  FileSearch,
  LoaderCircle,
  Play,
  RefreshCw,
  Search,
  ServerCog,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { runDemoInvestigation } from "../api/groundRca";
import { BrandMark } from "../components/BrandMark";
import { ArchitectureView } from "../views/ArchitectureView";
import { IncidentView } from "../views/IncidentView";
import { OpsView } from "../views/OpsView";

type View = "incident" | "ops" | "architecture";

const views: Array<{ id: View; label: string; Icon: typeof FileSearch }> = [
  { id: "incident", label: "Incident", Icon: FileSearch },
  { id: "ops", label: "AI Ops", Icon: Activity },
  { id: "architecture", label: "Architecture", Icon: Boxes },
];

function initialView(): View {
  const requested = new URLSearchParams(window.location.search).get("view");
  return requested === "ops" || requested === "architecture" ? requested : "incident";
}

export function App() {
  const [view, setView] = useState<View>(initialView);
  const [searchTerm, setSearchTerm] = useState("");
  const searchRef = useRef<HTMLInputElement>(null);
  const investigation = useQuery({
    queryKey: ["stateless-public-demo"],
    queryFn: runDemoInvestigation,
    staleTime: Number.POSITIVE_INFINITY,
  });

  const selectView = useCallback((nextView: View) => {
    setView(nextView);
    const url = new URL(window.location.href);
    if (nextView === "incident") url.searchParams.delete("view");
    else url.searchParams.set("view", nextView);
    window.history.replaceState({}, "", url);
  }, []);

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        searchRef.current?.focus();
      }
      if (event.altKey && ["1", "2", "3"].includes(event.key)) {
        event.preventDefault();
        selectView(views[Number(event.key) - 1].id);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [selectView]);

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">Skip to main content</a>
      <header className="topbar">
        <a className="wordmark" href="/" aria-label="GROUND RCA home">
          <BrandMark className="brand-mark" />
          <span className="wordmark__name">GROUND<i>//</i>RCA</span>
          <small>Incident observatory</small>
        </a>

        <label className="global-search">
          <Search aria-hidden="true" size={16} />
          <span className="sr-only">Search current incident evidence</span>
          <input
            ref={searchRef}
            value={searchTerm}
            onChange={(event) => setSearchTerm(event.target.value)}
            placeholder="Search current evidence"
          />
          <kbd><Command size={11} /> K</kbd>
        </label>

        <nav className="view-switcher" aria-label="Primary views">
          {views.map(({ id, label, Icon }, index) => (
            <button
              key={id}
              className={view === id ? "is-active" : ""}
              aria-label={label}
              aria-current={view === id ? "page" : undefined}
              onClick={() => selectView(id)}
              title={`Alt+${index + 1}`}
            >
              <Icon aria-hidden="true" size={15} />
              <span>{label}</span>
            </button>
          ))}
        </nav>

        <div className="deployment-state" title="Backend deployment mode">
          <i aria-hidden="true" />
          <ServerCog aria-hidden="true" size={15} />
          <span>Public stateless demo</span>
        </div>

        <button
          className="run-button"
          onClick={() => investigation.refetch()}
          disabled={investigation.isFetching}
        >
          {investigation.isFetching ? <LoaderCircle className="spin" size={15} /> : <Play size={15} />}
          {investigation.isFetching ? "Running" : "Run again"}
        </button>
      </header>

      <div id="main-content" tabIndex={-1}>
        {investigation.isPending ? (
          <LoadingState />
        ) : investigation.isError ? (
          <ErrorState message={investigation.error.message} onRetry={() => investigation.refetch()} />
        ) : (
          <>
            <div className="runtime-banner" role="status" aria-live="polite">
              <span><span className="runtime-dot" /> Live API response</span>
              <code>{investigation.data.payload.incident.id}</code>
              <span>{investigation.data.roundTripMs.toFixed(1)} ms browser round trip</span>
              <span>{new Date(investigation.data.observedAtUtc).toLocaleString()}</span>
            </div>
            {view === "incident" ? <IncidentView run={investigation.data} searchTerm={searchTerm} /> : null}
            {view === "ops" ? <OpsView run={investigation.data} /> : null}
            {view === "architecture" ? <ArchitectureView /> : null}
          </>
        )}
      </div>
    </div>
  );
}

function LoadingState() {
  return (
    <main className="system-state" aria-live="polite">
      <LoaderCircle className="spin" aria-hidden="true" />
      <h1>Running evidence-bounded investigation</h1>
      <p>Snapshotting sources, challenging hypotheses and verifying citations.</p>
      <div className="skeleton-stack" aria-hidden="true"><i /><i /><i /></div>
    </main>
  );
}

function ErrorState({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <main className="system-state system-state--error" role="alert">
      <AlertTriangle aria-hidden="true" />
      <h1>Live investigation unavailable</h1>
      <p>{message}</p>
      <button className="run-button" onClick={onRetry}><RefreshCw size={15} /> Retry live API</button>
    </main>
  );
}
