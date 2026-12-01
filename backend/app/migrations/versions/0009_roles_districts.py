"""Rollar va yagona tumanlar ro'yxati: users.role/district_mode, districts, district_keys, user_districts.

Revision ID: 0009
Revises: 0008
"""
import sqlalchemy as sa
from alembic import op

from app.migrations.helpers import add_column, has_table
from app.models import District, DistrictKey, UserDistrict

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    add_column("users", sa.Column("role", sa.String(10), nullable=False, server_default="admin"))
    add_column("users", sa.Column("district_mode", sa.String(10), nullable=False, server_default="all"))
    for m in (District, DistrictKey, UserDistrict):
        if not has_table(m.__tablename__):
            m.__table__.create(op.get_bind())


def downgrade() -> None:
    for m in (UserDistrict, DistrictKey, District):
        if has_table(m.__tablename__):
            op.drop_table(m.__tablename__)
