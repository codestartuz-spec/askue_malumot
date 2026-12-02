"""Generatsiya (xom CAS hisobotlaridan Area/Details tayyorlash): ishlar, bo'lakli yuklash, tekshirish, generatsiya
(worker'da alohida jarayon), bazaga qo'llash (mavjud Job/ingest orqali) va eski natijalarni tozalash.

Oqim: 1) fayllar bo'laklab yuklanadi → 2) generatsiya (xom fayllar muvaffaqiyatdan keyin o'chiriladi, natija 7 kun
saqlanadi) → 3) natija bazaga qo'llanadi (qo'lda). Aloqa operatorlari moduliga bog'liq emas."""
import hashlib
import json
import math
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..config import settings
from ..db import engine
from ..models import GenFile, GenRun, Job

CHUNK = 8 * 1048576                     # bo'lak hajmi
MAX_CHUNK = 16 * 1048576
KEEP_DAYS = 7                           # tayyor natija saqlanadigan muddat
DRAFT_HOURS = 48                        # tugallanmagan ish saqlanadigan muddat
GEN_TIMEOUT = 90 * 60                   # generatsiya uchun eng uzoq vaqt (soniya)
MAX_FILE = 1_000_000_000                # bitta xom fayl uchun yuqori chegara (bayt)
MIN_FREE = 2 * 1024 ** 3                # yangi ish uchun diskda kamida shuncha bo'sh joy

# slot: sarlavha, ko'p faylmi, qaysi qismga kerak, papka (ko'p fayl) yoki kanonik nom (bitta fayl)
SLOTS = {
    "archive": {"title": "Meter Archive Details", "multi": True, "group": "details", "dir": "Meter Archive Details"},
    "metering": {"title": "MeteringDevicesReport", "multi": True, "group": "details", "dir": "MeteringDevicesReport"},
    "direct": {"title": "DirectMeter", "multi": False, "group": "details", "canon": "DirectMeter.xlsx"},
    "nometer": {"title": "NoMeterData", "multi": False, "group": "details", "canon": "NoMeterData.xlsx"},
    "area": {"title": "AreaInformationReport", "multi": False, "group": "area", "canon": "AreaInformationReport.xlsx"},
    "comm": {"title": "CommissioningStatus", "multi": False, "group": "area", "canon": "CommissioningStatus.xlsx"},
    "online": {"title": "Online Device Monitoring", "multi": False, "group": "area",
               "canon": "Online_Device_Monitroing_Report.xlsx"},
}


class GenError(Exception):
    def __init__(self, msg: str, code: int = 400):
        super().__init__(msg)
        self.msg, self.code = msg, code


# ---------------------------------------------------------------- yo'llar ----
def root() -> Path:
    p = settings.data_dir / "gen"
    p.mkdir(parents=True, exist_ok=True)
    return p


def run_dir(rid: int) -> Path:
    return root() / str(rid)


def in_dir(rid: int) -> Path:
    return run_dir(rid) / "in"


def out_dir(rid: int) -> Path:
    return run_dir(rid) / "out"


def chunk_dir(rid: int, fid: int) -> Path:
    return run_dir(rid) / "chunks" / str(fid)


def log_path(rid: int) -> Path:
    return run_dir(rid) / "log.txt"


def _rm(p) -> None:
    p = Path(p)
    if p.is_dir():
        shutil.rmtree(p, ignore_errors=True)
    else:
        try:
            p.unlink()
        except OSError:
            pass


def safe_name(name: str) -> str:
    n = re.sub(r"[^\w.\-() ]+", "_", os.path.basename(name or "fayl.xlsx")).strip(" .") or "fayl.xlsx"
    return n[:150]


# ---------------------------------------------------------------- ishlar -----
def create_run(db: Session, user, snap_date: date, only: str | None, excel: bool) -> GenRun:
    if snap_date > date.today():
        raise GenError("Kelajak sanasini tanlab bo'lmaydi")
    if only not in (None, "details", "area"):
        raise GenError("Hisobot turi noto'g'ri")
    try:
        free = shutil.disk_usage(settings.data_dir).free
    except OSError:
        free = MIN_FREE
    if free < MIN_FREE:
        raise GenError(f"Serverda bo'sh joy yetarli emas ({free // 1048576} MB). Eski ishlarni o'chiring", 507)
    r = GenRun(snap_date=snap_date, opts={"only": only, "excel": bool(excel)}, created_by=user.username)
    db.add(r)
    db.commit()
    run_dir(r.id).mkdir(parents=True, exist_ok=True)
    return r


