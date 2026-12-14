"""Xodimlar va ruxsatlar. Sadmin — hammasi. `users.manage` ruxsatli admin — faqat Rahbar, bo'lim va tuman xodimlarini
boshqaradi (ularning ruxsatlari lavozimdan keladi; admin o'zida yo'q ruxsatli lavozimni bera olmaydi).
Lavozim ruxsatlari va alohida istisno (perm_add / perm_del) — faqat sadmin; har bir o'zgarish ruxsatlar jurnalida."""
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import log, need
from ..models import District, User, UserDistrict
from ..perms import GUEST_ALLOWED, GUEST_ROLE, PERM_CODES, ROLES, TUMAN_ROLES, effective_codes, needs_closure
from ..security import hash_password
from ..services import positions as P
from ..services import scope as S
from .auth import clean_contact, user_out

router = APIRouter(prefix="/users", tags=["users"])
FIXED = P.POS_ROLES      # ruxsatlari lavozimdan keladigan rollar (Rahbar, bo'lim xodimi, Tuman rahbari / muhandisi)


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
    position_id: int | None = None
    perm_add: list[str] = []
    perm_del: list[str] = []
    expires: str | None = None          # mehmon: amal qilish muddati (YYYY-MM-DD, shu kun oxirigacha)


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
    position_id: int | None = None
    perm_add: list[str] | None = None
    perm_del: list[str] | None = None
    expires: str | None = None


def _expires(v: str | None) -> datetime:
    """Mehmon muddati: sana (YYYY-MM-DD) shu kun 23:59:59 gacha; bugundan oldin va 2 yildan uzoq bo'lmasin."""
    try:
        d = date.fromisoformat((v or "").strip()[:10])
    except ValueError:
        raise HTTPException(400, "Mehmon uchun amal qilish muddatini (sana) kiriting") from None
    if d < date.today():
        raise HTTPException(400, "Muddat bugundan oldin bo'lishi mumkin emas")
    if d > date.today() + timedelta(days=731):
        raise HTTPException(400, "Muddat 2 yildan oshmasin")
    return datetime.combine(d, time(23, 59, 59))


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


def _pos_codes(db: Session, role: str, position_id: int | None) -> set[str]:
    p = P.pos_of(db, role, position_id)
    return set(p.perms or []) if p else set()


def _check_role(db: Session, me: User, role: str, position_id: int | None) -> None:
    if role not in ROLES:
        raise HTTPException(400, "Rol noto'g'ri")
    if not me.is_super and role not in FIXED:
        raise HTTPException(403, "Admin rolini faqat sadmin bera oladi")
    if not me.is_super and role == GUEST_ROLE:
        raise HTTPException(403, "Mehmon hisobini faqat sadmin ochadi")
    if role == "bolim" and P.pos_of(db, role, position_id) is None:
        raise HTTPException(400, "Bo'lim lavozimini tanlang")
    if not me.is_super and not _pos_codes(db, role, position_id) <= effective_codes(me):
        raise HTTPException(403, "Bu lavozimning ruxsatlari sizda to'liq mavjud emas — o'zingizda yo'q ruxsatni bera olmaysiz")


def _can_touch(me: User, u: User) -> bool:
    if me.is_super:
        return True
    role = u.role or "admin"
    if u.is_super or role not in FIXED or role == GUEST_ROLE:
        return False
    from sqlalchemy.orm import object_session
    db = object_session(u)
    return db is not None and _pos_codes(db, role, u.position_id) <= effective_codes(me)


def _snap(db: Session, u: User) -> dict:
    """O'zgarishdan oldingi holat — ruxsatlar jurnali uchun."""
    return {"role": u.role or "admin", "pos": P.pos_name(db, u), "codes": set(effective_codes(u)),
            "add": sorted(u.perm_add or []), "del": sorted(u.perm_del or []), "ds": P.district_names(db, u.id) if u.id else "",
            "mode": u.district_mode or "all"}


