from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Header, HTTPException, status
from sqlalchemy import select

from app.api.dependencies import SessionDependency, TenantDependency
from app.db.database import Database
from app.db.models import AuditEvent, Incident
from app.domain.contracts import (
    AuditEventView,
    AuditTrailView,
    DemoInvestigationView,
    IncidentCreate,
    IncidentView,
    TenantContext,
)
from app.services.audit import AuditLedger
from app.services.fixtures import seed_demo_knowledge
from app.services.workflow import InvestigationWorkflow

router = APIRouter(prefix="/api/v1")


def _visible_incident(session, incident_id: str, tenant_id: str) -> Incident:
    incident = session.scalar(
        select(Incident).where(
            Incident.id == incident_id,
            Incident.tenant_id == tenant_id,
        )
    )
    if incident is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    return incident


@router.post("/incidents", response_model=IncidentView, status_code=status.HTTP_201_CREATED)
def create_incident(
    body: IncidentCreate,
    session: SessionDependency,
    context: TenantDependency,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8)],
) -> Incident:
    existing = session.scalar(
        select(Incident).where(
            Incident.tenant_id == context.tenant_id,
            Incident.idempotency_key == idempotency_key,
        )
    )
    if existing is not None:
        return existing

    incident = Incident(
        id=str(uuid4()),
        tenant_id=context.tenant_id,
        service_id=body.service_id,
        incident_at=body.incident_at.replace(tzinfo=None),
        alert_fingerprint=body.alert_fingerprint,
        severity=body.severity.value,
        idempotency_key=idempotency_key,
        status="RECEIVED",
    )
    session.add(incident)
    session.flush()
    AuditLedger().append(
        session,
        incident.id,
        "state.received",
        {
            "service_id": body.service_id,
            "severity": body.severity.value,
            "actor_role": context.role,
        },
    )
    session.commit()
    return incident


@router.get("/incidents/{incident_id}", response_model=IncidentView)
def get_incident(
    incident_id: str,
    session: SessionDependency,
    context: TenantDependency,
) -> Incident:
    return _visible_incident(session, incident_id, context.tenant_id)


@router.post("/incidents/{incident_id}/investigate", response_model=IncidentView)
def investigate_incident(
    incident_id: str,
    session: SessionDependency,
    context: TenantDependency,
) -> Incident:
    incident = _visible_incident(session, incident_id, context.tenant_id)
    InvestigationWorkflow().run(session, incident, context)
    session.refresh(incident)
    return incident


@router.get("/incidents/{incident_id}/audit", response_model=AuditTrailView)
def get_audit_trail(
    incident_id: str,
    session: SessionDependency,
    context: TenantDependency,
) -> AuditTrailView:
    _visible_incident(session, incident_id, context.tenant_id)
    events = list(
        session.scalars(
            select(AuditEvent)
            .where(AuditEvent.incident_id == incident_id)
            .order_by(AuditEvent.sequence)
        )
    )
    return AuditTrailView(
        incident_id=incident_id,
        chain_valid=AuditLedger().verify(events),
        events=[AuditEventView.model_validate(event) for event in events],
    )


@router.post("/demo/investigate", response_model=DemoInvestigationView)
def run_stateless_public_demo() -> DemoInvestigationView:
    """Run the labelled vertical slice inside one request.

    This endpoint exists so serverless deployments remain correct without pretending
    ephemeral SQLite is durable application storage.
    """
    database = Database("sqlite:///:memory:")
    database.create_schema()
    with database.session_factory() as session:
        seed_demo_knowledge(session)
        context = TenantContext(tenant_id="acme", role="oncall")
        incident = Incident(
            id=str(uuid4()),
            tenant_id=context.tenant_id,
            service_id="checkout",
            incident_at=IncidentCreate.model_validate(
                {
                    "service_id": "checkout",
                    "incident_at": "2026-08-05T10:00:00Z",
                    "alert_fingerprint": "checkout payment connection refused after deployment",
                    "severity": "high",
                }
            ).incident_at.replace(tzinfo=None),
            alert_fingerprint="checkout payment connection refused after deployment",
            severity="high",
            idempotency_key="stateless-public-demo",
            status="RECEIVED",
        )
        session.add(incident)
        session.flush()
        ledger = AuditLedger()
        ledger.append(
            session,
            incident.id,
            "state.received",
            {"service_id": "checkout", "severity": "high", "actor_role": "demo"},
        )
        session.commit()
        InvestigationWorkflow().run(session, incident, context)
        session.refresh(incident)
        events = list(
            session.scalars(
                select(AuditEvent)
                .where(AuditEvent.incident_id == incident.id)
                .order_by(AuditEvent.sequence)
            )
        )
        audit = AuditTrailView(
            incident_id=incident.id,
            chain_valid=ledger.verify(events),
            events=[AuditEventView.model_validate(event) for event in events],
        )
        return DemoInvestigationView(
            deployment_mode="stateless_public_demo",
            persistence_warning=(
                "This public endpoint runs one complete labelled investigation per request. "
                "Durable incident storage remains a local-only MVP capability until PostgreSQL "
                "is deployed."
            ),
            incident=IncidentView.model_validate(incident),
            audit=audit,
        )
