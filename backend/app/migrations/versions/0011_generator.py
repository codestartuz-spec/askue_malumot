"""Generatsiya bo'limi: gen_runs, gen_files.

Revision ID: 0011
Revises: 0010
"""
from alembic import op

from app.migrations.helpers import has_table
from app.models import GenFile, GenRun

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None

_ORDER = (GenRun, GenFile)


def upgrade() -> None:
    for m in _ORDER:
        if not has_table(m.__tablename__):
            m.__table__.create(op.get_bind())


def downgrade() -> None:
    for m in reversed(_ORDER):
        if has_table(m.__tablename__):
            op.drop_table(m.__tablename__)
