"""Dinamika nomma-nom ro'yxatlari: yuklash (bo'laklab, orqa fonda o'qish), jadval katagi bo'yicha ro'yxat va Excel."""
import hashlib
import json
import shutil
import time
import uuid
from datetime import date
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import log, need, need_any
from ..models import PdfJob, RepublicReport, User
from ..perms import is_guest
from ..services import dynlist as L
from ..settings_store import app_cfg

router = APIRouter(prefix="/dynlist", tags=["dynlist"])
CHUNK = 2 * 1048576
MAX_MB = 120
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _default_date(db: Session) -> date:
    d = db.scalar(select(RepublicReport.end_date).order_by(RepublicReport.end_date.desc()).limit(1))
    return d or date.today()


@router.get("/meta")
def meta(_: User = Depends(need_any("republic.view", "republic.upload")), db: Session = Depends(get_db)):
    j = L.active_job(db)
    return {"files": L.files_meta(db), "spec": L.spec_json(), "default_date": _default_date(db).isoformat(),
            "kinds": [{"k": k, "title": L.KINDS[k]["title"]} for k in L.ORDER], "job": L.job_out(j) if j else None}


def _q(db, user, page, col, row, q, off, lim, everything=False):
    lim = max(1, min(lim, 200))
    return L.query(db, page, col, row, q, max(0, off), lim, is_guest(user), everything)


@router.get("/list")
def listing(page: int, col: int, row: str = "Jami", q: str = "", off: int = 0, lim: int = 50,
            user: User = Depends(need("republic.view")), db: Session = Depends(get_db)):
    return _q(db, user, page, col, row, q, off, lim)


@router.get("/list.xlsx")
def listing_xlsx(page: int, col: int, row: str = "Jami", q: str = "", user: User = Depends(need("republic.view")),
                 _d: User = Depends(need("report.download")), db: Session = Depends(get_db)):
    res = _q(db, user, page, col, row, q, 0, 200, everything=True)
    blob = L.export_xlsx(res, app_cfg("region_name") or L.REGION)
    dates = sorted({s["date"] for s in res["secs"] if s["date"]})
    name = f"{res['name']} — {res['row']} ({L._dmy(dates[-1]) if dates else ''}).xlsx".replace("/", "-")
    return Response(blob, media_type=XLSX, headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})


class SendIn(BaseModel):
    kinds: list[str]
    chat_ids: list[int]
    ack: bool = False


@router.post("/send")
def send(body: SendIn, user: User = Depends(need("telegram.send")), _p: User = Depends(need("republic.view")),
         db: Session = Depends(get_db)):
    """Belgilangan nomma-nom ro'yxatlarni (faqat Qashqadaryo qatorlari, to'liq) guruhlarga — har biri alohida fayl."""
    from ..services import posts as P
    from ..services import scope as S
    from ..services import sendjobs
    from ..tasks import submit
    S.deny_if_restricted(db, user, "Telegramga yuborish")
    have = L.files_meta(db)
    kinds = [k for k in L.ORDER if k in set(body.kinds)]
    if not kinds:
        raise HTTPException(400, "Kamida bitta ro'yxatni belgilang")
    miss = [L.KINDS[k]["title"] for k in kinds if k not in have]
    if miss:
        raise HTTPException(400, "Yuklanmagan ro'yxat: " + ", ".join(miss))
    chats = sendjobs.chats_for(db, body.chat_ids)
    sendjobs.require_bot(db)
    job_id = sendjobs.create_job(db, user.username)
    log(db, user.username, "royxat_yuborish", f"{len(kinds)} ta ro'yxat → {', '.join(c[1] for c in chats)}")
    db.commit()
    region = app_cfg("region_name") or L.REGION
    pid, pitems = P.create_post("republic", f"Nomma-nom ro'yxatlar ({len(kinds)} ta)", "", [], body.ack, user.username, chats)
    submit("dynlist.send", job_id, kinds, chats, region, pid, pitems, body.ack)
    return {"id": job_id}


# ----------------------------------------------------------------------------------------- yuklash (bo'laklab)
class UpFile(BaseModel):
    name: str
    size: int


class UpStart(BaseModel):
    date: str = ""
    files: list[UpFile]


def _up_dir(token: str):
    if not token.isalnum() or len(token) != 32:
        raise HTTPException(404, "Yuklash topilmadi")
    return L.pending_dir() / f"_up_{token}"


def _up_meta(token: str, user: User) -> tuple:
    d = _up_dir(token)
    try:
        m = json.loads((d / "meta.json").read_text("utf-8"))
    except (OSError, ValueError):
        raise HTTPException(404, "Yuklash topilmadi yoki eskirgan — qaytadan yuklang") from None
    if m.get("user") != user.username or m.get("started"):
        raise HTTPException(404, "Yuklash topilmadi")
    return d, m


def _date(s: str, db: Session) -> date:
    if not s:
        return _default_date(db)
    try:
        return date.fromisoformat(s)
    except ValueError:
        raise HTTPException(400, "Sana noto'g'ri") from None


