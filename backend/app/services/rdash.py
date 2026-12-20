"""R-Dinamika → «Dashboard»: yuklangan respublika (R-Dynamic) PDF'laridan vaqt qatorlari.

Kunlik rejim — oxirgi 7 ta yuklangan kun (yoki tanlangan oraliq: kamida 7, ko'pi bilan 30 kun).
Oylik rejim — har oyning oxirgi yuklangan kuni; standart: oxirgi 12 oy, oylarni qo'lda tanlash mumkin.
Hudud: «Jami» (Respublika) yoki viloyat HETK qatori (standart — Qashqadaryo HETK). Faqat o'qiydi, hech narsa yozmaydi."""
import re
import time
from datetime import date

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import NationReport, RepublicReport

JAMI = "Jami"
DEFAULT_REGION = "Qashqadaryo HETK"
MIN_DAYS, MAX_DAYS, MAX_MONTHS = 7, 30, 24
MONTHS = ["Yan", "Fev", "Mar", "Apr", "May", "Iyun", "Iyul", "Avg", "Sen", "Okt", "Noy", "Dek"]


def nk(s) -> str:
    t = str(s or "").strip().lower()
    for ch in "‘’ʻʼ`´′":
        t = t.replace(ch, "'")
    return " ".join(t.split())


def _pct(p) -> float | None:
    if not p:
        return None
    m = re.search(r"-?\d+(?:[.,]\d+)?", str(p))
    return float(m.group().replace(",", ".")) if m else None


def _day(s: str | None) -> date | None:
    if not s:
        return None
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        raise HTTPException(400, "Sana noto'g'ri (YYYY-MM-DD)") from None


def _pick(dates: list[date], mode: str, frm: str | None, to: str | None, months: str | None) -> tuple[list[date], dict]:
    info: dict = {}
    if mode == "oy":
        last: dict[str, date] = {}
        for d in dates:
            last[f"{d.year}-{d.month:02d}"] = d                       # sanalar o'sish tartibida — oxirgisi qoladi
        avail = sorted(last)
        info["available_months"] = avail
        if months:
            sel = sorted({m.strip() for m in months.split(",") if m.strip()} & set(avail))
            if not sel:
                raise HTTPException(400, "Tanlangan oylarda ma'lumot yo'q")
            if len(sel) > MAX_MONTHS:
                raise HTTPException(400, f"Ko'pi bilan {MAX_MONTHS} oy tanlash mumkin")
        else:
            y, m = map(int, avail[-1].split("-"))
            t = y * 12 + m - 1 - 11
            first = f"{t // 12}-{t % 12 + 1:02d}"
            sel = [k for k in avail if k >= first]
        info["months"] = sel
        return [last[k] for k in sel], info
    a, b = _day(frm), _day(to)
    if a or b:
        if not (a and b):
            raise HTTPException(400, "Oraliqning boshi va oxirini kiriting")
        if b < a:
            a, b = b, a
        span = (b - a).days + 1
        if span < MIN_DAYS or span > MAX_DAYS:
            raise HTTPException(400, f"Oraliq kamida {MIN_DAYS} kun, ko'pi bilan {MAX_DAYS} kun bo'lishi kerak (tanlangan: {span} kun)")
        sel = [d for d in dates if a <= d <= b]
        info.update({"from": a.isoformat(), "to": b.isoformat(), "custom": True})
    else:
        sel = dates[-MIN_DAYS:]
        info.update({"from": sel[0].isoformat(), "to": sel[-1].isoformat(), "custom": False})
    return sel, info


KINDS = {"nation": (NationReport, DEFAULT_REGION), "republic": (RepublicReport, JAMI)}   # R-Dinamika / Dinamika (tumanlar)


