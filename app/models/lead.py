from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db


class Lead(db.Model):
    __tablename__ = "leads"

    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(db.String(220), nullable=False, index=True)
    description = db.Column(db.Text, nullable=True)

    priority = db.Column(db.String(40), nullable=False, default="normal", index=True)
    budget_amount = db.Column(db.Numeric(12, 2), nullable=True)

    customer_id = db.Column(
        db.Integer,
        db.ForeignKey("customers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status_id = db.Column(
        db.Integer,
        db.ForeignKey("lead_statuses.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    source_id = db.Column(
        db.Integer,
        db.ForeignKey("lead_sources.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    assigned_to_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    due_at = db.Column(db.DateTime(timezone=True), nullable=True)
    closed_at = db.Column(db.DateTime(timezone=True), nullable=True)

    archived_at = db.Column(db.DateTime(timezone=True), nullable=True, index=True)
    archived_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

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

    customer = db.relationship(
        "Customer",
        back_populates="leads",
    )
    status = db.relationship(
        "LeadStatus",
        back_populates="leads",
    )
    source = db.relationship(
        "LeadSource",
        back_populates="leads",
    )
    assigned_to = db.relationship(
        "User",
        foreign_keys=[assigned_to_id],
        back_populates="assigned_leads",
    )
    created_by = db.relationship(
        "User",
        foreign_keys=[created_by_id],
        back_populates="created_leads",
    )
    archived_by = db.relationship(
        "User",
        foreign_keys=[archived_by_id],
    )

    comments = db.relationship(
        "LeadComment",
        back_populates="lead",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    tasks = db.relationship(
        "LeadTask",
        back_populates="lead",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    activity_logs = db.relationship(
        "ActivityLog",
        back_populates="lead",
        lazy="dynamic",
    )
    attachments = db.relationship(
        "LeadAttachment",
        back_populates="lead",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )

    @property
    def is_closed(self) -> bool:
        return self.closed_at is not None

    @property
    def is_archived(self) -> bool:
        return self.archived_at is not None

    def close(self) -> None:
        self.closed_at = datetime.now(timezone.utc)

    def reopen(self) -> None:
        self.closed_at = None

    def sync_closed_state(self, is_final_status: bool) -> None:
        if is_final_status:
            if self.closed_at is None:
                self.close()
            return

        if self.closed_at is not None:
            self.reopen()

    def archive(self, user_id: int | None = None) -> None:
        self.archived_at = datetime.now(timezone.utc)
        self.archived_by_id = user_id

    def restore_from_archive(self) -> None:
        self.archived_at = None
        self.archived_by_id = None

    def __repr__(self) -> str:
        return f"<Lead {self.id}: {self.title}>"