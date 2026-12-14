"""Zayavkalar (SIM kartalar) bo'limi — butun mantiq.

Jarayon: tuman zayavka beradi (bir zayavkada 4 ta operatorgacha, har biriga soni) → markaz omborga kirim qiladi (ICCID —
kartadagi shtrix-kod ostidagi raqam) → zayavkani faqat TO'LIQ beradi (ombordagi SIMlar ro'yxatidan belgilab; qisman berish
yo'q, markaz faqat sonni kamaytira oladi) → hisob varaq faktura (PDF) avtomatik shakllanadi → zayavka bergan xodim (yoki sadmin)
fakturani ekranda chizib imzolaydi («Imzo kutilmoqda» → «Yakunlandi») → tuman SIMni 12 xonali qurilma raqamiga bog'laydi.
Buzilgan / yo'qolgan SIMni tuman xabar qiladi, markaz tasdiqlaydi.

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

from ..models import District, User, ZvEvent, ZvReceipt, ZvReqLine, ZvRequest, ZvSim
from . import zv_cas as C

OPERS = {"ucell": "Ucell", "beeline": "Beeline", "mobiuz": "Mobiuz", "uzmobile": "Uzmobile"}
STATUS = {"stock": "Omborda", "issued": "Tumanga berilgan (o'rnatilmagan)", "installed": "O'rnatilgan",
          "broken": "Buzilgan", "lost": "Yo'qolgan", "blocked": "Bloklangan", "deleted": "O'chirilgan"}
REQ_STATUS = {"new": "Yangi", "sign": "Imzo kutilmoqda", "done": "Yakunlandi", "cancel": "Bekor qilindi"}
ACTIONS = {"receive": "Omborga kirim", "issue": "Tumanga berildi", "install": "O'rnatildi", "move": "Boshqa qurilmaga ko'chirildi",
           "uninstall": "Demontaj (qurilmadan olindi)", "report": "Tuman xabari", "unreport": "Xabar qaytarib olindi",
           "confirm": "Markaz tasdiqladi", "reject": "Markaz rad etdi", "block": "Bloklandi", "return": "Omborga qaytarildi",
           "delete": "Ombordan o'chirildi", "req_new": "Zayavka ochildi", "req_reduce": "Zayavka soni kamaytirildi",
           "req_cancel": "Zayavka bekor qilindi", "req_issue": "Zayavka berildi (faktura)", "req_signed": "Faktura imzolandi",
           "req_unsign": "Faktura imzosi bekor qilindi", "cas_install": "CAS orqali avtomatik o'rnatildi",
           "req_move": "Zayavka boshqa tumanga o'tkazildi", "transfer": "Boshqa tumanga o'tkazildi",
           "reactivate": "Qayta faollashtirildi"}
ACTIVE = ("new",)
VIEW_OPS = ("ucell", "beeline", "uzmobile", "mobiuz")                 # svod jadvalidagi ustunlar tartibi (Excel namunasi)
GIVEN = ("sign", "done")                                            # berilgan zayavkalar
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


def _event(db: Session, s: ZvSim, action: str, user: str, frm: str | None, note: str = "", device: str | None = None,
           cas: bool = True) -> None:
    db.add(ZvEvent(sim_id=s.id, iccid=s.iccid, action=action, from_status=frm, to_status=s.status, district_id=s.district_id,
                   request_id=s.request_id, device_no=device if device is not None else s.device_no, username=user,
                   at=datetime.now(), note=_txt(note, 300)))
    if cas:                                         # holat/qurilma o'zgardi — CAS holatini yangilash
        C.refresh_one(db, s)


# ----------------------------------------------------------------------------- svod (real vaqt)
def _empty() -> dict:
    return {"req": 0, "wait": 0, "rgiven": 0, "given": 0, "inst": 0, "notinst": 0, "a1": 0, "a2": 0, "a3": 0,
            "broken": 0, "lost": 0, "blocked": 0, "pending": 0, "dcu": 0, "meter": 0, "on": 0, "off": 0,
            "nocas": 0, "ret": 0}


def svod(db: Session, allowed: set[int] | None) -> dict:
    ds = districts(db, allowed)
    ids = {d["id"] for d in ds}
    cells: dict[tuple[int, str], dict] = {}

    def cell(did, op):
        return cells.setdefault((did, op), _empty())

    for did, op, st, qty, iss in db.execute(select(ZvRequest.district_id, ZvReqLine.oper, ZvRequest.status, ZvReqLine.qty,
                                                   ZvReqLine.issued)
                                            .join(ZvRequest, ZvRequest.id == ZvReqLine.request_id)
                                            .where(ZvRequest.status != "cancel", ZvReqLine.qty > 0)):
        if did not in ids or op not in OPERS:
            continue
        c = cell(did, op)
        c["req"] += qty
        if st in ACTIVE:                          # zayavka qilingan, hozircha berilmagan
            c["wait"] += qty
        elif st in GIVEN:                         # shu vaqtgacha berilganlar (zayavka bo'yicha)
            c["rgiven"] += iss or qty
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
    # o'rnatilganlar: qurilma turi (CAS fayli bo'yicha: konsentrator / hisoblagich) va holati (Online / Offline)
    inst = db.execute(select(ZvSim.district_id, ZvSim.oper, ZvSim.device_no, ZvSim.cas_state).where(ZvSim.status == "installed")).all()
    kinds = C.dev_kinds(db, {x.device_no for x in inst})
    for did, op, dev, state in inst:
        if did not in ids:
            continue
        c = cell(did, op)
        if kinds.get(dev) in ("dcu", "meter"):
            c[kinds[dev]] += 1
        if state in ("on", "off"):
            c[state] += 1
        elif state == "none":                     # nosozliklar: qurilma CAS dasturiga kiritilmagan
            c["nocas"] += 1
    # nosozliklar: shu tumandan omborga qaytarilgan SIMlar (butun davr; SIM keyin boshqa joyga berilgan bo'lsa ham)
    for did, op, n in db.execute(select(ZvEvent.district_id, ZvSim.oper, func.count(func.distinct(ZvEvent.sim_id)))
                                 .join(ZvSim, ZvSim.id == ZvEvent.sim_id)
                                 .where(ZvEvent.action == "return").group_by(ZvEvent.district_id, ZvSim.oper)):
        if did in ids:
            cell(did, op)["ret"] += n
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
            "opers": OPERS, "at": datetime.now().isoformat(timespec="seconds"), "cas": C.summary(db, allowed)}


# ----------------------------------------------------------------------------- zayavkalar
def _lines(db: Session, rids) -> dict[int, dict[str, ZvReqLine]]:
    out: dict[int, dict[str, ZvReqLine]] = {}
    rids = list(rids)
    for i in range(0, len(rids), 1000):
        for ln in db.scalars(select(ZvReqLine).where(ZvReqLine.request_id.in_(rids[i:i + 1000]))):
            out.setdefault(ln.request_id, {})[ln.oper] = ln
    return out


def _fnames(db: Session, users) -> dict[str, str]:
    users = {u for u in users if u}
    if not users:
        return {}
    return {u: (f or "").strip() or u for u, f in db.execute(select(User.username, User.full_name).where(User.username.in_(users)))}


def req_out(r: ZvRequest, lines: dict[str, ZvReqLine], names: dict[int, str], fn: dict[str, str] | None = None) -> dict:
    iso = lambda v: v.isoformat() if v else None  # noqa: E731
    ls = {op: {"qty": ln.qty, "orig": ln.orig_qty, "issued": ln.issued} for op, ln in lines.items() if ln.qty or ln.orig_qty}
    return {"id": r.id, "district_id": r.district_id, "district": names.get(r.district_id, r.district_name),
            "lines": ls, "opers": [op for op in OPERS if ls.get(op, {}).get("qty")],
            "qty": r.qty, "issued": r.issued, "reduced": any(v["qty"] < v["orig"] for v in ls.values()),
            "status": r.status, "status_name": REQ_STATUS.get(r.status, r.status), "note": r.note,
            "created_by": r.created_by, "created_name": r.taker_name or (fn or {}).get(r.created_by, r.created_by),
            "created_at": iso(r.created_at), "closed_by": r.closed_by,
            "closed_at": iso(r.closed_at), "close_reason": r.close_reason, "issued_at": iso(r.issued_at),
            "issued_by": r.issued_by, "giver_name": r.giver_name, "taker_name": r.taker_name, "faktura_no": r.faktura_no,
            "signed": bool(r.signed_at), "signed_by": r.signed_by, "signed_at": iso(r.signed_at),
            "signed_name": (fn or {}).get(r.signed_by, r.signed_by) if r.signed_by else None}


def list_requests(db: Session, allowed: set[int] | None, status: str = "", district_id: int | None = None,
                  oper: str = "") -> list[dict]:
    q = select(ZvRequest)
    if allowed is not None:
        q = q.where(ZvRequest.district_id.in_(allowed or {-1}))
    if district_id:
        q = q.where(ZvRequest.district_id == district_id)
    if oper:
        q = q.where(ZvRequest.id.in_(select(ZvReqLine.request_id).where(ZvReqLine.oper == oper_key(oper), ZvReqLine.qty > 0)))
    if status == "active":
        q = q.where(ZvRequest.status.in_(("new", "sign")))
    elif status == "given":                      # svoddagi «Berilgan» — berilgan (imzo kutilmoqda / yakunlangan)
        q = q.where(ZvRequest.status.in_(GIVEN))
    elif status == "live":                       # svoddagi «Zayavka» — bekor qilinganidan boshqa barchasi
        q = q.where(ZvRequest.status != "cancel")
    elif status:
        q = q.where(ZvRequest.status == status)
    names = dnames(db)
    reqs = db.scalars(q.order_by(ZvRequest.id.desc()).limit(5000)).all()
    lines = _lines(db, [r.id for r in reqs])
    fn = _fnames(db, {r.created_by for r in reqs} | {r.signed_by for r in reqs})
    return [req_out(r, lines.get(r.id, {}), names, fn) for r in reqs]


def req_stats(db: Session, allowed: set[int] | None) -> dict:
    """Zayavkalar statistikasi (kartochkalar): holatlar bo'yicha soni, operatorlar bo'yicha so'ralgan va hali beriladigan SIMlar."""
    q = select(ZvRequest.id, ZvRequest.status)
    if allowed is not None:
        q = q.where(ZvRequest.district_id.in_(allowed or {-1}))
    st = {k: 0 for k in REQ_STATUS}
    ids: dict[int, str] = {}
    for rid, s in db.execute(q):
        st[s] = st.get(s, 0) + 1
        ids[rid] = s
    need = {op: 0 for op in OPERS}           # so'ralgan (bekor qilinganidan tashqari)
    wait = {op: 0 for op in OPERS}           # faol (yangi) zayavkalarda hali beriladigan
    given = {op: 0 for op in OPERS}
    for rid, lines in _lines(db, ids).items():
        s = ids[rid]
        if s == "cancel":
            continue
        for op, ln in lines.items():
            if op not in OPERS:
                continue
            need[op] += ln.qty
            if s in ACTIVE:
                wait[op] += ln.qty
            else:
                given[op] += ln.issued
    return {"count": sum(v for k, v in st.items() if k != "cancel"), "status": st, "need": need, "need_all": sum(need.values()),
            "wait": wait, "wait_all": sum(wait.values()), "given": given, "given_all": sum(given.values())}