def _plog_user(db: Session, me: User, u: User, old: dict, created: bool = False) -> None:
    """Xodim holatini oldingisi bilan solishtirib, ruxsatlar jurnaliga yozadi (lavozim, istisno, tumanlar, admin ruxsatlari)."""
    from ..perms import clear_position_cache
    clear_position_cache(db)
    db.flush()
    new = _snap(db, u)
    name = f"{u.full_name or u.username} ({u.username})"
    added, removed = new["codes"] - old["codes"], old["codes"] - new["codes"]
    if created or (old["role"], old["pos"]) != (new["role"], new["pos"]):
        P.plog(db, me.username, "user", u.id, name, "role", added, removed,
               before="—" if created else old["pos"], after=new["pos"])
        added = removed = set()
    if (old["add"], old["del"]) != (new["add"], new["del"]):
        fmt = lambda s: f"+{len(s['add'])} / −{len(s['del'])}"   # noqa: E731
        P.plog(db, me.username, "user", u.id, name, "exception", added, removed, before=fmt(old), after=fmt(new))
        added = removed = set()
    if added or removed:
        P.plog(db, me.username, "user", u.id, name, "perms", added, removed,
               before=f"{len(old['codes'])} ta ruxsat", after=f"{len(new['codes'])} ta ruxsat")
    if not created and (old["ds"], old["mode"]) != (new["ds"], new["mode"]) and new["role"] in TUMAN_ROLES:
        P.plog(db, me.username, "user", u.id, name, "districts",
               before=old["ds"] or ("hamma tuman" if old["mode"] == "all" else "—"),
               after=new["ds"] or ("hamma tuman" if new["mode"] == "all" else "—"))
    elif created and new["role"] in TUMAN_ROLES:
        P.plog(db, me.username, "user", u.id, name, "districts", before="—", after=new["ds"] or "—")


def _set_exceptions(db: Session, me: User, u: User, add, rem) -> None:
    if not me.is_super:
        raise HTTPException(403, "Alohida istisnoni faqat sadmin belgilaydi")
    if (u.role or "admin") not in FIXED:
        u.perm_add = u.perm_del = None
        return
    a, r = P.norm_exceptions(_pos_codes(db, u.role, u.position_id), add, rem, u.role in TUMAN_ROLES,
                             GUEST_ALLOWED if u.role == GUEST_ROLE else None)
    u.perm_add, u.perm_del = a or None, r or None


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
        q = q.where(User.is_super.is_(False), User.role.in_([r for r in FIXED if r != GUEST_ROLE]))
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
               kind: str = "", me: User = Depends(need("users.manage")), db: Session = Depends(get_db)):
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
    if kind in ("amal", "sahifa", "yuklash"):
        w.append("kind=:k")
        p["k"] = kind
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
    rows = db.execute(text(f"SELECT id, action, detail, ip, created_at, kind, device FROM audit{where} ORDER BY id DESC LIMIT :l OFFSET :o"),
                      p | {"l": size, "o": (max(page, 1) - 1) * size}).mappings()
    actions = [a for (a,) in db.execute(text("SELECT DISTINCT action FROM audit WHERE username=:u ORDER BY action"), {"u": u.username})]
    counts = dict(db.execute(text("SELECT kind, COUNT(*) FROM audit WHERE username=:u GROUP BY kind"), {"u": u.username}).all())
    return {"total": total, "actions": actions, "counts": counts,
            "items": [dict(r) | {"created_at": r["created_at"].isoformat()} for r in rows]}


@router.get("/{uid}/permlog")
def user_permlog(uid: int, page: int = 1, size: int = 30, action: str = "", export: bool = False,
                 me: User = Depends(need("users.manage")), db: Session = Depends(get_db)):
    """Xodimning ruxsatlar jurnali (lavozim, istisno, tumanlar, ruxsatlar o'zgarishlari)."""
    from .positions import log_page, log_query
    u = _target(db, me, uid)
    return log_page(db, log_query(db, "user", u.id, action), page, size, export, f"Ruxsatlar jurnali — {u.username}")


@router.post("")
def create_user(body: UserIn, me: User = Depends(need("users.manage")), db: Session = Depends(get_db)):
    name = body.username.strip().lower()
    if len(name) < 3 or not name.replace("_", "").replace(".", "").isalnum():
        raise HTTPException(400, "Login kamida 3 ta harf/raqamdan iborat bo'lsin")
    if len(body.password) < 6:
        raise HTTPException(400, "Parol kamida 6 belgidan iborat bo'lsin")
    if db.scalar(select(User).where(User.username == name)):
        raise HTTPException(400, "Bunday login mavjud")
    _check_role(db, me, body.role, body.position_id)
    ph, cid = clean_contact(db, body.phone, body.chat_id, None)
    perms = [] if body.role in FIXED else _clean(body.perms)
    u = User(username=name, full_name=body.full_name.strip(), password_hash=hash_password(body.password),
             role=body.role, perms=perms, phone=ph, chat_id=cid, tabel=_tabel(db, body.tabel, None),
             position_id=body.position_id if body.role == "bolim" else None,
             expires_at=_expires(body.expires) if body.role == GUEST_ROLE else None)
    if body.perm_add or body.perm_del:
        _set_exceptions(db, me, u, body.perm_add, body.perm_del)
    db.add(u)
    db.flush()
    scope = _set_districts(db, u, body.district_mode, body.districts, me)
    _plog_user(db, me, u, {"role": "", "pos": "", "codes": set(), "add": [], "del": [], "ds": "", "mode": ""}, created=True)
    log(db, me.username, "xodim_qo'shildi", f"{name}: {P.pos_name(db, u)}, {scope}" + (f", {u.perms}" if perms else "")
        + (f", muddat {u.expires_at:%d.%m.%Y} gacha" if u.expires_at else ""))
    db.commit()
    return user_out(u)


