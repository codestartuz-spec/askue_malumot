"""Zayavkalar (SIM kartalar): svod, zayavkalar (bir zayavkada 4 tagacha operator), markaziy ombor (kirim), tumanga to'liq
berish va hisob varaq faktura (PDF), fakturani ekranda imzolash, o'rnatish, buzilgan/yo'qolganni tasdiqlash, qidiruv,
Excel, oylik statistika, bo'lim sozlamalari, imzo rasmlari va arxivni tozalash. Tuman bo'yicha cheklash — services/scope.py (district_ids)."""
from datetime import date, datetime
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import has_perm, log, need, need_any, sadmin_only
from ..models import User, ZvRequest
from ..perms import is_tuman
from ..services import scope as S
from ..services import zayavka as Z
from ..services import zv_cas as C
from ..services import zv_faktura as F

router = APIRouter(prefix="/zayavka", tags=["zayavka"])
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MAX_XLSX = 10 * 1048576
MAX_CAS = 40 * 1048576


def _allowed(db: Session, user: User):
    return S.district_ids(db, user)


def _file(blob: bytes, name: str) -> Response:
    return Response(blob, media_type=XLSX, headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})


def _pdf(blob: bytes, name: str, inline: bool = True) -> Response:
    disp = "inline" if inline else "attachment"
    return Response(blob, media_type="application/pdf",
                    headers={"Content-Disposition": f"{disp}; filename*=UTF-8''{quote(name)}", "Cache-Control": "no-store"})


def _png(blob: bytes | None) -> Response:
    if not blob:
        raise HTTPException(404, "Imzo yuklanmagan")
    return Response(blob, media_type="image/png", headers={"Cache-Control": "no-store"})


def needs_sign(user: User) -> bool:
    """Imzo rasmi talab qilinadiganlar: sadmin va adminlar (SIM beruvchi tomon). Rahbar va tuman rahbariga kerak emas."""
    return user.is_super or user.role == "admin"


def _sign_gate(user: User, what: str) -> None:
    if needs_sign(user) and not F.has_sign(user.id):
        raise HTTPException(403, f"{what} uchun profilingizga imzo rasmi yuklang («Mening profilim» → Imzo)")


def _rout(db: Session, r: ZvRequest) -> dict:
    return Z.one_request(db, r)


def _day(s: str | None) -> date | None:
    if not s:
        return None
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        raise HTTPException(400, "Sana noto'g'ri (YYYY-MM-DD)") from None


class ReqIn(BaseModel):
    district_id: int
    qtys: dict[str, int | str | None]          # {operator: soni}; 0 / bo'sh — olinmaydi
    note: str = ""


class ReduceIn(BaseModel):
    qtys: dict[str, int | str | None]
    reason: str = ""


class IssueIn(BaseModel):
    picks: dict[str, list[str]]                # {operator: [ICCID, ...]}


class ReasonIn(BaseModel):
    reason: str = ""
    return_ids: list[int] | None = None        # berilgan zayavka bekor qilinganda omborga qaytariladigan SIMlar


class MoveIn(BaseModel):
    district_id: int
    reason: str = ""


class IdsIn(BaseModel):
    ids: list[int] = []
    note: str = ""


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


class SignIn(BaseModel):
    image: str                                 # canvas.toDataURL("image/png")


class ClearIn(BaseModel):
    confirm: str = ""


CLEAR_WORD = "TOZALASH"


# ----------------------------------------------------------------------------- umumiy
@router.get("/meta")
def meta(db: Session = Depends(get_db), user: User = Depends(need("zv.view"))):
    allowed = _allowed(db, user)
    return {"districts": Z.districts(db, allowed), "opers": Z.OPERS, "status": Z.STATUS, "req_status": Z.REQ_STATUS,
            "restricted": allowed is not None, "is_super": user.is_super, "is_tuman": is_tuman(user), "me": user.username, "needs_sign": needs_sign(user), "sign_ok": F.has_sign(user.id),
            "setup": F.ready(db) if has_perm(user, "zv.issue") else "",
            "can": {c.split(".")[1]: has_perm(user, c) for c in
                    ("zv.download", "zv.request", "zv.install", "zv.stock", "zv.issue", "zv.confirm", "zv.settings", "zv.cas")},
            "cas_states": C.STATES, "cas_warns": C.WARNS}


