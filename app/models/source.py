from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db


class LeadSource(db.Model):
    __tablename__ = "lead_sources"

    id = db.Column(db.Integer, primary_key=True)

    key = db.Column(db.String(80), nullable=False, unique=True, index=True)
    title = db.Column(db.String(120), nullable=False)
    color = db.Column(db.String(32), nullable=False, default="#60a5fa")

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    leads = db.relationship(
        "Lead",
        back_populates="source",
        lazy="dynamic",
    )

    def __repr__(self) -> str:
        return f"<LeadSource {self.key}>"