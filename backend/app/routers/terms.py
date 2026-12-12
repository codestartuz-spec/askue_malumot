"""Foydalanish shartlari: tahrirlash (versiyalar) va tuman xodimlarining tanishish jurnali (terms.manage)."""
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import log, need
from ..models import TermsVersion, User, UserDistrict
from ..perms import ROLES, TUMAN_ROLES
from ..services import terms as T

router = APIRouter(prefix="/terms", tags=["terms"])


@router.get("")
def overview(_: User = Depends(need("terms.manage")), db: Session = Depends(get_db)):
    vers = [T.out(t) | {"accepted": 0} for t in db.scalars(select(TermsVersion).order_by(TermsVersion.version.desc()))]
    cnt = {v: n for v, n in db.execute(text("SELECT version, COUNT(DISTINCT COALESCE(user_id, -app_id)) FROM terms_log GROUP BY version"))}
    for v in vers:
        v["accepted"] = cnt.get(v["version"], 0)
    return {"current": vers[0] if vers else None, "required": T.required_ver(db), "versions": vers,
            "default_title": T.DEFAULT_TITLE}


class TermsIn(BaseModel):
    title: str = ""
    body: str
    minor: bool = False
    note: str = ""


@router.post("")
def save(body: TermsIn, me: User = Depends(need("terms.manage")), db: Session = Depends(get_db)):
    t = T.save(db, me, body.title, body.body, body.minor, body.note)
    log(db, me.username, "shartlar_tahrir", f"{t.version}-versiya" + (" (kichik tuzatish)" if t.minor else " — qayta tasdiqlash talab qilinadi"))
    db.commit()
    return overview(me, db)


def _staff(db: Session) -> list[dict]:
    dn = {i: n for i, n in db.execute(text("SELECT id, name FROM districts"))}
    ud: dict[int, list[str]] = {}
    for uid, did in db.execute(select(UserDistrict.user_id, UserDistrict.district_id)):
        ud.setdefault(uid, []).append(dn.get(did, ""))
    out = []
    for u in db.scalars(select(User).where(User.role.in_(TUMAN_ROLES), User.is_super.is_(False)).order_by(User.full_name)):
        out.append({"id": u.id, "username": u.username, "full_name": u.full_name, "role": ROLES[u.role]["title"],
                    "districts": ", ".join(sorted(x for x in ud.get(u.id, []) if x)) or "—", "is_active": u.is_active,
                    "terms_ver": u.terms_ver or 0})
    return out


@router.get("/log")
def journal(version: int | None = None, q: str = "", date_from: str = "", date_to: str = "", page: int = 1, size: int = 50,
            _: User = Depends(need("terms.manage")), db: Session = Depends(get_db)):
    size = max(10, min(size, 200))
    w, p = ["1=1"], {}
    if version:
        w.append("l.version=:v")
        p["v"] = version
    if q.strip():
        w.append("(l.full_name LIKE :q OR l.username LIKE :q OR l.ip LIKE :q)")
        p["q"] = f"%{q.strip()[:80]}%"
    try:
        if date_from:
            w.append("l.accepted_at>=:df")
            p["df"] = datetime.combine(date.fromisoformat(date_from), datetime.min.time())
        if date_to:
            w.append("l.accepted_at<:dt")
            p["dt"] = datetime.combine(date.fromisoformat(date_to), datetime.min.time()) + timedelta(days=1)
    except ValueError as e:
        raise HTTPException(400, "Sana noto'g'ri") from e
    where = " AND ".join(w)
    total = db.execute(text(f"SELECT COUNT(*) FROM terms_log l WHERE {where}"), p).scalar() or 0
    rows = db.execute(text(
        "SELECT l.id, l.version, l.user_id, l.app_id, l.username, l.full_name, l.place, l.ip, l.accepted_at, "
        "u.role, u.tabel FROM terms_log l LEFT JOIN users u ON u.id=l.user_id "
        f"WHERE {where} ORDER BY l.id DESC LIMIT :l OFFSET :o"), p | {"l": size, "o": (max(page, 1) - 1) * size}).mappings()
    items = [dict(r) | {"accepted_at": r["accepted_at"].isoformat(), "role": ROLES.get(r["role"] or "", {}).get("title", "")}
             for r in rows]
    req = T.required_ver(db)
    staff = _staff(db)
    return {"total": total, "items": items, "required": req,
            "pending": [s for s in staff if s["terms_ver"] < req], "staff_total": len(staff)}
