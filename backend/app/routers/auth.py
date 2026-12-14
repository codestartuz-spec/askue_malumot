import hashlib
import re
import secrets
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import current_user, log
from ..config import settings
from ..models import Kv, PwReset, User, UserSession
from ..services.devices import BLOCKED_MSG, client_ip, ctx_set, touch_device
from ..services import telegram as tg
from .. import throttle
from ..perms import is_guest
from ..security import hash_password, make_token, read_token, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


def user_out(u: User) -> dict:
    from sqlalchemy.orm import object_session
    from ..models import UserDistrict
    from ..perms import effective_codes, guest_expired
    db = object_session(u)
    ids = sorted(d for (d,) in db.execute(select(UserDistrict.district_id).where(UserDistrict.user_id == u.id))) if db and u.id else []
    from ..services import positions as P
    from ..services import terms as T
    return {"id": u.id, "username": u.username, "full_name": u.full_name, "is_super": u.is_super,
            "role": "sadmin" if u.is_super else (u.role or "admin"), "district_mode": u.district_mode or "all", "districts": ids,
            "is_active": u.is_active, "phone": u.phone or "", "chat_id": u.chat_id or "",
            "perms": sorted(effective_codes(u)), "own_perms": [] if u.is_super else sorted(u.perms or []),
            "last_login": u.last_login.isoformat() if u.last_login else None, "tabel": u.tabel or "",
            "must_change_pw": bool(u.must_change_pw) and not u.is_super, "terms_ver": u.terms_ver or 0,
            "terms_pending": bool(db and u.id and T.pending(db, u)),
            "position_id": u.position_id, "position_name": P.pos_name(db, u) if db else "",
            "perm_add": sorted(u.perm_add or []), "perm_del": sorted(u.perm_del or []),
            "expires_at": u.expires_at.isoformat() if u.expires_at else None,
            "expired": guest_expired(u)}


class LoginIn(BaseModel):
    username: str
    password: str
    device_id: str | None = None


class PingIn(BaseModel):
    device_id: str | None = None


@router.post("/ping")
def ping(body: PingIn, request: Request, response: Response, db: Session = Depends(get_db)):
    """Ilova ochilganda qurilmani ro'yxatga oladi va bloklanganini bildiradi."""
    d = touch_device(db, request, body.device_id, response=response)
    db.commit()
    bot = db.scalar(select(Kv.v).where(Kv.k == "tg_bot_username")) or ""
    from ..settings_store import app_cfg
    return {"blocked": d.is_blocked, "message": BLOCKED_MSG if d.is_blocked else "", "bot_username": bot,
            "region_name": app_cfg("region_name")}


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    ip = client_ip(request)
    wait = throttle.retry_after(body.username, ip)
    if wait:
        raise HTTPException(429, f"Urinishlar ko'p. {throttle.fmt_wait(wait)}dan keyin qayta urinib ko'ring",
                            headers={"Retry-After": str(wait)})
    dev = touch_device(db, request, body.device_id, response=response)
    ctx_set(dev=(dev.id, dev.name))
    if dev.is_blocked:
        db.commit()
        raise HTTPException(403, BLOCKED_MSG)
    u = db.scalar(select(User).where(User.username == body.username.strip()))
    if not u or not u.is_active or not verify_password(body.password, u.password_hash):
        locked = throttle.register_fail(body.username, ip)
        log(db, body.username.strip()[:64], "kirish_xato", f"Noto'g'ri login yoki parol • {dev.name}"
            + (f" • {throttle.fmt_wait(locked)}ga bloklandi" if locked else ""))
        db.commit()
        raise HTTPException(401, "Login yoki parol noto'g'ri")
    throttle.clear(body.username, ip)
    from ..deps import guest_expired_msg
    from ..perms import guest_expired
    if guest_expired(u):
        log(db, u.username, "kirish_xato", f"Mehmon muddati tugagan • {dev.name}")
        db.commit()
        raise HTTPException(403, guest_expired_msg(u))
    u.last_login = datetime.now()
    dev.last_user = u.username
    # bitta login — bitta qurilma: boshqa faol sessiyalar tugatiladi
    old = db.scalars(select(UserSession).where(UserSession.user_id == u.id, UserSession.revoked.is_(False))).all()
    kicked = []
    for o in old:
        o.revoked = True
        o.reason = "Hisobingizga boshqa qurilmadan kirildi, shuning uchun bu qurilmadan chiqarildingiz"
        if o.device_id != dev.id:
            kicked.append(o.device_id)
    sid = secrets.token_hex(16)
    db.add(UserSession(sid=sid, user_id=u.id, username=u.username, device_id=dev.id, ip=client_ip(request)))
    log(db, u.username, "kirish", f"{dev.name}" + (f" • {len(kicked)} ta boshqa qurilmadan chiqarildi" if kicked else ""))
    db.commit()
    return {"token": make_token(u.id, sid), "user": user_out(u)}


