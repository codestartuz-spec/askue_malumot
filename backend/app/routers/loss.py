"""Yo'qotishlar bo'limi (ASKUE ma'lumotlaridan ALOHIDA): oylik balans jadvali, dashboard, solishtirish, tarix, Excel/PDF."""
from datetime import datetime
from decimal import Decimal
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import delete as sql_delete, func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import has_perm, log, need
from ..models import LossHistory, LossMonth, LossRow, User
from ..services import loss as L

router = APIRouter(prefix="/loss", tags=["loss"])
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MAX_XLSX = 5 * 1048576


def _per(p: str) -> str:
    if not L.PERIOD_RE.match(p or ""):
        raise HTTPException(400, "Oy noto'g'ri (YYYY-MM ko'rinishida bo'lishi kerak)")
    return p


def _guard_save(db: Session, user: User, period: str) -> bool:
    """Oy bor bo'lsa — yangilash ruxsati, yo'q bo'lsa — qo'shish ruxsati kerak. Qaytaradi: oy mavjudmi."""
    exists = db.scalar(select(LossMonth.id).where(LossMonth.period == period)) is not None
    if not has_perm(user, "loss.edit" if exists else "loss.add"):
        raise HTTPException(403, "Bu oy jadvali kiritilgan — uni yangilash uchun «Mavjud oy jadvalini yangilash» ruxsati kerak"
                            if exists else "Bu amal uchun ruxsat yo'q")
    return exists


class RowIn(BaseModel):
    key: str
    b: object = None
    c: object = None
    e: object = None
    h: object = None
    i: object = None


class SaveIn(BaseModel):
    rows: list[RowIn]
    note: str = ""


def _clean(body: SaveIn, cfg: dict) -> dict[str, dict]:
    keys = {d["key"]: d["name"] for d in cfg["districts"]}
    got, errs = {}, []
    for r in body.rows:
        if r.key not in keys:
            errs.append(f"Noma'lum tuman: {r.key}")
            continue
        if r.key in got:
            errs.append(f"Tuman takrorlangan: {keys[r.key]}")
            continue
        vals = {}
        for k in L.COLS:
            try:
                vals[k] = L.dec(getattr(r, k), f"{keys[r.key]}, {L.LABEL[k]}")
            except ValueError as e:
                errs.append(str(e))
        got[r.key] = vals
    for k, nm in keys.items():
        if k not in got:
            errs.append(f"{nm}: qator yo'q (0 bo'lsa ham 0 yozing)")
    if errs:
        raise HTTPException(400, "; ".join(errs[:8]) + (f" … (+{len(errs) - 8} ta xato)" if len(errs) > 8 else ""))
    return got


def _changes(old: dict, new: dict, cfg: dict) -> list[dict]:
    names = {d["key"]: d["name"] for d in cfg["districts"]}
    res = []
    for k, nv in new.items():
        ov = old.get(k)
        for c in L.COLS:
            o = ov[c] if ov else None
            if o is None or Decimal(o) != nv[c]:
                res.append({"key": k, "name": names.get(k, k), "col": c, "col_label": L.LABEL[c],
                            "old": None if o is None else L.f3(o), "new": L.f3(nv[c])})
    return res


def _preview(db: Session, period: str, new: dict, cfg: dict) -> dict:
    old = L.load(db, [period])[period]
    pp = L.prev_period(period)
    prev = L.load(db, [pp])[pp]
    fl = []
    for k, name, v in L.ordered(cfg, new):
        if not v:
            continue
        c = L.calc(**{x: v[x] for x in L.COLS})
        pc = L.calc(**{x: prev[k][x] for x in L.COLS}) if k in prev else None
        for f in L.flags(c, pc, cfg):
            fl.append({"key": k, "name": name, **f})
    ch = _changes(old, new, cfg) if old else []
    return {"exists": bool(old), "changes": ch[:300], "n_changes": len(ch), "flags": fl, "total": L.out(L.total(list(new.values()))),
            "old_total": L.out(L.total(list(old.values()))) if old else None}


