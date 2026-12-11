"""Zayavkalar (SIM kartalar): svod, zayavkalar, markaziy ombor (kirim), tumanga berish, o'rnatish, buzilgan/yo'qolganni
tasdiqlash, qidiruv va Excel. Tuman bo'yicha cheklash — services/scope.py (district_ids)."""
from datetime import date, datetime
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import has_perm, log, need
from ..models import User
from ..services import scope as S
from ..services import zayavka as Z

router = APIRouter(prefix="/zayavka", tags=["zayavka"])
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MAX_XLSX = 10 * 1048576


def _allowed(db: Session, user: User):
    return S.district_ids(db, user)


def _file(blob: bytes, name: str) -> Response:
    return Response(blob, media_type=XLSX, headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})


def _day(s: str | None) -> date | None:
    if not s:
        return None
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        raise HTTPException(400, "Sana noto'g'ri (YYYY-MM-DD)") from None


class ReqIn(BaseModel):
    district_id: int
    oper: str
    qty: int
    note: str = ""


class ReasonIn(BaseModel):
    reason: str = ""


class IccidsIn(BaseModel):
    iccids: list[str]


class CheckIn(BaseModel):
    iccids: list[str]
    mode: str = "stock"            # stock | issue
    request_id: int | None = None


class ReceiptIn(BaseModel):
    oper: str
    doc_no: str = ""
    doc_date: str = ""
    note: str = ""
    iccids: list[str]


class InstallIn(BaseModel):
    device_no: str


class NoteIn(BaseModel):
    note: str = ""


class ReportIn(BaseModel):
    kind: str
    note: str = ""


class ConfirmIn(BaseModel):
    ok: bool
    note: str = ""


# ----------------------------------------------------------------------------- umumiy
@router.get("/meta")
def meta(db: Session = Depends(get_db), user: User = Depends(need("zv.view"))):
    allowed = _allowed(db, user)
    return {"districts": Z.districts(db, allowed), "opers": Z.OPERS, "status": Z.STATUS, "req_status": Z.REQ_STATUS,
            "restricted": allowed is not None,
            "can": {c.split(".")[1]: has_perm(user, c) for c in
                    ("zv.download", "zv.request", "zv.install", "zv.stock", "zv.issue", "zv.confirm")}}


@router.get("/svod")
def svod(db: Session = Depends(get_db), user: User = Depends(need("zv.view"))):
    return Z.svod(db, _allowed(db, user))


@router.get("/svod/download")
def svod_download(db: Session = Depends(get_db), user: User = Depends(need("zv.download"))):
    d = Z.svod(db, _allowed(db, user))
    log(db, user.username, "zv_eksport", "svod")
    db.commit()
    return _file(Z.svod_xlsx(d), f"SIM_kartalar_svodi_{datetime.now():%d.%m.%Y_%H%M}.xlsx")


# ----------------------------------------------------------------------------- zayavkalar
@router.get("/requests")
def requests(status: str = "", district_id: int | None = None, oper: str = "", db: Session = Depends(get_db),
             user: User = Depends(need("zv.view"))):
    return Z.list_requests(db, _allowed(db, user), status, district_id, oper)


@router.get("/requests/download")
def requests_download(status: str = "", district_id: int | None = None, oper: str = "", db: Session = Depends(get_db),
                      user: User = Depends(need("zv.download"))):
    items = Z.list_requests(db, _allowed(db, user), status, district_id, oper)
    log(db, user.username, "zv_eksport", "zayavkalar")
    db.commit()
    return _file(Z.table_xlsx(f"Zayavkalar — {datetime.now():%d.%m.%Y %H:%M}", Z.REQ_HEAD, Z.req_rows(items)),
                 f"Zayavkalar_{datetime.now():%d.%m.%Y}.xlsx")


@router.get("/requests/{rid}")
def request_detail(rid: int, db: Session = Depends(get_db), user: User = Depends(need("zv.view"))):
    return Z.request_detail(db, _allowed(db, user), rid)


@router.post("/requests")
def create_request(body: ReqIn, db: Session = Depends(get_db), user: User = Depends(need("zv.request"))):
    r = Z.create_request(db, user.username, _allowed(db, user), body.district_id, body.oper, body.qty, body.note)
    log(db, user.username, "zv_zayavka", f"№{r.id}: {r.district_name}, {Z.OPERS[r.oper]}, {r.qty} ta")
    db.commit()
    return Z.req_out(r, Z.dnames(db))


