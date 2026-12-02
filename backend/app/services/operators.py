"""Aloqa operatorlari: CAS «Online Device Monitoring» Excel fayli → konsentrator va hisoblagichlar holati.

 • Fayl ustun NOMI bilan emas, katak O'RNI bilan o'qiladi (CAS tili o'zgarsa ham ishlaydi): 0 ESP, 1 podstansiya, 2 fider,
   3 TP, 4 turi, 5 raqam, 6 holat, 7 oxirgi aloqa vaqti, 8 aloqa operatori, 11 IP, 12 port, 14 SIM, 15 mas'ul xodim.
 • Har yuklash — qurilma raqami bo'yicha sinxronlash: yangisi qo'shiladi, o'zgargani yangilanadi, faylda yo'qi o'chadi.
 • Har yuklashdan keyin hudud bo'yicha yig'indi (snapshot) saqlanadi: arxiv va sanalarni solishtirish shundan olinadi."""
import io
import re
from collections import Counter
from datetime import date, datetime, timedelta

from sqlalchemy import and_, delete as sql_delete, func, insert, or_, select, update
from sqlalchemy.orm import Session

from ..models import OpDevice, OpSnapshot, OpUpload
from .districts import nk

KINDS = ("dcu", "meter")
KIND_NAMES = {"dcu": "Konsentrator", "meter": "Hisoblagich"}
OPERS = ["Ucell", "Beeline", "Mobi UZ", "Uzmobile", "Nomolum"]
OPER_COL = {"Ucell": "uc", "Beeline": "bl", "Mobi UZ": "mo", "Uzmobile": "uz", "Nomolum": "nm"}
NUM = ["j", "on", "off", "b1", "b2", "b3", "uc", "bl", "mo", "uz", "nm"]
MAX_ROWS = 250_000
IX = {"esp": 0, "sub": 1, "feeder": 2, "tr": 3, "type": 4, "devno": 5, "status": 6, "time": 7, "oper": 8, "ip": 11,
      "port": 12, "sim": 14, "mgr": 15}
SIZES = {"esp": 80, "sub": 150, "feeder": 150, "tr": 60, "devno": 40, "ip": 60, "port": 12, "sim": 60, "mgr": 300}
FIELDS = ["esp", "esp_key", "sub", "feeder", "tr", "online", "seen_at", "oper", "ip", "port", "sim", "mgr"]

# Jadvaldagi hududlar tartibi. Boshqa nomlar oxiriga qo'shiladi.
ORDER_RAW = ["G'uzor TETK", "Dehqonobod TETK", "Qamashi TETK", "Qarshi TETK", "Koson TETK", "Baxoriston ETK", "Kitob TETK",
             "Mirishkor TETK", "Muborak TETK", "Nishon TETK", "Kasbi TETK", "Ko'kdala TETK", "Chiroqchi TETK", "Shahrisabz TETK",
             "Shahrisabz ShETK", "Yakkabog' TETK", "Qarshi ShETK"]
ORDER = [nk(x) for x in ORDER_RAW]
RAW_BY_KEY = dict(zip(ORDER, ORDER_RAW))


# ----------------------------------------------------------------------------- nomlar
def label(raw: str) -> str:
    """CAS nomi → jadvaldagi nom: G‘uzor TETK → G'uzor TET, Qarshi ShETK → Qarshi SHET."""
    s = " ".join(str(raw or "").split())
    for ch in "‘’ʻʼ`´′":
        s = s.replace(ch, "'")
    s = re.sub(r"\bShETK$", "SHET", s, flags=re.I)
    s = re.sub(r"\bTETK$", "TET", s, flags=re.I)
    s = re.sub(r"\bETK$", "ET", s, flags=re.I)
    return s.replace("Baxoriston", "Bahoriston")


def _s(v, n: int | None = None) -> str:
    t = "" if v is None else str(v).strip()
    if t.endswith(".0") and t[:-2].isdigit():
        t = t[:-2]
    return t[:n] if n else t


def _kind(v) -> str:
    t = _s(v).lower()
    return "dcu" if ("dcu" in t or "концентр" in t or "konsentr" in t) else "meter"


