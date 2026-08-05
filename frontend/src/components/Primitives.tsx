import {
  AlertTriangle,
  Check,
  CircleDashed,
  CircleOff,
  Clock3,
  type LucideIcon,
} from "lucide-react";
import type { CapabilityStatus, VerdictStatus } from "../domain/types";

type Tone = "success" | "danger" | "warning" | "info" | "muted";

const capabilityTone: Record<CapabilityStatus, Tone> = {
  verified: "success",
  measured: "info",
  partial: "warning",
  planned: "muted",
  "not-configured": "warning",
  "not-selected": "muted",
};

const capabilityIcon: Record<CapabilityStatus, LucideIcon> = {
  verified: Check,
  measured: Clock3,
  partial: AlertTriangle,
  planned: CircleDashed,
  "not-configured": CircleOff,
  "not-selected": CircleOff,
};

export function StatusMark({
  status,
  label,
  compact = false,
}: {
  status: CapabilityStatus;
  label?: string;
  compact?: boolean;
}) {
  const Icon = capabilityIcon[status];
  return (
    <span className={`status-mark status-mark--${capabilityTone[status]}`}>
      <Icon aria-hidden="true" size={compact ? 13 : 15} strokeWidth={2.1} />
      <span>{label ?? status.replace("-", " ")}</span>
    </span>
  );
}

export function VerdictMark({ status }: { status: VerdictStatus }) {
  const config = {
    SUPPORTED: { label: "Supported", tone: "success", Icon: Check },
    CONTRADICTED: { label: "Contradicted", tone: "danger", Icon: CircleOff },
    INSUFFICIENT: { label: "Insufficient", tone: "warning", Icon: AlertTriangle },
  }[status];
  const Icon = config.Icon;
  return (
    <span className={`status-mark status-mark--${config.tone}`}>
      <Icon aria-hidden="true" size={15} strokeWidth={2.1} />
      <span>{config.label}</span>
    </span>
  );
}

export function PanelHeading({
  title,
  description,
  action,
}: {
  title: string;
  description?: string;
  action?: React.ReactNode;
}) {
  return (
    <header className="panel-heading">
      <div>
        <h2>{title}</h2>
        {description ? <p>{description}</p> : null}
      </div>
      {action}
    </header>
  );
}

export function Metric({
  label,
  value,
  detail,
  tone = "neutral",
}: {
  label: string;
  value: string;
  detail?: string;
  tone?: "neutral" | "success" | "warning" | "danger" | "info";
}) {
  return (
    <div className={`metric metric--${tone}`}>
      <span className="metric__label">{label}</span>
      <strong>{value}</strong>
      {detail ? <small>{detail}</small> : null}
    </div>
  );
}