@router.get("/svod")
def svod(db: Session = Depends(get_db), user: User = Depends(need("zv.view"))):
    return Z.svod(db, _allowed(db, user))


@router.get("/svod/download")
def svod_download(db: Session = Depends(get_db), user: User = Depends(need("zv.download"))):
    allowed = _allowed(db, user)
    d = Z.svod(db, allowed)
    if allowed is not None:                    # tuman foydalanuvchisiga markaziy ombor ko'rsatilmaydi
        d["stock"] = None
    log(db, user.username, "zv_eksport", "svod")
    db.commit()
    return _file(Z.svod_xlsx(d), f"SIM_kartalar_svodi_{datetime.now():%d.%m.%Y_%H%M}.xlsx")


# ----------------------------------------------------------------------------- zayavkalar
@router.get("/requests")
def requests(status: str = "", district_id: int | None = None, oper: str = "", db: Session = Depends(get_db),
             user: User = Depends(need("zv.view"))):
    return Z.list_requests(db, _allowed(db, user), status, district_id, oper)


@router.get("/requests/stats")
def requests_stats(db: Session = Depends(get_db), user: User = Depends(need("zv.view"))):
    return Z.req_stats(db, _allowed(db, user))


@router.get("/stats")
def stats(months: int = 12, oper: str = "", district_id: int | None = None, db: Session = Depends(get_db),
          user: User = Depends(need("zv.view"))):
    return Z.stats(db, _allowed(db, user), months, oper, district_id)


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
    r = Z.create_request(db, user.username, _allowed(db, user), body.district_id, body.qtys, body.note)
    out = _rout(db, r)
    log(db, user.username, "zv_zayavka", f"№{r.id}: {r.district_name}, " +
        ", ".join(f"{Z.OPERS[op]} {v['qty']}" for op, v in out["lines"].items()))
    db.commit()
    return out


@router.post("/requests/{rid}/cancel")
def cancel_request(rid: int, body: ReasonIn, db: Session = Depends(get_db), user: User = Depends(need("zv.view"))):
    # Tuman (zayavka bergan) o'z tumani zayavkasini, markaz (SIM beruvchi) istalganini bekor qiladi.
    # Berilgan, lekin imzolanmagan zayavkani markaz (zv.issue) bekor qiladi; imzolangan (Yakunlandi) — faqat sadmin.
    # Tanlangan SIMlar omborga qaytadi, zayavka o'chirilmaydi — «Bekor qilindi», faktura raqami saqlanadi.
    r0 = db.get(ZvRequest, rid)
    if r0 is not None and r0.status in Z.GIVEN:
        if r0.status == "done" and not user.is_super:
            raise HTTPException(403, "Imzolangan zayavkani faqat sadmin bekor qila oladi")
        if not has_perm(user, "zv.issue"):
            raise HTTPException(403, "Berilgan zayavkani faqat markaz (SIM beruvchi) bekor qila oladi")
        S.deny_if_restricted(db, user, "Berilgan zayavkani bekor qilish")
        r, n = Z.cancel_given(db, user.username, rid, body.reason, body.return_ids)
        F.make_faktura(db, r)
        log(db, user.username, "zv_bekor", f"zayavka №{r.id} (faktura №{r.faktura_no}): {r.close_reason}; omborga {n} ta SIM")
        db.commit()
        return _rout(db, r)
    if has_perm(user, "zv.issue"):
        allowed = None
    elif has_perm(user, "zv.request"):
        allowed = _allowed(db, user)
    else:
        raise HTTPException(403, "Bu amal uchun ruxsat yo'q")
    r = Z.cancel_request(db, user.username, allowed, rid, body.reason)
    log(db, user.username, "zv_bekor", f"zayavka №{r.id}" + (f": {r.close_reason}" if r.close_reason else ""))
    db.commit()
    return _rout(db, r)


