"""Zayavkalar (SIM kartalar) bo'limi — butun mantiq.

Jarayon: tuman zayavka beradi (operator + soni) → markaz omborga kirim qiladi (ICCID — kartadagi shtrix-kod ostidagi raqam)
→ zayavka bo'yicha SIMlarni tumanga beradi (to'liq yoki qisman; zayavkasiz berilmaydi) → tuman SIMni 12 xonali qurilma
raqamiga bog'laydi (o'rnatish). Buzilgan / yo'qolgan SIMni tuman xabar qiladi, markaz tasdiqlaydi.

SIM holatlari: stock (omborda) → issued (tumanga berilgan, o'rnatilmagan) → installed (o'rnatilgan);
yakuniy: broken / lost / blocked. Har bir amal zv_events ga kim va qachon bajargani bilan yoziladi.
Sanoqlar har so'rovda bazadan hisoblanadi — real vaqt. Bo'lim boshqa bo'limlar jadvallariga tegmaydi."""
import io
import re
from datetime import date, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import District, ZvEvent, ZvReceipt, ZvRequest, ZvSim

OPERS = {"ucell": "Ucell", "beeline": "Beeline", "mobiuz": "Mobiuz", "uzmobile": "Uzmobile"}
STATUS = {"stock": "Omborda", "issued": "Tumanga berilgan (o'rnatilmagan)", "installed": "O'rnatilgan",
          "broken": "Buzilgan", "lost": "Yo'qolgan", "blocked": "Bloklangan"}
REQ_STATUS = {"new": "Yangi", "partial": "Qisman berildi", "done": "Bajarildi", "closed": "Yopildi (qisman)",
              "cancel": "Bekor qilindi"}
ACTIONS = {"receive": "Omborga kirim", "issue": "Tumanga berildi", "install": "O'rnatildi", "move": "Boshqa qurilmaga ko'chirildi",
           "uninstall": "Demontaj (qurilmadan olindi)", "report": "Tuman xabari", "unreport": "Xabar qaytarib olindi",
           "confirm": "Markaz tasdiqladi", "reject": "Markaz rad etdi", "block": "Bloklandi", "return": "Omborga qaytarildi",
           "delete": "Ombordan o'chirildi"}
ACTIVE = ("new", "partial")
OWNED = ("issued", "installed", "broken", "lost", "blocked")      # tumanga berilgan (omborga qaytarilmagan) SIMlar
AGE = ((7, "a1"), (30, "a2"), (None, "a3"))                         # o'rnatilmaganlar: 0–7, 8–30, 30+ kun
MAX_BATCH = 5000


# ----------------------------------------------------------------------------- tekshiruvlar
def norm_iccid(v) -> str:
    return re.sub(r"\D", "", str(v or ""))


def iccid_ok(s: str) -> bool:
    return bool(re.fullmatch(r"\d{18,20}", s or ""))


def luhn_ok(s: str) -> bool:
    """ICCID oxirgi raqami — Luhn nazorat raqami. Mos kelmasa faqat ogohlantiriladi (qabul qilinadi)."""
    tot = 0
    for i, ch in enumerate(reversed(s)):
        d = int(ch)
        if i % 2:
            d *= 2
            if d > 9:
                d -= 9
        tot += d
    return tot % 10 == 0


def norm_device(v) -> str:
    s = re.sub(r"[\s-]", "", str(v or ""))
    if not re.fullmatch(r"\d{12}", s):
        raise HTTPException(400, "Qurilma raqami aniq 12 xonali raqam bo'lishi kerak")
    return s


def oper_key(v) -> str:
    k = str(v or "").strip().lower().replace(" ", "")
    if k not in OPERS:
        raise HTTPException(400, "Aloqa operatori noto'g'ri")
    return k


def _txt(v, n: int) -> str:
    return " ".join(str(v or "").split())[:n]


def _uniq_iccids(raw) -> list[str]:
    if not isinstance(raw, list):
        raise HTTPException(400, "SIM raqamlari ro'yxati kerak")
    if len(raw) > MAX_BATCH:
        raise HTTPException(400, f"Bir martada ko'pi bilan {MAX_BATCH} ta SIM")
    return [norm_iccid(x) for x in raw if norm_iccid(x)]


# ----------------------------------------------------------------------------- tumanlar va ruxsat doirasi
def districts(db: Session, allowed: set[int] | None, with_inactive: bool = False) -> list[dict]:
    q = select(District.id, District.name, District.active).order_by(District.pos, District.name)
    out = [{"id": i, "name": n, "active": bool(a)} for i, n, a in db.execute(q) if with_inactive or a]
    return [d for d in out if allowed is None or d["id"] in allowed]


def dnames(db: Session) -> dict[int, str]:
    return {i: n for i, n in db.execute(select(District.id, District.name))}


def check_district(allowed: set[int] | None, did: int | None) -> None:
    if allowed is not None and (did is None or did not in allowed):
        raise HTTPException(403, "Bu tuman sizga biriktirilmagan")


