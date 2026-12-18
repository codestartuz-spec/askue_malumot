"""Harakatlar (audit) jurnali: qidiruv, filtrlar (tur: amal / sahifa / yuklash), CSV/Excel eksport,
sahifa ochilishlari (POST /visit) va fayl yuklab olishlar (main.py middleware -> log_download)."""
import csv
import io
import re
from datetime import date, datetime, timedelta
from urllib.parse import parse_qsl, unquote, urlencode

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..config import settings
from ..db import SessionLocal, engine, get_db
from ..deps import current_user, log, need
from ..models import Audit, User

router = APIRouter(prefix="/audit", tags=["audit"])
MAX_EXPORT = 50000
KINDS = {"amal": "Amal", "sahifa": "Sahifa", "yuklash": "Yuklab olish"}
VISIT_DEDUP_SEC = 60                       # bir sahifa 1 daqiqa ichida qayta ochilsa — qayta yozilmaydi


def _where(q, user, action, ip, date_from, date_to, kind="") -> tuple[str, dict]:
    w, p = [], {}
    if kind in KINDS:
        w.append("kind=:k")
        p["k"] = kind
    if q:
        w.append("(detail LIKE :q OR username LIKE :q OR action LIKE :q OR ip LIKE :q)")
        p["q"] = f"%{q.strip()[:100]}%"
    if user:
        w.append("username=:u")
        p["u"] = user
    if action:
        w.append("action=:a")
        p["a"] = action
    if ip:
        w.append("ip=:ip")
        p["ip"] = ip.strip()
    try:
        if date_from:
            p["df"] = datetime.combine(date.fromisoformat(date_from), datetime.min.time())
            w.append("created_at>=:df")
        if date_to:
            p["dt"] = datetime.combine(date.fromisoformat(date_to), datetime.min.time()) + timedelta(days=1)
            w.append("created_at<:dt")
    except ValueError as e:
        raise HTTPException(400, "Sana noto'g'ri (YYYY-MM-DD)") from e
    return (" WHERE " + " AND ".join(w)) if w else "", p


@router.get("")
def audit(page: int = 1, size: int = 50, q: str = "", user: str = "", action: str = "", ip: str = "",
          date_from: str = "", date_to: str = "", kind: str = "", _: User = Depends(need("audit.view")),
          db: Session = Depends(get_db)):
    size = max(10, min(size, 200))
    where, p = _where(q, user, action, ip, date_from, date_to, kind)
    total = db.execute(text(f"SELECT COUNT(*) FROM audit{where}"), p).scalar()
    rows = db.execute(text(f"SELECT id, username, action, detail, ip, created_at, kind, device FROM audit{where} "
                           "ORDER BY id DESC LIMIT :l OFFSET :o"),
                      p | {"l": size, "o": (max(page, 1) - 1) * size}).mappings()
    return {"total": total, "items": [dict(r) | {"created_at": r["created_at"].isoformat()} for r in rows]}


@router.get("/facets")
def facets(_: User = Depends(need("audit.view")), db: Session = Depends(get_db)):
    """Filtr ro'yxatlari uchun: harakat turlari va foydalanuvchilar."""
    return {"actions": [r[0] for r in db.execute(text("SELECT DISTINCT action FROM audit ORDER BY action"))],
            "users": [r[0] for r in db.execute(text("SELECT DISTINCT username FROM audit WHERE username<>'' ORDER BY username"))],
            "kinds": KINDS}


