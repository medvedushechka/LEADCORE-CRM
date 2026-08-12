from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db


class LeadStatus(db.Model):
    __tablename__ = "lead_statuses"

    id = db.Column(db.Integer, primary_key=True)

    key = db.Column(db.String(80), nullable=False, unique=True, index=True)
    title = db.Column(db.String(120), nullable=False)
    color = db.Column(db.String(32), nullable=False, default="#6ee7b7")

    sort_order = db.Column(db.Integer, nullable=False, default=100)
    is_final = db.Column(db.Boolean, nullable=False, default=False)

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    leads = db.relationship(
        "Lead",
        back_populates="status",
        lazy="dynamic",
    )

    def __repr__(self) -> str:
        return f"<LeadStatus {self.key}>"