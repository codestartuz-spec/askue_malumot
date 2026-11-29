import os
import re
import shutil
import time
from datetime import date, datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..deps import log, need
from ..models import Job, User

router = APIRouter(prefix="/uploads", tags=["uploads"])


PART = re.compile(r"^(?P<base>.*?)\.part(?P<n>\d+)-of-(?P<m>\d+)(?P<ext>\.csv(?:\.gz)?)$", re.I)


def _save(f: UploadFile, tag: str, dest=None) -> str:
    name = re.sub(r"[^\w.\-]+", "_", f.filename or tag)
    if not name.lower().endswith((".csv", ".csv.gz", ".gz")):
        raise HTTPException(400, f"{tag}: faqat .csv.gz yoki .csv fayl qabul qilinadi")
    path = dest or settings.data_dir / "uploads" / f"{int(time.time() * 1000)}_{tag}_{name}"
    path.parent.mkdir(parents=True, exist_ok=True)
    limit, size, first = settings.max_upload_mb * 1048576, 0, True
    try:
        with open(path, "wb") as out:
            while chunk := f.file.read(1024 * 1024):
                if first and name.lower().endswith(".gz") and chunk[:2] != b"\x1f\x8b":
                    raise HTTPException(400, f"{tag}: bu haqiqiy .gz fayl emas")
                first = False
                size += len(chunk)
                if size > limit:
                    raise HTTPException(400, f"{tag}: fayl {settings.max_upload_mb} MB dan katta")
                out.write(chunk)
    except HTTPException:
        path.unlink(missing_ok=True)
        raise
    return str(path)


def _save_group(files: list[UploadFile] | None, tag: str) -> tuple[str | None, str | None]:
    """Bitta fayl yoki generator bo'lgan qismlar (…part001-of-008.csv.gz) — hammasi bitta papkaga.
    Qaytaradi: (serverdagi yo'l, ko'rsatiladigan nom)."""
    files = [f for f in (files or []) if f and f.filename]
    if not files:
        return None, None
    parts = [PART.match(f.filename) for f in files]
    if len(files) == 1:
        if parts[0] and int(parts[0]["m"]) > 1:
            raise HTTPException(400, f"{tag}: fayl {parts[0]['m']} qismdan biri. Hamma qismlarni birga tanlang "
                                     f"(fayllar oynasida Ctrl+A bosing)")
        return _save(files[0], tag), files[0].filename
    if not all(parts):
        raise HTTPException(400, f"{tag}: bir nechta fayl faqat generator qismlari bo'lsa qabul qilinadi "
                                 f"(nomi …part001-of-008.csv.gz ko'rinishida)")
    bases, exts = {p["base"] for p in parts}, {p["ext"].lower() for p in parts}
    if len(bases) > 1 or len(exts) > 1:
        raise HTTPException(400, f"{tag}: turli fayllarning qismlari aralashib ketgan. Bir yuklashda bitta fayl qismlarini tanlang")
    m = int(parts[0]["m"])
    nums = sorted(int(p["n"]) for p in parts)
    if any(int(p["m"]) != m for p in parts) or len(set(nums)) != len(nums):
        raise HTTPException(400, f"{tag}: qismlar raqamlari mos kelmaydi yoki takrorlangan")
    missing = [n for n in range(1, m + 1) if n not in nums]
    if missing:
        raise HTTPException(400, f"{tag}: {m} qismdan {len(nums)} tasi tanlangan. Yetishmayotgan qism(lar): "
                                 + ", ".join(f"{n:03d}" for n in missing))
    folder = settings.data_dir / "uploads" / f"{int(time.time() * 1000)}_{tag}_parts"
    try:
        for f, p in sorted(zip(files, parts), key=lambda t: int(t[1]["n"])):
            _save(f, f"{tag} (qism {p['n']})", folder / f"part{int(p['n']):03d}{p['ext'].lower()}")
    except HTTPException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return str(folder), f"{parts[0]['base']}{parts[0]['ext']} ({m} qism)"