def _qtys(raw, need_one: bool = True) -> dict[str, int]:
    """{operator: soni}; bo'sh / 0 — shu operator olinmaydi. Jami kamida 1 ta."""
    if not isinstance(raw, dict):
        raise HTTPException(400, "Operatorlar bo'yicha sonlar kerak")
    out = {}
    for k, v in raw.items():
        op = oper_key(k)
        if v in (None, ""):
            v = 0
        try:
            n = int(v)
        except (TypeError, ValueError):
            raise HTTPException(400, f"{OPERS[op]}: soni noto'g'ri") from None
        if not 0 <= n <= 10000:
            raise HTTPException(400, f"{OPERS[op]}: soni 0 dan 10 000 gacha bo'lishi kerak")
        out[op] = n
    if need_one and sum(out.values()) < 1:
        raise HTTPException(400, "Zayavkada kamida 1 ta SIM karta bo'lishi kerak")
    return out


def _req_event(db: Session, r: ZvRequest, action: str, user: str, note: str = "") -> None:
    db.add(ZvEvent(sim_id=None, iccid="", action=action, from_status=None, to_status=r.status, district_id=r.district_id,
                   request_id=r.id, username=user, at=datetime.now(), note=_txt(note, 300)))


def create_request(db: Session, user: str, allowed: set[int] | None, district_id: int, qtys, note: str) -> ZvRequest:
    check_district(allowed, district_id)
    d = db.get(District, district_id)
    if not d or not d.active:
        raise HTTPException(400, "Tuman topilmadi yoki faol emas")
    q = {op: n for op, n in _qtys(qtys).items() if n > 0}
    # parallel so'rovlar bir xil bo'sh SIMni band qilmasligi uchun ombor qatorlari qulflanadi
    db.execute(select(ZvSim.id).where(ZvSim.status == "stock", ZvSim.oper.in_(list(q) or [""])).with_for_update())
    check_avail(db, q)
    r = ZvRequest(district_id=d.id, district_name=d.name, oper="", qty=sum(q.values()), issued=0, status="new",
                  note=_txt(note, 500), created_by=user, created_at=datetime.now())
    db.add(r)
    db.flush()
    for op in OPERS:
        if op in q:
            db.add(ZvReqLine(request_id=r.id, oper=op, qty=q[op], orig_qty=q[op], issued=0))
    _req_event(db, r, "req_new", user, ", ".join(f"{OPERS[op]}: {q[op]}" for op in OPERS if op in q))
    return r


