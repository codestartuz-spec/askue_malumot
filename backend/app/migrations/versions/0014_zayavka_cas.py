"""Zayavkalar: CAS tekshiruvi — CAS «Online Device Monitoring» fayllari (konsentrator / GPRS hisoblagich) va
SIM kartalarning CAS holati (zv_sims.cas_state / cas_warn / cas_note). Aloqa operatorlari jadvallariga tegilmaydi.

Revision ID: 0014
Revises: 0013
"""
import sqlalchemy as sa
from alembic import op

from app.migrations.helpers import add_column, add_index, has_table
from app.models import ZvCasDevice, ZvCasUpload

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None

_COLS = (
    sa.Column("cas_state", sa.String(4), nullable=True),
    sa.Column("cas_warn", sa.String(40), nullable=True),
    sa.Column("cas_note", sa.String(300), nullable=True),
)


def upgrade() -> None:
    bind = op.get_bind()
    for m in (ZvCasUpload, ZvCasDevice):
        if not has_table(m.__tablename__):
            m.__table__.create(bind)
    for c in _COLS:
        add_column("zv_sims", c)
    add_index("ix_zv_sim_cas", "zv_sims", ["cas_state"])


def downgrade() -> None:
    for m in (ZvCasDevice, ZvCasUpload):
        if has_table(m.__tablename__):
            op.drop_table(m.__tablename__)
