"""Ro'yxatdan o'tish: telefon Telegram'da mos kelgach bot 5 xonali tasdiqlash kodi yuboradi, xodim uni formaga kiritadi.
reg_apps: phone_ok_at (bot raqamni tasdiqladi), code_hash, code_at, code_tries, code_sends.

Revision ID: 0019
Revises: 0018
"""
import sqlalchemy as sa

from app.migrations.helpers import add_column

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    add_column("reg_apps", sa.Column("phone_ok_at", sa.DateTime(), nullable=True))
    add_column("reg_apps", sa.Column("code_hash", sa.String(64), nullable=True))
    add_column("reg_apps", sa.Column("code_at", sa.DateTime(), nullable=True))
    add_column("reg_apps", sa.Column("code_tries", sa.Integer(), nullable=False, server_default="0"))
    add_column("reg_apps", sa.Column("code_sends", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    pass
