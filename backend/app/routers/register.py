"""Ro'yxatdan o'tish (ommaviy forma, login talab qilinmaydi) va «Arizalar» sahifasi (users.apply)."""
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import throttle
from ..db import get_db
from ..deps import log, need
from ..models import User
from ..services import reg as R
from ..services.devices import client_ip

router = APIRouter(prefix="/reg", tags=["reg"])


def _limit(request: Request, key: str, scope: str, count: bool = True) -> str:
    ip = client_ip(request)
    wait = throttle.retry_after(key, ip, scope)
    if wait:
        raise HTTPException(429, f"Urinishlar ko'p. {throttle.fmt_wait(wait)}dan keyin qayta urinib ko'ring",
                            headers={"Retry-After": str(wait)})
    if count:
        throttle.register_fail(key, ip, scope)
    return ip


def _site(request: Request) -> str:
    """Kirish havolasi (bot xabari uchun): so'rov yuborilgan sahifa manzili."""
    for h in ("origin", "referer"):
        v = request.headers.get(h) or ""
        p = urlsplit(v)
        if p.scheme in ("http", "https") and p.netloc:
            return f"{p.scheme}://{p.netloc}"
    return ""


# ----------------------------------------------------------------------------- ommaviy
@router.get("/meta")
def reg_meta(db: Session = Depends(get_db)):
    return R.meta(db)


class VerifyIn(BaseModel):
    phone: str


@router.post("/verify")
def verify(body: VerifyIn, request: Request, db: Session = Depends(get_db)):
    ip = _limit(request, R.norm_phone(body.phone) or "x", "reg")
    out = R.verify_start(db, body.phone, ip)
    db.commit()
    return out


@router.get("/verify/{token}")
def verify_state(token: str, db: Session = Depends(get_db)):
    return R.verify_state(db, token)


class CodeIn(BaseModel):
    code: str


@router.post("/verify/{token}/code")
def verify_code(token: str, body: CodeIn, db: Session = Depends(get_db)):
    """Bot yuborgan 5 xonali kod. Bitta kodga 5 urinish, bitta tasdiqlashga ko'pi bilan 6 kod (qayta yuborish 60 s),
    tasdiqlash boshlash esa IP/raqam bo'yicha cheklangan — kodni tanlab topib bo'lmaydi."""
    ok, msg = R.check_code(db, token, body.code)
    db.commit()
    if not ok:
        raise HTTPException(400, msg)
    return R.verify_state(db, token)


@router.post("/verify/{token}/resend")
def resend_code(token: str, request: Request, db: Session = Depends(get_db)):
    _limit(request, token[:40] or "x", "regsend")
    R.resend_code(db, token)
    db.commit()
    return R.verify_state(db, token)


class ApplyIn(BaseModel):
    token: str
    full_name: str
    tabel: str
    role: str
    district_id: int
    phone: str
    terms_version: int = 0
    agree: bool = False


@router.post("/apply")
def apply(body: ApplyIn, request: Request, db: Session = Depends(get_db)):
    ip = _limit(request, body.tabel or "x", "regapply", count=False)
    try:
        a = R.submit(db, body.model_dump(), ip)
    except HTTPException:
        throttle.register_fail(body.tabel or "x", ip, "regapply")      # faqat xato urinishlar sanaladi
        raise
    log(db, f"ariza#{a.id}", "ariza_yuborildi", f"{a.full_name}, tabel {a.tabel}, {a.role}, {a.phone}")
    db.commit()
    return {"id": a.id, "status": a.status}


# ----------------------------------------------------------------------------- Arizalar (ko'rib chiqish)
@router.get("/apps")
def apps(status: str = "new", q: str = "", district_id: int | None = None, _: User = Depends(need("users.apply")),
         db: Session = Depends(get_db)):
    return R.listing(db, status, q, district_id)


class ApproveIn(BaseModel):
    role: str | None = None
    district_id: int | None = None


@router.post("/apps/{aid}/approve")
def approve(aid: int, body: ApproveIn, request: Request, me: User = Depends(need("users.apply")), db: Session = Depends(get_db)):
    a, pw = R.approve(db, me, aid, body.role, body.district_id, _site(request))
    log(db, me.username, "ariza_tasdiqlandi", f"№{a.id} {a.full_name} → login {a.username}" + (f" ({a.reason})" if a.reason else ""))
    db.commit()
    return {"app": R.app_out(a, R._dnames(db)), "password": pw}


class EditIn(BaseModel):
    full_name: str
    tabel: str
    role: str
    district_id: int


@router.put("/apps/{aid}")
def edit(aid: int, body: EditIn, me: User = Depends(need("users.apply")), db: Session = Depends(get_db)):
    a, ch = R.edit(db, me, aid, body.model_dump())
    log(db, me.username, "ariza_tahrirlandi", f"№{a.id}: " + "; ".join(ch))
    db.commit()
    return {"app": R.app_out(a, R._dnames(db))}


class RejectIn(BaseModel):
    reason: str


@router.post("/apps/{aid}/reject")
def reject(aid: int, body: RejectIn, request: Request, me: User = Depends(need("users.apply")), db: Session = Depends(get_db)):
    a = R.reject(db, me, aid, body.reason, _site(request))
    log(db, me.username, "ariza_rad_etildi", f"№{a.id} {a.full_name}: {a.reason}")
    db.commit()
    return {"app": R.app_out(a, R._dnames(db))}