@router.post("/logout")
def logout(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    auth = request.headers.get("authorization", "")
    tk = read_token(auth[7:]) if auth.lower().startswith("bearer ") else None
    if tk:
        ss = db.scalar(select(UserSession).where(UserSession.sid == tk[1]))
        if ss and not ss.revoked:
            ss.revoked, ss.reason = True, "Tizimdan chiqildi"
            log(db, user.username, "chiqish", "")
            db.commit()
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return user_out(user)


GUEST_PW = "Mehmon hisobining parolini faqat sadmin o'zgartiradi"

class PwIn(BaseModel):
    old_password: str
    new_password: str


@router.post("/change-password")
def change_password(body: PwIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if is_guest(user):
        raise HTTPException(403, GUEST_PW)
    if not verify_password(body.old_password, user.password_hash):
        raise HTTPException(400, "Joriy parol noto'g'ri")
    if len(body.new_password) < 6:
        raise HTTPException(400, "Yangi parol kamida 6 belgidan iborat bo'lsin")
    if body.new_password == body.old_password:
        raise HTTPException(400, "Yangi parol joriy paroldan farq qilsin")
    user.password_hash = hash_password(body.new_password)
    user.must_change_pw = False
    log(db, user.username, "parol", "Parol almashtirildi")
    db.commit()
    return {"ok": True}


# ----------------------------------------------------------------- foydalanish shartlari (tuman xodimlari)
@router.get("/terms")
def my_terms(user: User = Depends(current_user), db: Session = Depends(get_db)):
    from ..services import terms as T
    return {"terms": T.public(db), "pending": T.pending(db, user), "accepted": user.terms_ver or 0}


class TermsAcceptIn(BaseModel):
    version: int
    agree: bool = False


@router.post("/terms/accept")
def accept_terms(body: TermsAcceptIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    from ..services import terms as T
    if not body.agree:
        raise HTTPException(400, "«Tanishdim va roziman» belgisini qo'ying")
    T.accept(db, user, body.version, client_ip(request))
    log(db, user.username, "shartlar", f"Foydalanish shartlari {body.version}-versiyasi tasdiqlandi")
    db.commit()
    return user_out(user)


# ----------------------------------------------------------------- profil
def clean_contact(db: Session, phone: str | None, chat_id: str | None, uid: int | None):
    """Telefon va chat ID'ni tekshiradi. Qaytadi: (phone|None, chat_id|None)."""
    ph = re.sub(r"[^\d+]", "", phone or "")[:30] or None
    if ph and len(re.sub(r"\D", "", ph)) < 9:
        raise HTTPException(400, "Telefon raqami noto'g'ri (masalan: +998901234567)")
    cid = (chat_id or "").strip() or None
    if cid:
        if not re.fullmatch(r"-?\d{5,15}", cid):
            raise HTTPException(400, "Telegram chat ID faqat raqamlardan iborat bo'lishi kerak")
        dup = db.scalar(select(User).where(User.chat_id == cid, User.id != (uid or 0)))
        if dup:
            raise HTTPException(400, f"Bu chat ID boshqa xodimga («{dup.username}») biriktirilgan")
    return ph, cid


class ProfileIn(BaseModel):
    full_name: str | None = None
    phone: str | None = None
    chat_id: str | None = None


@router.patch("/profile")
def update_profile(body: ProfileIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ph, cid = clean_contact(db, body.phone, body.chat_id, user.id)
    user.phone, user.chat_id = ph, cid
    if body.full_name is not None:
        user.full_name = body.full_name.strip()[:150]
    log(db, user.username, "profil", "Telefon / Telegram chat ID yangilandi")
    db.commit()
    return user_out(user)


# ------------------------------------------------- parolni Telegram orqali tiklash
def _hash_code(code: str, uid: int) -> str:
    return hashlib.sha256(f"{settings.secret_key}|{uid}|{code}".encode()).hexdigest()


class ForgotIn(BaseModel):
    username: str


@router.post("/forgot")
def forgot(body: ForgotIn, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request)
    wait = throttle.retry_after(body.username, ip, "forgot")
    if wait:
        raise HTTPException(429, f"Urinishlar ko'p. {throttle.fmt_wait(wait)}dan keyin qayta urinib ko'ring",
                            headers={"Retry-After": str(wait)})
    throttle.register_fail(body.username, ip, "forgot")
    u = db.scalar(select(User).where(User.username == body.username.strip().lower()))
    if not u or not u.is_active:
        raise HTTPException(404, "Bunday login topilmadi")
    if is_guest(u):
        raise HTTPException(403, GUEST_PW)
    if not u.chat_id:
        raise HTTPException(400, "Bu xodimga Telegram chat ID kiritilmagan. Sadmin'ga murojaat qiling")
    last = db.scalar(select(PwReset).where(PwReset.user_id == u.id).order_by(PwReset.id.desc()))
    if last and datetime.now() - last.created_at < timedelta(seconds=45):
        raise HTTPException(429, "Kod yaqinda yuborilgan. Bir daqiqa kuting")
    code = f"{secrets.randbelow(1_000_000):06d}"
    try:
        tg.send_text(u.chat_id, f"🔐 ASKUE ma'lumot — parolni tiklash kodi: {code}\n"
                                "Kod 10 daqiqa amal qiladi. Siz so'ramagan bo'lsangiz, e'tibor bermang.")
    except tg.TgError as e:
        raise HTTPException(502, f"Kodni yuborib bo'lmadi: {e}. Botga /start bosganingizni tekshiring") from e
    db.query(PwReset).filter(PwReset.user_id == u.id).delete()
    db.add(PwReset(user_id=u.id, code_hash=_hash_code(code, u.id), expires=datetime.now() + timedelta(minutes=10)))
    db.commit()
    return {"ok": True}


class ResetIn(BaseModel):
    username: str
    code: str
    new_password: str


@router.post("/reset")
def reset(body: ResetIn, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request)
    wait = throttle.retry_after(body.username, ip, "reset")
    if wait:
        raise HTTPException(429, f"Urinishlar ko'p. {throttle.fmt_wait(wait)}dan keyin qayta urinib ko'ring",
                            headers={"Retry-After": str(wait)})
    if len(body.new_password) < 6:
        raise HTTPException(400, "Yangi parol kamida 6 belgidan iborat bo'lsin")
    u = db.scalar(select(User).where(User.username == body.username.strip().lower()))
    r = db.scalar(select(PwReset).where(PwReset.user_id == u.id).order_by(PwReset.id.desc())) if u else None
    if u and is_guest(u):
        raise HTTPException(403, GUEST_PW)
    if not u or not r or r.expires < datetime.now() or r.tries >= 5:
        raise HTTPException(400, "Kod eskirgan yoki noto'g'ri. Yangi kod so'rang")
    if not secrets.compare_digest(r.code_hash, _hash_code(body.code.strip(), u.id)):
        throttle.register_fail(body.username, ip, "reset")
        r.tries += 1
        db.commit()
        raise HTTPException(400, "Kod noto'g'ri")
    u.password_hash = hash_password(body.new_password)
    db.delete(r)
    log(db, u.username, "parol_tiklash", "Parol Telegram kodi orqali tiklandi")
    db.commit()
    return {"ok": True}
