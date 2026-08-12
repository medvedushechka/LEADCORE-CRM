from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db


class LeadAttachment(db.Model):
    __tablename__ = "lead_attachments"

    id = db.Column(db.Integer, primary_key=True)

    lead_id = db.Column(
        db.Integer,
        db.ForeignKey("leads.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    uploaded_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False)
    storage_path = db.Column(db.String(500), nullable=False)

    mime_type = db.Column(db.String(180), nullable=True)
    size_bytes = db.Column(db.Integer, nullable=False, default=0)

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    lead = db.relationship(
        "Lead",
        back_populates="attachments",
    )

    uploaded_by = db.relationship(
        "User",
        foreign_keys=[uploaded_by_id],
    )

    @property
    def size_label(self) -> str:
        size = self.size_bytes or 0

        if size >= 1024 * 1024:
            return f"{size / (1024 * 1024):.1f} MB"

        if size >= 1024:
            return f"{size / 1024:.1f} KB"

        return f"{size} B"

    def __repr__(self) -> str:
        return f"<LeadAttachment {self.original_filename}>"