def get_run(db: Session, rid: int) -> GenRun:
    r = db.get(GenRun, rid)
    if not r:
        raise GenError("Ish topilmadi", 404)
    return r


def files_of(db: Session, rid: int) -> list[GenFile]:
    return list(db.query(GenFile).filter(GenFile.run_id == rid, GenFile.status != "deleted").order_by(GenFile.id))


def _busy(r: GenRun) -> bool:
    return r.gen_state in ("queued", "running")


def _ensure_editable(r: GenRun) -> None:
    if _busy(r):
        raise GenError("Generatsiya bajarilmoqda — fayllarni o'zgartirib bo'lmaydi", 409)
    if r.gen_state == "done":
        raise GenError("Generatsiya tugagan. Yangi fayllar uchun yangi ish oching", 409)


# ---------------------------------------------------------------- yuklash ----
def add_file(db: Session, r: GenRun, slot: str, name: str, size: int) -> tuple[GenFile, list[int]]:
    """Faylni ro'yxatga oladi. Xuddi shu fayl (slot + nom + hajm) to'liq yuklanmagan bo'lsa — davom ettiriladi."""
    _ensure_editable(r)
    if slot not in SLOTS:
        raise GenError("Hisobot turi noto'g'ri")
    if not (name or "").lower().endswith(".xlsx"):
        raise GenError(f"{name}: faqat .xlsx fayl qabul qilinadi")
    if size <= 0 or size > MAX_FILE:
        raise GenError(f"{name}: fayl hajmi noto'g'ri")
    sn = safe_name(name)
    same = [f for f in files_of(db, r.id) if f.slot == slot]
    for f in same:
        if f.name == sn and f.size == size and f.status in ("uploading", "error"):
            f.status, f.error = "uploading", None
            db.commit()
            return f, received(r.id, f)
    for f in same:                              # bitta faylli slotda eskisi almashtiriladi; ko'p faylli slotda — shu nomlisi
        if not SLOTS[slot]["multi"] or f.name == sn:
            remove_file(db, r, f, commit=False)
    f = GenFile(run_id=r.id, slot=slot, name=sn, size=size, chunk_size=CHUNK, chunks=max(1, math.ceil(size / CHUNK)))
    db.add(f)
    db.commit()
    chunk_dir(r.id, f.id).mkdir(parents=True, exist_ok=True)
    return f, []


def received(rid: int, f: GenFile) -> list[int]:
    d = chunk_dir(rid, f.id)
    if not d.is_dir():
        return []
    return sorted(int(p.stem) for p in d.iterdir() if p.suffix == ".part" and p.stem.isdigit())


def put_chunk(r: GenRun, f: GenFile, i: int, data: bytes, sha: str | None) -> int:
    _ensure_editable(r)
    if f.status not in ("uploading", "error"):
        raise GenError("Bu fayl allaqachon yuklangan", 409)
    if not 0 <= i < f.chunks:
        raise GenError("Bo'lak raqami noto'g'ri")
    exp = f.chunk_size if i < f.chunks - 1 else f.size - f.chunk_size * (f.chunks - 1)
    if len(data) != exp:
        raise GenError(f"Bo'lak hajmi mos emas ({len(data)} / {exp} bayt) — qayta yuboring", 422)
    if sha and hashlib.sha256(data).hexdigest() != sha.lower():
        raise GenError("Bo'lak yo'lda buzilgan (SHA-256 mos emas) — qayta yuboriladi", 422)
    d = chunk_dir(r.id, f.id)
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / f"{i}.tmp"
    tmp.write_bytes(data)
    os.replace(tmp, d / f"{i}.part")
    return len(received(r.id, f))


def dest_path(r: GenRun, f: GenFile) -> Path:
    sp = SLOTS[f.slot]
    if sp["multi"]:
        return in_dir(r.id) / sp["dir"] / f"{f.id:04d}_{f.name}"
    return in_dir(r.id) / sp["canon"]


