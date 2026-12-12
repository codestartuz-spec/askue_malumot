"""Zayavkalar → CAS tekshiruvi. CAS «Online Device Monitoring» fayllari (konsentratorlar va GPRS hisoblagichlar) shu bo'limda
alohida yuklanadi — «Aloqa operatorlari» bo'limi jadvallariga hech qanday aloqasi yo'q.

 • Fayl ustun nomi bilan emas, katak O'RNI bilan o'qiladi (CAS tili o'zgarsa ham ishlaydi): 0 ESP (tuman), 1 podstansiya,
   2 fider, 3 TP, 4 turi (DCU / Meter), 5 qurilma raqami, 6 holat, 7 oxirgi aloqa vaqti, 14 SIM (ICCID), 18 hisob raqami.
 • Har tur bo'yicha eng oxirgi fayl (nomidagi vaqt: ..._12122026_231313.xlsx) amalda qoladi; eskirog'i rad etiladi.
 • Faqat ombordan chiqarilgan SIMlar tekshiriladi (tumanga berilgan / o'rnatilgan); ombordagi, buzilgan, yo'qolgan va
   bloklanganlariga tegilmaydi.
 • Tumanga berilgan SIMning ICCID'i konsentratorlar faylida AYNAN mos kelsa — SIM avtomatik «O'rnatilgan» bo'ladi va qurilma
   raqami yoziladi (tarixda «CAS orqali avtomatik o'rnatildi»). Mos kelmasa — hech narsa qilinmaydi.
 • Qo'lda kiritilgan qurilma doim ustun: o'zgartirilmaydi, faqat ogohlantiriladi.
 • Holat (cas_state): on / off — qurilma CAS fayllarida bor; none — ikkala faylda ham yo'q («CAS dasturiga kiritilmagan»).
   Ogohlantirishlar (cas_warn): dist — qurilma CAS'da boshqa tumanda; dev — SIM CAS'da boshqa qurilmada;
   busy — ICCID CAS'da topildi, lekin o'sha qurilmada boshqa SIM o'rnatilgan (avtomatik o'rnatilmadi)."""
import io
import json
import re
from datetime import date, datetime
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import delete as sql_delete, func, insert, or_, select
from sqlalchemy.orm import Session

from ..db import SessionLocal
from ..models import DistrictKey, PdfJob, ZvCasDevice, ZvCasUpload, ZvSim
from ..tasks import task
from .districts import nk

KINDS = {"dcu": "Konsentratorlar (DCU)", "meter": "GPRS hisoblagichlar"}
STATES = {"on": "Online", "off": "Offline", "none": "CAS dasturiga kiritilmagan"}
WARNS = {"dist": "Qurilma CAS'da boshqa tumanda", "dev": "SIM CAS'da boshqa qurilmada",
         "busy": "CAS'dagi qurilmada boshqa SIM o'rnatilgan", "none": "Qurilma CAS dasturiga kiritilmagan"}
IX = {"esp": 0, "sub": 1, "feeder": 2, "tr": 3, "type": 4, "devno": 5, "status": 6, "time": 7, "sim": 14, "acc": 18}
AUTO_BY = "CAS (avto)"
MAX_ROWS = 300_000
_FMT = ("%d/%m/%Y %H:%M:%S", "%d.%m.%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M", "%d.%m.%Y %H:%M", "%d/%m/%Y", "%d.%m.%Y")


# ----------------------------------------------------------------------------- faylni o'qish
def _s(v, n: int | None = None) -> str:
    t = "" if v is None else str(v).strip()
    if t.endswith(".0") and t[:-2].isdigit():
        t = t[:-2]
    return t[:n] if n else t


def _dt(v) -> datetime | None:
    if isinstance(v, datetime):
        return v.replace(microsecond=0)
    if isinstance(v, date):
        return datetime(v.year, v.month, v.day)
    t = _s(v)
    for f in _FMT:
        try:
            return datetime.strptime(t, f)
        except ValueError:
            continue
    return None


def _online(v) -> bool | None:
    t = _s(v).lower()
    if t in ("online", "онлайн", "onlayn", "в сети"):
        return True
    if t in ("offline", "офлайн", "оффлайн", "oflayn", "не в сети"):
        return False
    return None


def _kind(v) -> str:
    t = _s(v).lower()
    return "dcu" if ("dcu" in t or "концентр" in t or "konsentr" in t) else "meter"


