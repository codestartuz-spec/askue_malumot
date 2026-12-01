"""Yo'qotishlar bo'limi: loss_months, loss_rows, loss_history, loss_settings.

Revision ID: 0006
Revises: 0005
"""
from alembic import op

from app.migrations.helpers import has_table
from app.models import LossHistory, LossMonth, LossRow, LossSetting

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

_ORDER = (LossMonth, LossRow, LossHistory, LossSetting)


def upgrade() -> None:
    for m in _ORDER:
        if not has_table(m.__tablename__):
            m.__table__.create(op.get_bind())


def downgrade() -> None:
    for m in reversed(_ORDER):
        if has_table(m.__tablename__):
            op.drop_table(m.__tablename__)