def complete_file(db: Session, r: GenRun, f: GenFile) -> GenFile:
    """Barcha bo'laklar kelganini tekshiradi, faylni yig'adi va tekshiruvga (alohida oqim) beradi."""
    _ensure_editable(r)
    if f.status == "ok":
        return f
    have = set(received(r.id, f))
    missing = [i for i in range(f.chunks) if i not in have]
    if missing:
        raise GenError(f"{len(missing)} ta bo'lak yetishmayapti. Qayta yuboring", 409)
    dest = dest_path(r, f)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".assemble")
    h, total = hashlib.sha256(), 0
    with open(tmp, "wb") as out:
        for i in range(f.chunks):
            with open(chunk_dir(r.id, f.id) / f"{i}.part", "rb") as part:
                while buf := part.read(1 << 20):
                    out.write(buf)
                    h.update(buf)
                    total += len(buf)
    if total != f.size:
        _rm(tmp)
        raise GenError("Yig'ilgan fayl hajmi mos emas — qayta yuklang", 422)
    os.replace(tmp, dest)
    _rm(chunk_dir(r.id, f.id))
    f.stored = str(dest.relative_to(settings.data_dir))
    f.status, f.error, f.warn = "checking", None, None
    f.info = {"sha256": h.hexdigest(), "t": time.time()}
    db.commit()
    start_inspect(f.id)
    return f


def remove_file(db: Session, r: GenRun, f: GenFile, commit: bool = True) -> None:
    _ensure_editable(r)
    if f.stored:
        _rm(settings.data_dir / f.stored)
    _rm(chunk_dir(r.id, f.id))
    db.delete(f)
    if commit:
        db.commit()


# ---------------------------------------------------------------- tekshiruv --
_INSPECT_LOCK = threading.Lock()


def start_inspect(fid: int) -> None:
    threading.Thread(target=inspect_file, args=(fid,), daemon=True, name=f"gen-inspect-{fid}").start()


_DATE_IN_NAME = re.compile(r"(?<!\d)(\d{2})(\d{2})(20\d{2})(?!\d)|(?<!\d)(\d{2})[-.](\d{2})[-.](20\d{2})(?!\d)|(20\d{2})-(\d{2})-(\d{2})")


def _name_date(name: str) -> date | None:
    m = _DATE_IN_NAME.search(name)
    if not m:
        return None
    g = m.groups()
    try:
        if g[0]:
            return date(int(g[2]), int(g[1]), int(g[0]))
        if g[3]:
            return date(int(g[5]), int(g[4]), int(g[3]))
        return date(int(g[6]), int(g[7]), int(g[8]))
    except ValueError:
        return None


def check_xlsx(path: Path, slot: str) -> tuple[dict, str | None]:
    """Fayl haqiqiy .xlsx va shu slot hisobotiga o'xshashligini tekshiradi. (ma'lumot, ogohlantirish) qaytaradi;
    mos kelmasa ValueError."""
    import zipfile

    from ..gen import config as gcfg
    from ..gen import specs
    from ..gen.schema import open_table, to_datetime
    from ..gen.sources import COUNT_LABELS, DATE_LABELS, TOTAL_LABELS, _to_days, _value_after_label
    from ..gen.xlsx_reader import iter_rows, meter_key

    try:
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            if "xl/workbook.xml" not in names or not any(n.startswith("xl/worksheets/") for n in names):
                raise ValueError("bu Excel (.xlsx) hisoboti emas")
    except zipfile.BadZipFile:
        raise ValueError("fayl buzilgan yoki to'liq yuklanmagan (haqiqiy .xlsx emas)") from None
    info: dict = {}
    warn = None
    if slot == "nometer":
        good = 0
        for rn, cells in iter_rows(path, {gcfg.NOMETER_METER_COL, gcfg.NOMETER_DAYS_COL}):
            if meter_key(cells.get(gcfg.NOMETER_METER_COL)) and _to_days(cells.get(gcfg.NOMETER_DAYS_COL)) is not None:
                good += 1
            if good >= 20 or rn > 400:
                break
        if good == 0:
            raise ValueError(f"NoMeterData hisobotiga o'xshamaydi ({gcfg.NOMETER_METER_COL} ustunda hisoblagich, "
                             f"{gcfg.NOMETER_DAYS_COL} ustunda kunlar soni topilmadi)")
        return info, None
    spec = {"archive": specs.ARCHIVE, "metering": specs.METERING, "direct": specs.DIRECT, "area": specs.AREA,
            "comm": specs.COMMISSIONING, "online": specs.ONLINE}[slot]
    tbl = open_table(path, spec)
    if tbl.note:
        info["note"] = tbl.note
    if slot == "metering":
        dec = _value_after_label(tbl.preface, COUNT_LABELS)
        d = to_datetime(_value_after_label(tbl.preface, DATE_LABELS))
        if isinstance(dec, (int, float)):
            info["declared"] = int(dec)
        if d:
            info["date"] = d.isoformat(timespec="minutes")
    elif slot == "area":
        dec = _value_after_label(tbl.preface, TOTAL_LABELS)
        if isinstance(dec, (int, float)):
            info["declared"] = int(dec)
    return info, warn


