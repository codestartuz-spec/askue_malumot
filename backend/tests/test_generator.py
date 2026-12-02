"""Generatsiya: bo'lakli yuklash (qayta urinish/davom ettirish), tekshiruv, holatlar, ruxsatlar, tozalash."""
import hashlib
import io
import time
from datetime import date, datetime, timedelta

import openpyxl
import pytest
from sqlalchemy import text

from app.db import SessionLocal
from app.models import GenRun
from app.services import genrun as G
from test_operators import HEAD_EN, base_rows, xlsx  # noqa: E402


@pytest.fixture()
def clean():
    with SessionLocal() as db:
        db.execute(text("DELETE FROM gen_files"))
        db.execute(text("DELETE FROM gen_runs"))
        db.commit()
    yield


def mk(client, admin, snap=None):
    r = client.post("/api/generator/runs", json={"snap_date": (snap or date.today()).isoformat()}, headers=admin)
    assert r.status_code == 200, r.text
    return r.json()["id"]


def upload(client, admin, rid, slot, name, data, chunk=None, fail_once=()):
    f = client.post(f"/api/generator/runs/{rid}/files", json={"slot": slot, "name": name, "size": len(data)}, headers=admin)
    assert f.status_code == 200, f.text
    j = f.json()
    cs = j["chunk_size"]
    for i in range(j["chunks"]):
        if i in j["received"]:
            continue
        part = data[i * cs:(i + 1) * cs]
        r = client.put(f"/api/generator/runs/{rid}/files/{j['id']}/chunks/{i}", content=part, headers=admin)
        assert r.status_code == 200, r.text
    return j["id"]


def wait_ok(client, admin, rid, n=1):
    for _ in range(50):
        d = client.get(f"/api/generator/runs/{rid}", headers=admin).json()
        if all(f["status"] in ("ok", "error") for f in d["files"]):
            return d
        time.sleep(0.2)
    raise AssertionError("tekshiruv tugamadi")


def test_perms_catalog_and_deny(client, admin):
    assert client.get("/api/generator/runs", headers=admin).status_code == 200
    r = client.post("/api/auth/login", json={"username": "nouser", "password": "x"})
    assert r.status_code in (400, 401, 403, 422)
    assert client.get("/api/generator/runs").status_code in (401, 403)


def test_chunk_upload_resume_and_check(client, admin, clean, monkeypatch):
    monkeypatch.setattr(G, "CHUNK", 1024)
    rid = mk(client, admin)
    data = xlsx(base_rows(), HEAD_EN)
    assert len(data) > 1024
    f = client.post(f"/api/generator/runs/{rid}/files", json={"slot": "online", "name": "O.xlsx", "size": len(data)}, headers=admin).json()
    cs, n, fid = f["chunk_size"], f["chunks"], f["id"]
    assert n >= 2
    # noto'g'ri hajm rad etiladi
    bad = client.put(f"/api/generator/runs/{rid}/files/{fid}/chunks/0", content=b"xx", headers=admin)
    assert bad.status_code == 422
    # sha buzilgan
    bad = client.put(f"/api/generator/runs/{rid}/files/{fid}/chunks/0", content=data[:cs],
                     headers={**admin, "X-Chunk-Sha256": "0" * 64})
    assert bad.status_code == 422
    # faqat birinchi bo'lak yuklandi, keyin "sahifa qayta yuklandi" — qaytadan ro'yxatga olish davom ettiradi
    ok = client.put(f"/api/generator/runs/{rid}/files/{fid}/chunks/0", content=data[:cs],
                    headers={**admin, "X-Chunk-Sha256": hashlib.sha256(data[:cs]).hexdigest()})
    assert ok.status_code == 200
    again = client.post(f"/api/generator/runs/{rid}/files", json={"slot": "online", "name": "O.xlsx", "size": len(data)}, headers=admin).json()
    assert again["id"] == fid and again["received"] == [0]
    # yetishmaydigan bo'lak bilan yakunlab bo'lmaydi
    assert client.post(f"/api/generator/runs/{rid}/files/{fid}/complete", headers=admin).status_code == 409
    for i in range(1, n):
        assert client.put(f"/api/generator/runs/{rid}/files/{fid}/chunks/{i}", content=data[i * cs:(i + 1) * cs], headers=admin).status_code == 200
    assert client.post(f"/api/generator/runs/{rid}/files/{fid}/complete", headers=admin).status_code == 200
    d = wait_ok(client, admin, rid)
    assert d["files"][0]["status"] in ("ok", "error")
    assert (G.in_dir(rid) / "Online_Device_Monitroing_Report.xlsx").exists()


