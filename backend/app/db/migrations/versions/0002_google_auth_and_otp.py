"""add google auth and email verification fields to users

Revision ID: 0002_google_auth_and_otp
Revises: 0001_initial_schema
Create Date: 2026-12-09 21:25:00.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_google_auth_and_otp"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column("password_hash", existing_type=sa.Text(), nullable=True)
        batch_op.add_column(
            sa.Column("auth_provider", sa.String(length=20), server_default="local", nullable=False)
        )
        batch_op.add_column(sa.Column("google_sub", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("avatar_url", sa.Text(), nullable=True))
        batch_op.add_column(
            sa.Column("email_verified", sa.Boolean(), server_default=sa.text("false"), nullable=False)
        )
        batch_op.create_index("ix_users_google_sub", ["google_sub"], unique=True)


def downgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_index("ix_users_google_sub")
        batch_op.drop_column("email_verified")
        batch_op.drop_column("avatar_url")
        batch_op.drop_column("google_sub")
        batch_op.drop_column("auth_provider")
        batch_op.alter_column("password_hash", existing_type=sa.Text(), nullable=False)
