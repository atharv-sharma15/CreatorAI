"""add per-creator email sender (gmail oauth & personal smtp) columns to users

Revision ID: 0004_creator_email_sender
Revises: 0003_admin_and_profile
Create Date: 2026-12-12 15:00:00.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_creator_email_sender"
down_revision: str | None = "0003_admin_and_profile"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(sa.Column("gmail_refresh_token_enc", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("gmail_connected_email", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("custom_smtp_host", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("custom_smtp_port", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("custom_smtp_user", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("custom_smtp_password_enc", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("custom_smtp_password_enc")
        batch_op.drop_column("custom_smtp_user")
        batch_op.drop_column("custom_smtp_port")
        batch_op.drop_column("custom_smtp_host")
        batch_op.drop_column("gmail_connected_email")
        batch_op.drop_column("gmail_refresh_token_enc")