def stamp_from_name(name: str) -> datetime | None:
    """Fayl nomidagi hisobot vaqti: ..._12122026_231313.xlsx → 12.12.2026 23:13:13."""
    m = re.search(r"(\d{2})(\d{2})(\d{4})[_-](\d{2})(\d{2})(\d{2})", name or "")
    if not m:
        return None
    d, mo, y, h, mi, se = map(int, m.groups())
    try:
        return datetime(y, mo, d, h, mi, se)
    except ValueError:
        return None


def parse_xlsx(blob: bytes, progress=None) -> dict[str, list[dict]]:
    """{kind: [qurilma…]}. Sarlavha qidirilmaydi: 12 xonali raqam va Online/Offline holati bor qatorlar o'qiladi.
    Bir qurilma bir necha marta uchrasa — oxirgi aloqa vaqti eng kechi olinadi."""
    from openpyxl import load_workbook
    try:
        wb = load_workbook(io.BytesIO(blob), read_only=True, data_only=True)
    except Exception:  # noqa: BLE001
        raise HTTPException(400, "Excel faylni o'qib bo'lmadi (.xlsx bo'lishi kerak)") from None
    ws = wb.worksheets[0]
    try:
        ws.reset_dimensions()          # CAS fayllarida o'lcham noto'g'ri (A1) yozilgan — aks holda faqat 1-qator o'qiladi
    except AttributeError:
        pass
    out: dict[str, dict[str, dict]] = {k: {} for k in KINDS}
    n = seen = 0
    est = max(1000, len(blob) // 120)              # taxminiy qatorlar soni (CAS faylida ~120 bayt/qator)
    for row in ws.iter_rows(values_only=True):
        seen += 1
        if progress and seen % 2000 == 0:
            progress(min(0.97, seen / est))
        if len(row) <= IX["status"]:
            continue
        devno = re.sub(r"\D", "", _s(row[IX["devno"]]))
        on = _online(row[IX["status"]])
        if len(devno) != 12 or on is None:
            continue
        n += 1
        if n > MAX_ROWS:
            raise HTTPException(400, f"Faylda {MAX_ROWS:,} tadan ortiq qator".replace(",", " "))
        g = lambda k: row[IX[k]] if len(row) > IX[k] else None  # noqa: E731
        kind = _kind(g("type"))
        sim = re.sub(r"\D", "", _s(g("sim")))
        rec = {"kind": kind, "devno": devno, "esp": _s(g("esp"), 80), "sub": _s(g("sub"), 150), "feeder": _s(g("feeder"), 150),
               "tr": _s(g("tr"), 60), "online": on, "seen_at": _dt(g("time")),
               "iccid": sim if 15 <= len(sim) <= 22 else None, "account": _s(g("acc"), 40) if kind == "meter" else ""}
        old = out[kind].get(devno)
        if old is None or (rec["seen_at"] or datetime.min) >= (old["seen_at"] or datetime.min):
            out[kind][devno] = rec
    wb.close()
    kinds = {k: list(v.values()) for k, v in out.items() if v}
    if not kinds:
        raise HTTPException(400, "Faylda qurilmalar topilmadi. CAS «Online Device Monitoring» faylini yuklang")
    return kinds


# ----------------------------------------------------------------------------- yuklash
def _esp_map(db: Session) -> dict[str, int]:
    return {k: did for k, did in db.execute(select(DistrictKey.key, DistrictKey.district_id).where(DistrictKey.source == "nom"))}


def last_upload(db: Session, kind: str) -> ZvCasUpload | None:
    return db.scalar(select(ZvCasUpload).where(ZvCasUpload.kind == kind).order_by(ZvCasUpload.stamp.desc(), ZvCasUpload.id.desc()).limit(1))


def upload(db: Session, blob: bytes, filename: str, user: str) -> dict:
    return upload_parsed(db, parse_xlsx(blob), filename, user)


def upload_parsed(db: Session, kinds: dict[str, list[dict]], filename: str, user: str, progress=None) -> dict:
    stamp = stamp_from_name(filename) or datetime.now().replace(microsecond=0)
    for k in kinds:
        lu = last_upload(db, k)
        if lu and stamp < lu.stamp:
            raise HTTPException(409, f"{KINDS[k]}: bu fayl ({stamp:%d.%m.%Y %H:%M}) amaldagi fayldan "
                                     f"({lu.stamp:%d.%m.%Y %H:%M}) eski. Eng oxirgi faylni yuklang")
    emap = _esp_map(db)
    ups = []
    total = sum(len(v) for v in kinds.values()) or 1
    done = 0
    for k, rows in kinds.items():
        db.execute(sql_delete(ZvCasDevice).where(ZvCasDevice.kind == k))
        for r in rows:
            r["district_id"] = emap.get(nk(r["esp"]))
        for i in range(0, len(rows), 5000):
            db.execute(insert(ZvCasDevice), rows[i:i + 5000])
            done += len(rows[i:i + 5000])
            if progress:
                progress(0.5 * done / total)
        up = ZvCasUpload(kind=k, filename=(filename or "")[:200], stamp=stamp, uploaded_at=datetime.now(), username=user,
                         n_rows=len(rows), n_sim=sum(1 for r in rows if r["iccid"]))
        db.add(up)
        ups.append(up)
    db.flush()
    res = sync(db, user, filename, (lambda p: progress(0.5 + 0.5 * p)) if progress else None)
    for up in ups:
        up.n_auto, up.n_warn = res["auto"], res["warn"]
    db.flush()
    return {**res, "uploads": [up_out(u) for u in ups],
            "unknown_esp": sorted({r["esp"] for rows in kinds.values() for r in rows if not r.get("district_id")})[:20]}


def up_out(u: ZvCasUpload | None) -> dict | None:
    if not u:
        return None
    return {"id": u.id, "kind": u.kind, "kind_name": KINDS.get(u.kind, u.kind), "filename": u.filename, "stamp": u.stamp.isoformat(),
            "uploaded_at": u.uploaded_at.isoformat(), "by": u.username, "rows": u.n_rows, "sims": u.n_sim, "auto": u.n_auto, "warn": u.n_warn}


# ----------------------------------------------------------------------------- tekshiruv
_DCOLS = (ZvCasDevice.kind, ZvCasDevice.devno, ZvCasDevice.district_id, ZvCasDevice.esp, ZvCasDevice.online,
          ZvCasDevice.seen_at, ZvCasDevice.iccid)


def _better(a, b) -> bool:
    """a qatori b dan yangiroqmi (oxirgi aloqa vaqti; teng bo'lsa — konsentrator)."""
    ta, tb = a.seen_at or datetime.min, b.seen_at or datetime.min
    return ta > tb or (ta == tb and a.kind == "dcu" and b.kind != "dcu")


def both_loaded(db: Session) -> bool:
    return len(set(db.scalars(select(ZvCasUpload.kind).distinct()))) >= len(KINDS)


def _calc(s: ZvSim, dev, icc, both: bool, busy: str | None = None) -> tuple:
    """SIMning CAS holati: (state, warn, note). dev — qurilma raqami bo'yicha CAS qatori, icc — ICCID bo'yicha."""
    if s.status not in ("issued", "installed"):
        return None, None, None
    warns, notes = [], []
    state = None
    if s.status == "installed" and s.device_no:
        if dev is not None:
            state = "on" if dev.online else "off"
            if dev.district_id and s.district_id and dev.district_id != s.district_id:
                warns.append("dist")
                notes.append(f"CAS: {dev.esp}")
        elif both:
            state = "none"
        if icc is not None and icc.devno != s.device_no:
            warns.append("dev")
            notes.append(f"CAS'da {icc.devno} qurilmasida")
    elif busy:
        warns.append("busy")
        notes.append(busy)
    return state, ",".join(warns) or None, "; ".join(notes)[:300] or None


def _set(s: ZvSim, v: tuple) -> bool:
    if (s.cas_state, s.cas_warn, s.cas_note) == v:
        return False
    s.cas_state, s.cas_warn, s.cas_note = v
    return True


def refresh_one(db: Session, s: ZvSim) -> None:
    """Bitta SIM o'zgarganda (o'rnatish, demontaj, qaytarish…) CAS holatini qayta hisoblash."""
    if s.status != "installed" or not s.device_no:
        _set(s, (None, None, None))
        return
    dev = None
    for r in db.execute(select(*_DCOLS).where(ZvCasDevice.devno == s.device_no)):
        dev = r if dev is None or _better(r, dev) else dev
    icc = db.execute(select(*_DCOLS).where(ZvCasDevice.kind == "dcu", ZvCasDevice.iccid == s.iccid)
                     .order_by(ZvCasDevice.seen_at.desc()).limit(1)).first()
    _set(s, _calc(s, dev, icc, both_loaded(db)))


def sync(db: Session, user: str, filename: str = "", progress=None) -> dict:
    """Barcha berilgan/o'rnatilgan SIMlarni oxirgi CAS fayllari bilan solishtiradi, ICCID aynan mos kelsa avtomatik o'rnatadi."""
    from . import zayavka as Z                      # aylanma importdan qochish
    by_dev, by_icc = {}, {}
    for r in db.execute(select(*_DCOLS)):
        o = by_dev.get(r.devno)
        if o is None or _better(r, o):
            by_dev[r.devno] = r
        if r.kind == "dcu" and r.iccid:
            o = by_icc.get(r.iccid)
            if o is None or _better(r, o):
                by_icc[r.iccid] = r
    both = both_loaded(db)
    if progress:
        progress(0.3)
    sims = db.scalars(select(ZvSim).where(ZvSim.status.in_(("issued", "installed"))).with_for_update()).all()
    taken = {s.device_no: s for s in sims if s.device_no}
    taken.update({x.device_no: x for x in db.scalars(select(ZvSim).where(ZvSim.device_no.is_not(None),
                                                                           ZvSim.status.not_in(("issued", "installed"))))})
    auto, busy = 0, {}
    now = datetime.now()
    for s in sims:
        if s.status != "issued" or s.report_kind:
            continue
        r = by_icc.get(s.iccid)
        if r is None:
            continue
        other = taken.get(r.devno)
        if other is not None and other.id != s.id:
            busy[s.id] = f"CAS'da {r.devno} qurilmasida, unda boshqa SIM o'rnatilgan: {other.iccid}"
            continue
        s.status, s.device_no, s.last_device, s.installed_at, s.installed_by, s.updated_at = \
            "installed", r.devno, r.devno, now, AUTO_BY, now
        taken[r.devno] = s
        Z._event(db, s, "cas_install", user, "issued", f"CAS orqali avtomatik o'rnatildi ({filename})"[:300], cas=False)
        auto += 1
    db.flush()
    if progress:
        progress(0.7)
    changed = warn = 0
    for s in sims:
        v = _calc(s, by_dev.get(s.device_no) if s.device_no else None, by_icc.get(s.iccid), both, busy.get(s.id))
        changed += _set(s, v)
        warn += bool(v[1] or v[0] == "none")
    db.flush()
    return {"auto": auto, "warn": warn, "checked": len(sims), "changed": changed, "both": both}


# ----------------------------------------------------------------------------- ko'rish
def dev_map(db: Session, devnos) -> dict[str, dict]:
    """qurilma raqami → CAS ma'lumoti (ro'yxatlarda ko'rsatish uchun)."""
    devnos = [d for d in {*devnos} if d]
    refs = {u.kind: u.stamp for u in (last_upload(db, k) for k in KINDS) if u}
    out: dict[str, dict] = {}
    for i in range(0, len(devnos), 1000):
        for r in db.scalars(select(ZvCasDevice).where(ZvCasDevice.devno.in_(devnos[i:i + 1000]))):
            o = out.get(r.devno)
            if o is not None and not _better(r, o["_r"]):
                continue
            ref = refs.get(r.kind)
            days = (ref.date() - r.seen_at.date()).days if (ref and r.seen_at and not r.online) else None
            out[r.devno] = {"_r": r, "kind": r.kind, "kind_name": "Konsentrator" if r.kind == "dcu" else "GPRS hisoblagich",
                            "esp": r.esp, "sub": r.sub, "feeder": r.feeder, "tr": r.tr, "account": r.account,
                            "online": r.online, "seen_at": r.seen_at.isoformat() if r.seen_at else None, "days": days,
                            "iccid": r.iccid, "district_id": r.district_id}
    for v in out.values():
        v.pop("_r", None)
    return out


def summary(db: Session, allowed: set[int] | None) -> dict:
    """SIMlar bo'yicha CAS holati soni (tuman cheklovi bilan) va oxirgi fayllar."""
    w = [ZvSim.status.in_(("issued", "installed"))]
    if allowed is not None:
        w.append(ZvSim.district_id.in_(allowed or {-1}))
    cnt = {"on": 0, "off": 0, "none": 0, "unchecked": 0, "dist": 0, "dev": 0, "busy": 0, "warn": 0, "installed": 0, "auto": 0}
    for st, state, warn, by in db.execute(select(ZvSim.status, ZvSim.cas_state, ZvSim.cas_warn, ZvSim.installed_by).where(*w)):
        if st == "installed":
            cnt["installed"] += 1
            cnt[state or "unchecked"] += 1
            cnt["auto"] += by == AUTO_BY
        for c in (warn or "").split(","):
            if c:
                cnt[c] += 1
        cnt["warn"] += bool(warn or state == "none")
    last = {k: up_out(last_upload(db, k)) for k in KINDS}
    return {"counts": cnt, "last": last, "both": all(last.values()), "kinds": KINDS, "states": STATES, "warns": WARNS}


def history(db: Session, limit: int = 60) -> list[dict]:
    return [up_out(u) for u in db.scalars(select(ZvCasUpload).order_by(ZvCasUpload.uploaded_at.desc(), ZvCasUpload.id.desc()).limit(limit))]


def dev_kinds(db: Session, devnos) -> dict[str, str]:
    """qurilma raqami → turi (dcu / meter) — oxirgi CAS fayllari bo'yicha (svod uchun)."""
    devnos = [d for d in {*devnos} if d]
    out: dict[str, str] = {}
    for i in range(0, len(devnos), 2000):
        for no, kind in db.execute(select(ZvCasDevice.devno, ZvCasDevice.kind).where(ZvCasDevice.devno.in_(devnos[i:i + 2000]))):
            if out.get(no) != "dcu":                # ikkala faylda bo'lsa — konsentrator
                out[no] = kind
    return out


def cas_filter(qq, cas: str):
    """SIM ro'yxati filtri: on | off | none | warn (barcha ogohlantirishlar) | dist | dev | busy | unchecked."""
    if not cas:
        return qq
    if cas in ("on", "off", "none"):
        return qq.where(ZvSim.cas_state == cas)
    if cas == "unchecked":
        return qq.where(ZvSim.status == "installed", ZvSim.cas_state.is_(None))
    if cas == "warn":
        return qq.where(or_(ZvSim.cas_warn.is_not(None), ZvSim.cas_state == "none"))
    if cas in ("dist", "dev", "busy"):
        return qq.where(ZvSim.cas_warn.like(f"%{cas}%"))
    if cas == "auto":
        return qq.where(ZvSim.status == "installed", ZvSim.installed_by == AUTO_BY)
    if cas in ("dcu", "meter"):
        sub = select(ZvCasDevice.devno).where(ZvCasDevice.kind == cas)
        if cas == "meter":
            sub = sub.where(ZvCasDevice.devno.not_in(select(ZvCasDevice.devno).where(ZvCasDevice.kind == "dcu")))
        return qq.where(ZvSim.status == "installed", ZvSim.device_no.in_(sub))
    raise HTTPException(400, "CAS filtri noto'g'ri")


def count_devices(db: Session) -> dict[str, int]:
    return {k: n for k, n in db.execute(select(ZvCasDevice.kind, func.count()).group_by(ZvCasDevice.kind))}



# ----------------------------------------------------------------------------- fon vazifasi (yuklash va tekshiruv, % bilan)
JOB_KIND = "zvcas"                                  # pdf_jobs jadvalidagi vazifa turi (umumiy vazifalar jadvali)


def pending_dir() -> Path:
    from ..config import settings
    p = Path(settings.data_dir) / "zayavka" / "cas_pending"
    p.mkdir(parents=True, exist_ok=True)
    return p


def job_out(j: PdfJob) -> dict:
    try:
        res = json.loads(j.message) if j.status == "done" and j.message else None
    except ValueError:
        res = None
    return {"id": j.id, "status": j.status, "progress": round(j.progress or 0, 1), "stage": j.stage,
            "error": j.message if j.status == "error" else None, "result": res, "filename": j.filename, "by": j.created_by,
            "at": j.created_at.isoformat(), "finished_at": j.finished_at.isoformat() if j.finished_at else None}


def active_job(db: Session) -> PdfJob | None:
    j = db.scalar(select(PdfJob).where(PdfJob.kind == JOB_KIND, PdfJob.status.in_(("queued", "running")))
                  .order_by(PdfJob.id.desc()).limit(1))
    if j and (datetime.now() - j.created_at).total_seconds() > 1800:     # 30 daqiqadan oshgan — osilib qolgan
        j.status, j.stage, j.message, j.finished_at = "error", "Xatolik", "Vazifa tugamay qoldi (server qayta ishga tushgan bo'lishi mumkin)", datetime.now()
        db.commit()
        return None
    return j


def jobs(db: Session, limit: int = 8) -> list[dict]:
    return [job_out(j) for j in db.scalars(select(PdfJob).where(PdfJob.kind == JOB_KIND).order_by(PdfJob.id.desc()).limit(limit))]


def start_job(db: Session, user: str, filename: str = "", blob: bytes | None = None) -> PdfJob:
    """Faylni serverga saqlaydi va vazifani navbatga qo'yadi (blob yo'q — faqat qayta tekshiruv)."""
    from ..tasks import submit
    if active_job(db):
        raise HTTPException(409, "Boshqa CAS fayli hozir qayta ishlanmoqda — tugashini kuting")
    path = None
    if blob is not None:
        path = pending_dir() / f"{int(datetime.now().timestamp() * 1000)}.xlsx"
        path.write_bytes(blob)
    j = PdfJob(kind=JOB_KIND, filename=(filename or "Qayta tekshiruv")[:200], path=str(path) if path else None, created_by=user,
               status="queued", progress=2, stage="Navbatda" if path else "Qayta tekshiruv navbatda")
    db.add(j)
    db.commit()
    submit("zvcas.run", j.id)
    return j


@task("zvcas.run")
def run_job(job_id: int) -> None:
    """Orqa fonda: Excel'ni o'qish (5–55%), bazaga yozish (55–75%), SIMlarni tekshirish (75–100%)."""
    with SessionLocal() as db:
        j = db.get(PdfJob, job_id)
        if not j:
            return
        path = Path(j.path) if j.path else None
        fname, by = j.filename, j.created_by
        db.expunge(j)                                   # vazifa qatori faqat alohida sessiyada yangilanadi (qulf bo'lmasin)
        last = [0.0, ""]

        def st(p: float, stage: str, force: bool = False) -> None:
            p = round(max(last[0], min(p, 99.0)), 1)
            if force or p - last[0] >= 1 or stage != last[1]:
                last[0], last[1] = p, stage
                with SessionLocal() as s2:              # asosiy tranzaksiyaga tegmasdan holatni yozish
                    s2.query(PdfJob).filter(PdfJob.id == job_id).update({"progress": p, "stage": stage, "status": "running"})
                    s2.commit()

        try:
            if path:
                st(5, "Excel fayl o'qilmoqda…", True)
                kinds = parse_xlsx(path.read_bytes(), lambda f: st(5 + 50 * f, "Excel fayl o'qilmoqda…"))
                n = sum(len(v) for v in kinds.values())
                st(55, f"{n:,} ta qurilma bazaga yozilmoqda…".replace(",", " "), True)

                def up_p(f: float) -> None:
                    st(55 + 45 * f, "Bazaga yozilmoqda…" if f < 0.5 else "SIM kartalar tekshirilmoqda…")
                res = upload_parsed(db, kinds, fname, by, up_p)
            else:
                st(10, "SIM kartalar tekshirilmoqda…", True)
                res = sync(db, by, "qayta tekshiruv", lambda f: st(10 + 89 * f, "SIM kartalar tekshirilmoqda…"))
            from ..deps import log
            log(db, by, "zv_cas", f"{fname}: " + ", ".join(f"{u['kind']} {u['rows']}" for u in res.get("uploads", [])) +
                f"; avto o'rnatildi {res['auto']}, ogohlantirish {res['warn']}")
            db.commit()
            with SessionLocal() as s2:
                s2.query(PdfJob).filter(PdfJob.id == job_id).update({
                    "status": "done", "progress": 100, "stage": "Tayyor", "finished_at": datetime.now(),
                    "message": json.dumps(res, ensure_ascii=False, default=str)})
                s2.commit()
        except HTTPException as e:
            db.rollback()
            _fail(job_id, str(e.detail))
        except Exception as e:  # noqa: BLE001
            db.rollback()
            _fail(job_id, f"Kutilmagan xato: {str(e)[:200]}")
        finally:
            if path:
                path.unlink(missing_ok=True)


def _fail(job_id: int, msg: str) -> None:
    with SessionLocal() as s2:
        s2.query(PdfJob).filter(PdfJob.id == job_id).update({"status": "error", "stage": "Xatolik", "message": msg,
                                                             "finished_at": datetime.now()})
        s2.commit()
