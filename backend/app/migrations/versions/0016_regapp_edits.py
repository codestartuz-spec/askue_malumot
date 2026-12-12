"""Arizani ko'rib chiquvchi tahrirlashi: reg_apps.edits — o'zgarishlar tarixi (JSON: kim, qachon, eski → yangi).

Revision ID: 0016
Revises: 0015
"""
import sqlalchemy as sa

from app.migrations.helpers import add_column

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    add_column("reg_apps", sa.Column("edits", sa.Text(), nullable=True))


def downgrade() -> None:
    pass
