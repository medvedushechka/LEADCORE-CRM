from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db


class Customer(db.Model):
    __tablename__ = "customers"

    id = db.Column(db.Integer, primary_key=True)

    full_name = db.Column(db.String(160), nullable=False, index=True)
    phone = db.Column(db.String(60), nullable=True, index=True)
    email = db.Column(db.String(180), nullable=True, index=True)

    company_name = db.Column(db.String(180), nullable=True, index=True)
    position = db.Column(db.String(120), nullable=True)

    notes = db.Column(db.Text, nullable=True)

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    leads = db.relationship(
        "Lead",
        back_populates="customer",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )

    def display_name(self) -> str:
        if self.company_name:
            return f"{self.full_name} · {self.company_name}"

        return self.full_name

    def __repr__(self) -> str:
        return f"<Customer {self.full_name}>"