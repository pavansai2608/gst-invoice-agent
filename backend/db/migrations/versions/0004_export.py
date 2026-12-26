"""when an approved invoice was written to the sheet"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    op.add_column("invoices", sa.Column("exported_at", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("invoices", "exported_at")
