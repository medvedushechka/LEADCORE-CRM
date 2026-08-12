from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db


class AppSettings(db.Model):
    __tablename__ = "app_settings"

    id = db.Column(db.Integer, primary_key=True)

    crm_name = db.Column(db.String(120), nullable=False, default="LeadCore CRM")
    company_name = db.Column(db.String(180), nullable=False, default="Demo Company")
    company_tagline = db.Column(
        db.String(240),
        nullable=True,
        default="Система управления заявками и клиентами.",
    )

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

    @classmethod
    def get_current(cls) -> "AppSettings":
        settings = cls.query.order_by(cls.id.asc()).first()

        if settings:
            return settings

        settings = cls()
        db.session.add(settings)
        db.session.commit()

        return settings

    def __repr__(self) -> str:
        return f"<AppSettings {self.company_name}>"