"""Qashqadaryo AG dinamikasi: agq_reports jadvali.

Revision ID: 0008
Revises: 0007
"""
from alembic import op

from app.migrations.helpers import has_table
from app.models import AgqReport

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if not has_table(AgqReport.__tablename__):
        AgqReport.__table__.create(op.get_bind())


def downgrade() -> None:
    if has_table(AgqReport.__tablename__):
        op.drop_table(AgqReport.__tablename__)
