"""Lavozimlar (positions) va ruxsatlar jurnali (perm_log); users.position_id / perm_add / perm_del.
Tizim lavozimlari (Rahbar, Tuman rahbari, Tuman muhandisi) hozirgi ruxsatlari bilan, bo'lim lavozimlari
(ASKUE, ORK, Noqonuniy) bo'sh yaratiladi — hech kimning ruxsati o'zgarmaydi.

Revision ID: 0017
Revises: 0016
"""
import json
from datetime import datetime

import sqlalchemy as sa
from alembic import op

from app.migrations.helpers import add_column, add_index, has_table
from app.models import PermLog, Position

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    for m in (Position, PermLog):
        if not has_table(m.__tablename__):
            m.__table__.create(bind)
    add_column("users", sa.Column("position_id", sa.Integer(), nullable=True))
    add_column("users", sa.Column("perm_add", sa.JSON(), nullable=True))
    add_column("users", sa.Column("perm_del", sa.JSON(), nullable=True))
    add_index("ix_users_position_id", "users", ["position_id"])
    from app.perms import PERM_CODES, SYSTEM_POSITIONS, default_codes
    allc = json.dumps(sorted(PERM_CODES))
    now = datetime.now()
    rows = [(k, t, "system", sc, sorted(default_codes(k)), i) for i, (k, t, sc) in enumerate(SYSTEM_POSITIONS, 1)]
    rows += [(k, t, "bolim", "viloyat", [], 10 + i) for i, (k, t) in enumerate(
        [("askue", "ASKUE bo'limi"), ("ork", "ORK (Yo'qotishlar) bo'limi"), ("noqonuniy", "Noqonuniy (Aktlar) bo'limi")])]
    for key, name, kind, scope, perms, sort in rows:
        if not bind.execute(sa.text("SELECT COUNT(*) FROM positions WHERE `key`=:k"), {"k": key}).scalar():
            bind.execute(sa.text("INSERT INTO positions (`key`,name,kind,scope,perms,seen,note,sort,created_at,updated_at,updated_by) "
                                 "VALUES (:k,:n,:kd,:sc,:p,:s,'',:o,:t,:t,'tizim')"),
                         {"k": key, "n": name, "kd": kind, "sc": scope, "p": json.dumps(perms), "s": allc, "o": sort, "t": now})


def downgrade() -> None:
    pass
