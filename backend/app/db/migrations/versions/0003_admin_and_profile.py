"""add admin role, account active status, and creator profile fields to users

Revision ID: 0003_admin_and_profile
Revises: 0002_google_auth_and_otp
Create Date: 2026-12-10 12:30:00.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_admin_and_profile"
down_revision: str | None = "0002_google_auth_and_otp"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(
            sa.Column("is_admin", sa.Boolean(), server_default=sa.text("false"), nullable=False)
        )
        batch_op.add_column(
            sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False)
        )
        batch_op.add_column(sa.Column("phone", sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column("upi_id", sa.String(length=120), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("upi_id")
        batch_op.drop_column("phone")
        batch_op.drop_column("is_active")
        batch_op.drop_column("is_admin")
