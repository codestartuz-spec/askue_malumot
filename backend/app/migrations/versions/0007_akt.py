"""Elektron aktlar bo'limi: akt_districts, akt_uploads, akt_acts, akt_snapshots, akt_user_scope.

Revision ID: 0007
Revises: 0006
"""
from alembic import op

from app.migrations.helpers import has_table
from app.models import AktAct, AktDistrict, AktSnapshot, AktUpload, AktUserScope

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

_ORDER = (AktDistrict, AktUpload, AktAct, AktSnapshot, AktUserScope)


def upgrade() -> None:
    for m in _ORDER:
        if not has_table(m.__tablename__):
            m.__table__.create(op.get_bind())


def downgrade() -> None:
    for m in reversed(_ORDER):
        if has_table(m.__tablename__):
            op.drop_table(m.__tablename__)
