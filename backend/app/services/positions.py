"""Lavozimlar va ruxsatlar jurnali: umumiy yordamchilar (routers/positions.py va routers/users.py)."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import District, PermLog, Position, User, UserDistrict
from ..perms import GUEST_ALLOWED, PERM_CODES, ROLES, TUMAN_ALLOWED, TUMAN_ROLES, needs_closure
from .devices import req_ip

POS_ROLES = ("rahbar", "bolim", "tuman", "muhandis", "mehmon")       # ruxsati lavozimdan keladigan rollar


def pos_of(db: Session, role: str, position_id: int | None) -> Position | None:
    if role == "bolim":
        p = db.get(Position, position_id) if position_id else None
        return p if p is not None and p.kind == "bolim" else None
    return db.scalar(select(Position).where(Position.key == role))


def pos_name(db: Session, u: User) -> str:
    role = u.role or "admin"
    if u.is_super:
        return "Sadmin"
    if role == "bolim":
        p = pos_of(db, role, u.position_id)
        return p.name if p else "Bo'lim tanlanmagan"
    p = pos_of(db, role, None) if role in POS_ROLES else None
    return p.name if p else ROLES.get(role, {}).get("title", role)


def allowed_for(scope: str) -> set[str]:
    if scope == "mehmon":
        return set(GUEST_ALLOWED)
    return set(TUMAN_ALLOWED) if scope == "tuman" else set(PERM_CODES)


def clean_codes(codes, scope: str) -> list[str]:
    """Faqat katalogdagi kodlar + bog'liq ruxsatlar zanjiri; tuman lavozimida — tuman doirasi."""
    ok = needs_closure(c for c in (codes or []) if c in PERM_CODES)
    return sorted(ok & allowed_for(scope))


def norm_exceptions(base: set[str], add, rem, tuman: bool, cap: set[str] | None = None) -> tuple[list[str], list[str]]:
    """Istisnoni lavozimga nisbatan ixchamlaydi: qo'shilgan — lavozimda yo'qlari, olingan — lavozimda borlari."""
    a = needs_closure(c for c in (add or []) if c in PERM_CODES)
    if tuman:
        a &= TUMAN_ALLOWED
    if cap is not None:
        a &= cap
    r = {c for c in (rem or []) if c in PERM_CODES}
    return sorted(a - base), sorted((r & base) - a)


def plog(db: Session, username: str, target: str, target_id: int, target_name: str, action: str,
         added=None, removed=None, before: str = "", after: str = "") -> None:
    db.add(PermLog(username=username, ip=req_ip.get() or None, target=target, target_id=target_id,
                   target_name=(target_name or "")[:160], action=action, added=sorted(added) if added else None,
                   removed=sorted(removed) if removed else None, before=before or "", after=after or ""))


def users_count(db: Session) -> dict:
    """Lavozim bo'yicha xodimlar soni: {('key', role) | ('id', position_id): n}."""
    out: dict = {}
    for role, pid, n in db.execute(select(User.role, User.position_id, func.count()).where(User.is_super.is_(False))
                                   .group_by(User.role, User.position_id)):
        if role == "bolim":
            out[("id", pid)] = out.get(("id", pid), 0) + n
        elif role in POS_ROLES:
            out[("key", role)] = out.get(("key", role), 0) + n
    return out


def users_of(db: Session, p: Position) -> list[User]:
    q = select(User).where(User.is_super.is_(False))
    q = q.where(User.role == "bolim", User.position_id == p.id) if p.kind == "bolim" else q.where(User.role == p.key)
    return list(db.scalars(q.order_by(User.full_name, User.username)))


def district_names(db: Session, uid: int) -> str:
    rows = db.execute(select(District.name).join(UserDistrict, UserDistrict.district_id == District.id)
                      .where(UserDistrict.user_id == uid).order_by(District.name)).scalars().all()
    return ", ".join(rows)


def is_tuman_role(role: str | None) -> bool:
    return role in TUMAN_ROLES
