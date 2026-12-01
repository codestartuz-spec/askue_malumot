"""Elektron aktlar (ASKUE va Yo'qotishlardan ALOHIDA): svod, dashboard, nomma-nom ro'yxat, Excel yuklash, tuman huquqlari."""
from datetime import datetime
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import current_user, has_perm, log, need, need_any, sadmin_only
from ..models import AktAct, AktDistrict, AktSnapshot, AktUpload, AktUserScope, User
from ..services import akt as A

router = APIRouter(prefix="/akt", tags=["akt"])
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MAX_XLSX = 40 * 1048576
ANY = ("akt.view", "akt.analysis", "akt.list", "akt.upload", "akt.settings")


def _allowed(db: Session, user: User):
    return A.scope(db, user)


def _wrap(fn, *a, **k):
    try:
        return fn(*a, **k)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None


@router.get("/meta")
def meta(db: Session = Depends(get_db), user: User = Depends(need_any(*ANY))):
    allowed = _allowed(db, user)
    A.seed_districts(db)
    db.commit()
    snaps = [d.isoformat() for (d,) in db.execute(select(func.date(AktSnapshot.snap_at)).distinct().order_by(func.date(AktSnapshot.snap_at)))]
    return {"districts": A.districts(db, allowed), "statuses": A.STATUSES, "last": A.up_out(A.last_upload(db)),
            "scope": None if allowed is None else sorted(allowed), "snap_dates": snaps, **A.meta_filters(db, allowed)}


@router.get("/svod")
def svod(mode: str = "created", frm: str | None = Query(None, alias="from"), to: str | None = None, date: str | None = None,
         cmp: str | None = None, db: Session = Depends(get_db), user: User = Depends(need("akt.view"))):
    allowed = _allowed(db, user)
    if mode == "asof":
        if not date:
            raise HTTPException(400, "Sana kiritilmagan")
        return _wrap(A.svod_asof, db, allowed, date, cmp or None)
    return _wrap(A.svod_live, db, allowed, frm, to)


@router.get("/svod/download")
def svod_download(mode: str = "created", frm: str | None = Query(None, alias="from"), to: str | None = None, date: str | None = None,
                  metric: str = "n", view: str = "all", fmt: str = Query("xlsx", pattern="^(xlsx|pdf)$"),
                  db: Session = Depends(get_db), user: User = Depends(need("akt.download"))):
    if not has_perm(user, "akt.view"):
        raise HTTPException(403, "Ruxsat yo'q")
    allowed = _allowed(db, user)
    if mode == "asof":
        if not date:
            raise HTTPException(400, "Sana kiritilmagan")
        d = _wrap(A.svod_asof, db, allowed, date, None)
        if d.get("empty"):
            raise HTTPException(404, "Bu sanagacha yuklangan fayl yo'q")
        cap = f"Akt jadvali — {date[8:10]}.{date[5:7]}.{date[:4]} holati bo'yicha ({A._METRICS.get(metric, A._METRICS['n'])[0]})"
    else:
        d = _wrap(A.svod_live, db, allowed, frm, to)
        per = f"{frm or 'boshidan'} – {to or 'hozirgacha'}"
        cap = f"Akt jadvali — yaratilgan: {per} ({A._METRICS.get(metric, A._METRICS['n'])[0]})"
    last = A.up_out(A.last_upload(db))
    if last:
        cap += f" • yangilangan: {last['at'][8:10]}.{last['at'][5:7]}.{last['at'][:4]} {last['at'][11:16]}"
    tables = A.svod_tables(d, metric, view)
    blob = A.svod_xlsx(tables, cap) if fmt == "xlsx" else A.svod_pdf(tables, cap)
    name = f"Akt_jadvali_{datetime.now():%d.%m.%Y}.{fmt}"
    log(db, user.username, "akt_eksport", f"svod {fmt}")
    db.commit()
    return Response(blob, media_type=XLSX if fmt == "xlsx" else "application/pdf",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})


@router.get("/dashboard")
def dashboard(frm: str | None = Query(None, alias="from"), to: str | None = None, db: Session = Depends(get_db),
              user: User = Depends(need("akt.analysis"))):
    return _wrap(A.dashboard, db, _allowed(db, user), frm, to)


