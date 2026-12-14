"""Lavozimlar va ularning umumiy ruxsatlari. Ko'rish — `users.manage` (xodim yaratishda lavozim tanlash uchun);
lavozim qo'shish, ruxsatlarini o'zgartirish, o'chirish va ruxsatlar jurnali — faqat sadmin."""
import io
import re
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import log, need, sadmin_only
from ..models import PermLog, Position, User
from ..perms import GUEST_ALLOWED, PERM_CODES, TUMAN_ALLOWED, clear_position_cache, effective_codes
from ..services import positions as P

router = APIRouter(prefix="/positions", tags=["positions"])
ACTIONS = {"create": "Yaratildi", "rename": "Nomi o'zgardi", "delete": "O'chirildi", "perms": "Ruxsatlar",
           "exception": "Alohida istisno", "role": "Lavozim / rol", "districts": "Tumanlar"}


class PosIn(BaseModel):
    name: str
    note: str = ""


class PosPatch(BaseModel):
    name: str | None = None
    note: str | None = None
    perms: list[str] | None = None


def _out(p: Position, counts: dict) -> dict:
    allowed = P.allowed_for(p.scope)
    return {"id": p.id, "key": p.key, "name": p.name, "kind": p.kind, "scope": p.scope, "note": p.note or "",
            "perms": sorted(set(p.perms or []) & allowed), "sort": p.sort,
            "new": sorted((PERM_CODES - set(p.seen or [])) & allowed),
            "users": counts.get(("id", p.id) if p.kind == "bolim" else ("key", p.key), 0),
            "updated_at": p.updated_at.isoformat() if p.updated_at else None, "updated_by": p.updated_by or ""}


def _get(db: Session, pid: int) -> Position:
    p = db.get(Position, pid)
    if not p:
        raise HTTPException(404, "Lavozim topilmadi")
    return p


@router.get("")
def list_positions(me: User = Depends(need("users.manage")), db: Session = Depends(get_db)):
    counts = P.users_count(db)
    items = [_out(p, counts) for p in db.scalars(select(Position).order_by(Position.sort, Position.id))]
    return {"items": items, "tuman_allowed": sorted(TUMAN_ALLOWED), "guest_allowed": sorted(GUEST_ALLOWED), "actions": ACTIONS}


@router.post("")
def create_position(body: PosIn, me: User = Depends(sadmin_only), db: Session = Depends(get_db)):
    name = re.sub(r"\s+", " ", body.name).strip()[:100]
    if len(name) < 2:
        raise HTTPException(400, "Bo'lim nomini kiriting")
    if db.scalar(select(Position.id).where(func.lower(Position.name) == name.lower())):
        raise HTTPException(400, "Bunday nomli lavozim mavjud")
    n = (db.scalar(select(func.max(Position.id))) or 0) + 1
    while db.scalar(select(Position.id).where(Position.key == f"bolim{n}")):
        n += 1
    sort = (db.scalar(select(func.max(Position.sort))) or 10) + 1
    p = Position(key=f"bolim{n}", name=name, kind="bolim", scope="viloyat", perms=[], seen=sorted(PERM_CODES),
                 note=body.note.strip()[:300], sort=sort, updated_by=me.username)
    db.add(p)
    db.flush()
    P.plog(db, me.username, "position", p.id, name, "create", after=name)
    log(db, me.username, "lavozim_qo'shildi", name)
    db.commit()
    return _out(p, {})


@router.post("/{pid}/preview")
def preview(pid: int, body: PosPatch, me: User = Depends(sadmin_only), db: Session = Depends(get_db)):
    """Saqlashdan oldin: qaysi ruxsatlar qo'shiladi / olinadi (bog'liqlar bilan) va nechta xodimga ta'sir qiladi."""
    p = _get(db, pid)
    new = set(P.clean_codes(body.perms or [], p.scope))
    old = set(p.perms or [])
    users = P.users_of(db, p) if new != old else []
    return {"perms": sorted(new), "added": sorted(new - old), "removed": sorted(old - new), "users": len(users),
            "names": [u.full_name or u.username for u in users[:30]]}


@router.patch("/{pid}")
def patch_position(pid: int, body: PosPatch, me: User = Depends(sadmin_only), db: Session = Depends(get_db)):
    p = _get(db, pid)
    if body.name is not None:
        name = re.sub(r"\s+", " ", body.name).strip()[:100]
        if len(name) < 2:
            raise HTTPException(400, "Nomni kiriting")
        if name != p.name:
            if db.scalar(select(Position.id).where(func.lower(Position.name) == name.lower(), Position.id != p.id)):
                raise HTTPException(400, "Bunday nomli lavozim mavjud")
            P.plog(db, me.username, "position", p.id, name, "rename", before=p.name, after=name)
            p.name = name
    if body.note is not None:
        p.note = body.note.strip()[:300]
    msg = ""
    if body.perms is not None:
        new = set(P.clean_codes(body.perms, p.scope))
        old = set(p.perms or [])
        if new != old:
            n = len(P.users_of(db, p))
            P.plog(db, me.username, "position", p.id, p.name, "perms", added=new - old, removed=old - new,
                   before=f"{len(old)} ta ruxsat", after=f"{len(new)} ta ruxsat; {n} ta xodimga ta'sir qildi")
            msg = f"+{len(new - old)} −{len(old - new)}, {n} ta xodim"
        p.perms = sorted(new)
        p.seen = sorted(PERM_CODES)             # «Yangi» belgisi olinadi — sadmin ko'rib chiqdi
    p.updated_at, p.updated_by = datetime.now(), me.username
    log(db, me.username, "lavozim_o'zgardi", f"{p.name}" + (f": {msg}" if msg else ""))
    db.commit()
    clear_position_cache(db)
    return _out(p, P.users_count(db))


