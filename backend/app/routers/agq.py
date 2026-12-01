"""AG dinamikasi — Qashqadaryo HETK (tumanlar kesimida): R-AG bilan bir xil jarayon, alohida jadval va ruxsatlar."""
import re
from datetime import date

from fastapi import HTTPException

from ..models import AgqReport
from ..services import ag as A
from ..services import filenames as FN
from ..settings_store import app_cfg
from .pdf_reports import Kind, Parsed, make_router


def _parse(rep: dict, _filename: str) -> Parsed:
    if not rep.get("end"):
        raise HTTPException(400, "PDF ichidan sana aniqlanmadi")
    return Parsed(rep["end"], rep["start"], {k: rep[k] for k in ("title", "region", "total", "rows")}, len(rep["rows"]))


def _render(res, fmt, ad, bd, start):
    from ..services import ag_report as AR
    blob = (AR.build_pdf if fmt == "pdf" else AR.build_xlsx)(res)
    return FN.file_name("fn_ag", fmt, bd, ad or start, hudud=res["region"]), blob


def _orig(bd, start, saved):
    return FN.file_name("fn_ag_orig", "pdf", bd, start, hudud=app_cfg("ag_region"),
                        asl=re.sub(r"\.pdf$", "", saved or "", flags=re.I) or "Qashqadaryo_HETK_AG")


KIND = Kind(
    key="agq", model=AgqReport, missing_msg="Hali Qashqadaryo AG PDF'i yuklanmagan",
    audit=("agq_yuklash", "agq_ochirish", "telegram_agq"), post_title="AG dinamikasi — Qashqadaryo",
    parse=_parse, count=lambda d: len(d.get("rows", [])),
    default_start=lambda end: date.fromisoformat(app_cfg("ag_start_date")),
    compare=A.compare, scoped=True, view=lambda res, ad, bd, start: dict(res), render=_render, orig=_orig)
router = make_router(KIND)
