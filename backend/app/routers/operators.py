"""Aloqa operatorlari: CAS «Online Device Monitoring» Excel → konsentrator/hisoblagich jadvallari, nomma-nom ro'yxat,
Excel eksport, yuklash (sinxronlash), arxiv va sanalar bo'yicha solishtirish. Tuman bo'yicha cheklash shu yerda."""
from datetime import date, datetime
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import current_user, has_perm, log, need, need_any
from ..models import OpUpload, User
from ..services import operators as O
from ..services import scope as S

router = APIRouter(prefix="/operators", tags=["operators"])
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MAX_XLSX = 60 * 1048576
ANY = ("op.view", "op.upload")


def _allowed(db: Session, user: User):
    return S.keys(db, user, "nom")


def _day(s: str | None) -> date | None:
    if not s:
        return None
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        raise HTTPException(400, "Sana noto'g'ri (YYYY-MM-DD)") from None


def _kind(k: str) -> str:
    if k not in ("all", *O.KINDS):
        raise HTTPException(400, "Tur noto'g'ri")
    return k


@router.get("/meta")
def meta(db: Session = Depends(get_db), user: User = Depends(need_any(*ANY))):
    return O.meta(db, _allowed(db, user))


@router.get("/table")
def table(kind: str = "all", date: str = "", db: Session = Depends(get_db), user: User = Depends(need("op.view"))):
    d = _day(date)
    if d and not has_perm(user, "op.compare"):
        raise HTTPException(403, "Arxivdagi sanani ko'rish uchun ruxsat yo'q")
    return O.table(db, _allowed(db, user), _kind(kind), d)


@router.get("/table/download")
def table_download(kind: str = "all", date: str = "", db: Session = Depends(get_db), user: User = Depends(need("op.download"))):
    if not has_perm(user, "op.view"):
        raise HTTPException(403, "Ruxsat yo'q")
    d = _day(date)
    if d and not has_perm(user, "op.compare"):
        raise HTTPException(403, "Arxivdagi sanani ko'rish uchun ruxsat yo'q")
    t = O.table(db, _allowed(db, user), _kind(kind), d)
    if t["empty"]:
        raise HTTPException(404, "Bu sanagacha yuklangan fayl yo'q")
    cap = ", ".join(f"{O.KIND_NAMES[k]}: {datetime.fromisoformat(a['stamp']):%d.%m.%Y %H:%M}" for k, a in t["asof"].items() if a)
    blob = O.table_xlsx(t, f"Aloqa operatorlari — {'Jami' if kind == 'all' else O.KIND_NAMES[kind]} ({cap})")
    name = f"Aloqa_operatorlari_{'jami' if kind == 'all' else O.KIND_NAMES[kind].lower()}_{datetime.now():%d.%m.%Y}.xlsx"
    log(db, user.username, "op_eksport", f"jadval {kind}")
    db.commit()
    return Response(blob, media_type=XLSX, headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})


@router.get("/list")
def devices(kind: str = "all", esp: str = "", status: str = "", bucket: str = "", oper: str = "", q: str = "", sort: str = "esp",
            dir: str = "asc", page: int = 1, size: int = 50, db: Session = Depends(get_db), user: User = Depends(need("op.list"))):
    return O.list_devices(db, _allowed(db, user), kind=_kind(kind), esp=esp, status=status, bucket=bucket, oper=oper, q=q, sort=sort,
                          dir="desc" if dir == "desc" else "asc", page=page, size=size)


@router.get("/list/download")
def devices_download(kind: str = "all", esp: str = "", status: str = "", bucket: str = "", oper: str = "", q: str = "", sort: str = "esp",
                     dir: str = "asc", db: Session = Depends(get_db), user: User = Depends(need("op.download"))):
    if not has_perm(user, "op.list"):
        raise HTTPException(403, "Ruxsat yo'q")
    blob, n = O.export_devices(db, _allowed(db, user), kind=_kind(kind), esp=esp, status=status, bucket=bucket, oper=oper, q=q,
                               sort=sort, dir="desc" if dir == "desc" else "asc")
    part = [O.KIND_NAMES[kind] if kind != "all" else "Qurilmalar", {"on": "Online", "off": "Offline"}.get(status, ""),
            {"today": "bugun", "b1": "1-30", "b2": "30-90", "b3": "90+"}.get(bucket, ""), oper]
    name = "_".join(p for p in part if p).replace(" ", "_").replace("/", "-") + f"_{datetime.now():%d.%m.%Y}.xlsx"
    log(db, user.username, "op_eksport", f"{name}: {n} ta")
    db.commit()
    return Response(blob, media_type=XLSX, headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})


# ----------------------------------------------------------------------------- yuklash va arxiv
@router.post("/upload")
async def upload(file: UploadFile = File(...), force: bool = False, db: Session = Depends(get_db), user: User = Depends(need("op.upload"))):
    S.deny_if_restricted(db, user, "Fayl yuklash")
    blob = await file.read(MAX_XLSX + 1)
    if len(blob) > MAX_XLSX:
        raise HTTPException(413, "Fayl juda katta (60 MB gacha)")
    name = file.filename or "operators.xlsx"
    if not name.lower().endswith(".xlsx"):
        raise HTTPException(400, "Faqat .xlsx fayl yuklanadi")
    try:
        parsed = O.parse_xlsx(blob)
        stamp = O.stamp_from_name(name) or datetime.now().replace(microsecond=0)
        O.check_order(db, parsed, stamp)
        if not force:
            O.check_shrink(db, parsed)
    except ValueError as e:
        raise HTTPException(409 if ("eski" in str(e) or str(e).startswith("Ogohlantirish")) else 400, str(e)) from None
    ups = O.apply_upload(db, parsed, stamp, user.username, name)
    log(db, user.username, "op_yuklandi", f"{name}: " + ", ".join(f"{u.kind} {u.n_rows} (+{u.n_new}, ~{u.n_changed}, -{u.n_removed})" for u in ups))
    db.commit()
    return {"items": [O.up_out(u) for u in ups], "stamp": stamp.isoformat(), "no_stamp": O.stamp_from_name(name) is None}


@router.get("/uploads")
def uploads(db: Session = Depends(get_db), _: User = Depends(need_any(*ANY))):
    return {"items": O.history(db)}


@router.delete("/uploads/{uid}")
def delete_upload(uid: int, db: Session = Depends(get_db), user: User = Depends(need("op.delete"))):
    S.deny_if_restricted(db, user, "Arxivdan o'chirish")
    up = db.get(OpUpload, uid)
    if not up:
        raise HTTPException(404, "Yozuv topilmadi")
    try:
        O.delete_upload(db, up)
    except ValueError as e:
        raise HTTPException(409, str(e)) from None
    log(db, user.username, "op_ochirildi", f"{up.filename} ({up.kind}, {up.snap_day})")
    db.commit()
    return {"ok": True}