def _req(db: Session, rid: int, allowed: set[int] | None) -> ZvRequest:
    r = db.scalar(select(ZvRequest).where(ZvRequest.id == rid).with_for_update())
    if not r or (allowed is not None and r.district_id not in allowed):
        raise HTTPException(404, "Zayavka topilmadi")
    return r


def one_request(db: Session, r: ZvRequest) -> dict:
    return req_out(r, _lines(db, [r.id]).get(r.id, {}), dnames(db), _fnames(db, {r.created_by, r.signed_by}))


def cancel_request(db: Session, user: str, allowed: set[int] | None, rid: int, reason: str) -> ZvRequest:
    r = _req(db, rid, allowed)
    if r.status not in ACTIVE:
        raise HTTPException(400, "Faqat hali berilmagan (yangi) zayavkani bekor qilish mumkin")
    r.status, r.closed_by, r.closed_at, r.close_reason = "cancel", user, datetime.now(), _txt(reason, 300)
    _req_event(db, r, "req_cancel", user, r.close_reason or "")
    return r


def _req_sims(db: Session, rid: int) -> list[ZvSim]:
    return list(db.scalars(select(ZvSim).where(ZvSim.request_id == rid).order_by(ZvSim.oper, ZvSim.iccid).with_for_update()))


def given_sims(db: Session, allowed: set[int] | None, rid: int) -> dict:
    """Berilgan zayavkaning hozir tumanda turgan SIMlari (bekor qilish / tumanni o'zgartirish oynasi uchun)."""
    r = _req(db, rid, allowed)
    names = dnames(db)
    sims = db.scalars(select(ZvSim).where(ZvSim.request_id == r.id).order_by(ZvSim.oper, ZvSim.iccid)).all()
    issued = db.scalar(select(func.count()).select_from(ZvEvent).where(ZvEvent.request_id == r.id, ZvEvent.action == "issue")) or 0
    return {"request_id": r.id, "status": r.status, "issued": issued, "items": [sim_out(x, names) for x in sims],
            "returned": max(issued - len(sims), 0)}


def cancel_given(db: Session, user: str, rid: int, reason: str, return_ids) -> tuple[ZvRequest, int]:
    """Berilgan (faktura shakllangan) zayavkani markaz bekor qiladi: belgilangan, tumanda o'rnatilmagan SIMlar omborga
    qaytadi; o'rnatilgan SIM bo'lsa — avval demontaj. Faktura raqami saqlanadi, PDF «BEKOR QILINGAN» bo'ladi."""
    r = _req(db, rid, None)
    if r.status not in GIVEN:
        raise HTTPException(400, "Bu zayavka berilmagan yoki allaqachon bekor qilingan")
    reason = _txt(reason, 300)
    if not reason:
        raise HTTPException(400, "Bekor qilish sababini yozing")
    sims = _req_sims(db, r.id)
    inst = [x.iccid for x in sims if x.status == "installed"]
    if inst:
        raise HTTPException(400, f"Zayavkaning {len(inst)} ta SIMi o'rnatilgan (masalan, {inst[0]}) — avval demontaj qiling")
    want = {int(i) for i in (return_ids or []) if str(i).isdigit()}
    n = 0
    for x in sims:
        if x.id in want and x.status == "issued" and not x.report_kind:
            return_stock(db, user, x.id, f"Zayavka №{r.id} bekor qilindi")
            n += 1
    r.status, r.closed_by, r.closed_at, r.close_reason = "cancel", user, datetime.now(), reason
    _req_event(db, r, "req_cancel", user, f"{reason}; omborga qaytarildi: {n} ta SIM")
    return r, n


def move_request(db: Session, user: str, rid: int, district_id: int, reason: str) -> tuple[ZvRequest, str, int]:
    """Zayavkani (va uning tumanda turgan SIMlarini) boshqa tumanga o'tkazish — noto'g'ri tumanga yaratilgan bo'lsa.
    Faqat imzolanmagan zayavka; faktura shu raqam bilan yangi «Qabul qiluvchi» bilan qayta shakllanadi."""
    r = _req(db, rid, None)
    if r.status not in ("new", "sign"):
        raise HTTPException(400, "Faqat yangi yoki imzo kutilayotgan zayavkani boshqa tumanga o'tkazish mumkin"
                            + (" — imzolangan bo'lsa, avval sadmin imzoni bekor qiladi" if r.status == "done" else ""))
    reason = _txt(reason, 300)
    if not reason:
        raise HTTPException(400, "O'zgartirish sababini yozing")
    d = db.get(District, district_id)
    if not d or not d.active:
        raise HTTPException(400, "Tuman topilmadi yoki faol emas")
    if d.id == r.district_id:
        raise HTTPException(400, "Zayavka allaqachon shu tumanda")
    sims = _req_sims(db, r.id)
    inst = [x.iccid for x in sims if x.status == "installed"]
    if inst:
        raise HTTPException(400, f"Zayavkaning {len(inst)} ta SIMi o'rnatilgan (masalan, {inst[0]}) — avval demontaj qiling")
    old = r.district_name
    r.district_id, r.district_name = d.id, d.name
    for x in sims:
        x.district_id, x.updated_at = d.id, datetime.now()
        _event(db, x, "transfer", user, x.status, f"{old} → {d.name} (zayavka №{r.id})")
    _req_event(db, r, "req_move", user, f"{old} → {d.name}: {reason}")
    return r, old, len(sims)


def reactivate(db: Session, user: str, sid: int, note: str) -> dict:
    """Bloklangan yoki yo'qolgan SIMni qayta faollashtirish: tumanga berilgan bo'lsa — o'sha tumanda «o'rnatilmagan»,
    aks holda — omborda. Qurilma raqami qaytarilmaydi (qayta o'rnatish kiritiladi)."""
    s = _sim(db, sid, None)
    if s.status not in ("blocked", "lost"):
        raise HTTPException(400, f"Faqat bloklangan yoki yo'qolgan SIMni qayta faollashtirish mumkin (hozir: {STATUS[s.status]})")
    frm = s.status
    s.status = "issued" if s.district_id else "stock"
    if s.status == "stock":
        s.request_id = None
    s.device_no, s.updated_at = None, datetime.now()
    s.report_kind = s.report_note = s.report_by = s.report_at = None
    _event(db, s, "reactivate", user, frm, note or f"{STATUS[frm]} → {STATUS[s.status]}")
    return sim_out(s, dnames(db))


