"""Добавление полей архивации заявок

Идентификатор ревизии: a57e573881b2
Предыдущая ревизия: fed28cd58c8f
Дата создания: 2026-04-28

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "a57e573881b2"
down_revision = "fed28cd58c8f"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("leads", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "archived_at",
                sa.DateTime(timezone=True),
                nullable=True,
            )
        )

        batch_op.add_column(
            sa.Column(
                "archived_by_id",
                sa.Integer(),
                nullable=True,
            )
        )

        batch_op.create_index(
            "ix_leads_archived_at",
            ["archived_at"],
            unique=False,
        )

        batch_op.create_index(
            "ix_leads_archived_by_id",
            ["archived_by_id"],
            unique=False,
        )

        batch_op.create_foreign_key(
            "fk_leads_archived_by_id_users",
            "users",
            ["archived_by_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    with op.batch_alter_table("leads", schema=None) as batch_op:
        batch_op.drop_constraint(
            "fk_leads_archived_by_id_users",
            type_="foreignkey",
        )

        batch_op.drop_index("ix_leads_archived_by_id")
        batch_op.drop_index("ix_leads_archived_at")

        batch_op.drop_column("archived_by_id")
        batch_op.drop_column("archived_at")