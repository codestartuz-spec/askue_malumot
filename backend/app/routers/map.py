import time

from fastapi import APIRouter, Depends
from sqlalchemy import bindparam, text
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import need
from ..metrics import METER_SPEC, TR_SPEC
from ..models import User
from ..services import scope as S

router = APIRouter(prefix="/map", tags=["map"])

POINT_LIMIT = 2500
CTYPE_KIND = {"aholi": 2, "ulgurji": 1, "balans": 3}
# Hisoblagich holatlari (har biri alohida): bucket 1..5 = 0-2 kun, 2-7, 7-30, 1-3 oy, 3 oydan ortiq; 0 = umuman obxod yo'q
METER_STATE = {"m1": "m.bucket=1", "m2": "m.bucket=2", "m3": "m.bucket=3", "m4": "m.bucket=4", "m5": "m.bucket=5",
               "m0": "m.bucket=0", "mdir": "m.direct=1"}
# Konsentrator holatlari: online / offline / 3 kundan ortiq offline / holati noma'lum / biriktirilmagan, obxod darajalari
TR_STATE = {"t1": "t.state=1", "t2": "(t.state=2 AND t.offline3=0)", "t3": "t.offline3=1", "t0": "t.state=0",
            "tun": "(t.has_dcu=1 AND t.attached=0)",
            "l1": "t.lv=1", "l2": "t.lv=2", "l3": "t.lv=3", "l4": "t.lv=4", "l5": "t.lv=5"}


def _filters(esp_id, brigade_id, s, w, n, e, alias: str, geo: str = "", esps=None) -> tuple[list[str], dict]:
    conds = [f"{alias}.lat IS NOT NULL"]
    p: dict = {}
    c = S.esp_cond(f"{alias}.esp_id", esp_id, esps, p)
    if c:
        conds.append(c)
    if brigade_id is not None:
        if brigade_id == 0:
            conds.append(f"{alias}.brigade_id IS NULL")
        else:
            conds.append(f"{alias}.brigade_id=:brig")
            p["brig"] = brigade_id
    if None not in (s, w, n, e):
        conds.append(f"{alias}.lat BETWEEN :s AND :n AND {alias}.lon BETWEEN :w AND :e")
        p.update(s=s, n=n, w=w, e=e)
    return conds, p


def _meter_where(kinds, status, metric, esp_id, brigade_id, bbox, esps=None):
    conds, p = _filters(esp_id, brigade_id, *bbox, alias="m", esps=esps)
    cts = [CTYPE_KIND[k] for k in kinds if k in CTYPE_KIND]
    if not cts:
        return None, p
    conds.append(f"m.ctype IN ({','.join(str(c) for c in cts)})")
    ms = [METER_STATE[x] for x in status if x in METER_STATE]
    if ms:
        conds.append("(" + " OR ".join(ms) + ")")
    if metric in METER_SPEC:
        conds.append(f"({METER_SPEC[metric]})")
    return " AND ".join(conds), p


def _tr_where(status, metric, esp_id, brigade_id, bbox, esps=None):
    conds, p = _filters(esp_id, brigade_id, *bbox, alias="t", esps=esps)
    ts = [TR_STATE[x] for x in status if x in TR_STATE]
    if ts:
        conds.append("(" + " OR ".join(ts) + ")")
    if metric in TR_SPEC:
        conds.append(f"({TR_SPEC[metric]})")
    return " AND ".join(conds), p


# Uzoq masshtabda (zoom <= GRID_ZOOM) butun hudud bo'yicha guruhlar bir marta hisoblanib, xotirada saqlanadi:
# xaritani surish/kattalashtirish va filtrni qayta tanlash bazani qayta skanerlamaydi. Yangi fayl yuklansa (jobs) yoki
# GRID_TTL o'tsa — qayta hisoblanadi.
GRID_ZOOM = 12
GRID_TTL = 120
GRID_MAX = 48
_GRID: dict = {}


def _stamp(db) -> int:
    return int(db.execute(text("SELECT COALESCE(MAX(id), 0) FROM jobs WHERE status='done'")).scalar() or 0)


def _cells(db, mw, mp, tw, tp, step) -> list[tuple]:
    """Tarmoq (grid) kataklari: (tur, soni, lat, lon, aloqasiz, obxodsiz, bitta bo'lsa — uning kaliti)."""
    cells = []
    if mw:
        cells += [("m", int(r["c"]), r["la"], r["lo"], int(r["bad"] or 0), int(r["nn"] or 0), r["k"]) for r in db.execute(text(
            f"SELECT FLOOR(m.lat/{step}) gy, FLOOR(m.lon/{step}) gx, COUNT(*) c, AVG(m.lat) la, AVG(m.lon) lo, "
            f"SUM(m.bucket>=3) bad, SUM(m.bucket=0) nn, MIN(m.meter_no) k FROM meters m WHERE {mw} GROUP BY gy, gx"), mp).mappings()]
    if tw:
        cells += [("t", int(r["c"]), r["la"], r["lo"], int(r["bad"] or 0), 0, r["k"]) for r in db.execute(text(
            f"SELECT FLOOR(t.lat/{step}) gy, FLOOR(t.lon/{step}) gx, COUNT(*) c, AVG(t.lat) la, AVG(t.lon) lo, "
            f"SUM(t.state=2) bad, MIN(t.id) k FROM trs t WHERE {tw} GROUP BY gy, gx"), tp).mappings()]
    return cells