def reduce_request(db: Session, user: str, rid: int, qtys, reason: str) -> ZvRequest:
    """Markaz zayavka sonini faqat kamaytira oladi (sababi bilan, tarixda qoladi). Hammasini 0 qilish — bekor qilish."""
    r = _req(db, rid, None)
    if r.status not in ACTIVE:
        raise HTTPException(400, "Faqat hali berilmagan zayavka sonini o'zgartirish mumkin")
    reason = _txt(reason, 250)
    if not reason:
        raise HTTPException(400, "Kamaytirish sababini yozing")
    lines = _lines(db, [r.id]).get(r.id, {})
    new = _qtys(qtys, need_one=False)
    changes = []
    for op, n in new.items():
        ln = lines.get(op)
        cur = ln.qty if ln else 0
        if n > cur:
            raise HTTPException(400, f"{OPERS[op]}: sonni faqat kamaytirish mumkin (hozir {cur} ta)")
        if n < cur:
            changes.append((ln, cur, n))
    if not changes:
        raise HTTPException(400, "Hech bir son kamaytirilmadi")
    total = sum(ln.qty for ln in lines.values()) - sum(c - n for _ln, c, n in changes)
    if total < 1:
        raise HTTPException(400, "Zayavkada kamida 1 ta SIM qolishi kerak — butunlay kerak bo'lmasa, zayavkani bekor qiling")
    for ln, _c, n in changes:
        ln.qty = n
    r.qty = total
    _req_event(db, r, "req_reduce", user, "; ".join(f"{OPERS[ln.oper]}: {c} → {n}" for ln, c, n in changes) + f". Sabab: {reason}")
    return r


def request_detail(db: Session, allowed: set[int] | None, rid: int) -> dict:
    r = db.get(ZvRequest, rid)
    if not r or (allowed is not None and r.district_id not in allowed):
        raise HTTPException(404, "Zayavka topilmadi")
    names = dnames(db)
    sims = db.scalars(select(ZvSim).where(ZvSim.request_id == rid).order_by(ZvSim.oper, ZvSim.iccid)).all()
    fak = {r.id: r.faktura_no} if r.faktura_no else {}
    evs = db.scalars(select(ZvEvent).where(ZvEvent.request_id == rid, ZvEvent.sim_id.is_(None), ZvEvent.iccid == "")
                     .order_by(ZvEvent.at, ZvEvent.id)).all()
    return {**one_request(db, r), "sims": [sim_out(s, names, fak) for s in sims], "events": [ev_out(e, names) for e in evs]}


def full_name(db: Session, username: str | None) -> str:
    if not username:
        return ""
    u = db.scalar(select(User).where(User.username == username))
    return (u.full_name or "").strip() or username if u else username


def stock_summary(db: Session) -> dict[str, int]:
    out = {op: 0 for op in OPERS}
    for op, n in db.execute(select(ZvSim.oper, func.count()).where(ZvSim.status == "stock").group_by(ZvSim.oper)):
        out[op] = n
    return out


def stock_avail(db: Session, exclude: int | None = None) -> dict[str, dict]:
    """Yangi zayavka uchun: operator bo'yicha omborda (stock), band (boshqa ochiq «Yangi» zayavkalardagi so'ralgan soni)
    va bo'sh = omborda − band (manfiy bo'lsa 0)."""
    stock = stock_summary(db)
    q = (select(ZvReqLine.oper, func.coalesce(func.sum(ZvReqLine.qty - ZvReqLine.issued), 0))
         .join(ZvRequest, ZvRequest.id == ZvReqLine.request_id).where(ZvRequest.status.in_(ACTIVE)))
    if exclude:
        q = q.where(ZvRequest.id != exclude)
    band = {op: int(n or 0) for op, n in db.execute(q.group_by(ZvReqLine.oper))}
    return {op: {"stock": stock[op], "band": band.get(op, 0), "free": max(stock[op] - band.get(op, 0), 0)} for op in OPERS}


def check_avail(db: Session, q: dict[str, int], exclude: int | None = None) -> None:
    """So'ralgan son ombordagi bo'sh SIMlardan oshmasligi kerak (aks holda zayavka berilmaydi)."""
    av = stock_avail(db, exclude)
    bad = [f"{OPERS[op]}: so'ralgan {n}, bo'sh {av[op]['free']}" for op, n in q.items() if n > av[op]["free"]]
    if bad:
        raise HTTPException(400, "Omborda yetarli SIM karta yo'q — " + "; ".join(bad))


def stock_list(db: Session, oper: str) -> list[dict]:
    """Berish oynasi uchun: shu operatorning omborda turgan SIMlari (ICCID tartibida — ketma-ket raqamlar)."""
    op = oper_key(oper)
    docs = {i: n for i, n in db.execute(select(ZvReceipt.id, ZvReceipt.doc_no))}
    return [{"id": s.id, "iccid": s.iccid, "receipt_id": s.receipt_id, "doc_no": docs.get(s.receipt_id, "")}
            for s in db.scalars(select(ZvSim).where(ZvSim.status == "stock", ZvSim.oper == op).order_by(ZvSim.iccid).limit(MAX_BATCH))]


def issue(db: Session, user: str, rid: int, picks) -> dict:
    """Zayavkani TO'LIQ berish: har operator bo'yicha aynan so'ralgan sondagi ombordagi SIM. Hammasi to'g'ri bo'lsa
    beriladi, aks holda hech biri (ok=False va xatolar). Muvaffaqiyatda zayavka «Imzo kutilmoqda» bo'ladi."""
    r = _req(db, rid, None)
    if r.status not in ACTIVE:
        raise HTTPException(400, "Zayavka allaqachon berilgan yoki bekor qilingan")
    if not isinstance(picks, dict):
        raise HTTPException(400, "SIM raqamlari operatorlar bo'yicha kerak")
    lines = {op: ln for op, ln in _lines(db, [r.id]).get(r.id, {}).items() if ln.qty > 0}
    errors, chosen, seen = [], {}, set()
    for k in picks:
        if oper_key(k) not in lines and _uniq_iccids(picks[k]):
            errors.append({"iccid": "", "error": f"{OPERS[oper_key(k)]} zayavkada yo'q"})
    for op, ln in lines.items():
        ids = _uniq_iccids(picks.get(op) or [])
        for x in ids:
            if x in seen:
                errors.append({"iccid": x, "error": "Ro'yxatda takrorlangan"})
            seen.add(x)
        if len(set(ids)) != ln.qty:
            errors.append({"iccid": "", "error": f"{OPERS[op]}: {ln.qty} ta kerak, {len(set(ids))} ta tanlangan (qisman berish mumkin emas)"})
        chosen[op] = sorted(set(ids))
    sims = {s.iccid: s for s in db.scalars(select(ZvSim).where(ZvSim.iccid.in_(seen)).with_for_update())} if seen else {}
    for op, ids in chosen.items():
        for x in ids:
            s = sims.get(x)
            if not s:
                errors.append({"iccid": x, "error": "Omborda yo'q (avval kirim qiling)"})
            elif s.status != "stock":
                errors.append({"iccid": x, "error": f"Omborda emas: {STATUS.get(s.status, s.status)}"})
            elif s.oper != op:
                errors.append({"iccid": x, "error": f"Operator mos emas: {OPERS[s.oper]} ({OPERS[op]} kerak)"})
    if errors:
        return {"ok": False, "message": "SIMlar berilmadi: xatolarni tuzating", "errors": errors}
    t = datetime.now()
    for op, ids in chosen.items():
        for x in ids:
            s = sims[x]
            s.status, s.district_id, s.request_id, s.issued_at, s.issued_by, s.updated_at = "issued", r.district_id, r.id, t, user, t
            _event(db, s, "issue", user, "stock", f"Zayavka №{r.id}")
        lines[op].issued = len(ids)
    r.issued = sum(len(v) for v in chosen.values())
    r.status, r.issued_at, r.issued_by = "sign", t, user
    r.giver_name, r.taker_name = full_name(db, user), full_name(db, r.created_by)
    _req_event(db, r, "req_issue", user, ", ".join(f"{OPERS[op]}: {len(v)}" for op, v in chosen.items()))
    return {"ok": True, "issued": r.issued, "request": r}


