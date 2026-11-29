"""Audit log helper — every create/update/delete/verify is recorded (PDPA accountability)."""
from sqlalchemy.orm import Session

from .auth import CurrentUser
from .models import AuditLog


def log(db: Session, user: CurrentUser, action: str, entity_type: str, entity_id, details: dict | None = None) -> None:
    db.add(AuditLog(user_id=user.id, action=action, entity_type=entity_type,
                    entity_id=str(entity_id) if entity_id is not None else None, details=details))
