"""Dinamika nomma-nom ro'yxatlari: dyn_list_files (tur bo'yicha oxirgi fayl) va dyn_list_rows (Qashqadaryo qatorlari).
PDF 5-beti (8-jadval) ma'lumoti republic_reports.data["p5"] ichida saqlanadi — sxema o'zgarmaydi.

Revision ID: 0021
Revises: 0020
"""
from alembic import op

from app.migrations.helpers import has_table
from app.models import DynListFile, DynListRow

revision = "0021"
down_revision = "0020"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    for m in (DynListFile, DynListRow):
        if not has_table(m.__tablename__):
            m.__table__.create(bind)


def downgrade() -> None:
    for m in (DynListRow, DynListFile):
        if has_table(m.__tablename__):
            op.drop_table(m.__tablename__)
