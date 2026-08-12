"""Добавление вложений к заявкам

Идентификатор ревизии: fed28cd58c8f
Предыдущая ревизия: d2f1d5da226a
Дата создания: 2026-04-28 11:54:17.816012

"""
from alembic import op
import sqlalchemy as sa


# Идентификаторы ревизии Alembic.
revision = 'fed28cd58c8f'
down_revision = 'd2f1d5da226a'
branch_labels = None
depends_on = None


def upgrade():
    # Операции миграции, сгенерированные Alembic.
    op.create_table('lead_attachments',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('lead_id', sa.Integer(), nullable=False),
    sa.Column('uploaded_by_id', sa.Integer(), nullable=True),
    sa.Column('original_filename', sa.String(length=255), nullable=False),
    sa.Column('stored_filename', sa.String(length=255), nullable=False),
    sa.Column('storage_path', sa.String(length=500), nullable=False),
    sa.Column('mime_type', sa.String(length=180), nullable=True),
    sa.Column('size_bytes', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['lead_id'], ['leads.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['uploaded_by_id'], ['users.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('lead_attachments', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_lead_attachments_created_at'), ['created_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_lead_attachments_lead_id'), ['lead_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_lead_attachments_uploaded_by_id'), ['uploaded_by_id'], unique=False)

    # Конец операций миграции Alembic.


def downgrade():
    # Операции миграции, сгенерированные Alembic.
    with op.batch_alter_table('lead_attachments', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_lead_attachments_uploaded_by_id'))
        batch_op.drop_index(batch_op.f('ix_lead_attachments_lead_id'))
        batch_op.drop_index(batch_op.f('ix_lead_attachments_created_at'))

    op.drop_table('lead_attachments')
    # Конец операций миграции Alembic.
