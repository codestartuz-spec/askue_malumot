"""CAS Dinamika → Dashboard (snapshotlar): viloyat / tuman (brigadalar reytingi), jadval ruxsatlari, kunlik/oylik."""
from datetime import date

import pytest
from sqlalchemy import text

from app.db import SessionLocal


@pytest.fixture()
def snaps():
    with SessionLocal() as db:
        db.execute(text("DELETE FROM snapshots"))
        eids = [r[0] for r in db.execute(text("SELECT id FROM esps ORDER BY id LIMIT 2"))]
        if len(eids) < 2:
            for i, n in ((9901, "Tst A"), (9902, "Tst B")):
                db.execute(text("INSERT INTO esps(id,name,code,label,sort) VALUES(:i,:n,:c,:n,:i)"), {"i": i, "n": n, "c": f"T{i}"})
            eids = [9901, 9902]
        for k, d in enumerate([date(2026, 10, 31), date(2026, 11, 30)] + [date(2026, 12, x) for x in range(1, 10)]):
            for e in eids:
                for b in (0, 1):
                    db.execute(text("INSERT INTO snapshots(snap_date,esp_id,brigade_id,cas_loaded,online,m_total,out_total,polled) "
                                    "VALUES(:d,:e,:b,10,:on,100,5,90)"), {"d": d, "e": e, "b": b, "on": 5 + k % 5})
        db.commit()
        labels = [r[0] for r in db.execute(text("SELECT label FROM esps WHERE id IN :a").bindparams(
            __import__("sqlalchemy").bindparam("a", expanding=True)), {"a": eids})]
    yield labels
    with SessionLocal() as db:
        db.execute(text("DELETE FROM snapshots"))
        db.execute(text("DELETE FROM esps WHERE id IN (9901, 9902)"))
        db.commit()


def test_cdash_region_and_perms(client, make_user, snaps):
    _, h = make_user(["view.konsentrator", "view.aloqa"])
    j = client.get("/api/cdash", headers=h).json()
    assert j["region"] == "Jami" and j["unit"] == "Tumanlar" and len(j["points"]) == 7
    assert set(j["pages"]) == {"1", "2"}                     # obxod ruxsati yo'q — 3-bo'lim yo'q
    assert j["pages"]["2"]["p"][-1][2] == 5.0 and j["pages"]["1"]["v"][-1][1] == 40
    assert len(j["rank"]["1"]) == 2
    t = client.get("/api/cdash", params={"region": snaps[0]}, headers=h).json()
    assert t["region"] == snaps[0] and t["unit"] == "Brigadalar" and t["pages"]["1"]["v"][-1][1] == 20
    m = client.get("/api/cdash?mode=oy", headers=h).json()
    assert [p["date"] for p in m["points"]] == ["2026-10-31", "2026-11-30", "2026-12-09"]
    _, h0 = make_user(["data.upload"])
    assert client.get("/api/cdash", headers=h0).status_code == 403
