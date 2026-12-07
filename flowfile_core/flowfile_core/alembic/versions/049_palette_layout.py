"""The shared node-palette layout.

One row holds the arrangement an admin saved for everyone: the order of the
palette's groups, the order of the operators inside each group, and any operator
moved to another group. A personal arrangement kept in the browser still wins;
this row is what a fresh browser starts from.

Revision ID: 049
Revises: 048
Create Date: 2026-12-05
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect

revision: str = "049"
down_revision: str | None = "048"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _has_table(table: str) -> bool:
    return inspect(op.get_bind()).has_table(table)


def upgrade() -> None:
    if not _has_table("palette_layout"):
        op.create_table(
            "palette_layout",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("layout", sa.Text(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        )


def downgrade() -> None:
    if _has_table("palette_layout"):
        op.drop_table("palette_layout")
