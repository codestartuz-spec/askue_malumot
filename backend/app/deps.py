from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import get_db
from datetime import datetime, timedelta

from .models import Audit, Device, User, UserSession
from .perms import guest_expired
from .security import read_token
from .services.devices import BLOCKED_MSG, client_ip, ctx_set, req_ctx, req_ip



def fmt_exp(user) -> str:
    return user.expires_at.strftime("%d.%m.%Y") if getattr(user, "expires_at", None) else "—"


def guest_expired_msg(user) -> str:
    return f"Mehmon hisobingizning amal qilish muddati tugagan ({fmt_exp(user)}). Muddatni uzaytirish uchun sadmin'ga murojaat qiling"

def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    auth = request.headers.get("authorization", "")
    token = auth[7:] if auth.lower().startswith("bearer ") else request.query_params.get("token", "")
    tk = read_token(token) if token else None
    if not tk:
        raise HTTPException(401, "Tizimga qayta kiring")
    uid, sid = tk
    ss = db.scalar(select(UserSession).where(UserSession.sid == sid)) if sid else None
    if not ss or ss.user_id != uid:
        raise HTTPException(401, "Tizimga qayta kiring")
    dev = db.get(Device, ss.device_id)
    if dev and dev.is_blocked:
        raise HTTPException(401, BLOCKED_MSG)
    if ss.revoked:
        raise HTTPException(401, ss.reason or "Tizimga qayta kiring")
    user = db.get(User, uid)
    if not user or not user.is_active:
        raise HTTPException(401, "Foydalanuvchi faol emas")
    if guest_expired(user):          # mehmon muddati tugadi — sessiya yopiladi, sadmin muddatni uzaytirmaguncha kira olmaydi
        ss.revoked, ss.reason = True, guest_expired_msg(user)
        log(db, user.username, "mehmon_muddat", f"Mehmon hisobining muddati tugadi ({fmt_exp(user)}) — tizimdan chiqarildi")
        db.commit()
        raise HTTPException(401, ss.reason)
    ctx_set(user=user.username, dev=(dev.id, dev.name) if dev else None)
    gate = gate_reason(db, user)
    if gate and request.url.path.rstrip("/") not in GATE_OK:
        raise HTTPException(403, gate)
    now = datetime.now()
    if now - ss.last_seen > timedelta(seconds=60):   # har so'rovda yozmaslik uchun
        ss.last_seen = now
        ss.ip = client_ip(request)
        if dev:
            dev.last_seen, dev.ip = now, ss.ip
        db.commit()
    return user


# Vaqtinchalik parol yoki tasdiqlanmagan foydalanish shartlari bo'lsa, faqat shu so'rovlar ochiq (frontend to'siq oynasini ko'rsatadi)
GATE_OK = {"/api/auth/me", "/api/auth/logout", "/api/auth/change-password", "/api/auth/terms", "/api/auth/terms/accept",
           "/api/meta/bootstrap", "/api/audit/visit"}
GATE_PW = "GATE:PAROL Avval vaqtinchalik parolni almashtiring"
GATE_TERMS = "GATE:SHARTLAR Foydalanish shartlarining yangi versiyasi bilan tanishib, tasdiqlang"


def gate_reason(db: Session, user: User) -> str:
    if user.is_super:
        return ""
    if user.must_change_pw:
        return GATE_PW
    from .services import terms as T
    return GATE_TERMS if T.pending(db, user) else ""


def has_perm(user: User, code: str) -> bool:
    from .perms import effective_codes      # rol bo'yicha (Rahbar / Tuman rahbari) yoki qo'lda belgilangan ruxsatlar
    return user.is_super or code in effective_codes(user)


def need(code: str):
    def dep(user: User = Depends(current_user)) -> User:
        if not has_perm(user, code):
            raise HTTPException(403, "Bu amal uchun ruxsat yo'q")
        return user
    return dep


def need_any(*codes: str):
    def dep(user: User = Depends(current_user)) -> User:
        if not any(has_perm(user, c) for c in codes):
            raise HTTPException(403, "Bu amal uchun ruxsat yo'q")
        return user
    return dep


def sadmin_only(user: User = Depends(current_user)) -> User:
    if not user.is_super:
        raise HTTPException(403, "Faqat sadmin uchun")
    return user


def log(db: Session, username: str, action: str, detail: str = "", kind: str = "amal") -> None:
    """Harakatlar jurnaliga yozuv: vaqt, IP va qurilma (joriy so'rovdan) bilan."""
    c = req_ctx.get() or {}
    dev = c.get("dev") or (None, "")
    db.add(Audit(username=username, action=action, detail=detail[:4000], ip=req_ip.get() or None, kind=kind,
                 device_id=dev[0], device=(dev[1] or "")[:120]))