@router.patch("/{uid}")
def patch_user(uid: int, body: UserPatch, me: User = Depends(need("users.manage")), db: Session = Depends(get_db)):
    u = _target(db, me, uid)
    if u.is_super and (body.perms is not None or body.is_active is False or body.role is not None):
        raise HTTPException(400, "Sadmin ruxsatlarini o'zgartirib bo'lmaydi")
    touch_acc = body.role is not None or body.perms is not None or body.position_id is not None \
        or body.perm_add is not None or body.perm_del is not None
    if u.is_super and touch_acc:
        raise HTTPException(400, "Sadmin ruxsatlarini o'zgartirib bo'lmaydi")
    if u.id == me.id and (body.is_active is False or touch_acc):
        raise HTTPException(400, "O'zingizning rol va ruxsatlaringizni o'zgartira olmaysiz")
    old = _snap(db, u)
    changes = []
    if body.full_name is not None:
        u.full_name = body.full_name.strip()
    role = body.role if body.role is not None else (u.role or "admin")
    pid = (body.position_id if body.position_id is not None else u.position_id) if role == "bolim" else None
    if role != (u.role or "admin") or pid != u.position_id:
        _check_role(db, me, role, pid)
        changes.append(f"lavozim: {old['pos']} → {P.pos_name(db, User(role=role, position_id=pid, is_super=False))}")
        if role != (u.role or "admin") and (u.perm_add or u.perm_del) and not me.is_super:
            raise HTTPException(403, "Xodimda alohida istisno bor — lavozimini faqat sadmin o'zgartira oladi")
        u.role, u.position_id = role, pid
        if u.role in FIXED:
            u.perms = []
        else:
            u.perm_add = u.perm_del = None
        if u.role in TUMAN_ROLES and body.district_mode is None:
            u.district_mode = "selected"
        if u.role != GUEST_ROLE:
            u.expires_at = None
        elif body.expires is None:
            raise HTTPException(400, "Mehmon uchun amal qilish muddatini (sana) kiriting")
        if u.perm_add or u.perm_del:                 # istisno yangi lavozimga nisbatan ixchamlanadi
            _set_exceptions(db, me, u, u.perm_add, u.perm_del)
    if body.perm_add is not None or body.perm_del is not None:
        _set_exceptions(db, me, u, body.perm_add if body.perm_add is not None else u.perm_add,
                        body.perm_del if body.perm_del is not None else u.perm_del)
        changes.append("alohida istisno")
    if body.perms is not None and u.role not in FIXED:
        if not me.is_super:
            raise HTTPException(403, "Admin ruxsatlarini faqat sadmin belgilaydi")
        was = set(u.perms or [])
        u.perms = _clean(body.perms)
        changes.append(f"ruxsatlar: +{sorted(set(u.perms) - was)} -{sorted(was - set(u.perms))}")
    if body.district_mode is not None or body.districts is not None:
        cur = [d for (d,) in db.execute(select(UserDistrict.district_id).where(UserDistrict.user_id == u.id))]
        changes.append("tumanlar: " + _set_districts(db, u, body.district_mode or u.district_mode,
                                                     body.districts if body.districts is not None else cur, me))
    if body.expires is not None and u.role == GUEST_ROLE:
        if not me.is_super:
            raise HTTPException(403, "Mehmon muddatini faqat sadmin o'zgartiradi")
        new = _expires(body.expires)
        if new != u.expires_at:
            was = f"{u.expires_at:%d.%m.%Y}" if u.expires_at else "—"
            u.expires_at = new
            changes.append(f"muddat: {was} → {new:%d.%m.%Y}")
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
    _plog_user(db, me, u, old)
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
    P.plog(db, me.username, "user", u.id, f"{u.full_name or name} ({name})", "delete", removed=effective_codes(u),
           before=P.pos_name(db, u))
    db.execute(delete(UserDistrict).where(UserDistrict.user_id == uid))
    db.delete(u)
    log(db, me.username, "xodim_ochirildi", name)
    db.commit()
    return {"ok": True}