@router.get("/requests/{rid}/sims")
def request_sims(rid: int, db: Session = Depends(get_db), user: User = Depends(need("zv.view"))):
    return Z.given_sims(db, _allowed(db, user), rid)


@router.post("/requests/{rid}/move")
def move_request(rid: int, body: MoveIn, db: Session = Depends(get_db), user: User = Depends(need("zv.issue"))):
    S.deny_if_restricted(db, user, "Zayavka tumanini o'zgartirish")
    r, old, n = Z.move_request(db, user.username, rid, body.district_id, body.reason)
    if r.status in Z.GIVEN:
        F.make_faktura(db, r)
    log(db, user.username, "zv_tuman", f"zayavka №{r.id}: {old} → {r.district_name}, {n} ta SIM. Sabab: {body.reason.strip()[:200]}")
    db.commit()
    return _rout(db, r)


@router.post("/requests/{rid}/reduce")
def reduce_request(rid: int, body: ReduceIn, db: Session = Depends(get_db), user: User = Depends(need("zv.issue"))):
    S.deny_if_restricted(db, user, "Zayavka sonini kamaytirish")
    r = Z.reduce_request(db, user.username, rid, body.qtys, body.reason)
    log(db, user.username, "zv_kamaytirish", f"zayavka №{r.id}: jami {r.qty} ta. Sabab: {body.reason.strip()[:200]}")
    db.commit()
    return _rout(db, r)


@router.post("/requests/{rid}/issue")
def issue(rid: int, body: IssueIn, db: Session = Depends(get_db), user: User = Depends(need("zv.issue"))):
    S.deny_if_restricted(db, user, "SIM berish")
    _sign_gate(user, "SIM berish")
    miss = F.ready(db)
    if miss:
        raise HTTPException(400, f"Faktura sozlamalari to'liq emas: {miss} (Boshqaruv → Sozlamalar → Zayavkalar (faktura))")
    res = Z.issue(db, user.username, rid, body.picks)
    if not res["ok"]:
        db.rollback()
        return res
    r = res["request"]
    F.make_faktura(db, r)
    log(db, user.username, "zv_berish", f"zayavka №{rid}: {res['issued']} ta SIM, faktura №{r.faktura_no}")
    db.commit()
    return {"ok": True, "issued": res["issued"], "request": _rout(db, r)}


def _given(db: Session, user: User, rid: int) -> ZvRequest:
    r = db.get(ZvRequest, rid)
    allowed = _allowed(db, user)
    if not r or (allowed is not None and r.district_id not in allowed):
        raise HTTPException(404, "Zayavka topilmadi")
    if r.status not in Z.GIVEN and not (r.status == "cancel" and r.faktura_no):     # bekor qilingani — «BEKOR QILINGAN» PDF
        raise HTTPException(400, "Zayavka hali berilmagan — faktura yo'q")
    return r


@router.get("/requests/{rid}/faktura")
def faktura(rid: int, db: Session = Depends(get_db), user: User = Depends(need("zv.view"))):
    _sign_gate(user, "Fakturani ko'rish")
    r = _given(db, user, rid)
    p = F.abs_path(r.faktura_path)
    if not p:                                  # eski (v1) zayavka yoki fayl yo'qolgan — qayta shakllantiriladi
        F.make_faktura(db, r)
        db.commit()
        p = F.abs_path(r.faktura_path)
    return _pdf(p.read_bytes(), f"Faktura_{r.faktura_no}_{r.district_name}.pdf")


