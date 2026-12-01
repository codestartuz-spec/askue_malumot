"""Elektron aktlar bo'limi (ASKUE va Yo'qotishlardan ALOHIDA): Excel o'qish, yuklash (qo'shish/yangilash/o'chirish),
yig'indi (snapshot), svod, dashboard, nomma-nom ro'yxat va Excel eksport. Tuman bo'yicha cheklash (scope) shu yerda."""
import io
import re
from collections import Counter, defaultdict
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation

from sqlalchemy import case, delete as sql_delete, func, insert, or_, select
from sqlalchemy.orm import Session

from ..models import AktAct, AktDistrict, AktSnapshot, AktUpload, AktUserScope, User

STATUSES = ["Amalga Oshirildi", "Ko'rib chiqish uchun qabul qilindi", "Qaytarilgan", "Rad etildi", "Tanlangan",
            "Tasdiqlangan", "Yaratildi", "Yuborildi"]
REJECTED, DRAFT = "Rad etildi", "Yaratildi"
TURI = ["Jismoniy", "Yuridik"]
CODE_NAMES = {"10207": "G'uzor tumani", "10212": "Dehqonobod tumani", "10220": "Qamashi tumani", "10224": "Qarshi tumani",
              "10229": "Koson tumani", "10231": "Mirishkor tumani", "10232": "Kitob tumani", "10233": "Mirishkor / Bahoriston",
              "10234": "Muborak tumani", "10235": "Nishon tumani", "10237": "Kasbi tumani", "10240": "Ko'kdala tumani",
              "10242": "Chiroqchi tumani", "10245": "Shahrisabz tumani", "10246": "Shahrisabz shahri",
              "10250": "Yakkabog' tumani", "10401": "Qarshi shahri"}
MAX_ROWS = 300_000

# Excel sarlavhasi (kichik harf, apostrof bir xillashtirilgan) boshlanishi → maydon
HEAD = [("seriya", "serial"), ("coato", "coato"), ("abonent", "abonent"), ("korxona", "firm"), ("pasport", "passport"),
        ("shaxs", "fio"), ("turi", "turi"), ("manba", "manba"), ("yaratilgan", "created_at"), ("muddat", "deadline"),
        ("yuborilgan", "sent_at"), ("kvt", "kwt"), ("summa", "summa"), ("huquqbuzarlik", "article"), ("holati", "status"),
        ("billingga", "billing_at"), ("billingdagi", "billing_status"), ("izoh", "note"), ("manzil", "address"),
        ("inspektor", "inspector"), ("qoidabuzarlik", "detail")]
REQUIRED = ("serial", "coato", "turi", "created_at", "status", "kwt", "summa")
FIELDS = ["coato", "abonent", "firm", "passport", "fio", "turi", "manba", "created_at", "deadline", "sent_at", "kwt", "summa",
          "article", "status", "billing_at", "billing_status", "note", "address", "inspector", "detail"]
# Ro'yxat/Excel ustunlari: (maydon, Excel sarlavhasi)
COLUMNS = [("serial", "Seriya raqami"), ("district", "Tuman"), ("abonent", "Abonent raqami"), ("firm", "Korxona nomi"),
           ("passport", "Pasport / STIR"), ("fio", "F.I.Sh."), ("turi", "Turi"), ("manba", "Manba"),
           ("created_at", "Yaratilgan sana"), ("deadline", "Muddati"), ("sent_at", "Yuborilgan (rad etilgan) sana"),
           ("kwt", "kVt·soat"), ("summa", "Summa (so'm)"), ("article", "Modda"), ("status", "Holati"),
           ("billing_at", "Billingga kelgan sana"), ("billing_status", "Billingdagi holati"), ("note", "Izoh"),
           ("address", "Manzil"), ("inspector", "Inspektor"), ("detail", "Qoidabuzarlik tafsiloti"),
           ("first_seen", "Birinchi yuklangan"), ("changed_at", "Oxirgi o'zgargan")]
