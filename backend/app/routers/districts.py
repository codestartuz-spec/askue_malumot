"""Tumanlar bo'limi: yagona tumanlar ro'yxati va ularning bo'limlardagi kalitlari (CAS, akt, yo'qotishlar, PDF)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import log, need, need_any
from ..models import AktDistrict, District, DistrictKey, User, UserDistrict
from ..services import districts as D
from ..services import loss as L

router = APIRouter(prefix="/districts", tags=["districts"])


class DistrictIn(BaseModel):
    name: str
    pos: int | None = None
    active: bool = True


class KeyIn(BaseModel):
    source: str
    key: str


class KeysIn(BaseModel):
    keys: list[KeyIn]


def _out(db: Session) -> list[dict]:
    keys: dict[int, list[dict]] = {}
    for k in db.scalars(select(DistrictKey).order_by(DistrictKey.source, DistrictKey.key)):
        keys.setdefault(k.district_id, []).append({"source": k.source, "key": k.key})
    users = dict(db.execute(select(UserDistrict.district_id, func.count()).group_by(UserDistrict.district_id)).all())
    return [{"id": d.id, "name": d.name, "pos": d.pos, "active": d.active, "keys": keys.get(d.id, []), "users": users.get(d.id, 0)}
            for d in db.scalars(select(District).order_by(District.pos, District.id))]


@router.get("")
def listing(_: User = Depends(need_any("users.manage", "districts.manage")), db: Session = Depends(get_db)):
    return {"items": _out(db), "sources": D.SOURCES}


def _name(v: str) -> str:
    v = " ".join(v.split())
    if not 2 <= len(v) <= 80:
        raise HTTPException(400, "Tuman nomi 2–80 belgi bo'lsin")
    return v


@router.post("")
def add(body: DistrictIn, me: User = Depends(need("districts.manage")), db: Session = Depends(get_db)):
    name = _name(body.name)
    if db.scalar(select(District).where(func.lower(District.name) == name.lower())):
        raise HTTPException(400, "Bunday tuman bor")
    pos = body.pos if body.pos is not None else (db.scalar(select(func.max(District.pos))) or 0) + 1
    d = District(name=name, pos=pos, active=body.active)
    db.add(d)
    log(db, me.username, "tuman_qo'shildi", name)
    db.commit()
    return {"id": d.id}


@router.patch("/{did}")
def update(did: int, body: DistrictIn, me: User = Depends(need("districts.manage")), db: Session = Depends(get_db)):
    d = db.get(District, did)
    if not d:
        raise HTTPException(404, "Topilmadi")
    name = _name(body.name)
    other = db.scalar(select(District).where(func.lower(District.name) == name.lower(), District.id != did))
    if other:
        raise HTTPException(400, "Bunday tuman bor")
    d.name, d.active = name, body.active
    if body.pos is not None:
        d.pos = body.pos
    log(db, me.username, "tuman_o'zgardi", f"#{did} {name}")
    db.commit()
    return {"ok": True}


@router.delete("/{did}")
def remove(did: int, me: User = Depends(need("districts.manage")), db: Session = Depends(get_db)):
    d = db.get(District, did)
    if not d:
        raise HTTPException(404, "Topilmadi")
    n = db.scalar(select(func.count()).select_from(UserDistrict).where(UserDistrict.district_id == did)) or 0
    db.execute(delete(UserDistrict).where(UserDistrict.district_id == did))
    db.execute(delete(DistrictKey).where(DistrictKey.district_id == did))
    name = d.name
    db.delete(d)
    log(db, me.username, "tuman_o'chirildi", f"{name} (biriktirilgan xodimlar: {n})")
    db.commit()
    return {"ok": True, "users": n}


@router.put("/{did}/keys")
def set_keys(did: int, body: KeysIn, me: User = Depends(need("districts.manage")), db: Session = Depends(get_db)):
    """Tumanning kalitlarini to'liq almashtiradi. Kalit boshqa tumanda bo'lsa — bu tumanga ko'chiriladi."""
    d = db.get(District, did)
    if not d:
        raise HTTPException(404, "Topilmadi")
    want = set()
    for k in body.keys:
        if k.source not in D.SOURCES:
            raise HTTPException(400, f"Noma'lum manba: {k.source}")
        key = D.nk(k.key) if k.source == "nom" else k.key.strip()
        if key:
            want.add((k.source, key[:160]))
    db.execute(delete(DistrictKey).where(DistrictKey.district_id == did))
    for src, key in want:
        db.execute(delete(DistrictKey).where(DistrictKey.source == src, DistrictKey.key == key))
        db.add(DistrictKey(district_id=did, source=src, key=key))
    log(db, me.username, "tuman_kalitlari", f"{d.name}: {len(want)} ta")
    db.commit()
    return {"ok": True}


@router.get("/sources")
def sources(_: User = Depends(need("districts.manage")), db: Session = Depends(get_db)):
    """Barcha bo'limlardagi ma'lum kalitlar va ular qaysi tumanga bog'langani (bog'lanmaganlari — null)."""
    assigned = {(k.source, k.key): k.district_id for k in db.scalars(select(DistrictKey))}
    names = {d.id: d.name for d in db.scalars(select(District))}
    out: dict[str, list[dict]] = {s: [] for s in D.SOURCES}

    def add(src: str, key: str, label: str):
        did = assigned.get((src, key))
        out[src].append({"key": key, "label": label, "district_id": did, "district": names.get(did)})
    for (n,) in db.execute(text("SELECT name FROM esps ORDER BY sort, name")):
        add("nom", D.nk(n), n)
    for a in db.scalars(select(AktDistrict).order_by(AktDistrict.pos, AktDistrict.code)):
        add("coato", a.code, f"{a.code} — {a.name or 'nomsiz'}")
    for x in L.get_cfg(db)["districts"]:
        add("loss", x["key"], f"{x['key']} — {x['name']}")
    return out