@router.post("/requests/{rid}/sign")
def sign(rid: int, body: SignIn, db: Session = Depends(get_db), user: User = Depends(need("zv.view"))):
    # faqat zayavka bergan xodim (o'z logini bilan) yoki sadmin — tekshiruv F.sign_request ichida
    r = db.get(ZvRequest, rid)
    allowed = None if user.is_super else _allowed(db, user)
    if not r or (allowed is not None and r.district_id not in allowed):
        raise HTTPException(404, "Zayavka topilmadi")
    # shu tumanga biriktirilgan tuman xodimlari (Tuman rahbari / muhandisi) ham imzolay oladi
    r = F.sign_request(db, user, rid, F.decode_png(body.image), tuman_ok=is_tuman(user) and has_perm(user, "zv.view"))
    log(db, user.username, "zv_imzolash", f"zayavka №{rid}, faktura №{r.faktura_no}")
    db.commit()
    return _rout(db, r)


@router.post("/requests/{rid}/unsign")
def unsign(rid: int, body: ReasonIn, db: Session = Depends(get_db), user: User = Depends(sadmin_only)):
    r = F.unsign_request(db, user, rid, body.reason)
    log(db, user.username, "zv_imzo_bekor", f"zayavka №{rid}, faktura №{r.faktura_no}: {body.reason.strip()[:200]}")
    db.commit()
    return _rout(db, r)


@router.get("/stock")
def stock(oper: str, db: Session = Depends(get_db), user: User = Depends(need("zv.issue"))):
    S.deny_if_restricted(db, user, "Ombor")
    return Z.stock_list(db, oper)


@router.get("/stock/avail")
def stock_avail(db: Session = Depends(get_db), user: User = Depends(need_any("zv.request", "zv.issue", "zv.stock"))):
    """Yangi zayavka oynasi uchun faqat sonlar: omborda / band / bo'sh (SIM ro'yxati emas)."""
    return Z.stock_avail(db)


@router.get("/stock/summary")
def stock_summary(db: Session = Depends(get_db), user: User = Depends(need_any("zv.stock", "zv.issue"))):
    S.deny_if_restricted(db, user, "Ombor")
    return Z.stock_summary(db)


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
def delete_stock(sid: int, note: str = "", db: Session = Depends(get_db), user: User = Depends(sadmin_only)):
    """Ombordan o'chirish — faqat sadmin."""
    iccid = Z.delete_stock(db, user.username, sid, note)
    log(db, user.username, "zv_ochirish", iccid + (f": {note.strip()[:200]}" if note.strip() else ""))
    db.commit()
    return {"ok": True}


# ----------------------------------------------------------------------------- SIM kartalar
@router.get("/sims")
def sims(status: str = "", district_id: int | None = None, oper: str = "", q: str = "", age: str = "", page: int = 1,
         size: int = 100, receipt_id: int | None = None, in_from: str = "", in_to: str = "", cas: str = "",
         db: Session = Depends(get_db), user: User = Depends(need("zv.view"))):
    return Z.list_sims(db, _allowed(db, user), page, size, status=status, district_id=district_id, oper=oper, q=q, age=age,
                       receipt_id=receipt_id, in_from=_day(in_from), in_to=_day(in_to), cas=cas)


@router.get("/sims/download")
def sims_download(status: str = "", district_id: int | None = None, oper: str = "", q: str = "", age: str = "",
                  receipt_id: int | None = None, in_from: str = "", in_to: str = "", cas: str = "",
                  db: Session = Depends(get_db), user: User = Depends(need("zv.download"))):
    items = Z.all_sims(db, _allowed(db, user), status=status, district_id=district_id, oper=oper, q=q, age=age,
                       receipt_id=receipt_id, in_from=_day(in_from), in_to=_day(in_to), cas=cas)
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


@router.post("/sims/reactivate")
def reactivate(body: IdsIn, db: Session = Depends(get_db), user: User = Depends(need("zv.confirm"))):
    """Bloklangan / yo'qolgan SIM(lar)ni qayta faollashtirish (bir nechtasini birdaniga ham)."""
    S.deny_if_restricted(db, user, "Qayta faollashtirish")
    ids = sorted({int(i) for i in body.ids})[:Z.MAX_BATCH]
    if not ids:
        raise HTTPException(400, "SIM tanlanmagan")
    out = [Z.reactivate(db, user.username, i, body.note) for i in ids]
    log(db, user.username, "zv_faollashtirish", ", ".join(x["iccid"] for x in out[:20]) + (f" va yana {len(out) - 20} ta" if len(out) > 20 else ""))
    db.commit()
    return {"ok": True, "n": len(out), "items": out}


