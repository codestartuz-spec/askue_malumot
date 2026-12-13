"""CAS Dinamika → «Dashboard». Ko'rish: konsentratorlar / aloqa / obxod jadvallaridan kamida biriga ruxsat;
har bir jadval bo'limi faqat o'z ruxsati bo'lsa chiqadi. Tuman bilan cheklangan xodim — faqat o'z tumanlari."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import current_user, has_perm
from ..models import User
from ..services import cdash as D
from ..services import scope as S

router = APIRouter(prefix="/cdash", tags=["cdash"])
VIEW = ("view.konsentrator", "view.aloqa", "view.obxod")


@router.get("")
def dashboard(mode: str = "kun", date_from: str = "", date_to: str = "", months: str = "", region: str = "",
              db: Session = Depends(get_db), user: User = Depends(current_user)):
    perms = {p for p in VIEW if has_perm(user, p)}
    if not perms:
        raise HTTPException(403, "CAS dinamika jadvallarini ko'rish uchun ruxsat yo'q")
    return D.dashboard(db, perms, S.esp_ids(db, user), mode, date_from or None, date_to or None, months or None, region or None)
