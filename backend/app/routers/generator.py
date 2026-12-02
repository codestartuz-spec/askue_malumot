"""Generatsiya: xom CAS hisobotlarini bo'laklab yuklash (1), generatsiya (2), bazani yangilash (3).
Aloqa operatorlari moduliga bog'liq emas. Ruxsatlar: gen.* (faqat sadmin va sadmin ruxsat bergan adminlar)."""
from datetime import date
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import log, need
from ..models import GenFile, GenRun, User
from ..services import genrun as G
from ..services import scope as S

router = APIRouter(prefix="/generator", tags=["generator"])


def _wrap(fn):
    try:
        return fn()
    except G.GenError as e:
        raise HTTPException(e.code, e.msg) from None


def _run(db: Session, rid: int) -> GenRun:
    return _wrap(lambda: G.get_run(db, rid))


def _file(db: Session, r: GenRun, fid: int) -> GenFile:
    f = db.get(GenFile, fid)
    if not f or f.run_id != r.id or f.status == "deleted":
        raise HTTPException(404, "Fayl topilmadi")
    return f


class NewRun(BaseModel):
    snap_date: date
    only: str | None = None
    excel: bool = True


class NewFile(BaseModel):
    slot: str
    name: str
    size: int


@router.get("/meta")
def meta(_: User = Depends(need("gen.view"))):
    return {"chunk": G.CHUNK, "keep_days": G.KEEP_DAYS,
            "slots": [{"slot": k, "title": v["title"], "multi": v["multi"], "group": v["group"]} for k, v in G.SLOTS.items()]}


@router.get("/runs")
def runs(db: Session = Depends(get_db), _: User = Depends(need("gen.view"))):
    rows = db.query(GenRun).order_by(GenRun.id.desc()).limit(30).all()
    return {"items": [G.run_out(db, r) for r in rows]}


@router.post("/runs")
def create(body: NewRun, db: Session = Depends(get_db), user: User = Depends(need("gen.upload"))):
    S.deny_if_restricted(db, user, "Generatsiya")
    r = _wrap(lambda: G.create_run(db, user, body.snap_date, body.only, body.excel))
    log(db, user.username, "gen_yaratish", f"Ish #{r.id}, sana {r.snap_date}")
    db.commit()
    return G.run_out(db, r)


@router.get("/runs/{rid}")
def one(rid: int, db: Session = Depends(get_db), _: User = Depends(need("gen.view"))):
    return G.run_out(db, _run(db, rid))


@router.post("/runs/{rid}/files")
def add_file(rid: int, body: NewFile, db: Session = Depends(get_db), user: User = Depends(need("gen.upload"))):
    r = _run(db, rid)
    f, got = _wrap(lambda: G.add_file(db, r, body.slot, body.name, body.size))
    return {"id": f.id, "chunk_size": f.chunk_size, "chunks": f.chunks, "received": got, "status": f.status, "name": f.name}


@router.put("/runs/{rid}/files/{fid}/chunks/{i}")
async def put_chunk(rid: int, fid: int, i: int, request: Request, db: Session = Depends(get_db),
                    user: User = Depends(need("gen.upload"))):
    r = _run(db, rid)
    f = _file(db, r, fid)
    data = await request.body()
    if len(data) > G.MAX_CHUNK:
        raise HTTPException(413, "Bo'lak juda katta")
    n = _wrap(lambda: G.put_chunk(r, f, i, data, request.headers.get("x-chunk-sha256")))
    return {"received": n, "chunks": f.chunks}


@router.get("/runs/{rid}/files/{fid}")
def file_state(rid: int, fid: int, db: Session = Depends(get_db), _: User = Depends(need("gen.view"))):
    r = _run(db, rid)
    f = _file(db, r, fid)
    return {"id": f.id, "status": f.status, "received": G.received(r.id, f), "chunks": f.chunks}


@router.post("/runs/{rid}/files/{fid}/complete")
def complete(rid: int, fid: int, db: Session = Depends(get_db), user: User = Depends(need("gen.upload"))):
    r = _run(db, rid)
    f = _file(db, r, fid)
    _wrap(lambda: G.complete_file(db, r, f))
    log(db, user.username, "gen_fayl", f"Ish #{rid}: {f.slot} — {f.name} ({f.size} bayt)")
    db.commit()
    return {"id": f.id, "status": f.status}


@router.post("/runs/{rid}/files/{fid}/recheck")
def recheck(rid: int, fid: int, db: Session = Depends(get_db), _: User = Depends(need("gen.upload"))):
    r = _run(db, rid)
    f = _file(db, r, fid)
    _wrap(lambda: G.recheck_file(db, f))
    return {"id": f.id, "status": f.status}


@router.delete("/runs/{rid}/files/{fid}")
def remove(rid: int, fid: int, db: Session = Depends(get_db), user: User = Depends(need("gen.upload"))):
    r = _run(db, rid)
    f = _file(db, r, fid)
    _wrap(lambda: G.remove_file(db, r, f))
    return {"ok": True}


@router.post("/runs/{rid}/generate")
def generate(rid: int, db: Session = Depends(get_db), user: User = Depends(need("gen.run"))):
    S.deny_if_restricted(db, user, "Generatsiya")
    r = _run(db, rid)
    _wrap(lambda: G.request_generation(db, r))
    log(db, user.username, "gen_boshlash", f"Ish #{rid} ({r.snap_date})")
    db.commit()
    return G.run_out(db, r)


@router.post("/runs/{rid}/cancel")
def cancel(rid: int, db: Session = Depends(get_db), user: User = Depends(need("gen.run"))):
    r = _run(db, rid)
    _wrap(lambda: G.cancel(db, r))
    log(db, user.username, "gen_bekor", f"Ish #{rid}")
    db.commit()
    return G.run_out(db, r)


@router.post("/runs/{rid}/apply")
def apply(rid: int, force: bool = False, db: Session = Depends(get_db), user: User = Depends(need("gen.apply"))):
    S.deny_if_restricted(db, user, "Bazani yangilash")
    r = _run(db, rid)
    job = _wrap(lambda: G.request_apply(db, r, user, force))
    log(db, user.username, "gen_qollash", f"Ish #{rid} ({r.snap_date}) → yuklash #{job.id}")
    db.commit()
    return G.run_out(db, r)


@router.get("/runs/{rid}/log", response_class=PlainTextResponse)
def run_log(rid: int, tail: int = Query(300, ge=1, le=2000), db: Session = Depends(get_db),
            _: User = Depends(need("gen.view"))):
    _run(db, rid)
    p = G.log_path(rid)
    if not p.exists():
        return ""
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    return "\n".join(lines[-tail:])


@router.get("/runs/{rid}/download/{name}")
def download(rid: int, name: str, db: Session = Depends(get_db), user: User = Depends(need("gen.download"))):
    r = _run(db, rid)
    allowed = {o["name"] for o in G.outputs(r)}
    if name not in allowed:
        raise HTTPException(404, "Fayl topilmadi (muddati tugagan bo'lishi mumkin)")
    log(db, user.username, "gen_yuklab_olish", f"Ish #{rid}: {name}")
    db.commit()
    return FileResponse(G.out_dir(rid) / name, filename=name,
                        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})


@router.delete("/runs/{rid}")
def delete(rid: int, db: Session = Depends(get_db), user: User = Depends(need("gen.delete"))):
    r = _run(db, rid)
    _wrap(lambda: G.delete_run(db, r))
    log(db, user.username, "gen_ochirish", f"Ish #{rid}")
    db.commit()
    return {"ok": True}