@router.post("/sims/{sid}/return")
def return_stock(sid: int, body: NoteIn, db: Session = Depends(get_db), user: User = Depends(need("zv.issue"))):
    S.deny_if_restricted(db, user, "Omborga qaytarish")
    s = Z.return_stock(db, user.username, sid, body.note)
    log(db, user.username, "zv_qaytarish", s["iccid"])
    db.commit()
    return s


# ----------------------------------------------------------------------------- qidiruv va tarix
# ----------------------------------------------------------------------------- CAS tekshiruvi
@router.get("/cas")
def cas_info(db: Session = Depends(get_db), user: User = Depends(need("zv.view"))):
    out = C.summary(db, _allowed(db, user))
    out["history"] = C.history(db) if has_perm(user, "zv.cas") else []
    out["devices"] = C.count_devices(db)
    out["jobs"] = C.jobs(db) if has_perm(user, "zv.cas") else []
    return out


@router.post("/cas/upload")
async def cas_upload(file: UploadFile = File(...), db: Session = Depends(get_db), user: User = Depends(need("zv.cas"))):
    """Fayl serverga olinadi (tez), o'qish va tekshiruv orqa fonda — holati /cas/jobs/{id} da (foizda)."""
    S.deny_if_restricted(db, user, "CAS faylini yuklash")
    name = file.filename or "cas.xlsx"
    if not name.lower().endswith(".xlsx"):
        raise HTTPException(400, "Faqat .xlsx fayl yuklanadi")
    blob = await file.read(MAX_CAS + 1)
    if len(blob) > MAX_CAS:
        raise HTTPException(413, "Fayl juda katta (40 MB dan oshmasin)")
    return C.job_out(C.start_job(db, user.username, name, blob))


@router.post("/cas/recheck")
def cas_recheck(db: Session = Depends(get_db), user: User = Depends(need("zv.cas"))):
    return C.job_out(C.start_job(db, user.username))


@router.get("/cas/jobs/{jid}")
def cas_job(jid: int, db: Session = Depends(get_db), user: User = Depends(need("zv.cas"))):
    from ..models import PdfJob
    j = db.get(PdfJob, jid)
    if not j or j.kind != C.JOB_KIND:
        raise HTTPException(404, "Vazifa topilmadi")
    return C.job_out(j)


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


# ----------------------------------------------------------------------------- sozlamalar va imzolar
class SettingsIn(BaseModel):
    supplier: str | None = None
    dept: str | None = None
    head_post: str | None = None
    head_name: str | None = None
    receiver_suffix: str | None = None
    purpose: str | None = None
    footer: str | None = None
    start_no: int | str | None = None


@router.get("/settings")
def get_settings(db: Session = Depends(get_db), user: User = Depends(need("zv.settings"))):
    return F.settings_out(db)


@router.put("/settings")
def put_settings(body: SettingsIn, db: Session = Depends(get_db), user: User = Depends(need("zv.settings"))):
    S.deny_if_restricted(db, user, "Sozlamalar")
    out = F.put_settings(db, body.model_dump(exclude_none=True))
    log(db, user.username, "zv_sozlamalar", "faktura sozlamalari")
    db.commit()
    return out


@router.get("/settings/head-sign")
def head_sign(user: User = Depends(need("zv.settings"))):
    return _png(F.get_sign(None))


@router.put("/settings/head-sign")
async def put_head_sign(file: UploadFile = File(...), db: Session = Depends(get_db), user: User = Depends(need("zv.settings"))):
    S.deny_if_restricted(db, user, "Sozlamalar")
    F.save_sign(None, await file.read(F.MAX_SIGN + 1))
    log(db, user.username, "zv_imzo", "rahbar imzosi yuklandi")
    db.commit()
    return F.settings_out(db)