@router.get("/export")
def export(fmt: str = "csv", q: str = "", user: str = "", action: str = "", ip: str = "", date_from: str = "",
           date_to: str = "", kind: str = "", me: User = Depends(need("audit.view")), _d: User = Depends(need("report.download")),
           db: Session = Depends(get_db)):
    if fmt not in ("csv", "xlsx"):
        raise HTTPException(400, "Noto'g'ri format")
    where, p = _where(q, user, action, ip, date_from, date_to, kind)
    rows = db.execute(text(f"SELECT id, created_at, username, action, ip, detail, kind, device FROM audit{where} "
                           "ORDER BY id DESC LIMIT :l"), p | {"l": MAX_EXPORT}).all()
    head = ["ID", "Vaqt", "Foydalanuvchi", "Harakat", "IP", "Tafsilot", "Turi", "Qurilma"]
    from .. import deps
    deps.log(db, me.username, "audit_eksport", f"{fmt}, {len(rows)} qator")
    db.commit()
    name = f"audit_{datetime.now():%Y%m%d_%H%M}.{fmt}"
    if fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=";")
        w.writerow(head)
        for r in rows:
            w.writerow([r[0], r[1].strftime("%Y-%m-%d %H:%M:%S"), r[2], r[3], r[4] or "", _safe(r[5]),
                        KINDS.get(r[6], r[6]), _safe(r[7] or "")])
        return Response(("﻿" + buf.getvalue()).encode("utf-8"), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})
    import xlsxwriter
    bio = io.BytesIO()
    wb = xlsxwriter.Workbook(bio, {"in_memory": True, "strings_to_formulas": False})
    ws = wb.add_worksheet("Audit")
    hf = wb.add_format({"bold": True, "bg_color": "#D9E1F2", "border": 1})
    for c, h in enumerate(head):
        ws.write(0, c, h, hf)
    for i, r in enumerate(rows, 1):
        ws.write_number(i, 0, r[0])
        ws.write_string(i, 1, r[1].strftime("%Y-%m-%d %H:%M:%S"))
        for c, v in enumerate((r[2], r[3], r[4] or "", r[5], KINDS.get(r[6], r[6]), r[7] or ""), 2):
            ws.write_string(i, c, _safe(str(v)))
    ws.set_column(0, 0, 8); ws.set_column(1, 1, 19); ws.set_column(2, 4, 18); ws.set_column(5, 5, 90)
    ws.set_column(6, 6, 13); ws.set_column(7, 7, 30)
    ws.freeze_panes(1, 0)
    ws.autofilter(0, 0, max(len(rows), 1), len(head) - 1)
    wb.close()
    return Response(bio.getvalue(), headers={"Content-Disposition": f'attachment; filename="{name}"'},
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def _safe(v: str) -> str:
    """CSV/Excel formula in'ektsiyasidan himoya: =, +, -, @ bilan boshlansa oldiga ' qo'yiladi."""
    v = (v or "").replace("\r", " ").replace("\n", " ")
    return "'" + v if v[:1] in ("=", "+", "-", "@") else v


def _purge(where: str, cut: datetime) -> int:
    total = 0
    while True:
        with engine.begin() as c:
            n = c.execute(text(f"DELETE FROM audit WHERE {where} created_at<:c LIMIT 5000"), {"c": cut}).rowcount
        total += n
        if n < 5000:
            return total


def purge_old() -> int:
    """Sahifa ochilishlari AUDIT_PAGE_KEEP_DAYS (6 oy) dan keyin o'chiriladi; amallar va yuklab olishlar —
    AUDIT_KEEP_DAYS > 0 bo'lsagina (standart: muddatsiz saqlanadi). Qismlarga bo'lib o'chiradi."""
    total = 0
    if settings.audit_page_keep_days > 0:
        total += _purge("kind='sahifa' AND", datetime.now() - timedelta(days=settings.audit_page_keep_days))
    if settings.audit_keep_days > 0:
        total += _purge("", datetime.now() - timedelta(days=settings.audit_keep_days))
    return total


# ----------------------------------------------------------------------------- sahifa va yuklab olishlar
class VisitIn(BaseModel):
    path: str
    title: str = ""


def _clean_path(path: str, query: str = "") -> str:
    """Yo'l + so'rov parametrlari (token kabi maxfiy qiymatlarsiz)."""
    path = re.sub(r"[\x00-\x1f]", "", path or "")[:300]
    if "?" in path and not query:
        path, query = path.split("?", 1)
    qs = [(k, v) for k, v in parse_qsl(query or "", keep_blank_values=False) if k.lower() not in ("token", "access_token", "sig")]
    return path + ("?" + urlencode(qs)[:300] if qs else "")


@router.post("/visit")
def visit(body: VisitIn, me: User = Depends(current_user), db: Session = Depends(get_db)):
    """Sahifa ochildi (frontend har sahifa o'zgarishida yuboradi). Bir xil sahifa 1 daqiqada bir marta yoziladi."""
    path = _clean_path(body.path)
    if not path.startswith("/"):
        raise HTTPException(400, "Noto'g'ri sahifa")
    title = re.sub(r"[\x00-\x1f]", "", body.title or "").strip()[:150]
    detail = f"{title} — {path}" if title else path
    last = db.execute(text("SELECT detail, created_at FROM audit WHERE username=:u AND kind='sahifa' ORDER BY id DESC LIMIT 1"),
                      {"u": me.username}).first()
    if last and last[0].endswith(path) and (last[0] == detail or last[0].endswith(" — " + path)) \
            and datetime.now() - last[1] < timedelta(seconds=VISIT_DEDUP_SEC):
        return {"ok": True, "dup": True}
    log(db, me.username, "sahifa", detail, kind="sahifa")
    db.commit()
    return {"ok": True}


class DownloadIn(BaseModel):
    name: str
    path: str = ""


@router.post("/download")
def download(body: DownloadIn, me: User = Depends(current_user), db: Session = Depends(get_db)):
    """Brauzerning o'zida tayyorlangan fayl (masalan, Bosh sahifa dashboardi PDF slaydlari) — «yuklash» yozuvi."""
    name = re.sub(r"[\x00-\x1f]", "", body.name or "").strip()[:200]
    if not name:
        raise HTTPException(400, "Fayl nomi yo'q")
    path = _clean_path(body.path or "")
    log(db, me.username, "yuklab_olish", f"{name} (yuklab olindi)" + (f" — {path}" if path.startswith("/") else ""), kind="yuklash")
    db.commit()
    return {"ok": True}


def _fname(cd: str) -> str:
    m = re.search(r"filename\*=UTF-8''([^;]+)", cd, re.I)
    if m:
        return unquote(m.group(1)).strip('"')
    m = re.search(r'filename="?([^";]+)"?', cd, re.I)
    return m.group(1) if m else ""


def log_download(ctx: dict, ip: str, path: str, query: str, cd: str) -> None:
    """Middleware chaqiradi: fayl berilgan har bir javob (Content-Disposition) — «yuklash» yozuvi."""
    dev = ctx.get("dev") or (None, "")
    how = "ochildi" if cd.lower().startswith("inline") else "yuklab olindi"
    name = _fname(cd) or path.rsplit("/", 1)[-1]
    with SessionLocal() as db:
        db.add(Audit(username=ctx["user"], action="yuklab_olish", kind="yuklash", ip=ip or None, device_id=dev[0],
                     device=(dev[1] or "")[:120], detail=f"{name} ({how}) — {_clean_path(path, query)}"[:4000]))
        db.commit()