@router.post("/upload/start")
def upload_start(body: UpStart, user: User = Depends(need("republic.upload")), db: Session = Depends(get_db)):
    d0 = _date(body.date, db)
    if not body.files:
        raise HTTPException(400, "Kamida bitta fayl tanlang")
    if len(body.files) > len(L.KINDS):
        raise HTTPException(400, f"Ko'pi bilan {len(L.KINDS)} ta fayl")
    for f in body.files:
        if not f.name.lower().endswith(".xlsx"):
            raise HTTPException(400, f"«{f.name}» — faqat .xlsx fayl qabul qilinadi")
        if f.size <= 0:
            raise HTTPException(400, f"«{f.name}» — bo'sh fayl")
        if f.size > MAX_MB * 1048576:
            raise HTTPException(400, f"«{f.name}» juda katta ({MAX_MB} MB dan oshmasin)")
    if L.active_job(db):
        raise HTTPException(409, "Oldingi ro'yxat fayllari hali qayta ishlanmoqda — tugashini kuting")
    root = L.pending_dir()
    for old in root.glob("_up_*"):
        try:
            if time.time() - old.stat().st_mtime > 86400:
                shutil.rmtree(old, ignore_errors=True)
        except OSError:
            pass
    token = uuid.uuid4().hex
    d = _up_dir(token)
    d.mkdir(parents=True)
    files = [{"name": f.name[:180], "size": f.size, "chunks": max(1, -(-f.size // CHUNK))} for f in body.files]
    (d / "meta.json").write_text(json.dumps({"user": user.username, "date": d0.isoformat(), "files": files}), "utf-8")
    return {"token": token, "chunk_size": CHUNK, "files": files, "date": d0.isoformat()}


@router.put("/upload/{token}/{idx}/{i}")
async def upload_chunk(token: str, idx: int, i: int, request: Request, user: User = Depends(need("republic.upload"))):
    d, m = _up_meta(token, user)
    files = m["files"]
    if not 0 <= idx < len(files) or not 0 <= i < files[idx]["chunks"]:
        raise HTTPException(400, "Bo'lak raqami noto'g'ri")
    f = files[idx]
    exp = CHUNK if i < f["chunks"] - 1 else f["size"] - CHUNK * (f["chunks"] - 1)
    data = await request.body()
    if len(data) != exp:
        raise HTTPException(422, f"Bo'lak to'liq kelmadi ({len(data)} / {exp} bayt) — qayta yuboriladi")
    sha = request.headers.get("x-chunk-sha256")
    if sha and hashlib.sha256(data).hexdigest() != sha.lower():
        raise HTTPException(422, "Bo'lak buzilib keldi — qayta yuboriladi")
    part = d / f"{idx}.{i}.part"
    part.with_suffix(".tmp").write_bytes(data)
    part.with_suffix(".tmp").replace(part)
    return {"ok": True}


@router.post("/upload/{token}/finish")
def upload_finish(token: str, user: User = Depends(need("republic.upload")), db: Session = Depends(get_db)):
    d, m = _up_meta(token, user)
    try:
        for idx, f in enumerate(m["files"]):
            parts = [d / f"{idx}.{i}.part" for i in range(f["chunks"])]
            lost = [i for i, p in enumerate(parts) if not p.exists()]
            if lost:
                raise HTTPException(400, f"«{f['name']}» to'liq yuklanmadi ({len(lost)} ta bo'lak yetishmaydi) — qaytadan yuklang")
            out = d / f"{idx}.xlsx"
            with open(out, "wb") as w:
                for p in parts:
                    w.write(p.read_bytes())
                    p.unlink()
            if out.stat().st_size != f["size"]:
                raise HTTPException(400, f"«{f['name']}» hajmi mos kelmadi — qaytadan yuklang")
        if L.active_job(db):
            raise HTTPException(409, "Oldingi ro'yxat fayllari hali qayta ishlanmoqda — tugashini kuting")
        m["started"] = True
        (d / "meta.json").write_text(json.dumps(m), "utf-8")
        j = L.start_job(db, user.username, d, [f["name"] for f in m["files"]], date.fromisoformat(m["date"]))
        return L.job_out(j)
    except HTTPException:
        shutil.rmtree(d, ignore_errors=True)
        raise


@router.get("/jobs/{jid}")
def job(jid: int, _: User = Depends(need("republic.upload")), db: Session = Depends(get_db)):
    j = db.get(PdfJob, jid)
    if not j or j.kind != L.JOB_KIND:
        raise HTTPException(404, "Vazifa topilmadi")
    if j.status in ("queued", "running"):
        L.active_job(db)            # 30 daqiqadan oshgan bo'lsa — xato deb belgilanadi
        db.refresh(j)
    return L.job_out(j)


@router.get("/jobs")
def jobs(_: User = Depends(need("republic.upload")), db: Session = Depends(get_db)):
    return L.jobs(db)