@router.delete("/settings/head-sign")
def del_head_sign(db: Session = Depends(get_db), user: User = Depends(need("zv.settings"))):
    S.deny_if_restricted(db, user, "Sozlamalar")
    F.del_sign(None)
    log(db, user.username, "zv_imzo", "rahbar imzosi o'chirildi")
    db.commit()
    return F.settings_out(db)


@router.get("/settings/sample")
def sample(db: Session = Depends(get_db), user: User = Depends(need("zv.settings"))):
    return _pdf(F.sample_pdf(db, user), "Faktura_namuna.pdf")


@router.get("/sign/me")
def my_sign(user: User = Depends(need("zv.view"))):
    return _png(F.get_sign(user.id))


@router.put("/sign/me")
async def put_my_sign(file: UploadFile = File(...), db: Session = Depends(get_db), user: User = Depends(need("zv.view"))):
    F.save_sign(user.id, await file.read(F.MAX_SIGN + 1))
    log(db, user.username, "zv_imzo", "o'z imzosini yukladi")
    db.commit()
    return {"ok": True}


@router.delete("/sign/me")
def del_my_sign(db: Session = Depends(get_db), user: User = Depends(need("zv.view"))):
    F.del_sign(user.id)
    log(db, user.username, "zv_imzo", "o'z imzosini o'chirdi")
    db.commit()
    return {"ok": True}


def _target(db: Session, uid: int) -> User:
    u = db.get(User, uid)
    if not u:
        raise HTTPException(404, "Foydalanuvchi topilmadi")
    return u


@router.get("/sign/user/{uid}")
def user_sign(uid: int, db: Session = Depends(get_db), user: User = Depends(sadmin_only)):
    return _png(F.get_sign(_target(db, uid).id))


@router.put("/sign/user/{uid}")
async def put_user_sign(uid: int, file: UploadFile = File(...), db: Session = Depends(get_db), user: User = Depends(sadmin_only)):
    u = _target(db, uid)
    F.save_sign(u.id, await file.read(F.MAX_SIGN + 1))
    log(db, user.username, "zv_imzo", f"{u.username} imzosi yuklandi")
    db.commit()
    return {"ok": True}


@router.delete("/sign/user/{uid}")
def del_user_sign(uid: int, db: Session = Depends(get_db), user: User = Depends(sadmin_only)):
    u = _target(db, uid)
    F.del_sign(u.id)
    log(db, user.username, "zv_imzo", f"{u.username} imzosi o'chirildi")
    db.commit()
    return {"ok": True}


@router.post("/archive/clear")
async def clear_archive(body: ClearIn, db: Session = Depends(get_db), user: User = Depends(sadmin_only)):
    """Arxivni tozalash (faqat sadmin): avval bazaning zaxira nusxasi olinadi, keyin barcha zayavkalar, fakturalar,
    imzolar (fakturadagi), SIMlar (ombordagilar ham), kirimlar va tarix o'chiriladi; faktura raqami 1 dan boshlanadi.
    Bo'lim sozlamalari va xodimlar imzo rasmlari saqlanadi."""
    if body.confirm.strip().upper() != CLEAR_WORD:
        raise HTTPException(400, f"Tasdiqlash uchun «{CLEAR_WORD}» so'zini yozing")
    from ..services import backup as B
    bk = await run_in_threadpool(B.run_backup, "manual")
    if bk.get("status") != "ok":
        raise HTTPException(500, f"Zaxira nusxa olinmadi — tozalash bekor qilindi. {bk.get('note') or ''}".strip())
    out = F.clear_archive(db)
    log(db, user.username, "zv_arxiv_tozalash",
        f"zaxira: {bk.get('filename')}; " + ", ".join(f"{k}: {v}" for k, v in out.items()))
    db.commit()
    F.wipe_files()
    return {"ok": True, "deleted": out, "backup": bk.get("filename"), "settings": F.settings_out(db)}
