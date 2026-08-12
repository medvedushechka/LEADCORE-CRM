from __future__ import annotations

from flask_login import current_user

from app.extensions import db
from app.models import ActivityLog, Lead


def log_lead_activity(lead: Lead, action: str, message: str | None = None) -> ActivityLog:
    user_id = current_user.id if current_user.is_authenticated else None

    activity = ActivityLog(
        user_id=user_id,
        lead_id=lead.id,
        entity_type="lead",
        entity_id=lead.id,
        action=action,
        message=message,
    )

    db.session.add(activity)

    return activity