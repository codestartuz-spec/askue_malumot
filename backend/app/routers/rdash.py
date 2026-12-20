"""R-Dinamika va Dinamika → «Dashboard» (yuklangan respublika PDF'lari bo'yicha kunlik / oylik grafiklar). Ko'rish huquqi — nation.view."""
import re
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import current_user, need
from ..models import User
from ..services import rdash as D

router = APIRouter(prefix="/rdash", tags=["rdash"])


@router.get("")
def dashboard(mode: str = "kun", date_from: str = "", date_to: str = "", months: str = "", region: str = "",
              db: Session = Depends(get_db), user: User = Depends(need("nation.view"))):
    return D.dashboard(db, mode, date_from or None, date_to or None, months or None, region or None, "nation")


@router.get("/tuman")
def dashboard_tuman(mode: str = "kun", date_from: str = "", date_to: str = "", months: str = "", region: str = "",
                    db: Session = Depends(get_db), user: User = Depends(need("republic.view"))):
    """Dinamika (Qashqadaryo, tumanlar kesimida) → Dashboard. Ko'rish huquqi — republic.view."""
    return D.dashboard(db, mode, date_from or None, date_to or None, months or None, region or None, "republic")


@router.get("/home")
def dashboard_home(kind: str = "nation", per: str = "d7", region: str = "",
                   db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Bosh sahifa dashboardi: R-Dinamika (nation) va Dinamika (republic) — tizimga kirgan har bir foydalanuvchi ko'radi."""
    return D.home(db, kind, per, region or None)


@router.get("/p5")
def home_p5(kind: str = "republic", db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Bosh sahifa: «Umuman aloqaga chiqmagan hisoblagichlar» (PDF 5-beti) tarixi. Hamma ko'radi."""
    from .republic import p5_payload
    k = None
    if kind == "nation":
        from .nation import KIND as k
    return p5_payload(db, None, None, "kun", 60, kind=k)


PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"


@router.get("/pptx")
def home_pptx(kind: str = "republic", per: str = "d7", region: str = "",
              db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Bosh sahifa dashboardi → bir betli tahrirlanadigan PPTX (1-slayd qora, 2-slayd oq). Hamma yuklab oladi
    (Content-Disposition — yuklab olish jurnalga avtomatik yoziladi)."""
    from ..services import home_pptx as HP
    data = D.home(db, kind, per, region or None)
    if data.get("empty"):
        raise HTTPException(404, "Hali dinamika PDF'i yuklanmagan")
    blob = HP.build(data, kind, per)
    title = HP.TABS.get(kind, HP.TABS["republic"])[0]
    reg = HP.TABS.get(kind, HP.TABS["republic"])[1] if data.get("region", "Jami") == "Jami" else data["region"]
    name = re.sub(r"[\\/:*?\"<>|()\s]+", "_", f"Dashboard_{title}_{reg}_{data.get('last_date') or ''}").strip("_")
    name = re.sub(r"_+", "_", name) + ".pptx"
    return Response(blob, media_type=PPTX, headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})
