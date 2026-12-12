"""Ro'yxatdan o'tish arizalari (reg_apps), foydalanish shartlari (terms_versions, terms_log), bot guruhlari
(tg_groups, tg_group_members); users.tabel/must_change_pw/terms_ver, tg_users.phone/blocked/first_seen.
Shartlarning 1-versiyasi (boshlang'ich matn) yoziladi.

Revision ID: 0015
Revises: 0014
"""
from datetime import datetime

import sqlalchemy as sa
from alembic import op

from app.migrations.helpers import add_column, add_index, has_table
from app.models import RegApp, TermsLog, TermsVersion, TgGroup, TgGroupMember

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    for m in (RegApp, TermsVersion, TermsLog, TgGroup, TgGroupMember):
        if not has_table(m.__tablename__):
            m.__table__.create(bind)
    add_column("users", sa.Column("tabel", sa.String(20), nullable=True))
    add_column("users", sa.Column("must_change_pw", sa.Boolean(), nullable=False, server_default="0"))
    add_column("users", sa.Column("terms_ver", sa.Integer(), nullable=False, server_default="0"))
    add_index("ix_users_tabel", "users", ["tabel"])
    add_column("tg_users", sa.Column("phone", sa.String(20), nullable=True))
    add_column("tg_users", sa.Column("blocked", sa.Boolean(), nullable=False, server_default="0"))
    add_column("tg_users", sa.Column("first_seen", sa.DateTime(), nullable=True))
    from app.services.terms import DEFAULT_BODY, DEFAULT_TITLE
    if not bind.execute(sa.text("SELECT COUNT(*) FROM terms_versions")).scalar():
        bind.execute(sa.text("INSERT INTO terms_versions (version,title,body,minor,note,created_by,created_at) "
                             "VALUES (1,:t,:b,0,'Boshlang''ich matn','tizim',:n)"),
                     {"t": DEFAULT_TITLE, "b": DEFAULT_BODY, "n": datetime.now()})


def downgrade() -> None:
    for m in (TgGroupMember, TgGroup, TermsLog, TermsVersion, RegApp):
        if has_table(m.__tablename__):
            op.drop_table(m.__tablename__)
