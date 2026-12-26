"""validation results and duplicate protection"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    op.add_column("invoices", sa.Column("issues", sa.JSON))
    op.add_column("invoices", sa.Column("confidence", sa.JSON))
    op.add_column("invoices", sa.Column("dedupe_key", sa.String(200)))
    op.create_index("ix_invoices_dedupe_key", "invoices", ["dedupe_key"])
    op.create_index(
        "uq_invoices_approved_dedupe",
        "invoices",
        ["dedupe_key"],
        unique=True,
        postgresql_where=sa.text("status = 'approved'"),
        sqlite_where=sa.text("status = 'approved'"),
    )


def downgrade() -> None:
    op.drop_index("uq_invoices_approved_dedupe", "invoices")
    op.drop_index("ix_invoices_dedupe_key", "invoices")
    for column in ("dedupe_key", "confidence", "issues"):
        op.drop_column("invoices", column)
