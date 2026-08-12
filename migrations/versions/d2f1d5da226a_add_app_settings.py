"""Добавление настроек приложения

Идентификатор ревизии: d2f1d5da226a
Предыдущая ревизия: c7d55cb5d72b
Дата создания: 2026-04-28 11:06:46.544888

"""
from alembic import op
import sqlalchemy as sa


# Идентификаторы ревизии Alembic.
revision = 'd2f1d5da226a'
down_revision = 'c7d55cb5d72b'
branch_labels = None
depends_on = None


def upgrade():
    # Операции миграции, сгенерированные Alembic.
    op.create_table('app_settings',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('crm_name', sa.String(length=120), nullable=False),
    sa.Column('company_name', sa.String(length=180), nullable=False),
    sa.Column('company_tagline', sa.String(length=240), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    # Конец операций миграции Alembic.


def downgrade():
    # Операции миграции, сгенерированные Alembic.
    op.drop_table('app_settings')
    # Конец операций миграции Alembic.
