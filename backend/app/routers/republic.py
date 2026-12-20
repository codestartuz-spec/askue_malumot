"""Respublika dinamikasi: PDF'dan o'qish, solishtirish, yuklab olish, Telegramga yuborish (umumiy fabrika: pdf_reports.py)."""
import re
from datetime import date

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from ..config import settings
from ..db import SessionLocal, get_db
from ..deps import need
from ..models import RepublicReport, User
from ..services import filenames as FN
from ..services import republic as R
from ..settings_store import app_cfg
from .pdf_reports import MIME, Kind, Parsed, SendIn, make_router  # noqa: F401  (MIME/SendIn boshqa joylar uchun)


def _parse(rep: dict, filename: str) -> Parsed:
    if rep.get("__is_ag"):
        raise HTTPException(400, "Bu AG dinamikasi PDF'i. «Ma'lumot yuklash» → «AG dinamikasi» bo'limidan yuklang")
    if rep.get("__is_nation"):
        raise HTTPException(400, "Bu respublika (barcha viloyatlar) PDF'i. «Ma'lumot yuklash» → «Respublika dinamikasi» bo'limidan yuklang")
    if not rep["pages"]:
        raise HTTPException(400, "PDF ichidan «Жами» (viloyat) qatori topilmadi — to'g'ri fayl ekanini tekshiring")
    end = rep["end"]
    if not end:
        m = re.search(r"(\d{2})\.(\d{2})\.(\d{4})\D*$", re.sub(r"\.pdf$", "", filename or "", flags=re.I))
        end = date(int(m[3]), int(m[2]), int(m[1])) if m else None
    if not end:
        raise HTTPException(400, "PDF ichidan sana aniqlanmadi")
    payload = {"pages": rep["pages"]}
    if rep.get("p5"):
        payload["p5"] = rep["p5"]                 # PDF 5-beti (8-jadval): diagrammalar ma'lumoti
    return Parsed(end, rep["start"], payload, len(rep["pages"]))


def _view(pages, ad, bd, start):
    return {"pages": pages}


def _render(pages, fmt, ad, bd, start):
    from ..services import reports as RP
    items = [(p["key"], {"rows": p["rows"], "total": {"cur": p["cur"], "base": p["base"]}, "base": p["from"], "to": p["to"]})
             for p in pages]
    scope = app_cfg("region_name")
    p5 = _p5_for(bd, ad)
    extra = None
    if p5:
        from ..services import p5_report as P5
        cur, base, bdate = p5
        if fmt == "pdf":
            def extra(c):                                   # 8-jadval: asl PDF 5-betidagidek bitta yotiq sahifa
                P5.draw_page(c, cur, base, scope, bdate, start.isoformat() if start else None, bd.isoformat())
                c.showPage()
        else:
            def extra(wb):
                P5.add_sheet(wb, cur, base, scope, bdate)
    blob = (RP.build_pdf if fmt == "pdf" else RP.build_xlsx)(items, scope, "Hudud nomi", extra=extra)
    return FN.file_name("fn_republic", fmt, bd, ad or start), blob


def _p5_for(bd, ad):
    """Yuklab olish uchun 8-jadval: (joriy p5, solishtirish p5, solishtirish sanasi) yoki None."""
    with SessionLocal() as db:
        reps = KIND.dates(db)
        bb = next((r for r in reps if r.end_date == bd), None)
        if not bb or not (bb.data or {}).get("p5"):
            return None
        base = _p5_base(reps, bb, ad.isoformat() if ad else None, "kun" if ad else "oy")
        return bb.data["p5"], (base.data["p5"] if base else None), (base.end_date.isoformat() if base else None)


def _orig(bd, start, saved):
    return FN.file_name("fn_republic_orig", "pdf", bd, start, asl=re.sub(r"\.pdf$", "", saved or "", flags=re.I) or "Qashqadaryo_HETK_dynamic")