def _sim(db: Session, sid: int, allowed: set[int] | None, lock: bool = True) -> ZvSim:
    q = select(ZvSim).where(ZvSim.id == sid)
    s = db.scalar(q.with_for_update() if lock else q)
    if not s or (allowed is not None and s.district_id not in allowed):
        raise HTTPException(404, "SIM karta topilmadi")
    return s


def _event(db: Session, s: ZvSim, action: str, user: str, frm: str | None, note: str = "", device: str | None = None) -> None:
    db.add(ZvEvent(sim_id=s.id, iccid=s.iccid, action=action, from_status=frm, to_status=s.status, district_id=s.district_id,
                   request_id=s.request_id, device_no=device if device is not None else s.device_no, username=user,
                   at=datetime.now(), note=_txt(note, 300)))


# ----------------------------------------------------------------------------- svod (real vaqt)
def _empty() -> dict:
    return {"req": 0, "wait": 0, "given": 0, "inst": 0, "notinst": 0, "a1": 0, "a2": 0, "a3": 0,
            "broken": 0, "lost": 0, "blocked": 0, "pending": 0}


def svod(db: Session, allowed: set[int] | None) -> dict:
    ds = districts(db, allowed)
    ids = {d["id"] for d in ds}
    cells: dict[tuple[int, str], dict] = {}

    def cell(did, op):
        return cells.setdefault((did, op), _empty())

    for did, op, st, qty, iss in db.execute(select(ZvRequest.district_id, ZvRequest.oper, ZvRequest.status, ZvRequest.qty,
                                                   ZvRequest.issued)):
        if did not in ids:
            continue
        c = cell(did, op)
        c["req"] += qty if st in ("new", "partial", "done") else iss if st == "closed" else 0
        if st in ACTIVE:
            c["wait"] += max(0, qty - iss)
    for did, op, st, n, pend in db.execute(
            select(ZvSim.district_id, ZvSim.oper, ZvSim.status, func.count(), func.count(ZvSim.report_kind))
            .where(ZvSim.status.in_(OWNED)).group_by(ZvSim.district_id, ZvSim.oper, ZvSim.status)):
        if did not in ids:
            continue
        c = cell(did, op)
        c["given"] += n
        c["pending"] += pend
        if st == "installed":
            c["inst"] += n
        elif st == "issued":
            c["notinst"] += n
        else:
            c[st] += n
    today = date.today()
    for did, op, at in db.execute(select(ZvSim.district_id, ZvSim.oper, ZvSim.issued_at).where(ZvSim.status == "issued")):
        if did not in ids:
            continue
        days = (today - at.date()).days if at else 0
        key = next(k for lim, k in AGE if lim is None or days <= lim)
        cell(did, op)[key] += 1
    rows = []
    total = {op: _empty() for op in OPERS} | {"all": _empty()}
    for d in ds:
        per = {op: cells.get((d["id"], op), _empty()) for op in OPERS}
        allc = _empty()
        for op, c in per.items():
            for k, v in c.items():
                allc[k] += v
                total[op][k] += v
                total["all"][k] += v
        rows.append({"id": d["id"], "name": d["name"], "ops": per, "all": allc})
    stock = {op: 0 for op in OPERS}
    for op, n in db.execute(select(ZvSim.oper, func.count()).where(ZvSim.status == "stock").group_by(ZvSim.oper)):
        stock[op] = n
    pend = db.scalar(select(func.count()).select_from(ZvSim).where(ZvSim.report_kind.is_not(None),
                     *( [ZvSim.district_id.in_(ids)] if allowed is not None else []))) or 0
    return {"rows": rows, "total": total, "stock": stock, "stock_all": sum(stock.values()), "pending": pend,
            "opers": OPERS, "at": datetime.now().isoformat(timespec="seconds")}


# ----------------------------------------------------------------------------- zayavkalar
def req_out(r: ZvRequest, names: dict[int, str]) -> dict:
    return {"id": r.id, "district_id": r.district_id, "district": names.get(r.district_id, r.district_name),
            "oper": r.oper, "oper_name": OPERS.get(r.oper, r.oper), "qty": r.qty, "issued": r.issued,
            "left": max(0, r.qty - r.issued) if r.status in ACTIVE else 0, "status": r.status,
            "status_name": REQ_STATUS.get(r.status, r.status), "note": r.note, "created_by": r.created_by,
            "created_at": r.created_at.isoformat() if r.created_at else None, "closed_by": r.closed_by,
            "closed_at": r.closed_at.isoformat() if r.closed_at else None, "close_reason": r.close_reason}


