"""Aloqa operatorlari bo'limi: op_uploads, op_devices, op_snapshots.

Revision ID: 0010
Revises: 0009
"""
from alembic import op

from app.migrations.helpers import has_table
from app.models import OpDevice, OpSnapshot, OpUpload

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

_ORDER = (OpUpload, OpDevice, OpSnapshot)


def upgrade() -> None:
    for m in _ORDER:
        if not has_table(m.__tablename__):
            m.__table__.create(op.get_bind())


def downgrade() -> None:
    for m in reversed(_ORDER):
        if has_table(m.__tablename__):
            op.drop_table(m.__tablename__)
