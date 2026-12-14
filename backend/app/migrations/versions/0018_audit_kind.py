"""Harakatlar jurnali turlari: audit.kind (amal | sahifa | yuklash) va qurilma (device_id, device).
Eski yozuvlar «amal» bo'lib qoladi.

Revision ID: 0018
Revises: 0017
"""
import sqlalchemy as sa

from app.migrations.helpers import add_column, add_index

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None


def upgrade() -> None:
    add_column("audit", sa.Column("kind", sa.String(10), nullable=False, server_default="amal"))
    add_column("audit", sa.Column("device_id", sa.Integer(), nullable=True))
    add_column("audit", sa.Column("device", sa.String(120), nullable=False, server_default=""))
    add_index("ix_audit_user_kind", "audit", ["username", "kind", "created_at"])
    add_index("ix_audit_kind_created", "audit", ["kind", "created_at"])


def downgrade() -> None:
    pass