@router.post("/requests/{rid}/cancel")
def cancel_request(rid: int, body: ReasonIn, db: Session = Depends(get_db), user: User = Depends(need("zv.view"))):
    # Tuman (zayavka bergan) o'z tumani zayavkasini, markaz (SIM beruvchi) istalganini bekor qiladi
    if has_perm(user, "zv.issue"):
        allowed = None
    elif has_perm(user, "zv.request"):
        allowed = _allowed(db, user)
    else:
        raise HTTPException(403, "Bu amal uchun ruxsat yo'q")
    r = Z.cancel_request(db, user.username, allowed, rid, body.reason)
    log(db, user.username, "zv_bekor", f"zayavka №{r.id}" + (f": {r.close_reason}" if r.close_reason else ""))
    db.commit()
    return Z.req_out(r, Z.dnames(db))


@router.post("/requests/{rid}/close")
def close_request(rid: int, body: ReasonIn, db: Session = Depends(get_db), user: User = Depends(need("zv.issue"))):
    S.deny_if_restricted(db, user, "Zayavkani yopish")
    r = Z.close_request(db, user.username, rid, body.reason)
    log(db, user.username, "zv_yopish", f"zayavka №{r.id} ({r.issued}/{r.qty}): {r.close_reason}")
    db.commit()
    return Z.req_out(r, Z.dnames(db))


@router.post("/requests/{rid}/issue")
def issue(rid: int, body: IccidsIn, db: Session = Depends(get_db), user: User = Depends(need("zv.issue"))):
    S.deny_if_restricted(db, user, "SIM berish")
    res = Z.issue(db, user.username, rid, body.iccids)
    if not res["ok"]:
        db.rollback()
        return res
    log(db, user.username, "zv_berish", f"zayavka №{rid}: {res['issued']} ta SIM")
    db.commit()
    return res


# ----------------------------------------------------------------------------- ombor
@router.post("/check")
def check(body: CheckIn, db: Session = Depends(get_db), user: User = Depends(need("zv.view"))):
    if not (has_perm(user, "zv.stock") or has_perm(user, "zv.issue")):
        raise HTTPException(403, "Bu amal uchun ruxsat yo'q")
    return Z.check(db, body.iccids, "stock" if body.mode == "stock" else "issue", body.request_id)


@router.post("/parse-xlsx")
async def parse_xlsx(file: UploadFile = File(...), user: User = Depends(need("zv.stock"))):
    blob = await file.read(MAX_XLSX + 1)
    if len(blob) > MAX_XLSX:
        raise HTTPException(413, "Fayl juda katta (10 MB dan oshmasin)")
    return {"iccids": Z.parse_xlsx(blob)}


@router.get("/receipts")
def receipts(db: Session = Depends(get_db), user: User = Depends(need("zv.stock"))):
    return Z.receipts(db)


@router.post("/receipts")
def add_receipt(body: ReceiptIn, db: Session = Depends(get_db), user: User = Depends(need("zv.stock"))):
    S.deny_if_restricted(db, user, "Omborga kirim")
    res = Z.add_receipt(db, user.username, body.oper, body.doc_no, body.doc_date, body.note, body.iccids)
    if not res["ok"]:
        db.rollback()
        return res
    log(db, user.username, "zv_kirim", f"kirim №{res['id']}: {Z.OPERS[Z.oper_key(body.oper)]}, {res['qty']} ta")
    db.commit()
    return res


@router.delete("/sims/{sid}")
def delete_stock(sid: int, db: Session = Depends(get_db), user: User = Depends(need("zv.stock"))):
    S.deny_if_restricted(db, user, "Ombordan o'chirish")
    iccid = Z.delete_stock(db, user.username, sid)
    log(db, user.username, "zv_ochirish", iccid)
    db.commit()
    return {"ok": True}


# ----------------------------------------------------------------------------- SIM kartalar
@router.get("/sims")
def sims(status: str = "", district_id: int | None = None, oper: str = "", q: str = "", age: str = "", page: int = 1,
         size: int = 100, db: Session = Depends(get_db), user: User = Depends(need("zv.view"))):
    return Z.list_sims(db, _allowed(db, user), page, size, status=status, district_id=district_id, oper=oper, q=q, age=age)