KIND = Kind(
    key="republic", model=RepublicReport, missing_msg="Hali respublika PDF'i yuklanmagan",
    audit=("respublika_yuklash", "respublika_ochirish", "telegram_respublika"), post_title="Qashqadaryo dinamikasi",
    parse=_parse, count=lambda d: len(d.get("pages", [])),
    default_start=lambda end: date(end.year, end.month, 1),
    compare=lambda a, b, base, to: R.compare(a, b, base, to), view=_view, render=_render, orig=_orig)
router = make_router(KIND)


def upgrade_stored() -> int:
    """Eski yuklangan PDF'larni (faqat Jami qatori saqlangan) tuman qatorlari bilan qayta o'qiydi."""
    n = 0
    folder = settings.data_dir / "republic"
    with SessionLocal() as db:
        for r in KIND.dates(db):
            if any(p.get("rows") for p in r.data.get("pages", [])):
                continue
            f = folder / f"{r.end_date.isoformat()}.pdf"
            if not f.exists():
                continue
            try:
                rep = R.parse_report(f.read_bytes())
            except Exception:  # noqa: BLE001
                continue
            if rep["pages"]:
                r.data = {"pages": rep["pages"], **({"p5": rep["p5"]} if rep.get("p5") else {})}
                n += 1
        db.commit()
    return n


def upgrade_p5() -> int:
    """Oldin yuklangan PDF'lardan 5-betni (8-jadval) o'qib qo'shadi — bir marta (keyin data["p5"] yoki "p5_none" bor)."""
    n = 0
    folder = settings.data_dir / "republic"
    with SessionLocal() as db:
        for r in KIND.dates(db):
            d = dict(r.data or {})
            if "p5" in d or d.get("p5_none"):
                continue
            f = folder / f"{r.end_date.isoformat()}.pdf"
            if not f.exists():
                continue
            try:
                p5 = R.parse_p5(f.read_bytes())
            except Exception:  # noqa: BLE001
                p5 = None
            if p5:
                d["p5"] = p5
                n += 1
            else:
                d["p5_none"] = True
            r.data = d
            db.commit()
    return n


def _p5_base(reps, bb, a: str | None, mode: str):
    """Solishtirish sanasi: a berilsa — o'sha; «oy» — shu oyning birinchi 5-betli PDF'i; «kun» — oldingi PDF."""
    with5 = [r for r in reps if (r.data or {}).get("p5")]
    if a:
        return next((r for r in with5 if r.end_date.isoformat() == a), None)
    older = [r for r in with5 if r.end_date < bb.end_date]
    if mode == "oy":
        same = [r for r in older if r.end_date.year == bb.end_date.year and r.end_date.month == bb.end_date.month]
        return same[-1] if same else None
    return older[0] if older else None


def p5_payload(db: Session, b: str | None, a: str | None, mode: str, hist_n: int = 0) -> dict:
    reps = KIND.dates(db)                                      # yangi → eski
    bb = next((r for r in reps if r.end_date.isoformat() == b), None) if b else next(
        (r for r in reps if (r.data or {}).get("p5")), reps[0] if reps else None)
    if not bb:
        return {"cur": None, "base": None, "hist": []}
    base = _p5_base(reps, bb, a, mode)
    hist = [{"d": r.end_date.isoformat(), "nc": r.data["p5"].get("chiqmagan"), "total": r.data["p5"].get("total"),
             "mu": sum((t.get("mu") or 0) for t in r.data["p5"].get("tumans", [])),
             "t": {t["name"]: t.get("nc") for t in r.data["p5"].get("tumans", [])}}
            for r in reversed(reps) if (r.data or {}).get("p5")]
    if hist_n:
        hist = hist[-hist_n:]
    return {"b": bb.end_date.isoformat(), "a": base.end_date.isoformat() if base else None,
            "cur": (bb.data or {}).get("p5"), "base": (base.data or {}).get("p5") if base else None, "hist": hist}


@router.get("/p5")
def p5(b: str | None = None, a: str | None = None, mode: str = "oy", _: User = Depends(need("republic.view")),
       db: Session = Depends(get_db)):
    """8-jadval (PDF 5-beti): tanlangan sana, solishtirish sanasi va barcha sanalar tarixi (faqat Qashqadaryo)."""
    return p5_payload(db, b, a, mode)
