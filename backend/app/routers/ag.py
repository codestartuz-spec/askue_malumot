"""AG dinamikasi: Respublika bilan bir xil jarayon (umumiy fabrika: pdf_reports.py)."""
import re
from datetime import date

from fastapi import HTTPException

from ..models import AgReport
from ..services import ag as A
from ..services import filenames as FN
from ..settings_store import app_cfg
from .pdf_reports import Kind, Parsed, make_router


def _parse(rep: dict, filename: str) -> Parsed:
    if not rep.get("end") or not rep.get("start"):      # «Farq» sanasi yo'q PDF: sanalarni fayl nomidan olamiz
        fs, fe = A.dates_from_name(filename)
        rep["start"], rep["end"] = rep.get("start") or (fs if fe and fe == (rep.get("end") or fe) else None), rep.get("end") or fe
    if not rep.get("end"):
        raise HTTPException(400, "PDF ichida «Farq: …» yoki «Hisobot Sanasi» topilmadi, fayl nomida ham sana yo'q")
    return Parsed(rep["end"], rep["start"], {k: rep[k] for k in ("title", "region", "total", "rows")}, len(rep["rows"]))


def _render(res, fmt, ad, bd, start):
    from ..services import ag_report as AR
    blob = (AR.build_pdf if fmt == "pdf" else AR.build_xlsx)(res)
    return FN.file_name("fn_ag", fmt, bd, ad or start, hudud=res["region"]), blob


def _orig(bd, start, saved):
    return FN.file_name("fn_ag_orig", "pdf", bd, start, hudud=app_cfg("ag_region"),
                        asl=re.sub(r"\.pdf$", "", saved or "", flags=re.I) or "Qashqadaryo_HETK_AG")


KIND = Kind(
    key="ag", model=AgReport, missing_msg="Hali AG PDF'i yuklanmagan",
    audit=("ag_yuklash", "ag_ochirish", "telegram_ag"), post_title="AG dinamikasi",
    parse=_parse, count=lambda d: len(d.get("rows", [])),
    default_start=lambda end: date.fromisoformat(app_cfg("ag_start_date")),
    compare=A.compare, view=lambda res, ad, bd, start: dict(res), render=_render, orig=_orig)
router = make_router(KIND)