def inspect_file(fid: int) -> None:
    """Fon oqimida: yig'ilgan faylni tekshiradi va holatini yangilaydi (ok / error)."""
    from sqlalchemy.orm import Session as S
    with _INSPECT_LOCK, S(engine) as db:
        f = db.get(GenFile, fid)
        if not f or f.status != "checking" or not f.stored:
            return
        r = db.get(GenRun, f.run_id)
        info, warn, err = dict(f.info or {}), None, None
        try:
            i2, warn = check_xlsx(settings.data_dir / f.stored, f.slot)
            info.update(i2)
            day = r.snap_date if r else None
            nd = _name_date(f.name)
            if day and info.get("date"):
                fd = datetime.fromisoformat(info["date"]).date()
                if fd != day:
                    warn = f"Fayl ichidagi hisobot sanasi {fd:%d.%m.%Y}, tanlangan sana {day:%d.%m.%Y}"
            elif day and nd and nd != day:
                warn = f"Fayl nomidagi sana {nd:%d.%m.%Y}, tanlangan sana {day:%d.%m.%Y}"
        except (ValueError, OSError) as e:
            err = str(e)[:500]
        except Exception as e:  # noqa: BLE001
            err = f"{type(e).__name__}: {e}"[:500]
        f = db.get(GenFile, fid)
        if not f:
            return
        f.status, f.error, f.warn, f.info = ("error" if err else "ok"), err, warn, info
        db.commit()


def recheck_file(db: Session, f: GenFile) -> None:
    if not f.stored or not (settings.data_dir / f.stored).exists():
        raise GenError("Fayl serverda yo'q — qayta yuklang", 409)
    f.status, f.error = "checking", None
    f.info = {**(f.info or {}), "t": time.time()}
    db.commit()
    start_inspect(f.id)


# ---------------------------------------------------------------- tayyorlik --
def readiness(r: GenRun, files: list[GenFile]) -> dict:
    only = (r.opts or {}).get("only")
    groups = ["details", "area"] if only is None else [only]
    by = {}
    for f in files:
        by.setdefault(f.slot, []).append(f)
    missing, ok = [], True
    for slot, sp in SLOTS.items():
        if sp["group"] not in groups:
            continue
        fs = by.get(slot, [])
        if not fs or not all(x.status == "ok" for x in fs):
            ok = False
        if not fs:
            missing.append(sp["title"])
    busy = any(f.status in ("uploading", "checking") for f in files)
    errors = sum(1 for f in files if f.status == "error")
    return {"ready": ok and not busy and not errors, "missing": missing, "busy": busy, "errors": errors}


# ---------------------------------------------------------------- ko'rinish ---
def outputs(r: GenRun) -> list[dict]:
    d = out_dir(r.id)
    if not r.out_ready or not d.is_dir():
        return []
    out = []
    for p in sorted(d.iterdir()):
        if p.is_file() and not p.name.endswith((".tmp", ".json")) or p.name.endswith(".manifest.json"):
            kind = ("excel" if p.suffix == ".xlsx" else "csv" if p.name.endswith(".csv.gz") else "manifest")
            out.append({"name": p.name, "size": p.stat().st_size, "kind": kind,
                        "report": "area" if p.name.startswith("Area_") else "details"})
    return out