# ----------------------------------------------------------------------------- ombor (kirim)
def check(db: Session, raw, mode: str, rid: int | None = None) -> list[dict]:
    """Skaner oynasi uchun oldindan tekshiruv: har raqam — ok / warn / error va izoh."""
    iccids = _uniq_iccids(raw)
    sims = {s.iccid: s for s in db.scalars(select(ZvSim).where(ZvSim.iccid.in_(set(iccids))))} if iccids else {}
    out, seen = [], set()
    for x in iccids:
        item = {"iccid": x, "state": "ok", "msg": ""}
        s = sims.get(x)
        if x in seen:
            item.update(state="error", msg="Takrorlangan")
        elif not iccid_ok(x):
            item.update(state="error", msg="18–20 xonali raqam bo'lishi kerak")
        elif mode == "stock":
            if s and s.status == "deleted":
                item.update(state="warn", msg="Avval o'chirilgan — omborga qayta tiklanadi")
            elif s:
                item.update(state="error", msg=f"Bazada bor: {STATUS.get(s.status, s.status)}")
            elif not luhn_ok(x):
                item.update(state="warn", msg="Nazorat raqami mos emas — raqamni tekshiring")
        else:
            if not s:
                item.update(state="error", msg="Omborda yo'q")
            elif s.status != "stock":
                item.update(state="error", msg=STATUS.get(s.status, s.status))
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
        old = {s.iccid: s for s in db.scalars(select(ZvSim).where(ZvSim.iccid.in_(iccids), ZvSim.status == "deleted")
                                               .with_for_update())}
        for x in iccids:
            s = old.get(x)
            if s:                                  # o'chirilgan SIM qayta kirim qilindi — tarixi bilan tiklanadi
                s.oper, s.receipt_id, s.status, s.updated_at = op, rc.id, "stock", t
            else:
                s = ZvSim(iccid=x, oper=op, receipt_id=rc.id, status="stock", created_at=t, updated_at=t)
                db.add(s)
                db.flush()
            _event(db, s, "receive", user, "deleted" if x in old else None,
                   f"Kirim №{rc.id}" + (f", hujjat {rc.doc_no}" if rc.doc_no else "") + (" (qayta tiklandi)" if x in old else ""))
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


def delete_stock(db: Session, user: str, sid: int, note: str = "") -> str:
    """Ombordagi SIMni o'chirish. Hech qachon berilmagan (xato kiritilgan) SIM bazadan o'chiriladi.
    Tarixi bor SIM (tumanga berilib, omborga qaytarilgan) o'chirilmaydi, «O'chirilgan» holatiga o'tadi:
    fakturalar, svod va statistika buzilmaydi, tarix saqlanadi; qayta kirim qilinsa omborga tiklanadi."""
    s = _sim(db, sid, None)
    if s.status != "stock":
        raise HTTPException(400, "Faqat omborda turgan SIMni o'chirish mumkin")
    if s.issued_at is not None or db.scalar(select(func.count()).select_from(ZvEvent).where(
            ZvEvent.sim_id == s.id, ZvEvent.action != "receive")):
        note = _txt(note, 300)
        if not note and s.issued_at is not None:
            raise HTTPException(400, "Tarixi bor SIMni o'chirish uchun sababini yozing")
        s.status, s.district_id, s.request_id, s.updated_at = "deleted", None, None, datetime.now()
        s.report_kind = s.report_note = s.report_by = s.report_at = None
        s.cas_state = s.cas_warn = s.cas_note = None
        _event(db, s, "delete", user, "stock", note or "Ombordan o'chirildi")
        return s.iccid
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
def sim_out(s: ZvSim, names: dict[int, str], fak: dict[int, int] | None = None, rcp: dict[int, tuple] | None = None,
            cas: dict[str, dict] | None = None) -> dict:
    rc = (rcp or {}).get(s.receipt_id) if s.receipt_id else None
    iso = lambda v: v.isoformat() if v else None  # noqa: E731
    return {"id": s.id, "iccid": s.iccid, "oper": s.oper, "oper_name": OPERS.get(s.oper, s.oper), "status": s.status,
            "status_name": STATUS.get(s.status, s.status), "district_id": s.district_id,
            "district": names.get(s.district_id, "") if s.district_id else "", "request_id": s.request_id,
            "faktura_no": (fak or {}).get(s.request_id) if s.request_id else None,
            "received_at": iso(s.created_at), "receipt_id": s.receipt_id,
            "receipt_doc": rc[0] if rc else "", "received_by": rc[1] if rc else "",
            "issued_at": iso(s.issued_at), "issued_by": s.issued_by, "device_no": s.device_no, "last_device": s.last_device,
            "installed_at": iso(s.installed_at), "installed_by": s.installed_by, "report_kind": s.report_kind,
            "report_note": s.report_note, "report_by": s.report_by, "report_at": iso(s.report_at),
            "days": (date.today() - s.issued_at.date()).days if s.status == "issued" and s.issued_at else None,
            "updated_at": iso(s.updated_at), "auto": s.installed_by == C.AUTO_BY,
            "cas_state": s.cas_state, "cas_warn": [w for w in (s.cas_warn or "").split(",") if w], "cas_note": s.cas_note,
            "cas": (cas or {}).get(s.device_no) if s.device_no else None}


