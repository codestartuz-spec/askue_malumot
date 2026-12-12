"""Xodimlar va ruxsatlar. Sadmin — hammasi. `users.manage` ruxsatli admin — faqat Rahbar va Tuman rahbari xodimlarini
boshqaradi (ularning ruxsatlari rol bilan qat'iy belgilanadi, shuning uchun o'z ruxsatidan ortig'ini bera olmaydi)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import log, need
from ..models import District, User, UserDistrict
from ..perms import PERM_CODES, ROLE_CODES, ROLES, TUMAN_ROLES, effective_codes, needs_closure
from ..security import hash_password
from ..services import scope as S
from .auth import clean_contact, user_out

router = APIRouter(prefix="/users", tags=["users"])
FIXED = ("rahbar", "tuman", "muhandis")      # ruxsatlari rol bilan belgilanadigan rollar


class UserIn(BaseModel):
    username: str
    full_name: str = ""
    password: str
    role: str = "admin"
    perms: list[str] = []
    district_mode: str = "all"
    districts: list[int] = []
    phone: str | None = None
    chat_id: str | None = None
    tabel: str | None = None


class UserPatch(BaseModel):
    full_name: str | None = None
    role: str | None = None
    perms: list[str] | None = None
    district_mode: str | None = None
    districts: list[int] | None = None
    is_active: bool | None = None
    password: str | None = None
    phone: str | None = None
    chat_id: str | None = None
    tabel: str | None = None


def _tabel(db: Session, v: str | None, uid: int | None) -> str | None:
    from sqlalchemy import func
    from ..services.reg import clean_tabel
    t = (v or "").strip()
    if not t:
        return None
    t = clean_tabel(t)
    if db.scalar(select(User.id).where(func.lower(User.tabel) == t.lower(), User.id != (uid or 0))):
        raise HTTPException(400, "Bu tabel raqami boshqa xodimga biriktirilgan")
    return t


def _clean(perms: list[str]) -> list[str]:
    return sorted(needs_closure(p for p in perms if p in PERM_CODES))      # bog'liq ruxsatlar zanjirini qo'shadi


def _check_role(me: User, role: str) -> None:
    if role not in ROLES:
        raise HTTPException(400, "Rol noto'g'ri")
    if not me.is_super and role not in FIXED:
        raise HTTPException(403, "Admin rolini faqat sadmin bera oladi")
    if not me.is_super and not ROLE_CODES[role] <= effective_codes(me):
        raise HTTPException(403, "Bu rolning ruxsatlari sizda to'liq mavjud emas — o'zingizda yo'q ruxsatni bera olmaysiz")


def _can_touch(me: User, u: User) -> bool:
    if me.is_super:
        return True
    role = u.role or "admin"
    return not u.is_super and role in FIXED and ROLE_CODES[role] <= effective_codes(me)


def _set_districts(db: Session, u: User, mode: str, ids: list[int], me: User | None = None) -> str:
    if mode not in ("all", "selected"):
        raise HTTPException(400, "Tuman rejimi noto'g'ri")
    valid = {d for (d,) in db.execute(select(District.id))}
    mine = S.district_ids(db, me) if me is not None else None
    if mine is not None:                      # tuman bilan cheklangan admin faqat o'z tumanlarini bera oladi
        valid &= mine
        mode = "selected"
    keep = sorted({i for i in ids if i in valid})
    if u.role not in TUMAN_ROLES:            # tuman bilan cheklash faqat tuman xodimlariga (rahbari / muhandisi) tegishli
        mode = "all"
    u.district_mode = mode
    db.execute(delete(UserDistrict).where(UserDistrict.user_id == u.id))
    if mode == "selected":
        for i in keep:
            db.add(UserDistrict(user_id=u.id, district_id=i))
    return "hamma tuman" if mode == "all" else f"{len(keep)} ta tuman"


@router.get("")
def list_users(me: User = Depends(need("users.manage")), db: Session = Depends(get_db)):
    q = select(User).order_by(User.is_super.desc(), User.id)
    if not me.is_super:
        q = q.where(User.is_super.is_(False), User.role.in_(FIXED))
    return [user_out(u) for u in db.scalars(q)]


def _target(db: Session, me: User, uid: int) -> User:
    u = db.get(User, uid)
    if not u or not _can_touch(me, u):
        raise HTTPException(404, "Topilmadi")
    return u


@router.get("/{uid}")
def get_user(uid: int, me: User = Depends(need("users.manage")), db: Session = Depends(get_db)):
    return user_out(_target(db, me, uid))


@router.get("/{uid}/audit")
def user_audit(uid: int, page: int = 1, size: int = 30, q: str = "", action: str = "", date_from: str = "", date_to: str = "",
               me: User = Depends(need("users.manage")), db: Session = Depends(get_db)):
    """Xodimning o'z harakatlari jurnali (login bo'yicha) + uning amallar turlari ro'yxati."""
    from datetime import date, datetime, timedelta
    from sqlalchemy import text
    u = _target(db, me, uid)
    size = max(10, min(size, 100))
    w, p = ["username=:u"], {"u": u.username}
    if q.strip():
        w.append("(detail LIKE :q OR action LIKE :q OR ip LIKE :q)")
        p["q"] = f"%{q.strip()[:100]}%"
    if action:
        w.append("action=:a")
        p["a"] = action
    try:
        if date_from:
            w.append("created_at>=:df")
            p["df"] = datetime.combine(date.fromisoformat(date_from), datetime.min.time())
        if date_to:
            w.append("created_at<:dt")
            p["dt"] = datetime.combine(date.fromisoformat(date_to), datetime.min.time()) + timedelta(days=1)
    except ValueError as e:
        raise HTTPException(400, "Sana noto'g'ri (YYYY-MM-DD)") from e
    where = " WHERE " + " AND ".join(w)
    total = db.execute(text(f"SELECT COUNT(*) FROM audit{where}"), p).scalar()
    rows = db.execute(text(f"SELECT id, action, detail, ip, created_at FROM audit{where} ORDER BY id DESC LIMIT :l OFFSET :o"),
                      p | {"l": size, "o": (max(page, 1) - 1) * size}).mappings()
    actions = [a for (a,) in db.execute(text("SELECT DISTINCT action FROM audit WHERE username=:u ORDER BY action"), {"u": u.username})]
    return {"total": total, "actions": actions,
            "items": [dict(r) | {"created_at": r["created_at"].isoformat()} for r in rows]}