def run_out(db: Session, r: GenRun) -> dict:
    files = files_of(db, r.id)
    now = time.time()
    fl = []
    for f in files:
        if f.status == "checking" and now - float((f.info or {}).get("t", now)) > 900:
            f.status, f.error = "error", "Tekshiruv tugamadi. «Qayta tekshirish» ni bosing yoki faylni qayta yuklang"
            db.commit()
        rec = len(received(r.id, f)) if f.status in ("uploading", "error") else f.chunks
        fl.append({"id": f.id, "slot": f.slot, "name": f.name, "size": f.size, "chunks": f.chunks, "received": rec,
                   "status": f.status, "error": f.error, "warn": f.warn,
                   "info": {k: v for k, v in (f.info or {}).items() if k not in ("sha256", "t")}})
    ap = {"state": "none", "job_id": r.apply_job_id, "progress": 0, "stage": "", "message": None,
          "applied_at": r.applied_at.isoformat() if r.applied_at else None, "stats": None}
    if r.apply_job_id:
        j = db.get(Job, r.apply_job_id)
        if j:
            ap.update(state={"queued": "queued", "running": "running", "done": "done", "error": "error"}[j.status],
                      progress=j.progress, stage=j.stage, message=j.message, stats=j.stats)
        else:
            ap["state"] = "none"
    return {
        "id": r.id, "snap_date": r.snap_date.isoformat(), "opts": r.opts or {}, "created_by": r.created_by,
        "created_at": r.created_at.isoformat(), "files": fl, "upload": readiness(r, files),
        "gen": {"state": r.gen_state, "progress": r.progress, "stage": r.stage, "message": r.message,
                "started_at": r.gen_started_at.isoformat() if r.gen_started_at else None,
                "finished_at": r.gen_finished_at.isoformat() if r.gen_finished_at else None,
                "expires_at": r.expires_at.isoformat() if r.expires_at else None,
                "out_ready": r.out_ready, "raw_deleted": r.raw_deleted, "stats": r.stats, "outputs": outputs(r)},
        "apply": ap,
    }


# ---------------------------------------------------------------- generatsiya -
def request_generation(db: Session, r: GenRun) -> None:
    if _busy(r):
        raise GenError("Generatsiya allaqachon navbatda yoki bajarilmoqda", 409)
    if r.gen_state == "done":
        raise GenError("Generatsiya allaqachon tugagan", 409)
    rd = readiness(r, files_of(db, r.id))
    if rd["busy"]:
        raise GenError("Fayllar hali yuklanmoqda yoki tekshirilmoqda — kuting", 409)
    if rd["errors"]:
        raise GenError("Xatolik bor fayllar bor — ularni qayta yuklang yoki o'chiring", 409)
    if rd["missing"]:
        raise GenError("Yetishmayotgan fayllar: " + ", ".join(rd["missing"]), 409)
    r.gen_state, r.progress, r.stage, r.message, r.cancel = "queued", 0, "Navbat kutilmoqda", None, False
    db.commit()


def cancel(db: Session, r: GenRun) -> None:
    if r.gen_state == "queued":
        r.gen_state, r.stage, r.message = "error", "Bekor qilindi", "Foydalanuvchi bekor qildi"
    elif r.gen_state == "running":
        r.cancel = True
    else:
        raise GenError("Bekor qilinadigan jarayon yo'q", 409)
    db.commit()


def claim_gen() -> int | None:
    """Worker: navbatdagi generatsiyani atomik oladi."""
    with engine.begin() as c:
        row = c.execute(text("SELECT id FROM gen_runs WHERE gen_state='queued' ORDER BY id LIMIT 1")).first()
        if not row:
            return None
        n = c.execute(text("UPDATE gen_runs SET gen_state='running', gen_started_at=:t, progress=0, "
                           "stage='Boshlanmoqda' WHERE id=:i AND gen_state='queued'"),
                      {"t": datetime.now(), "i": row[0]}).rowcount
        return row[0] if n == 1 else None