def list_requests(db: Session, allowed: set[int] | None, status: str = "", district_id: int | None = None,
                  oper: str = "") -> list[dict]:
    q = select(ZvRequest)
    if allowed is not None:
        q = q.where(ZvRequest.district_id.in_(allowed or {-1}))
    if district_id:
        q = q.where(ZvRequest.district_id == district_id)
    if oper:
        q = q.where(ZvRequest.oper == oper_key(oper))
    if status == "active":
        q = q.where(ZvRequest.status.in_(ACTIVE))
    elif status:
        q = q.where(ZvRequest.status == status)
    names = dnames(db)
    return [req_out(r, names) for r in db.scalars(q.order_by(ZvRequest.id.desc()).limit(5000))]


def create_request(db: Session, user: str, allowed: set[int] | None, district_id: int, oper: str, qty, note: str) -> ZvRequest:
    check_district(allowed, district_id)
    d = db.get(District, district_id)
    if not d or not d.active:
        raise HTTPException(400, "Tuman topilmadi yoki faol emas")
    try:
        qty = int(qty)
    except (TypeError, ValueError):
        raise HTTPException(400, "Soni noto'g'ri") from None
    if not 1 <= qty <= 10000:
        raise HTTPException(400, "Soni 1 dan 10 000 gacha bo'lishi kerak")
    r = ZvRequest(district_id=d.id, district_name=d.name, oper=oper_key(oper), qty=qty, issued=0, status="new",
                  note=_txt(note, 500), created_by=user, created_at=datetime.now())
    db.add(r)
    db.flush()
    return r


def _req(db: Session, rid: int, allowed: set[int] | None) -> ZvRequest:
    r = db.scalar(select(ZvRequest).where(ZvRequest.id == rid).with_for_update())
    if not r or (allowed is not None and r.district_id not in allowed):
        raise HTTPException(404, "Zayavka topilmadi")
    return r


def cancel_request(db: Session, user: str, allowed: set[int] | None, rid: int, reason: str) -> ZvRequest:
    r = _req(db, rid, allowed)
    if r.status not in ACTIVE:
        raise HTTPException(400, "Zayavka faol emas")
    if r.issued:
        raise HTTPException(400, "Zayavka bo'yicha SIM berilgan — bekor qilib bo'lmaydi, uni markaz «Yopish» orqali yakunlaydi")
    r.status, r.closed_by, r.closed_at, r.close_reason = "cancel", user, datetime.now(), _txt(reason, 300)
    return r


def close_request(db: Session, user: str, rid: int, reason: str) -> ZvRequest:
    r = _req(db, rid, None)
    if r.status not in ACTIVE:
        raise HTTPException(400, "Zayavka faol emas")
    if not r.issued:
        raise HTTPException(400, "Hali SIM berilmagan — zayavkani bekor qiling")
    if not _txt(reason, 300):
        raise HTTPException(400, "Yopish sababini yozing")
    r.status, r.closed_by, r.closed_at, r.close_reason = "closed", user, datetime.now(), _txt(reason, 300)
    return r


def request_detail(db: Session, allowed: set[int] | None, rid: int) -> dict:
    r = db.get(ZvRequest, rid)
    if not r or (allowed is not None and r.district_id not in allowed):
        raise HTTPException(404, "Zayavka topilmadi")
    names = dnames(db)
    sims = db.scalars(select(ZvSim).where(ZvSim.request_id == rid).order_by(ZvSim.issued_at, ZvSim.id)).all()
    return {**req_out(r, names), "sims": [sim_out(s, names) for s in sims]}


def issue(db: Session, user: str, rid: int, raw) -> dict:
    """Zayavka bo'yicha berish: hammasi to'g'ri bo'lsa beriladi, aks holda hech biri (ok=False va xatolar ro'yxati)."""
    r = _req(db, rid, None)
    if r.status not in ACTIVE:
        raise HTTPException(400, "Zayavka faol emas — berib bo'lmaydi")
    iccids = _uniq_iccids(raw)
    if not iccids:
        raise HTTPException(400, "SIM raqamlarini kiriting")
    errors = []
    seen = set()
    for x in iccids:
        if x in seen:
            errors.append({"iccid": x, "error": "Ro'yxatda takrorlangan"})
        seen.add(x)
    left = r.qty - r.issued
    if len(seen) > left:
        errors.append({"iccid": "", "error": f"Zayavka qoldig'i {left} ta, siz {len(seen)} ta kiritdingiz"})
    sims = {s.iccid: s for s in db.scalars(select(ZvSim).where(ZvSim.iccid.in_(seen)).with_for_update())}
    for x in sorted(seen):
        s = sims.get(x)
        if not s:
            errors.append({"iccid": x, "error": "Omborda yo'q (avval kirim qiling)"})
        elif s.status != "stock":
            errors.append({"iccid": x, "error": f"Omborda emas: {STATUS.get(s.status, s.status)}"})
        elif s.oper != r.oper:
            errors.append({"iccid": x, "error": f"Operator mos emas: {OPERS[s.oper]} (zayavka — {OPERS[r.oper]})"})
    if errors:
        return {"ok": False, "message": "SIMlar berilmadi: xatolarni tuzating", "errors": errors}
    t = datetime.now()
    for x in sorted(seen):
        s = sims[x]
        s.status, s.district_id, s.request_id, s.issued_at, s.issued_by, s.updated_at = "issued", r.district_id, r.id, t, user, t
        _event(db, s, "issue", user, "stock", f"Zayavka №{r.id}")
    r.issued += len(seen)
    r.status = "done" if r.issued >= r.qty else "partial"
    return {"ok": True, "issued": len(seen), "request": req_out(r, dnames(db))}


