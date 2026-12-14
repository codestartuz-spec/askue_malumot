"""Mehmon roli: users.expires_at (muddat tugagach avtomatik bloklanadi) va «Mehmon» tizim lavozimi
(faqat ko'rish: R-Dinamika, Dinamika, R-AG, CAS Dinamika, Xarita).

Revision ID: 0020
Revises: 0019
"""
import json
from datetime import datetime

import sqlalchemy as sa
from alembic import op

from app.migrations.helpers import add_column

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    add_column("users", sa.Column("expires_at", sa.DateTime(), nullable=True))
    from app.perms import GUEST_ALLOWED, PERM_CODES
    bind = op.get_bind()
    if not bind.execute(sa.text("SELECT COUNT(*) FROM positions WHERE `key`='mehmon'")).scalar():
        now = datetime.now()
        bind.execute(sa.text("INSERT INTO positions (`key`,name,kind,scope,perms,seen,note,sort,created_at,updated_at,updated_by) "
                             "VALUES ('mehmon','Mehmon','system','mehmon',:p,:s,'',4,:t,:t,'tizim')"),
                     {"p": json.dumps(sorted(GUEST_ALLOWED)), "s": json.dumps(sorted(PERM_CODES)), "t": now})


def downgrade() -> None:
    pass
