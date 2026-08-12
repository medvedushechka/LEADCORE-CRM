from __future__ import annotations

from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db, login_manager


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(180), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)

    role = db.Column(db.String(40), nullable=False, default="manager")
    active = db.Column(db.Boolean, nullable=False, default=True)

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

    assigned_leads = db.relationship(
        "Lead",
        foreign_keys="Lead.assigned_to_id",
        back_populates="assigned_to",
        lazy="dynamic",
    )

    created_leads = db.relationship(
        "Lead",
        foreign_keys="Lead.created_by_id",
        back_populates="created_by",
        lazy="dynamic",
    )

    comments = db.relationship(
        "LeadComment",
        back_populates="user",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )

    tasks = db.relationship(
        "LeadTask",
        foreign_keys="LeadTask.assigned_to_id",
        back_populates="assigned_to",
        lazy="dynamic",
    )

    activity_logs = db.relationship(
        "ActivityLog",
        back_populates="user",
        lazy="dynamic",
    )

    @property
    def is_active(self) -> bool:
        return bool(self.active)

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def __repr__(self) -> str:
        return f"<User {self.email}>"


@login_manager.user_loader
def load_user(user_id: str):
    if not user_id or not user_id.isdigit():
        return None

    return db.session.get(User, int(user_id))