def _sim_query(allowed, status="", district_id=None, oper="", q="", age="", receipt_id=None, in_from=None, in_to=None, cas=""):
    qq = C.cas_filter(select(ZvSim), cas)
    if status == "returned":                       # tumandan omborga qaytarilganlar: tuman qaytarish yozuvidan olinadi
        sub = select(ZvEvent.sim_id).where(ZvEvent.action == "return")
        if allowed is not None:
            sub = sub.where(ZvEvent.district_id.in_(allowed or {-1}))
        if district_id:
            sub = sub.where(ZvEvent.district_id == district_id)
        qq = qq.where(ZvSim.id.in_(sub))
        if oper:
            qq = qq.where(ZvSim.oper == oper_key(oper))
        t = re.sub(r"\D", "", q or "")
        if t:
            qq = qq.where(or_(ZvSim.iccid.like(f"%{t}%"), ZvSim.device_no.like(f"%{t}%"), ZvSim.last_device.like(f"%{t}%")))
        return qq
    if receipt_id:
        qq = qq.where(ZvSim.receipt_id == receipt_id)
    if in_from:                                    # omborga kirim sanasi (SIM yozuvi yaratilgan vaqt)
        qq = qq.where(ZvSim.created_at >= datetime.combine(in_from, datetime.min.time()))
    if in_to:
        qq = qq.where(ZvSim.created_at < datetime.combine(in_to + timedelta(days=1), datetime.min.time()))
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
    else:                                          # «Hammasi» — o'chirilganlar faqat o'z filtri bilan ko'rinadi
        qq = qq.where(ZvSim.status != "deleted")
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
    items = db.scalars(qq.order_by(ZvSim.updated_at.desc(), ZvSim.id.desc()).offset((page - 1) * size).limit(size)).all()
    fak = fakturas(db, {s.request_id for s in items})
    rcp = receipt_map(db, {s.receipt_id for s in items})
    cm = C.dev_map(db, {s.device_no for s in items})
    return {"total": total, "page": page, "size": size, "items": [sim_out(s, names, fak, rcp, cm) for s in items]}


def receipt_map(db: Session, ids) -> dict[int, tuple]:
    """kirim id → (hujjat matni, kiritgan)."""
    ids = [i for i in ids if i]
    out: dict[int, tuple] = {}
    for i in range(0, len(ids), 1000):
        for r in db.scalars(select(ZvReceipt).where(ZvReceipt.id.in_(ids[i:i + 1000]))):
            doc = " · ".join(x for x in (r.doc_no, r.doc_date.strftime("%d.%m.%Y") if r.doc_date else "") if x)
            out[r.id] = (f"№{r.id}" + (f" ({doc})" if doc else ""), r.created_by)
    return out


def fakturas(db: Session, rids) -> dict[int, int]:
    """zayavka id → faktura raqami."""
    rids = [r for r in rids if r]
    out: dict[int, int] = {}
    for i in range(0, len(rids), 1000):
        out.update({a: b for a, b in db.execute(select(ZvRequest.id, ZvRequest.faktura_no)
                                                .where(ZvRequest.id.in_(rids[i:i + 1000]), ZvRequest.faktura_no.is_not(None)))})
    return out


def all_sims(db: Session, allowed, **flt) -> list[dict]:
    names = dnames(db)
    items = db.scalars(_sim_query(allowed, **flt).order_by(ZvSim.district_id, ZvSim.oper, ZvSim.iccid)).all()
    fak = fakturas(db, {s.request_id for s in items})
    rcp = receipt_map(db, {s.receipt_id for s in items})
    cm = C.dev_map(db, {s.device_no for s in items})
    return [sim_out(s, names, fak, rcp, cm) for s in items]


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
    if s.status in ("lost", "blocked", "deleted"):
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
    cm = C.dev_map(db, {s.device_no for s in sims} | {s.last_device for s in sims} | ({t} if len(t) == 12 else set()))
    out = []
    for s in sims:
        evs = db.scalars(select(ZvEvent).where(ZvEvent.sim_id == s.id).order_by(ZvEvent.at, ZvEvent.id)).all()
        if allowed is not None:                       # tuman rahbari — o'z tumaniga tegishli tarix
            evs = [e for e in evs if e.district_id in allowed or e.action == "receive"]
        out.append({**sim_out(s, names, cas=cm), "events": [ev_out(e, names) for e in evs]})
    # qurilma raqami bilan qidirilsa — u CAS fayllarida bormi (SIM topilmasa ham ko'rsatiladi)
    dev = cm.get(t) if len(t) == 12 else None
    if dev and allowed is not None and dev.get("district_id") not in allowed:      # boshqa tuman qurilmasi ko'rsatilmaydi
        dev = None
    return {"q": t, "items": out, "cas_device": dev, "cas_both": C.both_loaded(db)}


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


# ----------------------------------------------------------------------------- statistika (oylar kesimida)
SERIES = {"kirim": "Omborga kirim", "berilgan": "Tumanlarga berilgan", "qaytarilgan": "Omborga qaytarilgan",
          "ornatilgan": "O'rnatilgan", "buzilgan": "Buzilgan / yo'qolgan", "bloklangan": "Bloklangan",
          "ochirilgan": "Ombordan o'chirilgan", "zayavka": "Zayavka (so'ralgan)"}
BAL = {"stock": "Ombor qoldig'i", "issued": "Tumanda o'rnatilmagan", "installed": "O'rnatilgan (jami)"}


def _series_key(action: str, to: str | None) -> str | None:
    if action == "receive":
        return "kirim"
    if action == "issue":
        return "berilgan"
    if action == "return":
        return "qaytarilgan"
    if action in ("install", "cas_install"):
        return "ornatilgan"
    if action == "confirm" and to in ("broken", "lost"):
        return "buzilgan"
    if action == "block":
        return "bloklangan"
    if action == "delete":
        return "ochirilgan"
    return None


def _ym_add(y: int, m: int, k: int) -> tuple[int, int]:
    t = y * 12 + (m - 1) + k
    return t // 12, t % 12 + 1