@router.get("/sims/download")
def sims_download(status: str = "", district_id: int | None = None, oper: str = "", q: str = "", age: str = "",
                  db: Session = Depends(get_db), user: User = Depends(need("zv.download"))):
    items = Z.all_sims(db, _allowed(db, user), status=status, district_id=district_id, oper=oper, q=q, age=age)
    log(db, user.username, "zv_eksport", f"SIM kartalar ({len(items)})")
    db.commit()
    return _file(Z.table_xlsx(f"SIM kartalar — {datetime.now():%d.%m.%Y %H:%M}", Z.SIM_HEAD, Z.sims_rows(items)),
                 f"SIM_kartalar_{datetime.now():%d.%m.%Y}.xlsx")


@router.post("/sims/{sid}/install")
def install(sid: int, body: InstallIn, db: Session = Depends(get_db), user: User = Depends(need("zv.install"))):
    s = Z.install(db, user.username, _allowed(db, user), sid, body.device_no)
    log(db, user.username, "zv_ornatish", f"{s['iccid']} → {s['device_no']}")
    db.commit()
    return s


@router.post("/sims/{sid}/uninstall")
def uninstall(sid: int, body: NoteIn, db: Session = Depends(get_db), user: User = Depends(need("zv.install"))):
    s = Z.uninstall(db, user.username, _allowed(db, user), sid, body.note)
    log(db, user.username, "zv_demontaj", f"{s['iccid']} ({s['last_device']})")
    db.commit()
    return s


@router.post("/sims/{sid}/report")
def report(sid: int, body: ReportIn, db: Session = Depends(get_db), user: User = Depends(need("zv.install"))):
    s = Z.report(db, user.username, _allowed(db, user), sid, body.kind, body.note)
    log(db, user.username, "zv_xabar", f"{s['iccid']}: {Z.STATUS[body.kind]}")
    db.commit()
    return s


@router.post("/sims/{sid}/unreport")
def unreport(sid: int, db: Session = Depends(get_db), user: User = Depends(need("zv.install"))):
    s = Z.unreport(db, user.username, _allowed(db, user), sid)
    log(db, user.username, "zv_xabar_qaytarish", s["iccid"])
    db.commit()
    return s


@router.post("/sims/{sid}/confirm")
def confirm(sid: int, body: ConfirmIn, db: Session = Depends(get_db), user: User = Depends(need("zv.confirm"))):
    S.deny_if_restricted(db, user, "Tasdiqlash")
    s = Z.confirm(db, user.username, sid, body.ok, body.note)
    log(db, user.username, "zv_tasdiq" if body.ok else "zv_rad", s["iccid"])
    db.commit()
    return s


@router.post("/sims/{sid}/block")
def block(sid: int, body: NoteIn, db: Session = Depends(get_db), user: User = Depends(need("zv.confirm"))):
    S.deny_if_restricted(db, user, "Bloklash")
    s = Z.block(db, user.username, sid, body.note)
    log(db, user.username, "zv_blok", s["iccid"])
    db.commit()
    return s


@router.post("/sims/{sid}/return")
def return_stock(sid: int, body: NoteIn, db: Session = Depends(get_db), user: User = Depends(need("zv.issue"))):
    S.deny_if_restricted(db, user, "Omborga qaytarish")
    s = Z.return_stock(db, user.username, sid, body.note)
    log(db, user.username, "zv_qaytarish", s["iccid"])
    db.commit()
    return s


# ----------------------------------------------------------------------------- qidiruv va tarix
@router.get("/search")
def search(q: str = "", db: Session = Depends(get_db), user: User = Depends(need("zv.view"))):
    return Z.search(db, _allowed(db, user), q)


@router.get("/events/download")
def events_download(date_from: str = "", date_to: str = "", db: Session = Depends(get_db),
                    user: User = Depends(need("zv.download"))):
    items = Z.events(db, _allowed(db, user), _day(date_from), _day(date_to))
    log(db, user.username, "zv_eksport", f"tarix ({len(items)})")
    db.commit()
    return _file(Z.table_xlsx(f"SIM kartalar tarixi — {datetime.now():%d.%m.%Y %H:%M}", Z.EV_HEAD, Z.ev_rows(items)),
                 f"SIM_tarixi_{datetime.now():%d.%m.%Y}.xlsx")