def dashboard(db: Session, mode: str = "kun", frm: str | None = None, to: str | None = None, months: str | None = None,
              region: str | None = None, kind: str = "nation", last_n: int | None = None) -> dict:
    """kind: nation — respublika (viloyatlar, standart hudud Qashqadaryo HETK); republic — Qashqadaryo (tumanlar,
    standart hudud — viloyat jami)."""
    Model, default_region = KINDS[kind]
    mode = "oy" if mode == "oy" else "kun"
    dates = [d for (d,) in db.execute(select(Model.end_date).order_by(Model.end_date))]
    if not dates:
        return {"empty": True, "mode": mode, "regions": [], "points": [], "pages": {}}
    if last_n and mode == "kun":                                 # Bosh sahifa: oxirgi N ta yuklangan kun
        sel = dates[-last_n:]
        info = {"from": sel[0].isoformat(), "to": sel[-1].isoformat(), "custom": False}
    else:
        sel, info = _pick(dates, mode, frm, to, months)
    reps = {r.end_date: r for r in db.scalars(select(Model).where(Model.end_date.in_(sel)))} if sel else {}
    sel = [d for d in sel if d in reps]
    latest = db.scalar(select(Model).order_by(Model.end_date.desc()).limit(1))
    regions = []
    for p in (latest.data or {}).get("pages", []):
        if p.get("n") == 1:
            regions = [r["name"] for r in p.get("rows", [])]
    want = nk(region or default_region)
    if want in (nk(JAMI), "respublika", "jami"):
        want, reg_name = "", JAMI
    else:
        reg_name = next((r for r in regions if nk(r) == want), None)
        if reg_name is None:
            reg_name = next((r for r in regions if nk(r) == nk(default_region)), JAMI if default_region == JAMI or not regions else regions[0])
            want = nk(reg_name) if reg_name != JAMI else ""
    pages: dict[int, dict] = {}
    for i, d in enumerate(sel):
        for p in (reps[d].data or {}).get("pages", []):
            n = p.get("n")
            if not want:
                cells = p.get("cells", [])
            else:
                row = next((r for r in p.get("rows", []) if nk(r.get("name")) == want), None)
                cells = row["cells"] if row else []
            pg = pages.setdefault(n, {"title": p.get("title", ""), "labels": [], "v": [[] for _ in sel], "p": [[] for _ in sel]})
            labs = [c.get("label", "") for c in p.get("cells", [])]
            if len(labs) >= len(pg["labels"]):
                pg["labels"] = labs
            pg["v"][i] = [c.get("v") for c in cells]
            pg["p"][i] = [_pct(c.get("p")) for c in cells]
    for pg in pages.values():
        k = len(pg["labels"])
        pg["v"] = [(row + [None] * k)[:k] for row in pg["v"]]
        pg["p"] = [(row + [None] * k)[:k] for row in pg["p"]]
    rank: dict[int, list] = {}
    if sel:
        for p in (reps[sel[-1]].data or {}).get("pages", []):
            rank[p.get("n")] = [{"name": r["name"], "v": [c.get("v") for c in r["cells"]],
                                 "p": [_pct(c.get("p")) for c in r["cells"]]} for r in p.get("rows", [])]

    def lab(d: date) -> str:
        return f"{MONTHS[d.month - 1]} {d.year}" if mode == "oy" else d.strftime("%d.%m")
    return {"empty": False, "mode": mode, **info, "region": reg_name, "regions": [JAMI] + regions,
            "points": [{"date": d.isoformat(), "label": lab(d)} for d in sel], "pages": pages, "rank": rank,
            "first_date": dates[0].isoformat(), "last_date": dates[-1].isoformat(), "uploaded": len(dates)}


# ---- Bosh sahifa dashboardi (barcha foydalanuvchilar uchun) ----
HOME_PERIODS = {"d7": ("kun", 7), "d30": ("kun", 30), "m12": ("oy", None)}
_home_cache: dict = {}


def _um(db: Session, Model, points: list[dict], region: str) -> dict:
    """«Umuman aloqaga chiqmagan» (PDF 5-beti) — har bir nuqta sanasi uchun: tanlangan hudud, jami va oxirgi sanadagi
    barcha hududlar. 5-beti yo'q sanalar — None."""
    ds = [date.fromisoformat(p["date"]) for p in points]
    reps = {r.end_date: (r.data or {}).get("p5") for r in db.scalars(select(Model).where(Model.end_date.in_(ds)))} if ds else {}
    want = "" if region == JAMI else nk(region)

    def val(p5, w):
        if not p5:
            return None
        if not w:
            return p5.get("chiqmagan")
        return next((t.get("nc") for t in p5.get("tumans", []) if nk(t.get("name")) == w), None)
    last = reps.get(ds[-1]) if ds else None
    return {"reg": [val(reps.get(d), want) for d in ds], "jam": [val(reps.get(d), "") for d in ds],
            "rank": {t["name"]: t.get("nc") for t in (last or {}).get("tumans", [])}}


def home(db: Session, kind: str, per: str, region: str | None) -> dict:
    """Tanlangan hudud qatori + taqqoslash uchun jami qatori + oxirgi sanadagi barcha hududlar (reyting).
    kind: nation (R-Dinamika, standart — Respublika jami) | republic (Dinamika, standart — Qashqadaryo jami)."""
    if kind not in KINDS:
        raise HTTPException(400, "Noma'lum dashboard turi")
    mode, n = HOME_PERIODS.get(per, HOME_PERIODS["d7"])
    Model = KINDS[kind][0]
    stamp = db.execute(select(Model.end_date).order_by(Model.end_date.desc()).limit(1)).scalar()
    cnt = db.query(Model).count()
    key = (kind, per, nk(region or JAMI), str(stamp), cnt)
    hit = _home_cache.get(key)
    if hit and time.monotonic() - hit[0] < 120:                  # qayta yuklangan (shu sanadagi) PDF 2 daqiqada ko'rinadi
        return hit[1]
    main = dashboard(db, mode, None, None, None, region or JAMI, kind, n)
    out = {"empty": main.get("empty", False), "kind": kind, "per": per, "mode": main["mode"], "region": main.get("region", JAMI),
           "regions": main.get("regions", []), "points": main.get("points", []), "reg": main.get("pages", {}),
           "rank": main.get("rank", {}), "last_date": main.get("last_date"), "uploaded": main.get("uploaded", 0)}
    if not out["empty"]:
        out["jam"] = main["pages"] if main["region"] == JAMI else dashboard(db, mode, None, None, None, JAMI, kind, n)["pages"]
        out["um"] = _um(db, Model, out["points"], out["region"])
    if len(_home_cache) > 64:
        _home_cache.clear()
    _home_cache[key] = (time.monotonic(), out)
    return out