def stats(db: Session, allowed: set[int] | None, months: int = 12, oper: str = "", district_id: int | None = None) -> dict:
    """Oxirgi N oy (joriy oy bilan) bo'yicha: kirim, berilgan, qaytarilgan, o'rnatilgan, buzilgan/yo'qolgan, bloklangan,
    o'chirilgan va so'ralgan (zayavka) SIMlar soni; har oy oxiridagi qoldiqlar (ombor, tumanda o'rnatilmagan, o'rnatilgan).
    Qoldiq = hozirgi son − shu oydan keyingi amallar ta'siri (zv_events dagi from/to holatlar bo'yicha).
    Tuman foydalanuvchisi (allowed) va tuman filtri — faqat shu tuman amallari (kirim va ombor ko'rinmaydi)."""
    months = max(3, min(int(months or 12), 24))
    op = oper_key(oper) if oper else ""
    if district_id:
        check_district(allowed, district_id)
    dset = {district_id} if district_id else allowed
    t = date.today()
    keys = [_ym_add(t.year, t.month, -i) for i in range(months - 1, -1, -1)]
    labels = [f"{y}-{m:02d}" for y, m in keys]
    idx = {k: i for i, k in enumerate(keys)}
    start = datetime(keys[0][0], keys[0][1], 1)
    ends = [datetime(*_ym_add(y, m, 1), 1) for y, m in keys]          # oy oxiri (keyingi oyning 1-kuni 00:00)
    ser = {k: [0] * months for k in SERIES}
    by_d: dict[int, dict[str, int]] = {}
    by_op = {o: {"berilgan": 0, "ornatilgan": 0, "kirim": 0} for o in OPERS}
    q = (select(ZvEvent.action, ZvEvent.from_status, ZvEvent.to_status, ZvEvent.at, ZvEvent.district_id, ZvSim.oper)
         .outerjoin(ZvSim, ZvSim.iccid == ZvEvent.iccid).where(ZvEvent.iccid != ""))
    if dset is not None:
        q = q.where(ZvEvent.district_id.in_(dset or {-1}))
    if op:
        q = q.where(ZvSim.oper == op)
    cur_q = select(ZvSim.status, func.count()).group_by(ZvSim.status)
    if dset is not None:
        cur_q = cur_q.where(ZvSim.district_id.in_(dset or {-1}))
    if op:
        cur_q = cur_q.where(ZvSim.oper == op)
    cur = {k: 0 for k in BAL}
    for st, n in db.execute(cur_q):
        if st in cur:
            cur[st] = n
    after = {k: [0] * months for k in BAL}           # har oy oxiridan keyingi sof o'zgarish
    for action, frm, to, at, did, sop in db.execute(q):
        if at is None:
            continue
        for k in BAL:
            dlt = (1 if to == k else 0) - (1 if frm == k else 0)
            if dlt:
                for i, e in enumerate(ends):
                    if at >= e:
                        after[k][i] += dlt
        if at < start:
            continue
        sk = _series_key(action, to)
        if not sk:
            continue
        i = idx.get((at.year, at.month))
        if i is None:
            continue
        ser[sk][i] += 1
        if sk in ("berilgan", "ornatilgan", "qaytarilgan", "buzilgan") and did:
            dd = by_d.setdefault(did, {"berilgan": 0, "ornatilgan": 0, "qaytarilgan": 0, "buzilgan": 0})
            dd[sk] += 1
        if sop in by_op and sk in by_op[sop]:
            by_op[sop][sk] += 1
    rq = (select(ZvRequest.created_at, ZvReqLine.qty).join(ZvRequest, ZvRequest.id == ZvReqLine.request_id)
          .where(ZvRequest.status != "cancel", ZvRequest.created_at >= start, ZvReqLine.qty > 0))
    if dset is not None:
        rq = rq.where(ZvRequest.district_id.in_(dset or {-1}))
    if op:
        rq = rq.where(ZvReqLine.oper == op)
    for at, qty in db.execute(rq):
        i = idx.get((at.year, at.month))
        if i is not None:
            ser["zayavka"][i] += qty
    bal = {k: [cur[k] - after[k][i] for i in range(months)] for k in BAL}
    names = dnames(db)
    show_stock = dset is None
    if not show_stock:
        for k in ("kirim", "ochirilgan"):
            ser[k] = [0] * months
        bal.pop("stock")
    return {"months": labels, "series": ser, "names": SERIES, "balance": bal, "bal_names": {k: BAL[k] for k in bal},
            "totals": {k: sum(v) for k, v in ser.items()}, "current": cur if show_stock else {k: cur[k] for k in bal},
            "by_district": sorted(({"id": i, "name": names.get(i, str(i)), **v} for i, v in by_d.items()),
                                  key=lambda x: -x["berilgan"]),
            "by_oper": by_op, "opers": OPERS, "show_stock": show_stock, "at": datetime.now().isoformat(timespec="seconds")}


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
    """Svod — foydalanuvchi namunasidagi 3 ta jadval ketma-ket:
    1) Zayavka: Jami | Berilgan (Jami + 4 operator) | Berilmagan (Jami + 4 operator);
    2) O'rnatilgan: Jami | shundan 4 operator, DCU, Meter, Online, Offline | Nosozliklar (CAS'da yo'q, yo'qolgan, qaytarilgan, nosoz);
    3) O'rnatilmagan: Jami | shundan 4 operator, 0–7 / 8–30 / 30+ kun."""
    import xlsxwriter
    bio = io.BytesIO()
    wb = xlsxwriter.Workbook(bio, {"in_memory": True})
    ws = wb.add_worksheet("Svod")
    base = {"font_name": "Times New Roman", "font_size": 11, "border": 1, "valign": "vcenter", "align": "center"}
    num = '#,##0;-#,##0;""'

    def hd(bg, **kw):
        return wb.add_format({**base, "bold": True, "text_wrap": True, "font_size": 10, "bg_color": bg, **kw})
    h_name, h_zv, h_ber, h_no_z = hd("#dce6f1", font_size=14), hd("#ddd9c4"), hd("#c4d79b"), hd("#fabf8f")
    h_orn, h_no = hd("#d8e4bc"), hd("#e6b8b7")
    h_830, h_30 = hd("#da9694"), hd("#ff0000", font_color="#ffffff")
    h_nos = hd("#fcd5b4")
    nm = wb.add_format({**base, "align": "left"})
    nb = wb.add_format({**base, "align": "left", "bold": True, "bg_color": "#fff2cc", "font_size": 12})
    nu = wb.add_format({**base, "num_format": num})
    tu = wb.add_format({**base, "num_format": num, "bold": True, "bg_color": "#fff2cc"})
    red = wb.add_format({**base, "num_format": num, "bold": True, "font_color": "#c00000"})
    ops = [(k, OPERS[k] if k != "mobiuz" else "MobiUz") for k in VIEW_OPS]
    ws.write(0, 0, f"SIM kartalar svodi — {_dtx(d['at'])} holatiga", wb.add_format({"font_name": "Times New Roman", "bold": True, "font_size": 13}))
    ws.set_column(0, 0, 22)
    ws.set_column(1, 13, 10)

    def table(r0, title, h_top, groups, getv, red_cols=(), tail=None):
        """groups: [(sarlavha, format, [(ustun nomi, format), ...])]; getv(c) → qiymatlar ro'yxati.
        tail: (sarlavha, format, ustunlar) — asosiy sarlavhadan keyin alohida guruh (masalan «Nosozliklar»)."""
        ncol = sum(len(g[2]) for g in groups)
        if tail:
            tn, tf, tcols = tail
            c0 = ncol + 1
            ws.merge_range(r0, c0, r0, c0 + len(tcols) - 1, tn, tf) if len(tcols) > 1 else ws.write(r0, c0, tn, tf)
            for j, (cn, cf) in enumerate(tcols):
                ws.merge_range(r0 + 1, c0 + j, r0 + 2, c0 + j, cn, cf)
            ws.set_column(c0, c0, 13)
        ws.merge_range(r0, 0, r0 + 2, 0, "T(SH)ET", h_name)
        ws.merge_range(r0, 1, r0, ncol, title, h_top) if ncol > 1 else ws.write(r0, 1, title, h_top)
        col = 1
        for gname, gfmt, cols in groups:
            if gname is None:                       # «Jami» — ikki qatorni egallaydi
                ws.merge_range(r0 + 1, col, r0 + 2, col, cols[0][0], cols[0][1])
            else:
                if len(cols) > 1:
                    ws.merge_range(r0 + 1, col, r0 + 1, col + len(cols) - 1, gname, gfmt)
                else:
                    ws.write(r0 + 1, col, gname, gfmt)
                for j, (cn, cf) in enumerate(cols):
                    ws.write(r0 + 2, col + j, cn, cf)
            col += len(cols)
        ws.set_row(r0 + 2, 30)

        def line(r, name, c, fn, ft):
            ws.write(r, 0, name, fn)
            for j, v in enumerate(getv(c), 1):
                ws.write_number(r, j, v, red if ft is nu and v and j in red_cols else ft)
        line(r0 + 3, "Jami", d["total"], nb, tu)
        for i, row in enumerate(d["rows"], r0 + 4):
            line(i, row["name"], {"all": row["all"], **row["ops"]}, nm, nu)
        return r0 + 4 + len(d["rows"]) + 1

    opc = lambda f: [(n, f) for _k, n in ops]  # noqa: E731
    r = table(2, "Zayavka", h_zv,
              [(None, h_zv, [("Jami", h_zv)]), ("Berilgan", h_ber, [("Jami", h_ber)] + opc(h_ber)),
               ("Berilmagan", h_no_z, [("Jami", h_no_z)] + opc(h_no_z))],
              lambda c: [c["all"]["req"], c["all"]["rgiven"], *[c[k]["rgiven"] for k, _ in ops],
                         c["all"]["wait"], *[c[k]["wait"] for k, _ in ops]])
    r = table(r + 1, "O'rnatilgan", h_orn,
              [(None, h_orn, [("Jami", h_orn)]),
               ("shundan", h_orn, opc(h_orn) + [("DCU", h_orn), ("Meter", h_orn), ("Online", h_orn), ("Offline", h_orn)])],
              lambda c: [c["all"]["inst"], *[c[k]["inst"] for k, _ in ops], c["all"]["dcu"], c["all"]["meter"],
                         c["all"]["on"], c["all"]["off"], c["all"]["nocas"], c["all"]["lost"], c["all"]["ret"],
                         c["all"]["broken"]], red_cols=(9, 10, 11, 13),
              tail=("Nosozliklar", h_nos, [("CAS dasturida mavjud emas", h_nos), ("Yo'qolgan", h_nos),
                                           ("Qaytarilgan", h_nos), ("Nosoz", h_nos)]))
    r = table(r + 1, "O'rnatilmagan", h_no,
              [(None, h_no, [("Jami", h_no)]),
               ("shundan", h_no, opc(h_no) + [("0-7 kun", h_no), ("8-30 kun", h_830), ("30+", h_30)])],
              lambda c: [c["all"]["notinst"], *[c[k]["notinst"] for k, _ in ops], c["all"]["a1"], c["all"]["a2"], c["all"]["a3"]],
              red_cols=(1, 8))
    if d.get("stock") is not None:
        ws.write(r + 1, 0, "Markaziy omborda", nb)
        for j, (k, n) in enumerate(ops):
            ws.write(r + 2 + j, 0, n, nm)
            ws.write_number(r + 2 + j, 1, d["stock"][k], nu)
    wb.close()
    return bio.getvalue()