# ----------------------------------------------------------------------------- ombor (kirim)
def check(db: Session, raw, mode: str, rid: int | None = None) -> list[dict]:
    """Skaner oynasi uchun oldindan tekshiruv: har raqam — ok / warn / error va izoh."""
    iccids = _uniq_iccids(raw)
    sims = {s.iccid: s for s in db.scalars(select(ZvSim).where(ZvSim.iccid.in_(set(iccids))))} if iccids else {}
    r = db.get(ZvRequest, rid) if rid else None
    out, seen = [], set()
    for x in iccids:
        item = {"iccid": x, "state": "ok", "msg": ""}
        s = sims.get(x)
        if x in seen:
            item.update(state="error", msg="Takrorlangan")
        elif not iccid_ok(x):
            item.update(state="error", msg="18–20 xonali raqam bo'lishi kerak")
        elif mode == "stock":
            if s:
                item.update(state="error", msg=f"Bazada bor: {STATUS.get(s.status, s.status)}")
            elif not luhn_ok(x):
                item.update(state="warn", msg="Nazorat raqami mos emas — raqamni tekshiring")
        else:
            if not s:
                item.update(state="error", msg="Omborda yo'q")
            elif s.status != "stock":
                item.update(state="error", msg=STATUS.get(s.status, s.status))
            elif r and s.oper != r.oper:
                item.update(state="error", msg=f"Operator: {OPERS[s.oper]}")
            else:
                item["msg"] = OPERS[s.oper]
        seen.add(x)
        out.append(item)
    return out


def add_receipt(db: Session, user: str, oper: str, doc_no: str, doc_date: str, note: str, raw) -> dict:
    op = oper_key(oper)
    iccids = _uniq_iccids(raw)
    if not iccids:
        raise HTTPException(400, "SIM raqamlarini kiriting")
    bad = [{"iccid": c["iccid"], "error": c["msg"]} for c in check(db, iccids, "stock") if c["state"] == "error"]
    if bad:
        return {"ok": False, "message": "Kirim saqlanmadi: xatolarni tuzating", "errors": bad}
    dd = None
    if doc_date:
        try:
            dd = date.fromisoformat(doc_date[:10])
        except ValueError:
            raise HTTPException(400, "Hujjat sanasi noto'g'ri") from None
    t = datetime.now()
    rc = ZvReceipt(oper=op, doc_no=_txt(doc_no, 60), doc_date=dd, qty=len(iccids), note=_txt(note, 300), created_by=user,
                   created_at=t)
    db.add(rc)
    db.flush()
    try:
        for x in iccids:
            s = ZvSim(iccid=x, oper=op, receipt_id=rc.id, status="stock", created_at=t, updated_at=t)
            db.add(s)
            db.flush()
            _event(db, s, "receive", user, None, f"Kirim №{rc.id}" + (f", hujjat {rc.doc_no}" if rc.doc_no else ""))
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Ba'zi SIMlar boshqa foydalanuvchi tomonidan hozirgina kiritildi — qayta tekshiring") from None
    warn = sum(1 for x in iccids if not luhn_ok(x))
    return {"ok": True, "id": rc.id, "qty": len(iccids), "warn": warn}


def receipts(db: Session) -> list[dict]:
    left = dict(db.execute(select(ZvSim.receipt_id, func.count()).where(ZvSim.status == "stock").group_by(ZvSim.receipt_id)).all())
    return [{"id": r.id, "oper": r.oper, "oper_name": OPERS.get(r.oper, r.oper), "doc_no": r.doc_no,
             "doc_date": r.doc_date.isoformat() if r.doc_date else None, "qty": r.qty, "in_stock": left.get(r.id, 0),
             "note": r.note, "created_by": r.created_by, "created_at": r.created_at.isoformat() if r.created_at else None}
            for r in db.scalars(select(ZvReceipt).order_by(ZvReceipt.id.desc()).limit(2000))]


def delete_stock(db: Session, user: str, sid: int) -> str:
    s = _sim(db, sid, None)
    if s.status != "stock" or s.issued_at is not None:
        raise HTTPException(400, "Faqat hali berilmagan (omborda turgan) SIMni o'chirish mumkin")
    if s.receipt_id:
        rc = db.get(ZvReceipt, s.receipt_id)
        if rc and rc.qty > 0:
            rc.qty -= 1
    db.add(ZvEvent(sim_id=None, iccid=s.iccid, action="delete", from_status="stock", to_status=None, username=user,
                   at=datetime.now(), note="Xato kiritilgan"))
    iccid = s.iccid
    db.delete(s)
    return iccid


