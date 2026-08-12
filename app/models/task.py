from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db


class LeadTask(db.Model):
    __tablename__ = "lead_tasks"

    id = db.Column(db.Integer, primary_key=True)

    lead_id = db.Column(
        db.Integer,
        db.ForeignKey("leads.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    assigned_to_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    title = db.Column(db.String(220), nullable=False)
    description = db.Column(db.Text, nullable=True)

    due_at = db.Column(db.DateTime(timezone=True), nullable=True)
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)

    is_completed = db.Column(db.Boolean, nullable=False, default=False)

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    lead = db.relationship(
        "Lead",
        back_populates="tasks",
    )
    assigned_to = db.relationship(
        "User",
        foreign_keys=[assigned_to_id],
        back_populates="tasks",
    )

    def mark_completed(self) -> None:
        self.is_completed = True
        self.completed_at = datetime.now(timezone.utc)

    def mark_open(self) -> None:
        self.is_completed = False
        self.completed_at = None

    def __repr__(self) -> str:
        return f"<LeadTask {self.id}: {self.title}>"