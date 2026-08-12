from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db


class ActivityLog(db.Model):
    __tablename__ = "activity_logs"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    lead_id = db.Column(
        db.Integer,
        db.ForeignKey("leads.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    entity_type = db.Column(db.String(80), nullable=True, index=True)
    entity_id = db.Column(db.Integer, nullable=True, index=True)

    action = db.Column(db.String(120), nullable=False, index=True)
    message = db.Column(db.Text, nullable=True)

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    user = db.relationship(
        "User",
        back_populates="activity_logs",
    )
    lead = db.relationship(
        "Lead",
        back_populates="activity_logs",
    )

    def __repr__(self) -> str:
        return f"<ActivityLog {self.action}>"