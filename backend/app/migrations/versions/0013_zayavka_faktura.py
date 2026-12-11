"""Zayavkalar v2: bitta zayavkada bir nechta operator (zv_req_lines), faqat to'liq berish, hisob varaq faktura,
imzolangan faktura (PDF), bo'lim sozlamalari (zv_settings). Eski zayavkalar yangi tuzilmaga o'tkaziladi.

Revision ID: 0013
Revises: 0012
"""
import sqlalchemy as sa
from alembic import op

from app.migrations.helpers import add_column, add_index, has_table
from app.models import ZvReqLine, ZvSetting

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None

_COLS = (
    sa.Column("issued_at", sa.DateTime(), nullable=True),
    sa.Column("issued_by", sa.String(64), nullable=True),
    sa.Column("giver_name", sa.String(150), nullable=True),
    sa.Column("taker_name", sa.String(150), nullable=True),
    sa.Column("faktura_no", sa.Integer(), nullable=True),
    sa.Column("faktura_path", sa.String(300), nullable=True),
    sa.Column("signed_path", sa.String(300), nullable=True),
    sa.Column("signed_by", sa.String(64), nullable=True),
    sa.Column("signed_at", sa.DateTime(), nullable=True),
)


def upgrade() -> None:
    bind = op.get_bind()
    for m in (ZvReqLine, ZvSetting):
        if not has_table(m.__tablename__):
            m.__table__.create(bind)
    for c in _COLS:
        add_column("zv_requests", c)
    insp = sa.inspect(bind)
    uniq = {tuple(u["column_names"]) for u in insp.get_unique_constraints("zv_requests")} | \
        {tuple(i["column_names"]) for i in insp.get_indexes("zv_requests") if i.get("unique")}
    if ("faktura_no",) not in uniq:
        op.create_unique_constraint("faktura_no", "zv_requests", ["faktura_no"])
    add_index("ix_zv_req_lines_request_id", "zv_req_lines", ["request_id"])

    # eski (v1) zayavkalar: har biri bitta operator qatori bo'ladi; qisman berilgan/yopilganlari berilgan soniga tenglanadi
    rows = bind.execute(sa.text("SELECT r.id, r.oper, r.qty, r.issued, r.status, r.created_by, "
                                "(SELECT MAX(s.issued_at) FROM zv_sims s WHERE s.request_id = r.id), "
                                "(SELECT MAX(s.issued_by) FROM zv_sims s WHERE s.request_id = r.id) "
                                "FROM zv_requests r WHERE NOT EXISTS (SELECT 1 FROM zv_req_lines l WHERE l.request_id = r.id)")).all()
    for rid, oper, qty, issued, st, _by, iat, iby in rows:
        if not oper:
            continue
        line_qty = qty
        if st in ("partial", "closed", "done") and issued:
            line_qty, st = issued, "sign"
        elif st in ("partial", "closed"):          # berilmagan holda yopilgan — bekor
            st = "cancel"
        bind.execute(sa.text("INSERT INTO zv_req_lines (request_id, oper, qty, orig_qty, issued) VALUES (:r, :o, :q, :oq, :i)"),
                     {"r": rid, "o": oper, "q": line_qty, "oq": qty, "i": issued or 0})
        bind.execute(sa.text("UPDATE zv_requests SET qty = :q, status = :s, issued_at = COALESCE(issued_at, :ia), "
                             "issued_by = COALESCE(issued_by, :ib) WHERE id = :r"),
                     {"q": line_qty, "s": st, "ia": iat if st == "sign" else None, "ib": iby if st == "sign" else None, "r": rid})


def downgrade() -> None:
    for m in (ZvSetting, ZvReqLine):
        if has_table(m.__tablename__):
            op.drop_table(m.__tablename__)
