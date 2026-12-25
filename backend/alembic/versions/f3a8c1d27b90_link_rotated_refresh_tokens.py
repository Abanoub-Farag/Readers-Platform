"""link rotated refresh tokens

Revision ID: f3a8c1d27b90
Revises: e61324dfdaff
Create Date: 2026-12-25 15:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f3a8c1d27b90"
down_revision: str | Sequence[str] | None = "e61324dfdaff"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "refresh_token", sa.Column("replaced_by_id", sa.Integer(), nullable=True)
    )
    op.create_index("ix_refresh_token_user_id", "refresh_token", ["user_id"])
    op.create_foreign_key(
        "fk_refresh_token_replaced_by_id",
        "refresh_token",
        "refresh_token",
        ["replaced_by_id"],
        ["id"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_refresh_token_replaced_by_id", "refresh_token", type_="foreignkey"
    )
    op.drop_index("ix_refresh_token_user_id", table_name="refresh_token")
    op.drop_column("refresh_token", "replaced_by_id")