@router.get("/meta")
def meta(db: Session = Depends(get_db), _: User = Depends(need("loss.view"))):
    cfg = L.get_cfg(db)
    ms = db.execute(select(LossMonth).order_by(LossMonth.period.desc())).scalars().all()
    n = dict(db.execute(select(LossRow.month_id, func.count()).group_by(LossRow.month_id)).all())
    return {"districts": cfg["districts"], "cfg": {k: cfg[k] for k in ("diff_pct", "jump_pct", "loss_pct")},
            "months": [{"period": m.period, "label": L.label(m.period), "rows": n.get(m.id, 0), "by": m.updated_by,
                        "at": m.updated_at.isoformat()} for m in ms]}


@router.get("/months/{period}")
def month(period: str, db: Session = Depends(get_db), _: User = Depends(need("loss.view"))):
    v = L.month_view(db, _per(period), L.get_cfg(db))
    if not v:
        raise HTTPException(404, "Bu oy uchun jadval kiritilmagan")
    return v


@router.get("/months/{period}/form")
def form(period: str, db: Session = Depends(get_db), user: User = Depends(need("loss.add"))):
    """Kiritish formasi uchun mavjud qiymatlar (bor bo'lsa, faqat yangilash ruxsati bilan)."""
    _per(period)
    cfg = L.get_cfg(db)
    m = db.scalar(select(LossMonth).where(LossMonth.period == period))
    if m and not has_perm(user, "loss.edit"):
        raise HTTPException(403, "Bu oy jadvali kiritilgan — uni yangilash uchun «Mavjud oy jadvalini yangilash» ruxsati kerak")
    cur = L.load(db, [period])[period]
    return {"exists": bool(m), "note": m.note if m else "",
            "rows": [{"key": d["key"], "name": d["name"], **({c: str(cur[d["key"]][c]) for c in L.COLS} if d["key"] in cur else {})}
                     for d in cfg["districts"]]}


@router.post("/months/{period}/preview")
def preview(period: str, body: SaveIn, db: Session = Depends(get_db), user: User = Depends(need("loss.add"))):
    _per(period)
    _guard_save(db, user, period)
    cfg = L.get_cfg(db)
    return _preview(db, period, _clean(body, cfg), cfg)


@router.put("/months/{period}")
def save(period: str, body: SaveIn, db: Session = Depends(get_db), user: User = Depends(need("loss.add"))):
    _per(period)
    exists = _guard_save(db, user, period)
    cfg = L.get_cfg(db)
    new = _clean(body, cfg)
    old = L.load(db, [period])[period]
    ch = _changes(old, new, cfg) if exists else []
    now = datetime.now()
    m = db.scalar(select(LossMonth).where(LossMonth.period == period))
    if not m:
        m = LossMonth(period=period, created_by=user.username, created_at=now)
        db.add(m)
        db.flush()
    m.note = (body.note or "").strip()[:300]
    m.updated_by, m.updated_at = user.username, now
    names = {d["key"]: d["name"] for d in cfg["districts"]}
    db.execute(sql_delete(LossRow).where(LossRow.month_id == m.id))
    for pos, d in enumerate(cfg["districts"]):
        v = new[d["key"]]
        db.add(LossRow(month_id=m.id, dkey=d["key"], name=names[d["key"]], pos=pos, **v))
    if not exists:
        db.add(LossHistory(period=period, action="create", username=user.username, at=now,
                           changes={"rows": len(new), "total": L.out(L.total(list(new.values())))}))
    elif ch:
        db.add(LossHistory(period=period, action="update", username=user.username, at=now, changes={"items": ch[:1000], "n": len(ch)}))
    log(db, user.username, "loss_saqlash", f"{period}: {'yangilandi' if exists else 'kiritildi'} ({len(ch) if exists else len(new)} ta qiymat)")
    db.commit()
    return L.month_view(db, period, cfg)