def _set(rid: int, **kw) -> None:
    cols = ", ".join(f"{k}=:{k}" for k in kw)
    with engine.begin() as c:
        c.execute(text(f"UPDATE gen_runs SET {cols} WHERE id=:_id"), {**kw, "_id": rid})


def _tail_error(lines: list[str]) -> str:
    clean = [re.sub(r"^\[\d\d:\d\d:\d\d\]\s*", "", ln).strip() for ln in lines]
    idx = [i for i, ln in enumerate(clean) if "XATO" in ln]
    if idx:
        sel = clean[idx[-1]:idx[-1] + 8]                  # XATO satri va undan keyingi tushuntirish satrlari
    else:
        tb = [i for i, ln in enumerate(clean) if ln.startswith("Traceback")]
        sel = clean[-3:] if not tb else clean[-2:]
    return " | ".join(x for x in sel if x)[:1500] or "Noma'lum xato"


def run_generation(rid: int) -> None:
    """Worker: generatorni alohida jarayonda ishga tushiradi, foizni kuzatadi, tugagach xom fayllarni o'chiradi."""
    with engine.connect() as c:
        row = c.execute(text("SELECT snap_date, opts FROM gen_runs WHERE id=:i"), {"i": rid}).mappings().one()
    opts = row["opts"] if isinstance(row["opts"], dict) else json.loads(row["opts"] or "{}")
    od = out_dir(rid)
    _rm(od)
    od.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-m", "app.gen.runner", "--in", str(in_dir(rid)), "--out", str(od),
           "--date", row["snap_date"].isoformat()]
    if opts.get("only"):
        cmd += ["--only", opts["only"]]
    if not opts.get("excel", True):
        cmd.append("--no-excel")
    env = {**os.environ, "GEN_PROGRESS": "1", "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"}
    backend = Path(__file__).resolve().parents[2]
    lines: list[str] = []
    lp = log_path(rid)
    t0 = time.time()
    cancelled = False
    with open(lp, "w", encoding="utf-8", buffering=1) as lf:
        lf.write(f"[{datetime.now():%H:%M:%S}] Generatsiya boshlandi (ish #{rid}, sana {row['snap_date']})\n")
        proc = subprocess.Popen(cmd, cwd=str(backend), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, encoding="utf-8", errors="replace", bufsize=1)
        q: queue.Queue = queue.Queue()

        def reader():
            for ln in proc.stdout:
                q.put(ln.rstrip("\n"))
            q.put(None)
        threading.Thread(target=reader, daemon=True).start()
        last_p, last_t, last_c = -1.0, 0.0, 0.0
        while True:
            try:
                ln = q.get(timeout=1.0)
            except queue.Empty:
                ln = ""
            now = time.time()
            if ln is None:
                break
            if ln.startswith("@@PROGRESS "):
                try:
                    pct, stage = ln[11:].split("|", 1)
                    p = float(pct)
                except ValueError:
                    p, stage = last_p, ""
                if now - last_t >= 1.0 and (abs(p - last_p) >= 0.3 or stage):
                    _set(rid, progress=round(p, 1), stage=stage[:190])
                    last_p, last_t = p, now
            elif ln and not ln.startswith("@@"):
                lf.write(ln + "\n")
                lines.append(ln)
                del lines[:-400]
            if now - last_c >= 2.0:
                last_c = now
                with engine.connect() as c:
                    cf = c.execute(text("SELECT cancel FROM gen_runs WHERE id=:i"), {"i": rid}).scalar()
                if cf or now - t0 > GEN_TIMEOUT:
                    cancelled = bool(cf)
                    proc.kill()
                    lf.write(f"[{datetime.now():%H:%M:%S}] {'Bekor qilindi' if cf else 'Vaqt tugadi'}\n")
                    break
        try:
            proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            proc.kill()
        rc = proc.returncode
        summ = od / "summary.json"
        if rc == 0 and summ.exists():
            stats = json.loads(summ.read_text(encoding="utf-8"))
            files = {p.name: p.stat().st_size for p in od.iterdir() if p.is_file()}
            stats["files"] = files
            now_dt = datetime.now()
            with engine.begin() as c:
                c.execute(text("UPDATE gen_runs SET gen_state='done', progress=100, stage='Tayyor', message=NULL, "
                               "gen_finished_at=:t, expires_at=:e, out_ready=1, raw_deleted=1, stats=:s WHERE id=:i"),
                          {"t": now_dt, "e": now_dt + timedelta(days=KEEP_DAYS), "s": json.dumps(stats), "i": rid})
                c.execute(text("UPDATE gen_files SET status='deleted', `stored`=NULL WHERE run_id=:i"), {"i": rid})
                c.execute(text("INSERT INTO audit (username, action, detail, created_at) VALUES "
                               "(:u,'generatsiya',:d,:t)"),
                          {"u": "worker", "t": now_dt, "d": f"Generatsiya #{rid} ({row['snap_date']}) tayyor, "
                                                          f"{stats.get('seconds', '?')} soniya"})
            _rm(in_dir(rid))                                  # xom fayllar faqat natija bazaga yozilgach o'chiriladi
            lf.write(f"[{datetime.now():%H:%M:%S}] Xom fayllar o'chirildi, natija {KEEP_DAYS} kun saqlanadi\n")
        else:
            _rm(od)
            msg = "Bekor qilindi" if cancelled else ("Vaqt tugadi (90 daqiqa)" if time.time() - t0 > GEN_TIMEOUT
                                                    else _tail_error(lines))
            with engine.begin() as c:
                c.execute(text("UPDATE gen_runs SET gen_state='error', stage='Xatolik', message=:m, "
                               "gen_finished_at=:t, out_ready=0, cancel=0 WHERE id=:i"),
                          {"m": msg, "t": datetime.now(), "i": rid})


