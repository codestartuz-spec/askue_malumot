"""Tuman bo'yicha cheklash — YAGONA joy. Har bir bo'lim shu yerdan ruxsat etilgan tumanlarni oladi.

 • None  — cheklov yo'q (sadmin, Rahbar, hamma tuman biriktirilgan xodim)
 • to'plam/ro'yxat — faqat shu tumanlar (bo'sh bo'lsa — hech narsa ko'rinmaydi)
Yangi bo'lim: o'z kalit turini districts.SOURCES ga qo'shing va shu yerdagi `keys(db, user, source)` dan foydalaning."""
from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from ..models import DistrictKey, User, UserDistrict
from .districts import nk


def district_ids(db: Session, user: User) -> set[int] | None:
    """None — hamma tuman (sadmin, Rahbar yoki «Barcha tumanlar»); aks holda biriktirilgan tuman id'lari."""
    if user.is_super or (user.role or "admin") == "rahbar" or (user.district_mode or "all") != "selected":
        return None
    return {d for (d,) in db.execute(select(UserDistrict.district_id).where(UserDistrict.user_id == user.id))}


def restricted(db: Session, user: User) -> bool:
    return district_ids(db, user) is not None


def keys(db: Session, user: User, source: str) -> set[str] | None:
    ids = district_ids(db, user)
    if ids is None:
        return None
    if not ids:
        return set()
    return {k for (k,) in db.execute(select(DistrictKey.key).where(DistrictKey.source == source, DistrictKey.district_id.in_(ids)))}


def esp_ids(db: Session, user: User) -> list[int] | None:
    """Ruxsat etilgan CAS tumanlari (esps.id) — esps.name ning normallashtirilgani 'nom' kalitiga mos kelsa."""
    allowed = keys(db, user, "nom")
    if allowed is None:
        return None
    return [r[0] for r in db.execute(text("SELECT id, name FROM esps")) if nk(r[1]) in allowed]


def eff_esp(db: Session, user: User, esp_id: int | None) -> tuple[int | None, list[int] | None]:
    """So'ralgan esp_id ni tekshiradi (ruxsat yo'q bo'lsa 403) va (esp_id, esps) qaytaradi:
    esps — cheklov bor bo'lsa ruxsat etilgan ro'yxat, aks holda None."""
    esps = esp_ids(db, user)
    if esps is not None and esp_id and esp_id not in esps:
        raise HTTPException(403, "Bu tuman sizga biriktirilmagan")
    return esp_id, esps


def esp_cond(col: str, esp_id: int | None, esps: list[int] | None, params: dict, pname: str = "esp") -> str | None:
    """SQL sharti: bitta tuman yoki ruxsat etilgan tumanlar ro'yxati (int'lar — xavfsiz)."""
    if esp_id:
        params[pname] = esp_id
        return f"{col}=:{pname}"
    if esps is not None:
        return f"{col} IN ({','.join(str(int(x)) for x in esps)})" if esps else "1=0"
    return None


def deny_if_restricted(db: Session, user: User, what: str = "Bu amal") -> None:
    """Butun viloyat bo'yicha amallar (yuklash, sozlash, Telegramga yuborish): tuman bilan cheklangan xodimga yopiq."""
    if restricted(db, user):
        raise HTTPException(403, f"{what} tuman bilan cheklangan foydalanuvchiga ruxsat etilmaydi")