@router.delete("/months/{period}")
def delete(period: str, db: Session = Depends(get_db), user: User = Depends(need("loss.delete"))):
    _per(period)
    m = db.scalar(select(LossMonth).where(LossMonth.period == period))
    if not m:
        raise HTTPException(404, "Bu oy uchun jadval kiritilmagan")
    snap = [{"key": k, "name": v["name"], **{c: str(v[c]) for c in L.COLS}} for k, v in L.load(db, [period])[period].items()]
    db.add(LossHistory(period=period, action="delete", username=user.username, at=datetime.now(), changes={"rows": snap}))
    db.execute(sql_delete(LossRow).where(LossRow.month_id == m.id))
    db.delete(m)
    log(db, user.username, "loss_ochirish", period)
    db.commit()
    return {"ok": True}


@router.post("/parse")
async def parse(file: UploadFile = File(...), db: Session = Depends(get_db), _: User = Depends(need("loss.add"))):
    name = (file.filename or "").lower()
    if not name.endswith(".xlsx"):
        raise HTTPException(400, "Faqat .xlsx fayl qabul qilinadi")
    blob = await file.read(MAX_XLSX + 1)
    if len(blob) > MAX_XLSX:
        raise HTTPException(400, "Fayl juda katta (5 MB dan oshmasligi kerak)")
    try:
        return L.parse_xlsx(blob, L.get_cfg(db))
    except ValueError as e:
        raise HTTPException(400, str(e)) from None


@router.get("/dashboard")
def dashboard(mode: str = Query("month", pattern="^(month|ytd)$"), period: str = "", db: Session = Depends(get_db),
              _: User = Depends(need("loss.analysis"))):
    ps = L.all_periods(db)
    if not ps:
        return {"empty": True, "periods": []}
    return L.dashboard(db, L.get_cfg(db), mode, _per(period) if period else ps[-1])


@router.get("/compare")
def compare(a: str, b: str, db: Session = Depends(get_db), _: User = Depends(need("loss.analysis"))):
    return L.compare(db, L.get_cfg(db), _per(a), _per(b))


@router.get("/district/{key}")
def district(key: str, year: str = "", db: Session = Depends(get_db), _: User = Depends(need("loss.analysis"))):
    """Tuman dinamikasi (modal oynasi uchun): tanlangan yil bo'yicha oyma-oy ko'rsatkichlar."""
    ps = L.all_periods(db)
    if not ps:
        raise HTTPException(404, "Ma'lumot kiritilmagan")
    y = year if (year.isdigit() and len(year) == 4) else ps[-1][:4]
    r = L.district_series(db, L.get_cfg(db), key, y)
    if not r:
        raise HTTPException(404, "Bu tuman uchun tanlangan yilda ma'lumot yo'q")
    return r


@router.get("/history")
def history(period: str = "", page: int = 1, size: int = 30, sort: str = "at", dir: str = "desc", db: Session = Depends(get_db), _: User = Depends(need("loss.history"))):
    size = max(5, min(size, 100))
    q = select(LossHistory)
    cq = select(func.count()).select_from(LossHistory)
    if period:
        q, cq = q.where(LossHistory.period == _per(period)), cq.where(LossHistory.period == period)
    total = db.scalar(cq) or 0
    col = {"at": LossHistory.id, "period": LossHistory.period, "action": LossHistory.action, "by": LossHistory.username}.get(sort, LossHistory.id)
    order = (col.asc() if dir == "asc" else col.desc(), LossHistory.id.desc())
    rows = db.scalars(q.order_by(*order).offset((max(page, 1) - 1) * size).limit(size)).all()
    items = []
    for h in rows:
        ch = h.changes or {}
        items.append({"id": h.id, "period": h.period, "label": L.label(h.period), "action": h.action, "by": h.username,
                      "at": h.at.isoformat(), "n": ch.get("n") or ch.get("rows") if not isinstance(ch.get("rows"), list) else len(ch["rows"]),
                      "items": (ch.get("items") or [])[:200], "total": ch.get("total")})
    return {"total": total, "page": page, "size": size, "items": items}