def parse_xlsx(blob: bytes) -> list[str]:
    """Excel fayldagi barcha 18–20 xonali raqamlar (ustun nomi va joyiga qaramaydi), tartib saqlanadi."""
    from openpyxl import load_workbook
    try:
        wb = load_workbook(io.BytesIO(blob), read_only=True, data_only=True)
    except Exception:  # noqa: BLE001
        raise HTTPException(400, "Excel faylni o'qib bo'lmadi (.xlsx bo'lishi kerak)") from None
    out, seen = [], set()
    for ws in wb.worksheets:
        for row in ws.iter_rows(values_only=True):
            for v in row:
                if v is None:
                    continue
                t = str(v).strip()
                if t.endswith(".0"):
                    t = t[:-2]
                d = norm_iccid(t) if re.fullmatch(r"[\d\s-]+", t) else ""
                if iccid_ok(d) and d not in seen:
                    seen.add(d)
                    out.append(d)
                    if len(out) > MAX_BATCH:
                        raise HTTPException(400, f"Faylda {MAX_BATCH} tadan ko'p SIM raqami bor")
    return out


# ----------------------------------------------------------------------------- SIM kartalar
def sim_out(s: ZvSim, names: dict[int, str]) -> dict:
    iso = lambda v: v.isoformat() if v else None  # noqa: E731
    return {"id": s.id, "iccid": s.iccid, "oper": s.oper, "oper_name": OPERS.get(s.oper, s.oper), "status": s.status,
            "status_name": STATUS.get(s.status, s.status), "district_id": s.district_id,
            "district": names.get(s.district_id, "") if s.district_id else "", "request_id": s.request_id,
            "issued_at": iso(s.issued_at), "issued_by": s.issued_by, "device_no": s.device_no, "last_device": s.last_device,
            "installed_at": iso(s.installed_at), "installed_by": s.installed_by, "report_kind": s.report_kind,
            "report_note": s.report_note, "report_by": s.report_by, "report_at": iso(s.report_at),
            "days": (date.today() - s.issued_at.date()).days if s.status == "issued" and s.issued_at else None,
            "updated_at": iso(s.updated_at)}


def _sim_query(allowed, status="", district_id=None, oper="", q="", age=""):
    qq = select(ZvSim)
    if allowed is not None:
        qq = qq.where(ZvSim.district_id.in_(allowed or {-1}))
    if district_id:
        qq = qq.where(ZvSim.district_id == district_id)
    if oper:
        qq = qq.where(ZvSim.oper == oper_key(oper))
    if status == "pending":
        qq = qq.where(ZvSim.report_kind.is_not(None))
    elif status == "owned":
        qq = qq.where(ZvSim.status.in_(OWNED))
    elif status:
        if status not in STATUS:
            raise HTTPException(400, "Holat noto'g'ri")
        qq = qq.where(ZvSim.status == status)
    if age in ("a1", "a2", "a3"):
        today = datetime.combine(date.today(), datetime.min.time())
        b7, b30 = today - timedelta(days=7), today - timedelta(days=30)
        qq = qq.where(ZvSim.status == "issued")
        qq = qq.where(ZvSim.issued_at >= b7) if age == "a1" else \
            qq.where(ZvSim.issued_at < b7, ZvSim.issued_at >= b30) if age == "a2" else qq.where(ZvSim.issued_at < b30)
    t = re.sub(r"\D", "", q or "")
    if t:
        qq = qq.where(or_(ZvSim.iccid.like(f"%{t}%"), ZvSim.device_no.like(f"%{t}%"), ZvSim.last_device.like(f"%{t}%")))
    return qq


def list_sims(db: Session, allowed, page: int = 1, size: int = 100, **flt) -> dict:
    qq = _sim_query(allowed, **flt)
    total = db.scalar(select(func.count()).select_from(qq.subquery())) or 0
    size = max(10, min(size, 500))
    page = max(1, page)
    names = dnames(db)
    items = db.scalars(qq.order_by(ZvSim.updated_at.desc(), ZvSim.id.desc()).offset((page - 1) * size).limit(size))
    return {"total": total, "page": page, "size": size, "items": [sim_out(s, names) for s in items]}


def all_sims(db: Session, allowed, **flt) -> list[dict]:
    names = dnames(db)
    return [sim_out(s, names) for s in db.scalars(_sim_query(allowed, **flt).order_by(ZvSim.district_id, ZvSim.oper, ZvSim.iccid))]