def _rm(p: str | None) -> None:
    """Fayl yoki qismlar papkasini o'chiradi."""
    if not p:
        return
    if os.path.isdir(p):
        shutil.rmtree(p, ignore_errors=True)
    else:
        try:
            os.remove(p)
        except OSError:
            pass


def _date_from(name: str | None) -> date | None:
    m = re.search(r"(\d{2})-(\d{2})-(\d{4})", name or "")
    if m:
        try:
            return date(int(m[3]), int(m[2]), int(m[1]))
        except ValueError:
            return None
    return None


def job_out(j) -> dict:
    return {"id": j.id, "status": j.status, "progress": j.progress, "stage": j.stage,
            "message": j.message, "snap_date": j.snap_date.isoformat(), "stats": j.stats,
            "area_name": j.area_name, "has_snapshot": j.status == "done", "details_name": j.details_name, "created_by": j.created_by,
            "created_at": j.created_at.isoformat(),
            "finished_at": j.finished_at.isoformat() if j.finished_at else None}


@router.post("")
def upload(area: list[UploadFile] | None = File(None), details: list[UploadFile] | None = File(None),
           snap_date: str | None = Form(None), user: User = Depends(need("data.upload")),
           db: Session = Depends(get_db)):
    area = [f for f in (area or []) if f and f.filename]
    details = [f for f in (details or []) if f and f.filename]
    if not area and not details:
        raise HTTPException(400, "Kamida bitta fayl tanlang")
    d = None
    if snap_date:
        try:
            d = date.fromisoformat(snap_date)
        except ValueError:
            raise HTTPException(400, "Sana noto'g'ri")
    d = d or _date_from(area[0].filename if area else None) or _date_from(details[0].filename if details else None) \
        or date.today()
    a_path, a_name = _save_group(area, "area")
    try:
        d_path, d_name = _save_group(details, "details")
    except HTTPException:
        _rm(a_path)
        raise
    job = Job(snap_date=d, created_by=user.username, area_path=a_path, details_path=d_path,
              area_name=a_name, details_name=d_name)
    db.add(job)
    db.commit()
    return job_out(job)


@router.get("/jobs")
def jobs(_: User = Depends(need("data.upload")), db: Session = Depends(get_db)):
    rows = db.query(Job).order_by(Job.id.desc()).limit(15).all()
    hb = db.execute(text("SELECT v FROM kv WHERE k='worker_heartbeat'")).scalar()
    return {"items": [job_out(j) for j in rows],
            "worker_alive": bool(hb and time.time() - int(hb) < 20)}


@router.get("/jobs/{jid}")
def job(jid: int, _: User = Depends(need("data.upload")), db: Session = Depends(get_db)):
    j = db.get(Job, jid)
    if not j:
        raise HTTPException(404, "Topilmadi")
    return job_out(j)


@router.delete("/jobs/{jid}")
def delete_job(jid: int, user: User = Depends(need("data.delete")), db: Session = Depends(get_db)):
    """Yuklash yozuvini, serverdagi fayllarni va (boshqa yuklash qolmasa) shu sana dinamikasini o'chiradi.
    Hisoblagich/TP ro'yxatlari (joriy holat) o'zgarmaydi — ular keyingi yuklash bilan yangilanadi."""
    j = db.get(Job, jid)
    if not j:
        raise HTTPException(404, "Topilmadi")
    if j.status == "running":
        raise HTTPException(400, "Bajarilayotgan yuklashni o'chirib bo'lmaydi. Tugashini kuting")
    for p in (j.area_path, j.details_path):
        _rm(p)
    d = j.snap_date
    others = db.scalar(text("SELECT COUNT(*) FROM jobs WHERE snap_date=:d AND status='done' AND id<>:i"), {"d": d, "i": jid})
    removed = 0
    if j.status == "done" and not others:
        removed = db.execute(text("DELETE FROM snapshots WHERE snap_date=:d"), {"d": d}).rowcount
    log(db, user.username, "yuklash_ochirish", f"#{jid} {d.isoformat()} (dinamika qatorlari: {removed})")
    db.delete(j)
    db.commit()
    return {"ok": True, "snapshot_removed": bool(removed)}