SORTABLE = {"serial": AktAct.serial, "district": AktAct.coato, "abonent": AktAct.abonent, "firm": AktAct.firm,
            "fio": AktAct.fio, "turi": AktAct.turi, "created_at": AktAct.created_at, "sent_at": AktAct.sent_at,
            "kwt": AktAct.kwt, "summa": AktAct.summa, "article": AktAct.article, "status": AktAct.status,
            "billing_status": AktAct.billing_status, "address": AktAct.address, "inspector": AktAct.inspector,
            "changed_at": AktAct.changed_at, "first_seen": AktAct.first_seen}


def _norm(s) -> str:
    return re.sub(r"\s+", " ", str(s or "").replace("`", "'").replace("ʼ", "'").replace("’", "'").replace("‘", "'")).strip().lower()


def _s(v) -> str:
    return "" if v is None else str(v).strip()


def _dec(v, q: str) -> Decimal | None:
    if v is None or v == "":
        return Decimal(0)
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        d = Decimal(str(v))
    else:
        t = re.sub(r"[\s ]", "", str(v)).replace(",", ".")
        try:
            d = Decimal(t)
        except InvalidOperation:
            return None
    if abs(d) >= Decimal("1e15"):
        return None
    return d.quantize(Decimal(q))


def _dt(v) -> datetime | None:
    if isinstance(v, datetime):
        return v
    if isinstance(v, date):
        return datetime.combine(v, time())
    t = _s(v)
    if not t:
        return None
    for f in ("%d.%m.%Y %H:%M:%S", "%d.%m.%Y %H:%M", "%d.%m.%Y", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(t, f)
        except ValueError:
            continue
    return None


# ----------------------------------------------------------------------------- Excel o'qish
def parse_xlsx(blob: bytes) -> dict:
    """Akt Excel faylini o'qiydi. Sarlavha qatori «Seriya raqami» bo'yicha topiladi; tuzilish o'zgarmasa ham ustun tartibi muhim emas."""
    import openpyxl
    try:
        wb = openpyxl.load_workbook(io.BytesIO(blob), read_only=True, data_only=True)
    except Exception:  # noqa: BLE001
        raise ValueError("Excel faylni o'qib bo'lmadi (.xlsx kerak)") from None
    ws = wb.worksheets[0]
    colmap: dict[int, str] = {}
    stamp = None
    rows: dict[str, dict] = {}
    skipped = bad = dup = 0
    for n, row in enumerate(ws.iter_rows(values_only=True), 1):
        if not colmap:
            if n > 60:
                break
            cells = list(row)
            for i, v in enumerate(cells):
                if _norm(v).startswith("yuklash sanasi"):
                    stamp = _dt(next((x for x in cells[i + 1:] if x not in (None, "")), None))
            heads = [_norm(v) for v in cells]
            if any(h.startswith("seriya") for h in heads):
                for i, h in enumerate(heads):
                    for pre, field in HEAD:
                        if h.startswith(pre) and field not in colmap.values():
                            colmap[i] = field
                            break
                miss = [f for f in REQUIRED if f not in colmap.values()]
                if miss:
                    raise ValueError("Fayldagi ustunlar mos emas. Topilmadi: " + ", ".join(miss))
            continue
        d = {f: row[i] if i < len(row) else None for i, f in colmap.items()}
        serial = _s(d.get("serial"))
        coato = _s(d.get("coato"))
        if not serial or not coato or serial.lower().startswith("seriya"):
            continue                                                    # bo'sh va oxirgi imzo qatorlari
        created = _dt(d.get("created_at"))
        if created is None:
            skipped += 1
            continue
        kwt, summa = _dec(d.get("kwt"), "0.001"), _dec(d.get("summa"), "0.01")
        if kwt is None or summa is None:
            bad += 1
            kwt, summa = kwt or Decimal(0), summa or Decimal(0)
        try:
            dl = int(float(_s(d.get("deadline")))) if _s(d.get("deadline")) else None
        except ValueError:
            dl = None
        rec = {"serial": serial[:60], "coato": coato[:12], "abonent": _s(d.get("abonent"))[:60], "firm": _s(d.get("firm"))[:300],
               "passport": _s(d.get("passport"))[:60], "fio": _s(d.get("fio"))[:250], "turi": _s(d.get("turi"))[:16],
               "manba": _s(d.get("manba"))[:40], "created_at": created, "deadline": dl, "sent_at": _dt(d.get("sent_at")),
               "kwt": kwt, "summa": summa, "article": _s(d.get("article"))[:30], "status": _s(d.get("status"))[:80],
               "billing_at": _dt(d.get("billing_at")), "billing_status": _s(d.get("billing_status"))[:60],
               "note": _s(d.get("note")), "address": _s(d.get("address"))[:400], "inspector": _s(d.get("inspector"))[:250],
               "detail": _s(d.get("detail"))}
        if rec["serial"] in rows:
            dup += 1
        rows[rec["serial"]] = rec
        if len(rows) > MAX_ROWS:
            raise ValueError("Fayl juda katta")
    wb.close()
    if not colmap:
        raise ValueError("Akt jadvali topilmadi: «Seriya raqami» ustunli sarlavha qatori yo'q")
    if not rows:
        raise ValueError("Faylda birorta akt topilmadi")
    return {"rows": list(rows.values()), "stamp": stamp, "skipped": skipped, "bad_numbers": bad, "dup": dup}


# ----------------------------------------------------------------------------- tuman bo'yicha cheklash
def scope(db: Session, user: User) -> set[str] | None:
    """None — hamma tuman; aks holda ruxsat berilgan COATO kodlari."""
    if user.is_super:
        return None
    sc = db.get(AktUserScope, user.id)
    if not sc or sc.mode != "selected":
        return None
    return {str(c) for c in (sc.codes or [])}


def districts(db: Session, allowed: set[str] | None, with_data: bool = True) -> list[dict]:
    """Tartib bo'yicha tumanlar (faqat faol yoki ma'lumoti borlari), cheklashga mos."""
    have = {c for (c,) in db.execute(select(AktAct.coato).distinct())} if with_data else set()
    out = []
    for d in db.scalars(select(AktDistrict).order_by(AktDistrict.pos, AktDistrict.code)):
        if allowed is not None and d.code not in allowed:
            continue
        if d.active or d.code in have:
            out.append({"code": d.code, "name": d.name or f"Kod {d.code}"})
    return out


def last_upload(db: Session) -> AktUpload | None:
    return db.scalar(select(AktUpload).order_by(func.coalesce(AktUpload.stamp, AktUpload.uploaded_at).desc(), AktUpload.id.desc()).limit(1))


def up_out(u: AktUpload | None) -> dict | None:
    if not u:
        return None
    return {"id": u.id, "filename": u.filename, "by": u.username, "uploaded_at": u.uploaded_at.isoformat(),
            "stamp": u.stamp.isoformat() if u.stamp else None, "at": (u.stamp or u.uploaded_at).isoformat(), "rows": u.n_rows,
            "new": u.n_new, "changed": u.n_changed, "removed": u.n_removed, "changes": u.changes or {}}


# ----------------------------------------------------------------------------- yuklash
def apply_upload(db: Session, parsed: dict, username: str, filename: str) -> AktUpload:
    """Butun ro'yxatning oxirgi holatini qo'llaydi: yangilari qo'shiladi, o'zgarganlari yangilanadi, faylda yo'qlari o'chadi."""
    rows = {r["serial"]: r for r in parsed["rows"]}
    now = datetime.now()
    up = AktUpload(filename=filename[:200], username=username, uploaded_at=now, stamp=parsed.get("stamp"), n_rows=len(rows))
    db.add(up)
    db.flush()
    existing = {a.serial: a for a in db.scalars(select(AktAct))}
    trans: Counter = Counter()
    n_new = n_changed = 0
    ins = []
    for sn, r in rows.items():
        a = existing.get(sn)
        if a is None:
            ins.append({**r, "first_seen": now, "changed_at": now})
            n_new += 1
            continue
        diff = [f for f in FIELDS if getattr(a, f) != r[f]]
        if diff:
            if a.status != r["status"]:
                trans[f"{a.status} → {r['status']}"] += 1
            for f in diff:
                setattr(a, f, r[f])
            a.changed_at = now
            n_changed += 1
    gone = [a.id for sn, a in existing.items() if sn not in rows]
    for i in range(0, len(gone), 800):
        db.execute(sql_delete(AktAct).where(AktAct.id.in_(gone[i:i + 800])))
    for i in range(0, len(ins), 1000):
        db.execute(insert(AktAct), ins[i:i + 1000])
    db.flush()
    # fayldagi yangi COATO kodlari — ro'yxatga bo'sh nom bilan qo'shiladi
    known = {c for (c,) in db.execute(select(AktDistrict.code))}
    newc = sorted({r["coato"] for r in rows.values()} - known)
    pos = (db.scalar(select(func.max(AktDistrict.pos))) or 0)
    for c in newc:
        pos += 1
        db.add(AktDistrict(code=c, name=CODE_NAMES.get(c, ""), pos=pos, active=True))
    up.n_new, up.n_changed, up.n_removed = n_new, n_changed, len(gone)
    up.changes = {"status": dict(trans.most_common(30)), "new_districts": newc, "skipped": parsed.get("skipped", 0),
                  "bad_numbers": parsed.get("bad_numbers", 0), "dup": parsed.get("dup", 0)}
    snap_at = parsed.get("stamp") or now
    agg = db.execute(select(AktAct.coato, AktAct.turi, AktAct.status, func.count(), func.coalesce(func.sum(AktAct.summa), 0),
                            func.coalesce(func.sum(AktAct.kwt), 0)).group_by(AktAct.coato, AktAct.turi, AktAct.status)).all()
    db.add_all([AktSnapshot(upload_id=up.id, snap_at=snap_at, coato=c, turi=t, status=s, n=n, summa=su, kwt=k) for c, t, s, n, su, k in agg])
    return up


def seed_districts(db: Session) -> None:
    """Ro'yxat bo'sh bo'lsa — viloyatning 17 ta tuman kodini nomlari bilan qo'shadi (nomni sozlamalardan o'zgartiriladi)."""
    if db.scalar(select(func.count()).select_from(AktDistrict)):
        return
    for i, (c, n) in enumerate(sorted(CODE_NAMES.items()), 1):
        db.add(AktDistrict(code=c, name=n, pos=i, active=True))
    db.flush()


# ----------------------------------------------------------------------------- svod
def _day(s: str | None, end: bool = False) -> datetime | None:
    if not s:
        return None
    try:
        d = date.fromisoformat(s[:10])
    except ValueError:
        raise ValueError("Sana noto'g'ri (YYYY-MM-DD)") from None
    return datetime.combine(d, time(23, 59, 59) if end else time())


def _cells(rows) -> tuple[dict, list[str]]:
    cells: dict = defaultdict(lambda: defaultdict(dict))
    seen = set()
    for c, t, s, n, su, k in rows:
        cells[c][t][s] = [int(n), float(su or 0), float(k or 0)]
        seen.add(s)
    extra = sorted(seen - set(STATUSES))
    return cells, STATUSES + extra


def svod_live(db: Session, allowed: set[str] | None, dfrom: str | None, dto: str | None) -> dict:
    q = select(AktAct.coato, AktAct.turi, AktAct.status, func.count(), func.sum(AktAct.summa), func.sum(AktAct.kwt))
    if allowed is not None:
        q = q.where(AktAct.coato.in_(allowed or {""}))
    a, b = _day(dfrom), _day(dto, True)
    if a:
        q = q.where(AktAct.created_at >= a)
    if b:
        q = q.where(AktAct.created_at <= b)
    cells, st = _cells(db.execute(q.group_by(AktAct.coato, AktAct.turi, AktAct.status)).all())
    return {"mode": "created", "from": dfrom, "to": dto, "districts": districts(db, allowed), "statuses": st, "cells": cells, "current": True}


def snapshot_at(db: Session, d: str) -> AktUpload | None:
    """Berilgan kun oxirigacha bo'lgan eng so'nggi yuklash (shu kundagi holat)."""
    end = _day(d, True)
    row = db.execute(select(AktSnapshot.upload_id).where(AktSnapshot.snap_at <= end).group_by(AktSnapshot.upload_id, AktSnapshot.snap_at)
                     .order_by(AktSnapshot.snap_at.desc(), AktSnapshot.upload_id.desc()).limit(1)).first()
    return db.get(AktUpload, row[0]) if row else None


def _snap_cells(db: Session, up: AktUpload, allowed: set[str] | None):
    q = select(AktSnapshot.coato, AktSnapshot.turi, AktSnapshot.status, AktSnapshot.n, AktSnapshot.summa, AktSnapshot.kwt).where(AktSnapshot.upload_id == up.id)
    if allowed is not None:
        q = q.where(AktSnapshot.coato.in_(allowed or {""}))
    return _cells(db.execute(q).all())


def svod_asof(db: Session, allowed: set[str] | None, d: str, cmp: str | None) -> dict:
    up = snapshot_at(db, d)
    base = {"mode": "asof", "date": d, "districts": districts(db, allowed)}
    if not up:
        first = db.scalar(select(func.min(AktSnapshot.snap_at)))
        return {**base, "empty": True, "first": first.isoformat() if first else None, "statuses": STATUSES, "cells": {}}
    cells, st = _snap_cells(db, up, allowed)
    lu = last_upload(db)
    res = {**base, "statuses": st, "cells": cells, "snap_at": (up.stamp or up.uploaded_at).isoformat(), "upload_id": up.id,
           "current": bool(lu and lu.id == up.id)}
    if cmp:
        up2 = snapshot_at(db, cmp)
        if not up2:
            res["cmp"] = {"empty": True, "date": cmp}
        else:
            c2, st2 = _snap_cells(db, up2, allowed)
            res["cmp"] = {"date": cmp, "cells": c2, "snap_at": (up2.stamp or up2.uploaded_at).isoformat(), "upload_id": up2.id}
            res["statuses"] = STATUSES + sorted((set(st) | set(st2)) - set(STATUSES))
    return res


# ----------------------------------------------------------------------------- dashboard
def dashboard(db: Session, allowed: set[str] | None, dfrom: str | None, dto: str | None) -> dict:
    a, b = _day(dfrom), _day(dto, True)

    def flt(q):
        if allowed is not None:
            q = q.where(AktAct.coato.in_(allowed or {""}))
        if a:
            q = q.where(AktAct.created_at >= a)
        if b:
            q = q.where(AktAct.created_at <= b)
        return q
    S = (func.count(), func.coalesce(func.sum(AktAct.summa), 0), func.coalesce(func.sum(AktAct.kwt), 0))
    by_st = {s: [int(n), float(su), float(k)] for s, n, su, k in db.execute(flt(select(AktAct.status, *S)).group_by(AktAct.status)).all()}
    by_turi = {t: [int(n), float(su), float(k)] for t, n, su, k in db.execute(flt(select(AktAct.turi, *S)).group_by(AktAct.turi)).all()}
    tot = [sum(v[i] for v in by_st.values()) for i in range(3)]
    rej = by_st.get(REJECTED, [0, 0, 0])
    months = [{"period": f"{y}-{m:02d}", "n": int(n), "summa": float(su), "kwt": float(k), "rej": int(r or 0)}
              for y, m, n, su, k, r in db.execute(flt(select(func.year(AktAct.created_at), func.month(AktAct.created_at), *S,
                                                             func.sum(case((AktAct.status == REJECTED, 1), else_=0)))).group_by(
                  func.year(AktAct.created_at), func.month(AktAct.created_at)).order_by(func.year(AktAct.created_at), func.month(AktAct.created_at))).all()]
    names = {d["code"]: d["name"] for d in districts(db, allowed)}
    dist = []
    for c, n, su, k, r, dr in db.execute(flt(select(AktAct.coato, *S, func.sum(case((AktAct.status == REJECTED, 1), else_=0)),
                                                    func.sum(case((AktAct.status == DRAFT, 1), else_=0)))).group_by(AktAct.coato)).all():
        dist.append({"code": c, "name": names.get(c, f"Kod {c}"), "n": int(n), "summa": float(su), "kwt": float(k), "rej": int(r or 0),
                     "draft": int(dr or 0), "rej_pct": round(int(r or 0) / int(n) * 100, 1) if n else None})
    arts = [{"article": ar or "—", "n": int(n), "summa": float(su), "kwt": float(k)}
            for ar, n, su, k in db.execute(flt(select(AktAct.article, *S)).group_by(AktAct.article).order_by(func.count().desc()).limit(10)).all()]
    # oldingi yuklashga nisbatan o'zgarish (yig'indilar bo'yicha)
    ups = list(db.scalars(select(AktUpload).order_by(func.coalesce(AktUpload.stamp, AktUpload.uploaded_at).desc(), AktUpload.id.desc()).limit(2)))
    delta = None
    if len(ups) == 2:
        def tot_n(up):
            q = select(func.coalesce(func.sum(AktSnapshot.n), 0)).where(AktSnapshot.upload_id == up.id)
            qr = q.where(AktSnapshot.status == REJECTED)
            if allowed is not None:
                q, qr = (x.where(AktSnapshot.coato.in_(allowed or {""})) for x in (q, qr))
            return int(db.scalar(q) or 0), int(db.scalar(qr) or 0)
        n1, r1 = tot_n(ups[0])
        n2, r2 = tot_n(ups[1])
        delta = {"n": n1 - n2, "rej": r1 - r2, "since": (ups[1].stamp or ups[1].uploaded_at).isoformat()}
    return {"from": dfrom, "to": dto, "total": {"n": int(tot[0]), "summa": tot[1], "kwt": tot[2]},
            "rej": {"n": rej[0], "pct": round(rej[0] / tot[0] * 100, 1) if tot[0] else None, "summa": rej[1]},
            "draft": by_st.get(DRAFT, [0, 0, 0])[0], "sent": by_st.get("Yuborildi", [0, 0, 0])[0],
            "by_status": by_st, "by_turi": by_turi, "months": months, "districts": dist, "articles": arts, "delta": delta,
            "statuses": STATUSES + sorted(set(by_st) - set(STATUSES))}


# ----------------------------------------------------------------------------- nomma-nom ro'yxat
def _where(allowed, coato, turi, status, article, dfrom, dto, q, billing=None):
    w = []
    if allowed is not None:
        w.append(AktAct.coato.in_(allowed or {""}))
    if coato:
        w.append(AktAct.coato == coato)
    if turi:
        w.append(AktAct.turi == turi)
    if status:
        w.append(AktAct.status == status)
    if article:
        w.append(AktAct.article == article)
    a, b = _day(dfrom), _day(dto, True)
    if a:
        w.append(AktAct.created_at >= a)
    if b:
        w.append(AktAct.created_at <= b)
    if billing == "none":
        w.append(AktAct.billing_status == "")
    elif billing:
        w.append(AktAct.billing_status == billing)
    if q and q.strip():
        like = f"%{q.strip()}%"
        w.append(or_(AktAct.serial.like(like), AktAct.abonent.like(like), AktAct.firm.like(like), AktAct.fio.like(like),
                     AktAct.passport.like(like), AktAct.address.like(like), AktAct.inspector.like(like)))
    return w


def _row(a: AktAct, names: dict) -> dict:
    iso = lambda d: d.isoformat(sep=" ") if d else None      # noqa: E731
    return {"serial": a.serial, "district": names.get(a.coato, f"Kod {a.coato}"), "coato": a.coato, "abonent": a.abonent, "firm": a.firm,
            "passport": a.passport, "fio": a.fio, "turi": a.turi, "manba": a.manba, "created_at": iso(a.created_at),
            "deadline": a.deadline, "sent_at": iso(a.sent_at), "kwt": float(a.kwt or 0), "summa": float(a.summa or 0), "article": a.article,
            "status": a.status, "billing_at": iso(a.billing_at), "billing_status": a.billing_status, "note": a.note,
            "address": a.address, "inspector": a.inspector, "detail": a.detail, "first_seen": iso(a.first_seen), "changed_at": iso(a.changed_at)}


def list_acts(db: Session, allowed, *, coato=None, turi=None, status=None, article=None, dfrom=None, dto=None, q=None, billing=None,
              sort="created_at", dir="desc", page=1, size=50) -> dict:
    w = _where(allowed, coato, turi, status, article, dfrom, dto, q, billing)
    total = db.scalar(select(func.count()).select_from(AktAct).where(*w)) or 0
    agg = db.execute(select(func.coalesce(func.sum(AktAct.summa), 0), func.coalesce(func.sum(AktAct.kwt), 0)).where(*w)).one()
    col = SORTABLE.get(sort, AktAct.created_at)
    order = col.asc() if dir == "asc" else col.desc()
    size = max(1, min(int(size), 200))
    page = max(1, int(page))
    rows = db.scalars(select(AktAct).where(*w).order_by(order, AktAct.id).offset((page - 1) * size).limit(size)).all()
    names = {d["code"]: d["name"] for d in districts(db, None)}
    return {"total": int(total), "summa": float(agg[0]), "kwt": float(agg[1]), "page": page, "size": size,
            "rows": [_row(a, names) for a in rows]}


def export_xlsx(db: Session, allowed, *, sort="created_at", dir="desc", limit=100_000, **flt) -> tuple[bytes, int]:
    """Ro'yxatni (filtr va tartib bilan) Excel qiladi. Qaytaradi: (fayl, qatorlar soni)."""
    from openpyxl import Workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Alignment, Font, PatternFill
    w = _where(allowed, flt.get("coato"), flt.get("turi"), flt.get("status"), flt.get("article"), flt.get("dfrom"), flt.get("dto"),
               flt.get("q"), flt.get("billing"))
    col = SORTABLE.get(sort, AktAct.created_at)
    names = {d["code"]: d["name"] for d in districts(db, None)}
    wb = Workbook(write_only=True)
    ws = wb.create_sheet("Aktlar")
    widths = [20, 22, 12, 26, 14, 24, 10, 10, 18, 8, 18, 12, 16, 10, 22, 18, 16, 28, 26, 22, 50, 18, 18]
    for i, wd in enumerate(widths, 1):
        ws.column_dimensions[chr(64 + i)].width = wd
    ws.freeze_panes = "A2"
    head = []
    for _, h in COLUMNS:
        c = WriteOnlyCell(ws, value=h)
        c.font = Font(name="Arial", bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F3A68")
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        head.append(c)
    ws.append(head)
    n = 0
    for a in db.scalars(select(AktAct).where(*w).order_by(col.asc() if dir == "asc" else col.desc(), AktAct.id).limit(limit)).yield_per(1000):
        r = _row(a, names)
        ws.append([r[f] if f not in ("kwt", "summa") else float(r[f]) for f, _ in COLUMNS])
        n += 1
    bio = io.BytesIO()
    wb.save(bio)
    return bio.getvalue(), n


def meta_filters(db: Session, allowed) -> dict:
    q = select(AktAct.article, func.count()).group_by(AktAct.article).order_by(func.count().desc()).limit(40)
    if allowed is not None:
        q = q.where(AktAct.coato.in_(allowed or {""}))
    mn, mx = db.execute(select(func.min(AktAct.created_at), func.max(AktAct.created_at))).one()
    return {"articles": [a for a, _ in db.execute(q).all() if a], "min": mn.date().isoformat() if mn else None,
            "max": mx.date().isoformat() if mx else None}



# ----------------------------------------------------------------------------- svodni yuklab olish (Excel / PDF)
_METRICS = {"n": ("Aktlar soni", 1, 0), "summa": ("Summa, mln so'm", 1e6, 1), "kwt": ("kVt·soat, ming", 1e3, 1)}
_TITLES = {"all": "Jami (barchasi)", "Jismoniy": "Axoli", "Yuridik": "Yuridik"}
TOTAL_ROW = "ҲЭТ АЖ бўйича жами"


def svod_tables(data: dict, metric: str, view: str) -> list[dict]:
    """UI'dagi svod bloklari bilan bir xil: [{title, head, rows(total birinchi)}]."""
    label, div, dec = _METRICS.get(metric, _METRICS["n"])
    kinds = ["all", "Jismoniy", "Yuridik"] if view == "all" else [view if view in _TITLES else "all"]
    sts = list(data.get("statuses") or STATUSES)
    out = []
    for k in kinds:
        def val(code, st):
            s = 0.0
            for t, byst in (data["cells"].get(code) or {}).items():
                if k != "all" and t != k:
                    continue
                for s_name, v in byst.items():
                    if st == "_all" or s_name == st:
                        s += v[{"n": 0, "summa": 1, "kwt": 2}.get(metric, 0)]
            return s
        rows = [[d["name"]] + [val(d["code"], st) / div for st in ["_all"] + sts] for d in data["districts"]]
        tot = [TOTAL_ROW] + [sum(r[i] for r in rows) for i in range(1, len(sts) + 2)]
        out.append({"title": _TITLES[k], "head": ["Tuman", "Jami"] + sts, "rows": [tot] + rows, "dec": dec})
    return out


def _fmt(v, dec):
    if v == 0:
        return ""
    return f"{v:,.{dec}f}".replace(",", " ").replace(".", ",")


def svod_xlsx(tables: list[dict], caption: str) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    wb = Workbook()
    ws = wb.active
    ws.title = "Svod"
    thin = Side(style="thin", color="C9D6EA")
    bd = Border(left=thin, right=thin, top=thin, bottom=thin)
    ws.cell(1, 1, caption).font = Font(name="Arial", bold=True, size=12)
    r = 3
    for t in tables:
        n = len(t["head"])
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=n)
        c = ws.cell(r, 1, t["title"])
        c.font, c.alignment = Font(name="Arial", bold=True, size=11), Alignment(horizontal="center")
        c.fill = PatternFill("solid", fgColor={"Axoli": "E2F4E6", "Yuridik": "FFF2CC"}.get(t["title"], "DDEBF7"))
        r += 1
        for j, h in enumerate(t["head"], 1):
            c = ws.cell(r, j, h)
            c.font, c.fill, c.border = Font(name="Arial", bold=True, size=10, color="0B2A6B"), PatternFill("solid", fgColor="DDEBF7"), bd
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        r += 1
        for i, row in enumerate(t["rows"]):
            for j, v in enumerate(row, 1):
                c = ws.cell(r, j, v if j == 1 else (v if v else None))
                c.border, c.font = bd, Font(name="Arial", size=10, bold=(i == 0 or j == 2))
                if j > 1:
                    c.number_format = "#,##0" if t["dec"] == 0 else "#,##0.0"
                if i == 0:
                    c.fill = PatternFill("solid", fgColor="FFF2CC")
            r += 1
        r += 1
    ws.column_dimensions["A"].width = 30
    for j in range(2, 14):
        ws.column_dimensions[ws.cell(1, j).column_letter].width = 16
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    bio = io.BytesIO()
    wb.save(bio)
    return bio.getvalue()


def svod_pdf(tables: list[dict], caption: str) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from . import reports as RP
    RP._fonts()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=10 * mm, rightMargin=10 * mm, topMargin=10 * mm, bottomMargin=10 * mm,
                            title="Akt jadvali")
    cell = ParagraphStyle("c", fontName="CA", fontSize=7.6, leading=9)
    head = ParagraphStyle("h", parent=cell, fontName="CA-B", alignment=1)
    num = ParagraphStyle("n", parent=cell, alignment=2)
    numb = ParagraphStyle("nb", parent=num, fontName="CA-B")
    ttl = ParagraphStyle("t", fontName="CA-B", fontSize=12, leading=15)
    story = []
    for ti, t in enumerate(tables):
        if ti:
            story.append(PageBreak())
        story += [Paragraph(f"{caption} — {t['title']}", ttl), Spacer(1, 3 * mm)]
        data = [[Paragraph(h, head) for h in t["head"]]]
        for i, row in enumerate(t["rows"]):
            data.append([Paragraph(row[0], ParagraphStyle("b", parent=cell, fontName="CA-B") if i == 0 else cell)] +
                        [Paragraph(_fmt(v, t["dec"]), numb if (i == 0 or j == 0) else num) for j, v in enumerate(row[1:])])
        first = 52 * mm
        w = (277 * mm - first) / (len(t["head"]) - 1)
        tb = Table(data, colWidths=[first] + [w] * (len(t["head"]) - 1), repeatRows=1)
        tb.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), .4, colors.HexColor("#c9d6ea")), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#ddebf7")),
                                ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#fff2cc")), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
        story.append(tb)
    doc.build(story)
    return buf.getvalue()