@router.delete("/{pid}")
def delete_position(pid: int, me: User = Depends(sadmin_only), db: Session = Depends(get_db)):
    p = _get(db, pid)
    if p.kind != "bolim":
        raise HTTPException(400, "Tizim lavozimini o'chirib bo'lmaydi")
    n = len(P.users_of(db, p))
    if n:
        raise HTTPException(400, f"Bu lavozimda {n} ta xodim bor — avval ularni boshqa lavozimga o'tkazing")
    P.plog(db, me.username, "position", p.id, p.name, "delete", removed=set(p.perms or []), before=p.name)
    log(db, me.username, "lavozim_o'chirildi", p.name)
    db.delete(p)
    db.commit()
    clear_position_cache(db)
    return {"ok": True}


def log_query(db: Session, target: str = "", target_id: int | None = None, action: str = "", q: str = "",
              date_from: str = "", date_to: str = ""):
    s = select(PermLog)
    if target in ("position", "user"):
        s = s.where(PermLog.target == target)
    if target_id:
        s = s.where(PermLog.target_id == target_id)
    if action in ACTIONS:
        s = s.where(PermLog.action == action)
    if q.strip():
        like = f"%{q.strip()[:100]}%"
        s = s.where(PermLog.target_name.like(like) | PermLog.username.like(like) | PermLog.ip.like(like))
    try:
        if date_from:
            s = s.where(PermLog.created_at >= datetime.combine(date.fromisoformat(date_from), datetime.min.time()))
        if date_to:
            s = s.where(PermLog.created_at < datetime.combine(date.fromisoformat(date_to), datetime.min.time()) + timedelta(days=1))
    except ValueError as e:
        raise HTTPException(400, "Sana noto'g'ri (YYYY-MM-DD)") from e
    return s


def log_row(r: PermLog) -> dict:
    return {"id": r.id, "created_at": r.created_at.isoformat(), "username": r.username, "ip": r.ip or "", "target": r.target,
            "target_id": r.target_id, "target_name": r.target_name, "action": r.action, "added": r.added or [],
            "removed": r.removed or [], "before": r.before or "", "after": r.after or ""}


def log_page(db: Session, s, page: int, size: int, export: bool, title: str):
    if export:
        return _xlsx(db, s, title)
    size = max(10, min(size, 100))
    total = db.scalar(select(func.count()).select_from(s.subquery()))
    rows = db.scalars(s.order_by(PermLog.id.desc()).limit(size).offset((max(page, 1) - 1) * size))
    return {"total": total, "items": [log_row(r) for r in rows], "actions": ACTIONS}


def _xlsx(db: Session, s, title: str):
    import xlsxwriter
    from urllib.parse import quote
    from ..perms import PERMS
    names = {c: n for c, _g, n, *_ in PERMS}
    buf = io.BytesIO()
    wb = xlsxwriter.Workbook(buf, {"in_memory": True})
    ws = wb.add_worksheet("Jurnal")
    hf = wb.add_format({"bold": True, "bg_color": "#0B3B8C", "font_color": "#FFFFFF", "border": 1, "text_wrap": True})
    wf = wb.add_format({"text_wrap": True, "valign": "top"})
    heads = ["Sana va vaqt", "Kim", "IP", "Obyekt", "Nomi", "Amal", "Qo'shildi", "Olib tashlandi", "Oldin", "Keyin"]
    widths = [18, 16, 15, 10, 28, 16, 45, 45, 28, 28]
    for i, (h, w) in enumerate(zip(heads, widths)):
        ws.write(0, i, h, hf)
        ws.set_column(i, i, w)
    for n, r in enumerate(db.scalars(s.order_by(PermLog.id.desc()).limit(50000)), start=1):
        vals = [r.created_at.strftime("%d.%m.%Y %H:%M:%S"), r.username, r.ip or "",
                "Lavozim" if r.target == "position" else "Xodim", r.target_name, ACTIONS.get(r.action, r.action),
                "\n".join(names.get(c, c) for c in (r.added or [])), "\n".join(names.get(c, c) for c in (r.removed or [])),
                r.before or "", r.after or ""]
        for c, v in enumerate(vals):
            ws.write(n, c, v, wf)
    ws.freeze_panes(1, 0)
    ws.autofilter(0, 0, 0, len(heads) - 1)
    wb.close()
    buf.seek(0)
    name = f"{title} — {datetime.now():%d.%m.%Y %H-%M}.xlsx"
    return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})


@router.get("/log")
def perm_log(target: str = "", target_id: int | None = None, action: str = "", q: str = "", date_from: str = "",
             date_to: str = "", page: int = 1, size: int = 30, export: bool = False,
             me: User = Depends(sadmin_only), db: Session = Depends(get_db)):
    s = log_query(db, target, target_id, action, q, date_from, date_to)
    return log_page(db, s, page, size, export, "Ruxsatlar jurnali")


@router.get("/{pid}/users")
def position_users(pid: int, me: User = Depends(need("users.manage")), db: Session = Depends(get_db)):
    p = _get(db, pid)
    return [{"id": u.id, "username": u.username, "full_name": u.full_name, "is_active": u.is_active,
             "exception": bool(u.perm_add or u.perm_del), "perms": len(effective_codes(u))} for u in P.users_of(db, p)]