def recover() -> None:
    """Worker ishga tushganda: yarim qolgan generatsiyani xatoga o'tkazadi; natijasi tayyor bo'lib, lekin holati
    noto'g'ri yozilib qolgan (summary.json bor, xom fayllar yo'q) ishlarni «tayyor» qiladi."""
    with engine.begin() as c:
        c.execute(text("UPDATE gen_runs SET gen_state='error', stage='Xatolik', cancel=0, "
                       "message='Jarayon to''xtatilgan (worker qayta ishga tushdi). Qayta ishga tushiring' "
                       "WHERE gen_state='running'"))
        ids = [r[0] for r in c.execute(text("SELECT id FROM gen_runs WHERE gen_state='error' AND out_ready=0")).all()]
    for rid in ids:
        summ = out_dir(rid) / "summary.json"
        if not summ.exists() or in_dir(rid).exists():
            continue
        try:
            stats = json.loads(summ.read_text(encoding="utf-8"))
            stats["files"] = {p.name: p.stat().st_size for p in out_dir(rid).iterdir() if p.is_file()}
        except (OSError, ValueError):
            continue
        now = datetime.now()
        with engine.begin() as c:
            c.execute(text("UPDATE gen_runs SET gen_state='done', progress=100, stage='Tayyor', message=NULL, "
                           "gen_finished_at=COALESCE(gen_finished_at,:t), expires_at=:e, out_ready=1, raw_deleted=1, "
                           "stats=:s WHERE id=:i"),
                      {"t": now, "e": now + timedelta(days=KEEP_DAYS), "s": json.dumps(stats), "i": rid})
            c.execute(text("UPDATE gen_files SET status='deleted', `stored`=NULL WHERE run_id=:i"), {"i": rid})


