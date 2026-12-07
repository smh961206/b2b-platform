"""one current identity per partner

Revision ID: f91a7c2d4e10
Revises: e46c99f410aa
Create Date: 2026-12-07 19:20:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f91a7c2d4e10"
down_revision: str | None = "e46c99f410aa"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "uq_current_relationship_partner",
        "relationships",
        ["merchant_org_id", "partner_org_id"],
        unique=True,
        sqlite_where=sa.text("status != 'ARCHIVED'"),
        postgresql_where=sa.text("status != 'ARCHIVED'"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_current_relationship_partner",
        table_name="relationships",
        sqlite_where=sa.text("status != 'ARCHIVED'"),
        postgresql_where=sa.text("status != 'ARCHIVED'"),
    )
