from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db


class LeadComment(db.Model):
    __tablename__ = "lead_comments"

    id = db.Column(db.Integer, primary_key=True)

    lead_id = db.Column(
        db.Integer,
        db.ForeignKey("leads.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    body = db.Column(db.Text, nullable=False)

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    lead = db.relationship(
        "Lead",
        back_populates="comments",
    )
    user = db.relationship(
        "User",
        back_populates="comments",
    )

    def __repr__(self) -> str:
        return f"<LeadComment {self.id}>"