def _online(v) -> bool | None:
    t = _s(v).lower()
    if re.match(r"(off|оф|ofl|oflayn)", t):
        return False
    if re.match(r"(on|он)", t):
        return True
    return None


def _oper(v) -> tuple[str, bool]:
    """(kanonik nom, tanildimi). Bo'sh qiymat — «Nomolum» (tanildi hisoblanadi)."""
    t = _s(v).lower()
    if not t or t in ("-", "—", "none", "null", "nan"):
        return "Nomolum", True
    if "ucell" in t or "укселл" in t or "юсел" in t:
        return "Ucell", True
    if "beeline" in t or "билайн" in t:
        return "Beeline", True
    if "uzmobile" in t or "узмобайл" in t or "узмобил" in t:
        return "Uzmobile", True
    if "ums" in t or "mobi" in t or "умс" in t or "моби" in t:
        return "Mobi UZ", True
    return "Nomolum", False


_FMT = ("%d/%m/%Y %H:%M:%S", "%d.%m.%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d.%m.%Y %H:%M", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y", "%d.%m.%Y")


def _dt(v) -> datetime | None:
    if isinstance(v, datetime):
        return v
    if isinstance(v, date):
        return datetime(v.year, v.month, v.day)
    t = _s(v)
    if not t:
        return None
    for f in _FMT:
        try:
            return datetime.strptime(t, f)
        except ValueError:
            continue
    return None


def stamp_from_name(name: str) -> datetime | None:
    """Fayl nomidagi hisobot vaqti: ..._02122026_090436.xlsx → 02.12.2026 09:04:36."""
    m = re.search(r"(\d{2})(\d{2})(\d{4})[_-](\d{2})(\d{2})(\d{2})", name or "")
    if not m:
        return None
    d, mo, y, h, mi, se = map(int, m.groups())
    try:
        return datetime(y, mo, d, h, mi, se)
    except ValueError:
        return None


# ----------------------------------------------------------------------------- faylni o'qish
def parse_xlsx(blob: bytes) -> dict:
    """{kind: [qator…]}. Sarlavha qatori topilmaydi: birinchi «raqam + holat» bor qatordan boshlanadi."""
    from openpyxl import load_workbook
    try:
        wb = load_workbook(io.BytesIO(blob), read_only=True, data_only=True)
    except Exception:  # noqa: BLE001
        raise ValueError("Excel faylni o'qib bo'lmadi (.xlsx bo'lishi kerak)") from None
    ws = wb.worksheets[0]
    try:
        ws.reset_dimensions()          # CAS fayllarida o'lcham noto'g'ri (A1) yozilgan bo'ladi — aks holda faqat 1-qator o'qiladi
    except AttributeError:
        pass
    out: dict[str, dict[str, dict]] = {k: {} for k in KINDS}
    started = False
    skipped = dup = n = 0
    unknown: Counter = Counter()
    for row in ws.iter_rows(values_only=True):
        if len(row) <= IX["status"]:
            continue
        devno = _s(row[IX["devno"]])
        st = _online(row[IX["status"]])
        if not started:
            if re.fullmatch(r"\d+", devno) and st is not None:
                started = True
            else:
                continue
        if not devno:
            continue
        n += 1
        if n > MAX_ROWS:
            raise ValueError(f"Fayl juda katta ({MAX_ROWS} qatordan oshmasin)")
        if st is None:
            skipped += 1
            continue
        g = lambda k: row[IX[k]] if len(row) > IX[k] else None  # noqa: E731
        oper, known = _oper(g("oper"))
        if not known:
            unknown[_s(g("oper"), 30)] += 1
        esp = _s(g("esp"), SIZES["esp"])
        k = _kind(g("type"))
        if devno in out[k]:
            dup += 1
        out[k][devno] = {"devno": devno[:SIZES["devno"]], "esp": esp, "esp_key": nk(esp), "sub": _s(g("sub"), SIZES["sub"]),
                         "feeder": _s(g("feeder"), SIZES["feeder"]), "tr": _s(g("tr"), SIZES["tr"]), "online": st,
                         "seen_at": _dt(g("time")), "oper": oper, "ip": _s(g("ip"), SIZES["ip"]), "port": _s(g("port"), SIZES["port"]),
                         "sim": _s(g("sim"), SIZES["sim"]), "mgr": _s(g("mgr"), SIZES["mgr"])}
    wb.close()
    if not started:
        raise ValueError("Fayl formati mos emas: qurilma raqami va holati bor qatorlar topilmadi (Online Device Monitoring hisoboti)")
    kinds = {k: list(v.values()) for k, v in out.items() if v}
    if not kinds:
        raise ValueError("Faylda o'qiladigan qurilma yo'q")
    return {"kinds": kinds, "skipped": skipped, "dup": dup, "unknown_oper": dict(unknown.most_common(10))}


# ----------------------------------------------------------------------------- yig'indi
def bucket(online: bool, seen: datetime | None, ref: date) -> str:
    """online | today (bugun offline, faqat jami) | b1 (1-30 kun) | b2 (31-90) | b3 (90+; vaqti noma'lum ham shu yerga)."""
    if online:
        return "on"
    if seen is None:
        return "b3"
    d = (ref - seen.date()).days
    return "today" if d <= 0 else "b1" if d <= 30 else "b2" if d <= 90 else "b3"


def aggregate(rows, ref: date) -> dict[str, dict]:
    """rows: (esp_key, esp, online, seen_at, oper) → {esp_key: {esp, j, on, off, b1, b2, b3, uc…}}."""
    agg: dict[str, dict] = {}
    for key, esp, online, seen, oper in rows:
        a = agg.get(key)
        if a is None:
            a = agg[key] = {"esp": esp, **{c: 0 for c in NUM}}
        a["j"] += 1
        a[OPER_COL.get(oper, "nm")] += 1
        b = bucket(online, seen, ref)
        if b == "on":
            a["on"] += 1
        else:
            a["off"] += 1
            if b != "today":
                a[b] += 1
    return agg


# ----------------------------------------------------------------------------- yuklash
def last_upload(db: Session, kind: str) -> OpUpload | None:
    return db.scalar(select(OpUpload).where(OpUpload.kind == kind).order_by(OpUpload.stamp.desc(), OpUpload.id.desc()).limit(1))


def up_out(u: OpUpload | None) -> dict | None:
    if not u:
        return None
    return {"id": u.id, "kind": u.kind, "kind_name": KIND_NAMES.get(u.kind, u.kind), "filename": u.filename, "by": u.username,
            "uploaded_at": u.uploaded_at.isoformat(), "stamp": u.stamp.isoformat(), "day": u.snap_day.isoformat(), "rows": u.n_rows,
            "new": u.n_new, "changed": u.n_changed, "removed": u.n_removed, "changes": u.changes or {}}


def check_order(db: Session, parsed: dict, stamp: datetime) -> None:
    for k in parsed["kinds"]:
        lu = last_upload(db, k)
        if lu and stamp < lu.stamp:
            raise ValueError(f"Bu fayl ({stamp:%d.%m.%Y %H:%M}) oxirgi yuklanganidan ({lu.stamp:%d.%m.%Y %H:%M}, "
                             f"{KIND_NAMES[k].lower()}) eski — yangiroq faylni yuklang")


def check_shrink(db: Session, parsed: dict) -> None:
    """Fayldagi qurilmalar joriydan keskin kam bo'lsa (masalan, faqat offline hisoboti) — to'liq o'chirib yubormaslik uchun ogohlantiradi."""
    for k, rows in parsed["kinds"].items():
        have = db.scalar(select(func.count()).select_from(OpDevice).where(OpDevice.kind == k)) or 0
        if have >= 200 and len(rows) < have * 0.5:
            raise ValueError(f"Ogohlantirish: faylda {len(rows):,} ta {KIND_NAMES[k].lower()} bor, joriy ma'lumotda {have:,} ta. "
                             "Bu to'liq hisobot emasga o'xshaydi (masalan, faqat offline qurilmalar) — yuklasangiz, faylda yo'q qurilmalar o'chiriladi.".replace(",", " "))


def apply_upload(db: Session, parsed: dict, stamp: datetime, username: str, filename: str) -> list[OpUpload]:
    """Faylda bor har bir qurilma turi uchun: qurilma raqami bo'yicha sinxronlash + yig'indi (snapshot) saqlash."""
    now = datetime.now()
    ups = []
    for kind, rows in parsed["kinds"].items():
        by_no = {r["devno"]: r for r in rows}
        up = OpUpload(kind=kind, filename=filename[:200], username=username, uploaded_at=now, stamp=stamp, snap_day=stamp.date(),
                      n_rows=len(by_no))
        db.add(up)
        db.flush()
        cols = [OpDevice.id, OpDevice.devno, *[getattr(OpDevice, f) for f in FIELDS]]
        existing = {r[1]: r for r in db.execute(select(*cols).where(OpDevice.kind == kind))}
        trans: Counter = Counter()
        ins, upd = [], []
        for no, r in by_no.items():
            ex = existing.get(no)
            if ex is None:
                ins.append({**r, "kind": kind, "first_seen": now, "changed_at": now})
                continue
            cur = dict(zip(FIELDS, ex[2:]))
            if any(cur[f] != r[f] for f in FIELDS):
                if cur["online"] != r["online"]:
                    trans["Online → Offline" if cur["online"] else "Offline → Online"] += 1
                upd.append({"id": ex[0], **{f: r[f] for f in FIELDS}, "changed_at": now})
        gone = [ex[0] for no, ex in existing.items() if no not in by_no]
        for i in range(0, len(gone), 800):
            db.execute(sql_delete(OpDevice).where(OpDevice.id.in_(gone[i:i + 800])))
        for i in range(0, len(upd), 2000):
            db.execute(update(OpDevice), upd[i:i + 2000])
        for i in range(0, len(ins), 2000):
            db.execute(insert(OpDevice), ins[i:i + 2000])
        up.n_new, up.n_changed, up.n_removed = len(ins), len(upd), len(gone)
        up.changes = {"status": dict(trans), "skipped": parsed.get("skipped", 0), "dup": parsed.get("dup", 0),
                      "unknown_oper": parsed.get("unknown_oper", {})}
        agg = aggregate(((r["esp_key"], r["esp"], r["online"], r["seen_at"], r["oper"]) for r in by_no.values()), stamp.date())
        db.add_all([OpSnapshot(upload_id=up.id, esp_key=k, **a) for k, a in agg.items()])
        ups.append(up)
    db.flush()
    return ups


def delete_upload(db: Session, up: OpUpload) -> None:
    """Arxivdagi yozuvni o'chiradi (qurilmalarning joriy holatiga tegmaydi). Oxirgi yuklashni o'chirib bo'lmaydi."""
    lu = last_upload(db, up.kind)
    if lu and lu.id == up.id:
        raise ValueError("Oxirgi yuklashni o'chirib bo'lmaydi: u joriy holatni ko'rsatadi")
    db.execute(sql_delete(OpSnapshot).where(OpSnapshot.upload_id == up.id))
    db.delete(up)


# ----------------------------------------------------------------------------- jadval
def _sort_keys(keys, names: dict) -> list[str]:
    pos = {k: i for i, k in enumerate(ORDER)}
    return sorted(keys, key=lambda k: (pos.get(k, 999), names.get(k, k).lower()))


def snap_upload(db: Session, kind: str, day: date | None) -> OpUpload | None:
    q = select(OpUpload).where(OpUpload.kind == kind)
    if day:
        q = q.where(OpUpload.snap_day <= day)
    return db.scalar(q.order_by(OpUpload.stamp.desc(), OpUpload.id.desc()).limit(1))


def table(db: Session, allowed: set[str] | None, kind: str, day: date | None) -> dict:
    """kind: dcu | meter | all (ikkalasining yig'indisi). day bo'sh — joriy (oxirgi) holat."""
    kinds = list(KINDS) if kind == "all" else [kind]
    asof: dict[str, dict | None] = {}
    cells: dict[str, dict] = {}
    names: dict[str, str] = {}
    for k in kinds:
        up = snap_upload(db, k, day)
        asof[k] = {"stamp": up.stamp.isoformat(), "day": up.snap_day.isoformat(), "id": up.id} if up else None
        if not up:
            continue
        for s in db.scalars(select(OpSnapshot).where(OpSnapshot.upload_id == up.id)):
            if allowed is not None and s.esp_key not in allowed:
                continue
            c = cells.setdefault(s.esp_key, {n: 0 for n in NUM})
            names.setdefault(s.esp_key, s.esp)
            for n in NUM:
                c[n] += getattr(s, n)
    keys = [k for k in ORDER if allowed is None or k in allowed] + [k for k in cells if k not in ORDER]
    rows = [{"key": k, "name": label(names.get(k) or RAW_BY_KEY.get(k) or k), "v": cells.get(k, {n: 0 for n in NUM})}
            for k in _sort_keys(keys, names)]
    tot = {n: sum(r["v"][n] for r in rows) for n in NUM}
    return {"kind": kind, "rows": rows, "total": tot, "asof": asof, "empty": not any(asof.values())}


def meta(db: Session, allowed: set[str] | None) -> dict:
    last = {k: up_out(last_upload(db, k)) for k in KINDS}
    days = {k: [d.isoformat() for (d,) in db.execute(select(OpUpload.snap_day).where(OpUpload.kind == k).distinct().order_by(OpUpload.snap_day))]
            for k in KINDS}
    alld = sorted(set(days["dcu"]) | set(days["meter"]))
    t = table(db, allowed, "all", None)
    return {"last": last, "days": days, "all_days": alld, "esps": [{"key": r["key"], "name": r["name"]} for r in t["rows"]],
            "opers": OPERS, "scope": None if allowed is None else sorted(allowed)}


def history(db: Session, limit: int = 120) -> list[dict]:
    return [up_out(u) for u in db.scalars(select(OpUpload).order_by(OpUpload.stamp.desc(), OpUpload.id.desc()).limit(limit))]


# ----------------------------------------------------------------------------- nomma-nom ro'yxat
STATUSES = {"on", "off"}
BUCKETS = {"today", "b1", "b2", "b3"}
SORTABLE = {"esp": OpDevice.esp_key, "sub": OpDevice.sub, "feeder": OpDevice.feeder, "tr": OpDevice.tr, "devno": OpDevice.devno,
            "kind": OpDevice.kind, "online": OpDevice.online, "seen_at": OpDevice.seen_at, "oper": OpDevice.oper,
            "ip": OpDevice.ip, "mgr": OpDevice.mgr, "sim": OpDevice.sim, "days": OpDevice.seen_at}
LIST_COLS = [("esp", "ESP"), ("sub", "Podstansiya"), ("feeder", "Fider"), ("tr", "TP"), ("devno", "Qurilma raqami"),
             ("kind", "Turi"), ("status", "Holati"), ("seen_at", "Oxirgi aloqa"), ("days", "Offline kun"), ("oper", "Aloqa operatori"),
             ("ip", "IP"), ("port", "Port"), ("mgr", "Mas'ul xodim"), ("sim", "SIM karta")]


def _bucket_cond(b: str, ref: date):
    d0 = datetime(ref.year, ref.month, ref.day)
    if b == "today":
        return OpDevice.seen_at >= d0
    if b == "b1":
        return and_(OpDevice.seen_at >= d0 - timedelta(days=30), OpDevice.seen_at < d0)
    if b == "b2":
        return and_(OpDevice.seen_at >= d0 - timedelta(days=90), OpDevice.seen_at < d0 - timedelta(days=30))
    return or_(OpDevice.seen_at.is_(None), OpDevice.seen_at < d0 - timedelta(days=90))


def refs(db: Session) -> dict[str, date]:
    return {k: u.snap_day for k in KINDS if (u := last_upload(db, k))}


def _where(db: Session, allowed, kind, esp, status, bucket_, oper, q):
    ref = refs(db)
    kinds = [k for k in KINDS if k in ref and kind in ("all", "", None, k)]
    if not kinds:
        return None, ref
    conds = []
    for k in kinds:
        c = [OpDevice.kind == k]
        if bucket_ in BUCKETS:
            c += [OpDevice.online.is_(False), _bucket_cond(bucket_, ref[k])]
        conds.append(and_(*c))
    w = [or_(*conds)]
    if allowed is not None:
        w.append(OpDevice.esp_key.in_(list(allowed) or [""]))
    if esp:
        w.append(OpDevice.esp_key == esp)
    if status == "on":
        w.append(OpDevice.online.is_(True))
    elif status == "off":
        w.append(OpDevice.online.is_(False))
    if oper in OPERS:
        w.append(OpDevice.oper == oper)
    if q:
        like = f"%{q.strip()}%"
        w.append(or_(OpDevice.devno.like(like), OpDevice.sub.like(like), OpDevice.feeder.like(like), OpDevice.tr.like(like),
                     OpDevice.mgr.like(like), OpDevice.ip.like(like), OpDevice.sim.like(like), OpDevice.esp.like(like)))
    return and_(*w), ref


def _row(d: OpDevice, ref: dict) -> dict:
    days = None
    if not d.online and d.seen_at and d.kind in ref:
        days = max((ref[d.kind] - d.seen_at.date()).days, 0)
    return {"esp": label(d.esp), "sub": d.sub, "feeder": d.feeder, "tr": d.tr, "devno": d.devno, "kind": KIND_NAMES.get(d.kind, d.kind),
            "status": "Online" if d.online else "Offline", "seen_at": d.seen_at.isoformat() if d.seen_at else None, "days": days,
            "oper": d.oper, "ip": d.ip, "port": d.port, "mgr": d.mgr, "sim": d.sim}


def list_devices(db: Session, allowed, *, kind="all", esp="", status="", bucket="", oper="", q="", sort="esp", dir="asc",
                 page=1, size=50) -> dict:
    where, ref = _where(db, allowed, kind, esp, status, bucket, oper, q)
    if where is None:
        return {"rows": [], "total": 0, "page": 1, "size": size}
    size = max(10, min(int(size), 200))
    page = max(1, int(page))
    total = db.scalar(select(func.count()).select_from(OpDevice).where(where)) or 0
    col = SORTABLE.get(sort, OpDevice.esp_key)
    desc = dir == "desc"
    if sort == "days":                           # ko'p kun = eski vaqt
        desc = not desc
    order = [col.desc() if desc else col.asc()]
    if sort != "devno":
        order.append(OpDevice.devno.asc())
    rows = db.scalars(select(OpDevice).where(where).order_by(*order).limit(size).offset((page - 1) * size)).all()
    return {"rows": [_row(d, ref) for d in rows], "total": int(total), "page": page, "size": size}


def export_devices(db: Session, allowed, *, kind="all", esp="", status="", bucket="", oper="", q="", sort="esp", dir="asc",
                   limit=150_000) -> tuple[bytes, int]:
    import xlsxwriter
    where, ref = _where(db, allowed, kind, esp, status, bucket, oper, q)
    rows = []
    if where is not None:
        col = SORTABLE.get(sort, OpDevice.esp_key)
        desc = (dir == "desc") != (sort == "days")
        rows = db.scalars(select(OpDevice).where(where).order_by(col.desc() if desc else col.asc(), OpDevice.devno).limit(limit)).all()
    bio = io.BytesIO()
    wb = xlsxwriter.Workbook(bio, {"in_memory": True})
    ws = wb.add_worksheet("Ro'yxat")
    hd = wb.add_format({"bold": True, "bg_color": "#1f3a8a", "font_color": "#ffffff", "border": 1, "align": "center", "valign": "vcenter",
                        "text_wrap": True, "font_name": "Arial", "font_size": 10})
    tx = wb.add_format({"num_format": "@", "font_name": "Arial", "font_size": 10})
    nm = wb.add_format({"font_name": "Arial", "font_size": 10})
    tm = wb.add_format({"num_format": "dd.mm.yyyy hh:mm", "font_name": "Arial", "font_size": 10})
    widths = [18, 28, 22, 10, 16, 13, 10, 17, 11, 16, 16, 8, 30, 18]
    for i, (_, t) in enumerate(LIST_COLS):
        ws.write(0, i, t, hd)
        ws.set_column(i, i, widths[i])
    ws.set_row(0, 30)
    for r, d in enumerate(rows, 1):
        o = _row(d, ref)
        for i, (k, _) in enumerate(LIST_COLS):
            v = o[k]
            if k == "seen_at":
                if v:
                    ws.write_datetime(r, i, datetime.fromisoformat(v), tm)
            elif k == "days":
                if v is not None:
                    ws.write_number(r, i, v, nm)
            else:
                ws.write_string(r, i, v or "", tx)
    ws.freeze_panes(1, 0)
    ws.autofilter(0, 0, max(len(rows), 1), len(LIST_COLS) - 1)
    wb.close()
    return bio.getvalue(), len(rows)


# ----------------------------------------------------------------------------- jadvalni Excel'ga
def table_xlsx(data: dict, title: str) -> bytes:
    """Jadval — foydalanuvchi ko'rsatgan ko'rinishda (3 qatorli sarlavha), jami va yig'indilar formulalar bilan."""
    import xlsxwriter
    bio = io.BytesIO()
    wb = xlsxwriter.Workbook(bio, {"in_memory": True})
    ws = wb.add_worksheet("Jadval")
    base = {"font_name": "Arial", "font_size": 10, "border": 1, "valign": "vcenter"}
    hd = wb.add_format({**base, "bold": True, "align": "center", "text_wrap": True, "bg_color": "#dbe7ff"})
    nm = wb.add_format({**base, "align": "left"})
    nb = wb.add_format({**base, "bold": True, "align": "left", "bg_color": "#eef3ff"})
    nu = wb.add_format({**base, "align": "right", "num_format": "#,##0"})
    tu = wb.add_format({**base, "align": "right", "num_format": "#,##0", "bold": True, "bg_color": "#eef3ff"})
    ws.merge_range(0, 0, 2, 0, "T(SH)ET", hd)
    ws.merge_range(0, 1, 2, 1, "Jami", hd)
    ws.merge_range(0, 2, 0, 11, "shundan", hd)
    ws.merge_range(1, 2, 2, 2, "Online", hd)
    ws.merge_range(1, 3, 1, 6, "Offline", hd)
    ws.merge_range(1, 7, 1, 11, "Aloqa operatori kesimida", hd)
    for i, t in enumerate(["Jami", "1-30", "30-90", "90+", "Ucell", "Beeline", "Mobi UZ", "Uzmobile", "Nomolum"], 3):
        ws.write(2, i, t, hd)
    ws.set_column(0, 0, 26)
    ws.set_column(1, 11, 11.5)
    cols = ["on", "off", "b1", "b2", "b3", "uc", "bl", "mo", "uz", "nm"]
    n = len(data["rows"])
    first, last = 5, 4 + n          # 1-asosli Excel qatorlari: 1-3 sarlavha, 4 — jami, 5.. — hududlar
    ws.write(3, 0, "ҲЭТ АЖ бўйича жами", nb)
    ws.write_formula(3, 1, f"=C4+D4", tu, data["total"]["j"])
    for i, c in enumerate(cols, 2):
        L = chr(ord("A") + i)
        ws.write_formula(3, i, f"=SUM({L}{first}:{L}{last})" if n else "=0", tu, data["total"][c])
    for r, row in enumerate(data["rows"], 4):
        ws.write(r, 0, row["name"], nm)
        ws.write_formula(r, 1, f"=C{r + 1}+D{r + 1}", nu, row["v"]["j"])
        for i, c in enumerate(cols, 2):
            ws.write_number(r, i, row["v"][c], nu)
    ws.write(n + 5, 0, title, wb.add_format({"font_name": "Arial", "font_size": 9, "italic": True}))
    ws.write(n + 6, 0, "«Offline jami» — barcha offline qurilmalar, bugun offline bo'lganlar ham; «1-30» = 1–30 kun, «30-90» = 31–90 kun, «90+» = 90 kundan ortiq.",
             wb.add_format({"font_name": "Arial", "font_size": 9, "italic": True}))
    ws.write(n + 7, 0, "Aloqa operatori barcha qurilmalar (Jami) bo'yicha. UMS = Mobi UZ; operatori ko'rsatilmaganlar «Nomolum».",
             wb.add_format({"font_name": "Arial", "font_size": 9, "italic": True}))
    ws.freeze_panes(3, 1)
    wb.close()
    return bio.getvalue()