def install(db: Session, user: str, allowed, sid: int, device) -> dict:
    s = _sim(db, sid, allowed)
    dev = norm_device(device)
    if s.status not in ("issued", "installed"):
        raise HTTPException(400, f"Bu SIM o'rnatib bo'lmaydi: {STATUS.get(s.status, s.status)}")
    if s.report_kind:
        raise HTTPException(400, "SIM bo'yicha xabar markaz tasdig'ini kutmoqda")
    if s.device_no == dev:
        raise HTTPException(400, "SIM allaqachon shu qurilmaga o'rnatilgan")
    other = db.scalar(select(ZvSim).where(ZvSim.device_no == dev, ZvSim.id != s.id))
    if other:
        raise HTTPException(409, f"{dev} qurilmasida boshqa SIM o'rnatilgan: {other.iccid}. Avval uni demontaj qiling")
    frm, old = s.status, s.device_no
    t = datetime.now()
    s.status, s.device_no, s.last_device, s.installed_at, s.installed_by, s.updated_at = "installed", dev, dev, t, user, t
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, f"{dev} qurilmasiga hozirgina boshqa SIM o'rnatildi") from None
    _event(db, s, "move" if frm == "installed" else "install", user, frm, f"{old} → {dev}" if old else "")
    return sim_out(s, dnames(db))


def uninstall(db: Session, user: str, allowed, sid: int, note: str) -> dict:
    s = _sim(db, sid, allowed)
    if s.status != "installed":
        raise HTTPException(400, "SIM o'rnatilmagan")
    if s.report_kind:
        raise HTTPException(400, "SIM bo'yicha xabar markaz tasdig'ini kutmoqda")
    old = s.device_no
    s.status, s.device_no, s.updated_at = "issued", None, datetime.now()
    _event(db, s, "uninstall", user, "installed", note, device=old)
    return sim_out(s, dnames(db))


def report(db: Session, user: str, allowed, sid: int, kind: str, note: str) -> dict:
    s = _sim(db, sid, allowed)
    if kind not in ("broken", "lost"):
        raise HTTPException(400, "Xabar turi noto'g'ri")
    if s.status not in ("issued", "installed"):
        raise HTTPException(400, f"Bu holatda xabar berib bo'lmaydi: {STATUS.get(s.status, s.status)}")
    if s.report_kind:
        raise HTTPException(400, "Xabar allaqachon yuborilgan, markaz tasdig'ini kutmoqda")
    s.report_kind, s.report_note, s.report_by, s.report_at = kind, _txt(note, 300), user, datetime.now()
    s.updated_at = s.report_at
    _event(db, s, "report", user, s.status, f"{STATUS[kind]}" + (f": {s.report_note}" if s.report_note else ""))
    return sim_out(s, dnames(db))


def unreport(db: Session, user: str, allowed, sid: int) -> dict:
    s = _sim(db, sid, allowed)
    if not s.report_kind:
        raise HTTPException(400, "Kutilayotgan xabar yo'q")
    kind = s.report_kind
    s.report_kind = s.report_note = s.report_by = s.report_at = None
    s.updated_at = datetime.now()
    _event(db, s, "unreport", user, s.status, STATUS[kind])
    return sim_out(s, dnames(db))


def confirm(db: Session, user: str, sid: int, ok: bool, note: str) -> dict:
    s = _sim(db, sid, None)
    if not s.report_kind:
        raise HTTPException(400, "Tasdiqlanadigan xabar yo'q")
    frm, kind = s.status, s.report_kind
    if ok:
        old = s.device_no
        s.status, s.device_no = kind, None
        _event(db, s, "confirm", user, frm, f"{STATUS[kind]}" + (f": {_txt(note, 200)}" if note else ""), device=old)
    else:
        _event(db, s, "reject", user, frm, f"{STATUS[kind]} rad etildi" + (f": {_txt(note, 200)}" if note else ""))
    s.report_kind = s.report_note = s.report_by = s.report_at = None
    s.updated_at = datetime.now()
    return sim_out(s, dnames(db))


def block(db: Session, user: str, sid: int, note: str) -> dict:
    s = _sim(db, sid, None)
    if s.status in ("lost", "blocked"):
        raise HTTPException(400, f"SIM holati: {STATUS[s.status]}")
    frm, old = s.status, s.device_no
    s.status, s.device_no, s.updated_at = "blocked", None, datetime.now()
    s.report_kind = s.report_note = s.report_by = s.report_at = None
    _event(db, s, "block", user, frm, note, device=old)
    return sim_out(s, dnames(db))


def return_stock(db: Session, user: str, sid: int, note: str) -> dict:
    s = _sim(db, sid, None)
    if s.status != "issued":
        raise HTTPException(400, "Faqat o'rnatilmagan (tumanda turgan) SIMni omborga qaytarish mumkin; o'rnatilganini avval demontaj qiling")
    if s.report_kind:
        raise HTTPException(400, "SIM bo'yicha xabar markaz tasdig'ini kutmoqda")
    db.add(ZvEvent(sim_id=s.id, iccid=s.iccid, action="return", from_status="issued", to_status="stock",   # tuman tarixda qoladi
                   district_id=s.district_id, request_id=s.request_id, username=user, at=datetime.now(), note=_txt(note, 300)))
    s.status, s.district_id, s.request_id, s.updated_at = "stock", None, None, datetime.now()
    return sim_out(s, dnames(db))


