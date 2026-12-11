"""Zayavkalar (SIM kartalar) bo'limi: zv_requests, zv_receipts, zv_sims, zv_events.

Revision ID: 0012
Revises: 0011
"""
from alembic import op

from app.migrations.helpers import has_table
from app.models import ZvEvent, ZvReceipt, ZvRequest, ZvSim

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

_ORDER = (ZvRequest, ZvReceipt, ZvSim, ZvEvent)


def upgrade() -> None:
    for m in _ORDER:
        if not has_table(m.__tablename__):
            m.__table__.create(op.get_bind())


def downgrade() -> None:
    for m in reversed(_ORDER):
        if has_table(m.__tablename__):
            op.drop_table(m.__tablename__)