def _flt(coato, turi, status, article, frm, to, q, billing):
    return {"coato": coato or None, "turi": turi or None, "status": status or None, "article": article or None,
            "dfrom": frm or None, "dto": to or None, "q": q or None, "billing": billing or None}


@router.get("/acts")
def acts(coato: str = "", turi: str = "", status: str = "", article: str = "", frm: str = Query("", alias="from"), to: str = "",
         q: str = "", billing: str = "", sort: str = "created_at", dir: str = "desc", page: int = 1, size: int = 50,
         db: Session = Depends(get_db), user: User = Depends(need("akt.list"))):
    f = _flt(coato, turi, status, article, frm, to, q, billing)
    return _wrap(A.list_acts, db, _allowed(db, user), **f, sort=sort, dir="asc" if dir == "asc" else "desc", page=page, size=size)


@router.get("/acts/download")
def acts_download(coato: str = "", turi: str = "", status: str = "", article: str = "", frm: str = Query("", alias="from"), to: str = "",
                  q: str = "", billing: str = "", sort: str = "created_at", dir: str = "desc",
                  db: Session = Depends(get_db), user: User = Depends(need("akt.download"))):
    f = _flt(coato, turi, status, article, frm, to, q, billing)
    blob, n = _wrap(A.export_xlsx, db, _allowed(db, user), sort=sort, dir="asc" if dir == "asc" else "desc", **f)
    name = "Aktlar"
    if coato:
        nm = next((d["name"] for d in A.districts(db, None) if d["code"] == coato), coato)
        name += "_" + nm.replace(" ", "_")
    if status:
        name += "_" + status.replace(" ", "_")
    if turi:
        name += "_" + turi
    name = name.replace("'", "").replace("/", "-") + f"_{datetime.now():%d.%m.%Y}.xlsx"
    log(db, user.username, "akt_eksport", f"{name}: {n} ta")
    db.commit()
    return Response(blob, media_type=XLSX, headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})


# ----------------------------------------------------------------------------- yuklash va sozlamalar
@router.post("/upload")
async def upload(file: UploadFile = File(...), db: Session = Depends(get_db), user: User = Depends(need("akt.upload"))):
    blob = await file.read(MAX_XLSX + 1)
    if len(blob) > MAX_XLSX:
        raise HTTPException(413, "Fayl juda katta (40 MB gacha)")
    if not (file.filename or "").lower().endswith(".xlsx"):
        raise HTTPException(400, "Faqat .xlsx fayl yuklanadi")
    parsed = _wrap(A.parse_xlsx, blob)
    lu = A.last_upload(db)
    if lu and lu.stamp and parsed["stamp"] and parsed["stamp"] < lu.stamp:
        raise HTTPException(409, f"Bu fayl ({parsed['stamp']:%d.%m.%Y %H:%M}) oxirgi yuklanganidan ({lu.stamp:%d.%m.%Y %H:%M}) eski — "
                                 "yangiroq faylni yuklang")
    A.seed_districts(db)
    up = A.apply_upload(db, parsed, user.username, file.filename or "akt.xlsx")
    log(db, user.username, "akt_yuklandi", f"{file.filename}: {up.n_rows} ta (+{up.n_new}, ~{up.n_changed}, -{up.n_removed})")
    db.commit()
    return A.up_out(up)


@router.get("/uploads")
def uploads(db: Session = Depends(get_db), _: User = Depends(need_any("akt.upload", "akt.settings"))):
    rows = db.scalars(select(AktUpload).order_by(AktUpload.id.desc()).limit(60)).all()
    return {"items": [A.up_out(u) for u in rows]}


class DistIn(BaseModel):
    code: str
    name: str = ""
    active: bool = True


class SettingsIn(BaseModel):
    districts: list[DistIn]


def _settings(db: Session) -> dict:
    A.seed_districts(db)
    cnt = dict(db.execute(select(AktAct.coato, func.count()).group_by(AktAct.coato)).all())
    return {"districts": [{"code": d.code, "name": d.name, "active": d.active, "n": int(cnt.get(d.code, 0))}
                          for d in db.scalars(select(AktDistrict).order_by(AktDistrict.pos, AktDistrict.code))]}


