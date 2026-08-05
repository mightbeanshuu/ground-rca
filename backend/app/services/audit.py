import json
from hashlib import sha256

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AuditEvent

GENESIS_HASH = "0" * 64


def _event_hash(
    incident_id: str,
    sequence: int,
    event_type: str,
    payload: dict,
    previous_hash: str,
) -> str:
    canonical = json.dumps(
        {
            "incident_id": incident_id,
            "sequence": sequence,
            "event_type": event_type,
            "payload": payload,
            "previous_hash": previous_hash,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return sha256(canonical.encode("utf-8")).hexdigest()


class AuditLedger:
    def append(self, session: Session, incident_id: str, event_type: str, payload: dict) -> None:
        previous = session.scalar(
            select(AuditEvent)
            .where(AuditEvent.incident_id == incident_id)
            .order_by(AuditEvent.sequence.desc())
            .limit(1)
        )
        sequence = 1 if previous is None else previous.sequence + 1
        previous_hash = GENESIS_HASH if previous is None else previous.event_hash
        session.add(
            AuditEvent(
                incident_id=incident_id,
                sequence=sequence,
                event_type=event_type,
                payload=payload,
                previous_hash=previous_hash,
                event_hash=_event_hash(
                    incident_id,
                    sequence,
                    event_type,
                    payload,
                    previous_hash,
                ),
            )
        )
        session.flush()

    def verify(self, events: list[AuditEvent]) -> bool:
        previous_hash = GENESIS_HASH
        for expected_sequence, event in enumerate(events, start=1):
            if event.sequence != expected_sequence or event.previous_hash != previous_hash:
                return False
            expected_hash = _event_hash(
                event.incident_id,
                event.sequence,
                event.event_type,
                event.payload,
                event.previous_hash,
            )
            if event.event_hash != expected_hash:
                return False
            previous_hash = event.event_hash
        return True