# ----------------------------------------------------------------------------- qidiruv va tarix
def ev_out(e: ZvEvent, names: dict[int, str]) -> dict:
    return {"id": e.id, "iccid": e.iccid, "action": e.action, "action_name": ACTIONS.get(e.action, e.action),
            "from": e.from_status, "to": e.to_status, "to_name": STATUS.get(e.to_status or "", ""),
            "district": names.get(e.district_id, "") if e.district_id else "", "request_id": e.request_id,
            "device_no": e.device_no, "user": e.username, "at": e.at.isoformat() if e.at else None, "note": e.note}


def search(db: Session, allowed, q: str) -> dict:
    t = re.sub(r"\D", "", q or "")
    if len(t) < 6:
        raise HTTPException(400, "Kamida 6 ta raqam kiriting (ICCID yoki qurilma raqami)")
    qq = select(ZvSim).where(or_(ZvSim.iccid == t, ZvSim.device_no == t, ZvSim.last_device == t, ZvSim.iccid.like(f"%{t}")))
    if allowed is not None:
        qq = qq.where(ZvSim.district_id.in_(allowed or {-1}))
    sims = db.scalars(qq.order_by(ZvSim.updated_at.desc()).limit(20)).all()
    names = dnames(db)
    out = []
    for s in sims:
        evs = db.scalars(select(ZvEvent).where(ZvEvent.sim_id == s.id).order_by(ZvEvent.at, ZvEvent.id)).all()
        if allowed is not None:                       # tuman rahbari — o'z tumaniga tegishli tarix
            evs = [e for e in evs if e.district_id in allowed or e.action == "receive"]
        out.append({**sim_out(s, names), "events": [ev_out(e, names) for e in evs]})
    return {"q": t, "items": out}


def events(db: Session, allowed, date_from: date | None = None, date_to: date | None = None) -> list[dict]:
    q = select(ZvEvent)
    if allowed is not None:
        q = q.where(ZvEvent.district_id.in_(allowed or {-1}))
    if date_from:
        q = q.where(ZvEvent.at >= datetime.combine(date_from, datetime.min.time()))
    if date_to:
        q = q.where(ZvEvent.at < datetime.combine(date_to, datetime.max.time()))
    names = dnames(db)
    return [ev_out(e, names) for e in db.scalars(q.order_by(ZvEvent.at.desc(), ZvEvent.id.desc()).limit(100000))]


# ----------------------------------------------------------------------------- Excel
def _dtx(v):
    if not v:
        return ""
    try:
        return datetime.fromisoformat(v).strftime("%d.%m.%Y %H:%M")
    except ValueError:
        return v


def table_xlsx(title: str, head: list[tuple[str, int]], rows: list[list]) -> bytes:
    """Oddiy jadval: sarlavha, ustunlar, filtr va muzlatilgan sarlavha. Matnli raqamlar (ICCID) matn sifatida yoziladi."""
    import xlsxwriter
    bio = io.BytesIO()
    wb = xlsxwriter.Workbook(bio, {"in_memory": True, "strings_to_numbers": False, "strings_to_formulas": False})
    ws = wb.add_worksheet("Jadval")
    base = {"font_name": "Arial", "font_size": 10, "border": 1, "valign": "vcenter"}
    tt = wb.add_format({"font_name": "Arial", "font_size": 12, "bold": True})
    hd = wb.add_format({**base, "bold": True, "align": "center", "text_wrap": True, "bg_color": "#dbe7ff"})
    tx = wb.add_format({**base, "num_format": "@"})
    nu = wb.add_format({**base, "num_format": "#,##0", "align": "right"})
    ws.write(0, 0, title, tt)
    for i, (h, w) in enumerate(head):
        ws.write(2, i, h, hd)
        ws.set_column(i, i, w)
    for r, row in enumerate(rows, 3):
        for c, v in enumerate(row):
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                ws.write_number(r, c, v, nu)
            else:
                ws.write_string(r, c, "" if v is None else str(v), tx)
    if rows:
        ws.autofilter(2, 0, 2 + len(rows), len(head) - 1)
    ws.freeze_panes(3, 0)
    wb.close()
    return bio.getvalue()