@router.get("/settings")
def get_settings(db: Session = Depends(get_db), _: User = Depends(need("akt.settings"))):
    out = _settings(db)
    db.commit()
    return out


@router.put("/settings")
def put_settings(body: SettingsIn, db: Session = Depends(get_db), user: User = Depends(need("akt.settings"))):
    seen, names = set(), set()
    for d in body.districts:
        code, nm = d.code.strip(), d.name.strip()
        if not code or len(code) > 12 or not code.isalnum():
            raise HTTPException(400, "Tuman kodi harf/raqamlardan iborat bo'lsin (12 tagacha)")
        if code in seen:
            raise HTTPException(400, f"Kod takrorlangan: {code}")
        if len(nm) > 120:
            raise HTTPException(400, "Tuman nomi 120 belgidan oshmasin")
        if nm and nm.lower() in names:
            raise HTTPException(400, f"Tuman nomi takrorlangan: {nm}")
        seen.add(code)
        names.add(nm.lower())
    old = {d.code: d for d in db.scalars(select(AktDistrict))}
    used = {c for (c,) in db.execute(select(AktAct.coato).distinct())}
    gone = [c for c in old if c not in seen]
    bad = [c for c in gone if c in used]
    if bad:
        raise HTTPException(400, "Aktlari bor tumanni o'chirib bo'lmaydi: " + ", ".join(f"{c} ({old[c].name or '—'})" for c in bad))
    for c in gone:
        db.delete(old[c])
    for i, d in enumerate(body.districts, 1):
        code = d.code.strip()
        row = old.get(code)
        if row is None:
            db.add(AktDistrict(code=code, name=d.name.strip(), pos=i, active=d.active))
        else:
            row.name, row.pos, row.active = d.name.strip(), i, d.active
    log(db, user.username, "akt_sozlama", f"{len(body.districts)} ta tuman kodi")
    db.commit()
    return _settings(db)


# ----------------------------------------------------------------------------- tuman huquqlari (sadmin)
class ScopeIn(BaseModel):
    mode: str = "all"
    codes: list[str] = []


@router.get("/access")
def access(db: Session = Depends(get_db), _: User = Depends(sadmin_only)):
    A.seed_districts(db)
    sc = {s.user_id: s for s in db.scalars(select(AktUserScope))}
    users = []
    for u in db.scalars(select(User).where(User.is_super.is_(False)).order_by(User.username)):
        s = sc.get(u.id)
        users.append({"id": u.id, "username": u.username, "full_name": u.full_name, "is_active": u.is_active,
                      "akt": sorted(p for p in (u.perms or []) if p.startswith("akt.")),
                      "mode": s.mode if s else "all", "codes": list(s.codes or []) if s else []})
    db.commit()
    return {"districts": [{"code": d.code, "name": d.name or f"Kod {d.code}", "active": d.active}
                          for d in db.scalars(select(AktDistrict).order_by(AktDistrict.pos, AktDistrict.code))], "users": users}


@router.put("/access/{uid}")
def put_access(uid: int, body: ScopeIn, db: Session = Depends(get_db), me: User = Depends(sadmin_only)):
    u = db.get(User, uid)
    if not u or u.is_super:
        raise HTTPException(404, "Xodim topilmadi")
    if body.mode not in ("all", "selected"):
        raise HTTPException(400, "Rejim noto'g'ri")
    valid = {c for (c,) in db.execute(select(AktDistrict.code))}
    codes = sorted({c for c in body.codes if c in valid})
    s = db.get(AktUserScope, uid)
    if s is None:
        s = AktUserScope(user_id=uid)
        db.add(s)
    s.mode, s.codes = body.mode, (codes if body.mode == "selected" else [])
    log(db, me.username, "akt_tuman_huquqi", f"{u.username}: {'hamma tuman' if s.mode == 'all' else ', '.join(codes) or 'tuman yo`q'}")
    db.commit()
    return {"id": uid, "mode": s.mode, "codes": s.codes}


@router.get("/me")
def me(db: Session = Depends(get_db), user: User = Depends(current_user)):
    a = A.scope(db, user)
    return {"scope": None if a is None else sorted(a), "has": any(has_perm(user, c) for c in ANY)}