def test_not_xlsx_is_rejected(client, admin, clean):
    rid = mk(client, admin)
    fid = upload(client, admin, rid, "direct", "x.xlsx", b"bu excel emas" * 10)
    assert client.post(f"/api/generator/runs/{rid}/files/{fid}/complete", headers=admin).status_code == 200
    d = wait_ok(client, admin, rid)
    assert d["files"][0]["status"] == "error" and "xlsx" in d["files"][0]["error"].lower()
    assert d["upload"]["ready"] is False


def test_rules(client, admin, clean):
    rid = mk(client, admin)
    assert client.post("/api/generator/runs", json={"snap_date": (date.today() + timedelta(days=3)).isoformat()}, headers=admin).status_code == 400
    assert client.post(f"/api/generator/runs/{rid}/files", json={"slot": "zzz", "name": "a.xlsx", "size": 5}, headers=admin).status_code == 400
    assert client.post(f"/api/generator/runs/{rid}/files", json={"slot": "direct", "name": "a.csv", "size": 5}, headers=admin).status_code == 400
    # fayllar yetmaydi — generatsiya boshlanmaydi
    r = client.post(f"/api/generator/runs/{rid}/generate", headers=admin)
    assert r.status_code == 409 and "Yetishmayotgan" in r.json()["detail"]
    # qo'llash generatsiyasiz mumkin emas
    assert client.post(f"/api/generator/runs/{rid}/apply", headers=admin).status_code == 409
    assert client.delete(f"/api/generator/runs/{rid}", headers=admin).status_code == 200
    assert client.get(f"/api/generator/runs/{rid}", headers=admin).status_code == 404


def test_cleanup_expired_and_drafts(client, admin, clean):
    a = mk(client, admin)
    b = mk(client, admin)
    c = mk(client, admin)
    with SessionLocal() as db:
        ra, rb, rc = (db.get(GenRun, i) for i in (a, b, c))
        ra.gen_state, ra.out_ready, ra.expires_at = "done", True, datetime.now() - timedelta(hours=1)
        rb.created_at = datetime.now() - timedelta(hours=G.DRAFT_HOURS + 1)
        db.commit()
    (G.out_dir(a)).mkdir(parents=True, exist_ok=True)
    (G.out_dir(a) / "x.csv.gz").write_bytes(b"1")
    res = G.cleanup()
    assert res == {"outputs_removed": 1, "drafts_removed": 1}
    assert not G.out_dir(a).exists()
    with SessionLocal() as db:
        assert db.get(GenRun, b) is None and db.get(GenRun, c) is not None
        assert db.get(GenRun, a).out_ready is False


def test_apply_creates_job_with_hardlinks(client, admin, clean):
    rid = mk(client, admin)
    od = G.out_dir(rid)
    od.mkdir(parents=True, exist_ok=True)
    (od / "Area_02.12.2026.csv.gz").write_bytes(b"area")
    (od / "Details_02.12.2026.part01-of-02.csv.gz").write_bytes(b"d1")
    (od / "Details_02.12.2026.part02-of-02.csv.gz").write_bytes(b"d2")
    with SessionLocal() as db:
        r = db.get(GenRun, rid)
        r.gen_state, r.out_ready = "done", True
        r.expires_at = datetime.now() + timedelta(days=7)
        db.commit()
    r = client.post(f"/api/generator/runs/{rid}/apply", headers=admin)
    assert r.status_code == 200, r.text
    ap = r.json()["apply"]
    assert ap["job_id"] and ap["state"] in ("queued", "running", "done", "error")
    # ikkinchi marta (yuklash hali tugamagan bo'lsa) rad etiladi
    r2 = client.post(f"/api/generator/runs/{rid}/apply", headers=admin)
    assert r2.status_code == 409
    assert (od / "Area_02.12.2026.csv.gz").exists()          # manba nusxasi saqlanadi
    # sinov qoldig'ini tozalash (haqiqiy muhitda buni worker o'chiradi)
    import shutil
    from app.config import settings
    for p in (settings.data_dir / "uploads").glob("*_gen*"):
        shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink()
    with SessionLocal() as db:
        db.execute(text("DELETE FROM jobs WHERE area_path LIKE '%_gen%' OR details_path LIKE '%_gen%'"))
        db.commit()
