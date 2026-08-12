"""${message}

Идентификатор ревизии: ${up_revision}
Предыдущая ревизия: ${down_revision | comma,n}
Дата создания: ${create_date}

"""
from alembic import op
import sqlalchemy as sa
${imports if imports else ""}

# Идентификаторы ревизии Alembic.
revision = ${repr(up_revision)}
down_revision = ${repr(down_revision)}
branch_labels = ${repr(branch_labels)}
depends_on = ${repr(depends_on)}


def upgrade():
    ${upgrades if upgrades else "pass"}


def downgrade():
    ${downgrades if downgrades else "pass"}