# ---------------------------------------------------------------- bazaga qo'llash
def request_apply(db: Session, r: GenRun, user, force: bool = False) -> Job:
    if r.gen_state != "done" or not r.out_ready:
        raise GenError("Avval generatsiya muvaffaqiyatli tugashi kerak", 409)
    od = out_dir(r.id)
    if not od.is_dir():
        raise GenError("Natija fayllari serverda yo'q (muddati tugagan)", 410)
    if r.apply_job_id:
        j = db.get(Job, r.apply_job_id)
        if j and j.status in ("queued", "running"):
            raise GenError("Bazani yangilash allaqachon navbatda yoki bajarilmoqda", 409)
        if j and j.status == "done" and not force:
            raise GenError("Ogohlantirish: bu natija bazaga allaqachon qo'llangan. Qayta qo'llaysizmi?", 409)
    last = db.query(Job).filter(Job.status == "done").order_by(Job.snap_date.desc()).first()
    if last and r.snap_date < last.snap_date and not force:
        raise GenError(f"Ogohlantirish: bazada {last.snap_date:%d.%m.%Y} sanasigacha ma'lumot bor, siz "
                       f"{r.snap_date:%d.%m.%Y} ni qo'llamoqchisiz. Joriy hisoblagich/TP ro'yxatlari shu eski "
                       f"sana holatiga qaytadi. Davom etasizmi?", 409)
    area = sorted(od.glob("Area_*.csv.gz"))
    parts = sorted(od.glob("Details_*.part*-of-*.csv.gz"))
    if not area and not parts:
        raise GenError("Natijada Area yoki Details fayli yo'q", 409)
    ts = int(time.time() * 1000)
    base = settings.data_dir / "uploads"
    base.mkdir(parents=True, exist_ok=True)

    def link(src: Path, dst: Path) -> None:
        dst.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(src, dst)                                 # joy olmaydi; ish tugagach shu nusxa o'chiriladi
        except OSError:
            shutil.copy2(src, dst)

    a_path = d_path = a_name = d_name = None
    if area:
        a_path = str(base / f"{ts}_gen{r.id}_area_{safe_name(area[0].name)}")
        link(area[0], Path(a_path))
        a_name = area[0].name
    if parts:
        folder = base / f"{ts}_gen{r.id}_details_parts"
        for i, p in enumerate(parts, 1):
            link(p, folder / f"part{i:03d}.csv.gz")
        d_path = str(folder)
        stem = re.sub(r"\.part\d+-of-\d+\.csv\.gz$", ".csv.gz", parts[0].name)
        d_name = f"{stem} ({len(parts)} qism)"
    job = Job(snap_date=r.snap_date, created_by=user.username, area_path=a_path, details_path=d_path,
              area_name=a_name, details_name=d_name)
    db.add(job)
    db.flush()
    r.apply_job_id, r.applied_at = job.id, datetime.now()
    db.commit()
    return job


# ---------------------------------------------------------------- o'chirish va tozalash
def delete_run(db: Session, r: GenRun) -> None:
    if _busy(r):
        raise GenError("Generatsiya bajarilmoqda — avval bekor qiling", 409)
    if r.apply_job_id:
        j = db.get(Job, r.apply_job_id)
        if j and j.status in ("queued", "running"):
            raise GenError("Bazani yangilash bajarilmoqda — tugashini kuting", 409)
    _rm(run_dir(r.id))
    db.query(GenFile).filter(GenFile.run_id == r.id).delete()
    db.delete(r)
    db.commit()


def cleanup() -> dict:
    """Worker (soatiga bir marta): muddati o'tgan natijalarni va tashlab ketilgan qoralamalarni o'chiradi."""
    from sqlalchemy.orm import Session as S
    n_out = n_draft = 0
    now = datetime.now()
    with S(engine) as db:
        for r in db.query(GenRun).filter(GenRun.out_ready.is_(True), GenRun.expires_at < now).all():
            _rm(out_dir(r.id))
            r.out_ready = False
            n_out += 1
        cut = now - timedelta(hours=DRAFT_HOURS)
        for r in db.query(GenRun).filter(GenRun.gen_state.in_(("none", "error")), GenRun.created_at < cut).all():
            last = db.query(GenFile).filter(GenFile.run_id == r.id).order_by(GenFile.created_at.desc()).first()
            if last and last.created_at > cut:
                continue
            if r.apply_job_id:
                continue
            _rm(run_dir(r.id))
            db.query(GenFile).filter(GenFile.run_id == r.id).delete()
            db.delete(r)
            n_draft += 1
        old = now - timedelta(days=60)                        # natijasi o'chgan eski yozuvlar tarixdan ham tushadi
        for r in db.query(GenRun).filter(GenRun.out_ready.is_(False), GenRun.gen_state == "done",
                                         GenRun.gen_finished_at < old).all():
            _rm(run_dir(r.id))
            db.query(GenFile).filter(GenFile.run_id == r.id).delete()
            db.delete(r)
        db.commit()
    return {"outputs_removed": n_out, "drafts_removed": n_draft}