def svod_xlsx(d: dict) -> bytes:
    import xlsxwriter
    bio = io.BytesIO()
    wb = xlsxwriter.Workbook(bio, {"in_memory": True})
    ws = wb.add_worksheet("Svod")
    base = {"font_name": "Arial", "font_size": 10, "border": 1, "valign": "vcenter"}
    hd = wb.add_format({**base, "bold": True, "align": "center", "text_wrap": True, "bg_color": "#dbe7ff"})
    nm = wb.add_format({**base})
    nb = wb.add_format({**base, "bold": True, "bg_color": "#fff2cc"})
    nu = wb.add_format({**base, "num_format": "#,##0;-#,##0;\"\"", "align": "center"})
    tu = wb.add_format({**base, "num_format": "#,##0;-#,##0;\"\"", "align": "center", "bold": True, "bg_color": "#fff2cc"})
    red = wb.add_format({**base, "num_format": "#,##0;-#,##0;\"\"", "align": "center", "bold": True, "font_color": "#c00000"})
    cols = [("req", "Zayavka"), ("wait", "Berilishi kutilmoqda"), ("given", "Berilgan"), ("inst", "O'rnatilgan"),
            ("notinst", "O'rnatilmagan")]
    ws.write(0, 0, f"SIM kartalar svodi — {_dtx(d['at'])} holatiga", wb.add_format({"font_name": "Arial", "bold": True, "font_size": 12}))
    ws.merge_range(2, 0, 3, 0, "Tuman", hd)
    groups = [("all", "Jami")] + list(OPERS.items())
    c = 1
    for _k, name in groups:
        ws.merge_range(2, c, 2, c + len(cols) - 1, name, hd)
        for j, (_ck, cn) in enumerate(cols):
            ws.write(3, c + j, cn, hd)
        c += len(cols)
    ws.merge_range(2, c, 2, c + 3, "O'rnatilmaganlar (jami) necha kundan beri", hd)
    for j, cn in enumerate(["0–7 kun", "8–30 kun", "30+ kun", "Tasdiq kutilmoqda"]):
        ws.write(3, c + j, cn, hd)
    ws.set_column(0, 0, 22)
    ws.set_column(1, c + 3, 10)
    ws.set_row(3, 42)

    def line(r, name, cells, fmt_n, fmt_t):
        ws.write(r, 0, name, fmt_n)
        cc = 1
        for k, _n in groups:
            for ck, _cn in cols:
                ws.write_number(r, cc, cells[k][ck], red if ck == "notinst" and cells[k][ck] and fmt_t is nu else fmt_t)
                cc += 1
        for ck in ("a1", "a2", "a3", "pending"):
            ws.write_number(r, cc, cells["all"][ck], fmt_t)
            cc += 1

    line(4, "Jami", d["total"], nb, tu)
    for i, row in enumerate(d["rows"], 5):
        line(i, row["name"], {"all": row["all"], **row["ops"]}, nm, nu)
    r = 6 + len(d["rows"])
    ws.write(r, 0, "Markaziy omborda", nb)
    for j, (k, n) in enumerate(OPERS.items()):
        ws.write(r + 1 + j, 0, n, nm)
        ws.write_number(r + 1 + j, 1, d["stock"][k], nu)
    ws.freeze_panes(4, 1)
    wb.close()
    return bio.getvalue()


SIM_HEAD = [("ICCID (shtrix-kod)", 24), ("Operator", 11), ("Holat", 22), ("Tuman", 18), ("Zayavka №", 10),
            ("Berilgan vaqti", 16), ("Bergan", 14), ("Qurilma raqami", 15), ("O'rnatilgan vaqti", 16), ("O'rnatgan", 14),
            ("Oxirgi qurilma", 15), ("O'rnatilmagan (kun)", 11), ("Tasdiq kutilmoqda", 16)]


def sims_rows(items: list[dict]) -> list[list]:
    return [[s["iccid"], s["oper_name"], s["status_name"], s["district"], s["request_id"] or "", _dtx(s["issued_at"]),
             s["issued_by"] or "", s["device_no"] or "", _dtx(s["installed_at"]), s["installed_by"] or "", s["last_device"] or "",
             s["days"] if s["days"] is not None else "",
             (STATUS.get(s["report_kind"], "") + f" ({s['report_by']}, {_dtx(s['report_at'])})") if s["report_kind"] else ""]
            for s in items]


REQ_HEAD = [("№", 7), ("Tuman", 18), ("Operator", 11), ("Soni", 8), ("Berilgan", 9), ("Qoldiq", 8), ("Holat", 16),
            ("Izoh", 30), ("Kim ochgan", 14), ("Qachon", 16), ("Yopgan / bekor qilgan", 16), ("Qachon", 16), ("Sababi", 30)]


def req_rows(items: list[dict]) -> list[list]:
    return [[r["id"], r["district"], r["oper_name"], r["qty"], r["issued"], r["left"], r["status_name"], r["note"], r["created_by"],
             _dtx(r["created_at"]), r["closed_by"] or "", _dtx(r["closed_at"]), r["close_reason"] or ""] for r in items]


EV_HEAD = [("Vaqt", 16), ("ICCID", 24), ("Amal", 26), ("Yangi holat", 20), ("Tuman", 18), ("Zayavka №", 10),
           ("Qurilma", 15), ("Foydalanuvchi", 14), ("Izoh", 36)]


def ev_rows(items: list[dict]) -> list[list]:
    return [[_dtx(e["at"]), e["iccid"], e["action_name"], e["to_name"], e["district"], e["request_id"] or "", e["device_no"] or "",
             e["user"], e["note"]] for e in items]