def _grid(db, key, mw, mp, tw, tp, step):
    now = time.monotonic()
    stamp = _stamp(db)
    hit = _GRID.get(key)
    if hit and hit[0] > now - GRID_TTL and hit[1] == stamp:
        return hit[2]
    cells = _cells(db, mw, mp, tw, tp, step)
    if len(_GRID) >= GRID_MAX:
        for k in sorted(_GRID, key=lambda x: _GRID[x][0])[:GRID_MAX // 4]:
            _GRID.pop(k, None)
    _GRID[key] = (now, stamp, cells)
    return cells


def _csv(v: str | None) -> list[str]:
    return [x for x in (v or "").split(",") if x]


@router.get("/points")
def points(kinds: str = "aholi,ulgurji,balans,tr", status: str = "", metric: str = "",
           esp_id: int | None = None, brigade_id: int | None = None,
           s: float | None = None, w: float | None = None, n: float | None = None, e: float | None = None,
           zoom: float = 10, user: User = Depends(need("map.view")), db: Session = Depends(get_db)):
    esp_id, esps = S.eff_esp(db, user, esp_id)
    ks, sts = _csv(kinds), _csv(status)
    bbox = (s, w, n, e)
    has_m = any(x in METER_STATE for x in sts)
    has_t = any(x in TR_STATE for x in sts)
    want_m = metric not in TR_SPEC and any(k in CTYPE_KIND for k in ks) and (has_m or not sts)
    want_t = metric not in METER_SPEC and "tr" in ks and (has_t or not sts)
    mw, mp = _meter_where(ks, sts, metric, esp_id, brigade_id, bbox, esps) if want_m else (None, {})
    tw, tp = _tr_where(sts, metric, esp_id, brigade_id, bbox, esps) if want_t else (None, {})
    step = 360.0 / (2 ** max(int(zoom), 1)) * 0.34
    cells = None
    if int(zoom) <= GRID_ZOOM:
        nb = (None, None, None, None)
        mw0, mp0 = _meter_where(ks, sts, metric, esp_id, brigade_id, nb, esps) if want_m else (None, {})
        tw0, tp0 = _tr_where(sts, metric, esp_id, brigade_id, nb, esps) if want_t else (None, {})
        key = (int(zoom), mw0, tw0, tuple(sorted(mp0.items())), tuple(sorted(tp0.items())), tuple(esps) if esps else None)
        inb = (lambda la, lo: s <= la <= n and w <= lo <= e) if None not in bbox else (lambda la, lo: True)
        cells = [c for c in _grid(db, key, mw0, mp0, tw0, tp0, step) if inb(c[2], c[3])]
        n_m = sum(c[1] for c in cells if c[0] == "m")
        n_t = sum(c[1] for c in cells if c[0] == "t")
    else:
        n_m = db.execute(text(f"SELECT COUNT(*) FROM meters m WHERE {mw}"), mp).scalar() if mw else 0
        n_t = db.execute(text(f"SELECT COUNT(*) FROM trs t WHERE {tw}"), tp).scalar() if tw else 0
    out = {"meters": n_m, "trs": n_t, "points": [], "clusters": []}

    if n_m + n_t <= POINT_LIMIT:
        out["mode"] = "points"
        if mw:
            for r in db.execute(text(
                    "SELECT m.meter_no, m.account, m.name, m.address, m.tp_no, m.ctype, m.mtype, m.link, "
                    "m.bucket, m.direct, m.days, m.last_poll, m.lat, m.lon, e.label AS esp, b.name AS brig "
                    "FROM meters m JOIN esps e ON e.id=m.esp_id LEFT JOIN brigades b ON b.id=m.brigade_id "
                    f"WHERE {mw}"), mp).mappings():
                out["points"].append({
                    "t": "m", "id": r["meter_no"], "la": r["lat"], "lo": r["lon"], "ct": r["ctype"], "b": r["bucket"], "dr": bool(r["direct"]),
                    "acc": r["account"], "name": r["name"], "addr": r["address"], "tp": r["tp_no"],
                    "mt": r["mtype"], "ln": r["link"], "days": r["days"], "esp": r["esp"], "brig": r["brig"],
                    "last": r["last_poll"].strftime("%Y-%m-%d %H:%M") if r["last_poll"] else None})
        if tw:
            for r in db.execute(text(
                    "SELECT t.id, t.tp_no, t.dcu, t.substation, t.feeder, t.state, t.obx_level, t.lv, t.lat, t.lon, "
                    "t.attached, t.offline3, e.label AS esp, b.name AS brig, "
                    "(SELECT COUNT(*) FROM meters m WHERE m.tr_id=t.id) AS mc, "
                    "(SELECT COUNT(*) FROM meters m WHERE m.tr_id=t.id AND m.bucket>=3) AS mout "
                    "FROM trs t JOIN esps e ON e.id=t.esp_id LEFT JOIN brigades b ON b.id=t.brigade_id "
                    f"WHERE {tw}"), tp).mappings():
                out["points"].append({
                    "t": "t", "id": r["id"], "la": r["lat"], "lo": r["lon"], "tp": r["tp_no"], "dcu": r["dcu"],
                    "sub": r["substation"], "feeder": r["feeder"], "st": r["state"], "obx": r["obx_level"],
                    "lv": r["lv"], "off3": bool(r["offline3"]), "att": bool(r["attached"]), "esp": r["esp"],
                    "brig": r["brig"], "mc": r["mc"], "mout": r["mout"]})
        out["meters"] = sum(p["t"] == "m" for p in out["points"])      # aniq son (guruhlar soni taxminiy bo'lishi mumkin)
        out["trs"] = len(out["points"]) - out["meters"]
        return out

    # Ko'p nuqta: tarmoq (grid) bo'yicha jamlash
    out["mode"] = "clusters"
    singles_m, singles_t = [], []
    if cells is None:
        cells = _cells(db, mw, mp, tw, tp, step)
    for t, c, la, lo, bad, nn, k in cells:
        if c == 1:
            (singles_m if t == "m" else singles_t).append(k)
        else:
            out["clusters"].append({"t": t, "n": c, "la": la, "lo": lo, "bad": bad, "nn": nn})
    if singles_m:
        singles_m = singles_m[:1500]
        for r in db.execute(text(
                "SELECT m.meter_no, m.account, m.name, m.address, m.tp_no, m.ctype, m.mtype, m.link, m.bucket, "
                "m.days, m.direct, m.last_poll, m.lat, m.lon, e.label AS esp, b.name AS brig FROM meters m "
                "JOIN esps e ON e.id=m.esp_id LEFT JOIN brigades b ON b.id=m.brigade_id "
                "WHERE m.meter_no IN :ids").bindparams(bindparam("ids", expanding=True)), {"ids": singles_m}).mappings():
            out["points"].append({
                "t": "m", "id": r["meter_no"], "la": r["lat"], "lo": r["lon"], "ct": r["ctype"], "b": r["bucket"], "dr": bool(r["direct"]),
                "acc": r["account"], "name": r["name"], "addr": r["address"], "tp": r["tp_no"], "mt": r["mtype"],
                "ln": r["link"], "days": r["days"], "esp": r["esp"], "brig": r["brig"],
                "last": r["last_poll"].strftime("%Y-%m-%d %H:%M") if r["last_poll"] else None})
    if singles_t:
        for r in db.execute(text(
                "SELECT t.id, t.tp_no, t.dcu, t.substation, t.feeder, t.state, t.obx_level, t.lv, t.lat, t.lon, "
                "t.attached, t.offline3, e.label AS esp, b.name AS brig, "
                "(SELECT COUNT(*) FROM meters m WHERE m.tr_id=t.id) AS mc, "
                "(SELECT COUNT(*) FROM meters m WHERE m.tr_id=t.id AND m.bucket>=3) AS mout "
                "FROM trs t JOIN esps e ON e.id=t.esp_id LEFT JOIN brigades b ON b.id=t.brigade_id "
                "WHERE t.id IN :ids").bindparams(bindparam("ids", expanding=True)), {"ids": singles_t[:1500]}).mappings():
            out["points"].append({
                "t": "t", "id": r["id"], "la": r["lat"], "lo": r["lon"], "tp": r["tp_no"], "dcu": r["dcu"],
                "sub": r["substation"], "feeder": r["feeder"], "st": r["state"], "obx": r["obx_level"], "lv": r["lv"],
                "off3": bool(r["offline3"]), "att": bool(r["attached"]), "esp": r["esp"], "brig": r["brig"],
                "mc": r["mc"], "mout": r["mout"]})
    return out


@router.get("/find")
def find(q: str, user: User = Depends(need("map.view")), db: Session = Depends(get_db)):
    """Hisoblagich raqami / hisob raqam / TP bo'yicha qidirish."""
    q = q.strip()
    res = []
    if not q:
        return res
    ep: dict = {}
    ec = S.esp_cond("esp_id", None, S.esp_ids(db, user), ep)       # tuman bilan cheklangan xodim
    ew = f" AND {ec}" if ec else ""
    tw = f" AND {ec.replace('esp_id', 't.esp_id')}" if ec else ""
    if q.isdigit():
        for r in db.execute(text(
                "SELECT meter_no, account, name, address, lat, lon FROM meters "
                f"WHERE (meter_no LIKE :q OR account LIKE :q){ew} LIMIT 8"), {"q": f"{q}%"}).mappings():
            res.append({"t": "m", "id": r["meter_no"], "title": f"{r['meter_no']} — {r['name']}",
                        "sub": r["address"], "la": r["lat"], "lo": r["lon"]})
    else:
        for r in db.execute(text(
                "SELECT meter_no, account, name, address, lat, lon FROM meters "
                f"WHERE name LIKE :q{ew} LIMIT 8"), {"q": f"%{q}%"}).mappings():
            res.append({"t": "m", "id": r["meter_no"], "title": f"{r['meter_no']} — {r['name']}",
                        "sub": r["address"], "la": r["lat"], "lo": r["lon"]})
    for r in db.execute(text(
            "SELECT t.id, t.tp_no, t.dcu, t.lat, t.lon, e.label FROM trs t JOIN esps e ON e.id=t.esp_id "
            f"WHERE (t.tp_no LIKE :q OR t.dcu LIKE :q){tw} LIMIT 6"), {"q": f"{q}%"}).mappings():
        res.append({"t": "t", "id": r["id"], "title": f"TP {r['tp_no']} — {r['label']}",
                    "sub": f"DCU {r['dcu'] or '—'}", "la": r["lat"], "lo": r["lon"]})
    return res


@router.get("/counts")
def counts(esp_id: int | None = None, brigade_id: int | None = None,
           user: User = Depends(need("map.view")), db: Session = Depends(get_db)):
    """Har bir holat bo'yicha koordinatasi bor qurilmalar soni (filtr tugmalarida ko'rsatish uchun)."""
    esp_id, esps = S.eff_esp(db, user, esp_id)
    mc, mp = _filters(esp_id, brigade_id, None, None, None, None, alias="m", esps=esps)
    tc, tp = _filters(esp_id, brigade_id, None, None, None, None, alias="t", esps=esps)
    msel = ", ".join(f"COALESCE(SUM({c}),0) AS {k}" for k, c in METER_STATE.items())
    tsel = ", ".join(f"COALESCE(SUM({c}),0) AS {k}" for k, c in TR_STATE.items())
    out = {k: int(v or 0) for k, v in db.execute(text(f"SELECT {msel} FROM meters m WHERE {' AND '.join(mc)}"), mp).mappings().first().items()}
    out |= {k: int(v or 0) for k, v in db.execute(text(f"SELECT {tsel} FROM trs t WHERE {' AND '.join(tc)}"), tp).mappings().first().items()}
    return out


@router.get("/stats")
def stats(esp_id: int | None = None, brigade_id: int | None = None,
          user: User = Depends(need("map.view")), db: Session = Depends(get_db)):
    p: dict = {}
    cm, ct = "1=1", "1=1"
    esp_id, esps = S.eff_esp(db, user, esp_id)
    ec = S.esp_cond("esp_id", esp_id, esps, p, "e")
    if ec:
        cm += f" AND {ec}"
        ct += f" AND {ec}"
    if brigade_id is not None:
        cond = " AND brigade_id IS NULL" if brigade_id == 0 else " AND brigade_id=:b"
        cm += cond
        ct += cond
        if brigade_id:
            p["b"] = brigade_id
    m = db.execute(text(f"SELECT COUNT(*) t, SUM(lat IS NOT NULL) g FROM meters WHERE {cm}"), p).first()
    t = db.execute(text(f"SELECT COUNT(*) t, SUM(lat IS NOT NULL) g FROM trs WHERE {ct}"), p).first()
    bb = db.execute(text(f"SELECT MIN(lat), MAX(lat), MIN(lon), MAX(lon) FROM trs WHERE lat IS NOT NULL AND {ct}"), p).first()
    if not bb or bb[0] is None:
        bb = db.execute(text(f"SELECT MIN(lat), MAX(lat), MIN(lon), MAX(lon) FROM meters WHERE lat BETWEEN 37 AND 40.5 "
                             f"AND lon BETWEEN 63 AND 69 AND {cm}"), p).first()
    bounds = [[float(bb[0]), float(bb[2])], [float(bb[1]), float(bb[3])]] if bb and bb[0] is not None else None
    return {"meters": int(m[0] or 0), "meters_geo": int(m[1] or 0), "trs": int(t[0] or 0), "trs_geo": int(t[1] or 0),
            "bounds": bounds}