@router.post("")
def create_user(body: UserIn, me: User = Depends(need("users.manage")), db: Session = Depends(get_db)):
    name = body.username.strip().lower()
    if len(name) < 3 or not name.replace("_", "").replace(".", "").isalnum():
        raise HTTPException(400, "Login kamida 3 ta harf/raqamdan iborat bo'lsin")
    if len(body.password) < 6:
        raise HTTPException(400, "Parol kamida 6 belgidan iborat bo'lsin")
    if db.scalar(select(User).where(User.username == name)):
        raise HTTPException(400, "Bunday login mavjud")
    _check_role(me, body.role)
    ph, cid = clean_contact(db, body.phone, body.chat_id, None)
    perms = [] if body.role in FIXED else _clean(body.perms)
    u = User(username=name, full_name=body.full_name.strip(), password_hash=hash_password(body.password),
             role=body.role, perms=perms, phone=ph, chat_id=cid, tabel=_tabel(db, body.tabel, None))
    db.add(u)
    db.flush()
    scope = _set_districts(db, u, body.district_mode, body.districts, me)
    log(db, me.username, "xodim_qo'shildi", f"{name}: {body.role}, {scope}" + (f", {u.perms}" if perms else ""))
    db.commit()
    return user_out(u)


@router.patch("/{uid}")
def patch_user(uid: int, body: UserPatch, me: User = Depends(need("users.manage")), db: Session = Depends(get_db)):
    u = _target(db, me, uid)
    if u.is_super and (body.perms is not None or body.is_active is False or body.role is not None):
        raise HTTPException(400, "Sadmin ruxsatlarini o'zgartirib bo'lmaydi")
    if u.id == me.id and (body.is_active is False or body.role is not None or body.perms is not None):
        raise HTTPException(400, "O'zingizning rol va ruxsatlaringizni o'zgartira olmaysiz")
    changes = []
    if body.full_name is not None:
        u.full_name = body.full_name.strip()
    if body.role is not None and body.role != u.role:
        _check_role(me, body.role)
        changes.append(f"rol: {u.role} → {body.role}")
        u.role = body.role
        if u.role in FIXED:
            u.perms = []
        if u.role in TUMAN_ROLES and body.district_mode is None:
            u.district_mode = "selected"
    if body.perms is not None and u.role not in FIXED:
        if not me.is_super:
            raise HTTPException(403, "Admin ruxsatlarini faqat sadmin belgilaydi")
        old = set(u.perms or [])
        u.perms = _clean(body.perms)
        changes.append(f"ruxsatlar: +{sorted(set(u.perms) - old)} -{sorted(old - set(u.perms))}")
    if body.district_mode is not None or body.districts is not None:
        cur = [d for (d,) in db.execute(select(UserDistrict.district_id).where(UserDistrict.user_id == u.id))]
        changes.append("tumanlar: " + _set_districts(db, u, body.district_mode or u.district_mode,
                                                     body.districts if body.districts is not None else cur, me))
    if body.is_active is not None and body.is_active != u.is_active:
        u.is_active = body.is_active
        changes.append("faol" if u.is_active else "bloklandi")
    if body.phone is not None or body.chat_id is not None:
        ph, cid = clean_contact(db, body.phone if body.phone is not None else u.phone,
                                body.chat_id if body.chat_id is not None else u.chat_id, u.id)
        if (ph, cid) != (u.phone, u.chat_id):
            u.phone, u.chat_id = ph, cid
            changes.append("telefon / chat ID")
    if body.tabel is not None and (body.tabel.strip() or None) != u.tabel:
        u.tabel = _tabel(db, body.tabel, u.id)
        changes.append(f"tabel: {u.tabel or '—'}")
    if body.password:
        if len(body.password) < 6:
            raise HTTPException(400, "Parol kamida 6 belgidan iborat bo'lsin")
        u.password_hash = hash_password(body.password)
        changes.append("parol almashtirildi")
    log(db, me.username, "xodim_o'zgardi", f"{u.username}: {'; '.join(changes) or 'ism'}")
    db.commit()
    return user_out(u)


@router.delete("/{uid}")
def delete_user(uid: int, me: User = Depends(need("users.manage")), db: Session = Depends(get_db)):
    """Xodimni butunlay o'chiradi (qaytarib bo'lmaydi). Harakatlar jurnalidagi yozuvlar login nomi bilan qoladi."""
    from sqlalchemy import text
    u = db.get(User, uid)
    if not u or not _can_touch(me, u):
        raise HTTPException(404, "Topilmadi")
    if u.is_super:
        raise HTTPException(400, "Sadminni o'chirib bo'lmaydi")
    if u.id == me.id:
        raise HTTPException(400, "O'zingizni o'chira olmaysiz")
    name = u.username
    try:
        db.execute(text("DELETE FROM pw_resets WHERE user_id=:i"), {"i": uid})
    except Exception:  # noqa: BLE001
        db.rollback()
        u = db.get(User, uid)
    db.execute(delete(UserDistrict).where(UserDistrict.user_id == uid))
    db.delete(u)
    log(db, me.username, "xodim_ochirildi", name)
    db.commit()
    return {"ok": True}