@router.get("/year/{year}")
def year_table(year: str, to: str = "", db: Session = Depends(get_db), _: User = Depends(need("loss.view"))):
    """Yillik jadval: yil boshidan (yoki `to` oyigacha) kiritilgan barcha oylar yig'indisi."""
    if not (year.isdigit() and len(year) == 4):
        raise HTTPException(400, "Yil noto'g'ri")
    have = [p for p in L.all_periods(db) if p.startswith(year)]
    if not have:
        raise HTTPException(404, "Bu yil uchun jadval kiritilmagan")
    last = _per(to) if to else have[-1]
    ps = [p for p in have if p <= last]
    if not ps:
        raise HTTPException(404, "Tanlangan oygacha jadval kiritilmagan")
    cfg = L.get_cfg(db)
    d = L.load(db, ps)
    rows = L.sum_rows(cfg, [d[p] for p in ps])
    plain = [{c: r[c] for c in L.COLS} for r in rows]
    end = int(ps[-1][5:])
    miss = [L.label(f"{year}-{m:02d}") for m in range(1, end + 1) if f"{year}-{m:02d}" not in ps]
    return {"year": year, "to": ps[-1], "label": f"{year}-yil, yanvar–{L.MONTHS[end].lower()}", "periods": ps, "missing": miss,
            "years": sorted({p[:4] for p in L.all_periods(db)}, reverse=True),
            "rows": [{"key": r["key"], "name": r["name"], **L.out(L.calc(**{c: r[c] for c in L.COLS}))} for r in rows],
            "total": L.out(L.total(plain)) if plain else None}


@router.get("/months/{period}/download")
def download(period: str, fmt: str = Query("xlsx", pattern="^(xlsx|pdf)$"), mode: str = Query("month", pattern="^(month|ytd)$"),
             db: Session = Depends(get_db), user: User = Depends(need("loss.download"))):
    _per(period)
    cfg = L.get_cfg(db)
    if mode == "ytd":
        ps = L.ytd_periods(db, period)
        if not ps:
            raise HTTPException(404, "Bu yil uchun jadval kiritilmagan")
        d = L.load(db, ps)
        rows = L.sum_rows(cfg, [d[p] for p in ps])
        text = f"{period[:4]}-yil, yanvar–{L.MONTHS[int(period[5:])].lower()}"
        fname = f"Yoqotishlar_{period[:4]}_yil_boshidan_{period[5:]}"
    else:
        d = L.load(db, [period])[period]
        if not d:
            raise HTTPException(404, "Bu oy uchun jadval kiritilmagan")
        rows = [{"key": k, "name": n, **v} for k, n, v in L.ordered(cfg, d) if v]
        text = period[5:] + "-" + period[:4]
        fname = f"Yoqotishlar_{period}"
    blob = L.build_xlsx(rows, text) if fmt == "xlsx" else L.build_pdf(rows, text if mode == "month" else text)
    log(db, user.username, "loss_yuklab_olish", f"{period} {mode} {fmt}")
    db.commit()
    return Response(blob, media_type=XLSX if fmt == "xlsx" else "application/pdf",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(fname)}.{fmt}"})


@router.get("/settings")
def get_settings(db: Session = Depends(get_db), _: User = Depends(need("loss.settings"))):
    cfg = L.get_cfg(db)
    used = {k for (k,) in db.execute(select(LossRow.dkey).distinct())}
    return {**cfg, "districts": [{**d, "used": d["key"] in used} for d in cfg["districts"]]}


class CfgIn(BaseModel):
    districts: list[dict]
    diff_pct: float
    jump_pct: float
    loss_pct: float
    target_pct: float | None = None


@router.put("/settings")
def put_settings(body: CfgIn, db: Session = Depends(get_db), user: User = Depends(need("loss.settings"))):
    try:
        cfg = L.clean_cfg(db, body.model_dump())
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    L.save_cfg(db, cfg)
    log(db, user.username, "loss_sozlama", f"{len(cfg['districts'])} ta tuman; chegaralar {cfg['diff_pct']:g}/{cfg['jump_pct']:g}/{cfg['loss_pct']:g}; reja {cfg['target_pct'] if cfg['target_pct'] is not None else '—'}")
    db.commit()
    return get_settings(db, user)