SIM_HEAD = [("ICCID (shtrix-kod)", 24), ("Operator", 11), ("Omborga kirim vaqti", 16), ("Kirim hujjati", 22), ("Kiritgan", 14),
            ("Holat", 22), ("Tuman", 18), ("Zayavka №", 10), ("Faktura №", 10),
            ("Berilgan vaqti", 16), ("Bergan", 14), ("Qurilma raqami", 15), ("O'rnatilgan vaqti", 16), ("O'rnatgan", 14),
            ("Oxirgi qurilma", 15), ("O'rnatilmagan (kun)", 11), ("Tasdiq kutilmoqda", 16),
            ("CAS holati", 14), ("CAS: qurilma turi", 14), ("CAS: tuman", 16), ("CAS: fider", 18), ("CAS: TP", 9),
            ("CAS: hisob raqami", 13), ("CAS: oxirgi aloqa", 16), ("CAS ogohlantirishi", 34)]


def sims_rows(items: list[dict]) -> list[list]:
    return [[s["iccid"], s["oper_name"], _dtx(s.get("received_at")), s.get("receipt_doc") or "", s.get("received_by") or "",
             s["status_name"], s["district"], s["request_id"] or "", s.get("faktura_no") or "",
             _dtx(s["issued_at"]),
             s["issued_by"] or "", s["device_no"] or "", _dtx(s["installed_at"]), s["installed_by"] or "", s["last_device"] or "",
             s["days"] if s["days"] is not None else "",
             (STATUS.get(s["report_kind"], "") + f" ({s['report_by']}, {_dtx(s['report_at'])})") if s["report_kind"] else "",
             *_cas_cells(s)]
            for s in items]


def _cas_cells(s: dict) -> list:
    c = s.get("cas") or {}
    st = C.STATES.get(s.get("cas_state") or "", "")
    if st and c.get("days") is not None and not c.get("online"):
        st += f" ({c['days']} kun)"
    warn = "; ".join(filter(None, [", ".join(C.WARNS.get(w, w) for w in s.get("cas_warn") or []), s.get("cas_note") or ""]))
    return [st, c.get("kind_name", ""), c.get("esp", ""), c.get("feeder", "") if c.get("kind") == "dcu" else "",
            c.get("tr", "") if c.get("kind") == "dcu" else "", c.get("account", ""), _dtx(c.get("seen_at")), warn]


REQ_HEAD = [("№", 7), ("Tuman", 18), ("Ucell", 8), ("Beeline", 8), ("Mobiuz", 8), ("Uzmobile", 9), ("Jami", 8),
            ("Holat", 16), ("Faktura №", 10), ("Izoh", 30), ("Zayavka bergan", 16), ("Qachon", 16), ("Bergan", 16),
            ("Qachon", 16), ("Imzolagan / vaqti", 22), ("Bekor qilgan / sababi", 30)]


def req_rows(items: list[dict]) -> list[list]:
    return [[r["id"], r["district"], *[r["lines"].get(op, {}).get("qty") or "" for op in OPERS], r["qty"], r["status_name"],
             r["faktura_no"] or "", r["note"], r["created_name"], _dtx(r["created_at"]), r["giver_name"] or r["issued_by"] or "",
             _dtx(r["issued_at"]), (f"{r['signed_name'] or r['signed_by']}, {_dtx(r['signed_at'])}" if r["signed"] else ""),
             (f"{r['closed_by']}: {r['close_reason'] or ''}" if r["status"] == "cancel" else "")] for r in items]


EV_HEAD = [("Vaqt", 16), ("ICCID", 24), ("Amal", 26), ("Yangi holat", 20), ("Tuman", 18), ("Zayavka №", 10),
           ("Qurilma", 15), ("Foydalanuvchi", 14), ("Izoh", 36)]


def ev_rows(items: list[dict]) -> list[list]:
    return [[_dtx(e["at"]), e["iccid"], e["action_name"], e["to_name"], e["district"], e["request_id"] or "", e["device_no"] or "",
             e["user"], e["note"]] for e in items]
