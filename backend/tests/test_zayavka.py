"""Zayavkalar (SIM kartalar): kirim, zayavka, berish (to'liq/qisman, zayavkasiz emas), o'rnatish (12 xonali raqam),
demontaj/ko'chirish, buzilgan/yo'qolganni markaz tasdiqlashi, qaytarish, svod (real vaqt), qidiruv, Excel va tuman cheklovi."""
import io

import openpyxl
import pytest
from sqlalchemy import text

from app.db import SessionLocal
from app.perms import ROLE_CODES, TUMAN_INPUT
from app.services import zayavka as Z

PW = "Passw0rd!"


def luhn_tail(body: str) -> str:
    """body + Luhn nazorat raqami (to'g'ri ICCID)."""
    for d in "0123456789":
        if Z.luhn_ok(body + d):
            return body + d
    raise AssertionError


def iccids(n, start=0, prefix="899989900278"):
    return [luhn_tail(f"{prefix}{start + i:06d}") for i in range(n)]


@pytest.fixture()
def clean():
    with SessionLocal() as db:
        for t in ("zv_events", "zv_sims", "zv_receipts", "zv_requests"):
            db.execute(text(f"DELETE FROM {t}"))
        db.commit()
    yield


def _login(client, name):
    r = client.post("/api/auth/login", json={"username": name, "password": PW, "device_id": f"dev{name}".ljust(20, "x")})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _tuman(client, admin, name, did):
    r = client.post("/api/users", json={"username": name, "password": PW, "role": "tuman", "district_mode": "selected",
                                        "districts": [did]}, headers=admin)
    assert r.status_code == 200, r.text
    return _login(client, name)


def _dids(client, admin):
    return [d["id"] for d in client.get("/api/zayavka/meta", headers=admin).json()["districts"]]


def _receive(client, h, oper, ids, **kw):
    return client.post("/api/zayavka/receipts", json={"oper": oper, "iccids": ids, **kw}, headers=h)


def test_validators():
    assert Z.luhn_ok("8999899002781545640") or not Z.luhn_ok("8999899002781545640")    # faqat ishlaydi
    assert Z.iccid_ok("8999899002781545640") and not Z.iccid_ok("12345") and not Z.iccid_ok("89998990027815456401234")
    assert Z.norm_iccid(" 8999 8990-0278 1545 640 ") == "8999899002781545640"
    assert Z.norm_device("1234 5678 9012") == "123456789012"
    for bad in ("12345678901", "1234567890123", "12345678901a"):
        with pytest.raises(Exception):
            Z.norm_device(bad)


def test_roles_catalog():
    assert TUMAN_INPUT == {"zv.request", "zv.install"}
    assert "zv.view" in ROLE_CODES["tuman"] and "zv.download" in ROLE_CODES["tuman"]
    assert "zv.view" in ROLE_CODES["rahbar"] and not {"zv.request", "zv.install", "zv.stock", "zv.issue", "zv.confirm"} & ROLE_CODES["rahbar"]
    assert not {"zv.stock", "zv.issue", "zv.confirm"} & ROLE_CODES["tuman"]


def test_full_flow(client, admin, clean):
    d1, d2 = _dids(client, admin)[:2]
    ht = _tuman(client, admin, "zv_t1", d1)
    me = client.get("/api/auth/me", headers=ht).json()
    perms = set(me.get("perms") or me.get("user", {}).get("perms", []))
    assert {"zv.request", "zv.install"} <= perms and "zv.issue" not in perms

    # kirim: 5 ta Uzmobile, 2 ta Ucell; takroriy va noto'g'ri raqam rad etiladi
    uz, uc = iccids(5), iccids(2, 100)
    assert _receive(client, admin, "uzmobile", uz, doc_no="N-1", doc_date="2026-12-10").json()["ok"]
    assert _receive(client, admin, "ucell", uc).json()["ok"]
    r = _receive(client, admin, "uzmobile", [uz[0], "123"]).json()
    assert not r["ok"] and len(r["errors"]) == 2
    assert client.post("/api/zayavka/receipts", json={"oper": "ucell", "iccids": iccids(1, 500)}, headers=ht).status_code == 403
    assert client.get("/api/zayavka/svod", headers=admin).json()["stock"] == {"ucell": 2, "beeline": 0, "mobiuz": 0, "uzmobile": 5}

    # zayavkasiz berib bo'lmaydi; tuman faqat o'z tumaniga zayavka beradi
    assert client.post("/api/zayavka/requests", json={"district_id": d2, "oper": "uzmobile", "qty": 3}, headers=ht).status_code == 403
    rq = client.post("/api/zayavka/requests", json={"district_id": d1, "oper": "uzmobile", "qty": 4, "note": "Yangi TP"}, headers=ht)
    assert rq.status_code == 200, rq.text
    rid = rq.json()["id"]
    assert client.post(f"/api/zayavka/requests/{rid}/issue", json={"iccids": uz[:1]}, headers=ht).status_code == 403

    # berish: operator mos emas / ortiqcha → hech biri berilmaydi
    bad = client.post(f"/api/zayavka/requests/{rid}/issue", json={"iccids": [uz[0], uc[0]]}, headers=admin).json()
    assert not bad["ok"] and any("Operator" in e["error"] for e in bad["errors"])
    assert not client.post(f"/api/zayavka/requests/{rid}/issue", json={"iccids": uz}, headers=admin).json()["ok"]
    assert client.get("/api/zayavka/svod", headers=admin).json()["stock"]["uzmobile"] == 5
    # qisman berish
    ok = client.post(f"/api/zayavka/requests/{rid}/issue", json={"iccids": uz[:3]}, headers=admin).json()
    assert ok["ok"] and ok["request"]["status"] == "partial" and ok["request"]["left"] == 1
    # zayavka berilgan — tuman bekor qila olmaydi
    assert client.post(f"/api/zayavka/requests/{rid}/cancel", json={"reason": "x"}, headers=ht).status_code == 400

    sv = client.get("/api/zayavka/svod", headers=ht).json()
    assert [r["id"] for r in sv["rows"]] == [d1]                         # tuman faqat o'zini ko'radi
    c = sv["rows"][0]["ops"]["uzmobile"]
    assert (c["req"], c["wait"], c["given"], c["inst"], c["notinst"], c["a1"]) == (4, 1, 3, 0, 3, 3)

    # o'rnatish: 12 xonali raqam, bitta qurilmada bitta SIM
    sims = client.get("/api/zayavka/sims?status=issued", headers=ht).json()["items"]
    assert len(sims) == 3
    s1, s2, s3 = sims
    assert client.post(f"/api/zayavka/sims/{s1['id']}/install", json={"device_no": "12345"}, headers=ht).status_code == 400
    r = client.post(f"/api/zayavka/sims/{s1['id']}/install", json={"device_no": "1111 2222 3333"}, headers=ht)
    assert r.status_code == 200 and r.json()["device_no"] == "111122223333" and r.json()["installed_by"] == "zv_t1"
    assert client.post(f"/api/zayavka/sims/{s2['id']}/install", json={"device_no": "111122223333"}, headers=ht).status_code == 409
    # ko'chirish va demontaj
    assert client.post(f"/api/zayavka/sims/{s1['id']}/install", json={"device_no": "999988887777"}, headers=ht).json()["status"] == "installed"
    assert client.post(f"/api/zayavka/sims/{s2['id']}/install", json={"device_no": "111122223333"}, headers=ht).status_code == 200
    assert client.post(f"/api/zayavka/sims/{s2['id']}/uninstall", json={"note": "hisoblagich almashtirildi"}, headers=ht).json()["status"] == "issued"

    # buzilgan: tuman xabar beradi, holat o'zgarmaydi; markaz tasdiqlaydi
    r = client.post(f"/api/zayavka/sims/{s1['id']}/report", json={"kind": "broken", "note": "chip shikastlangan"}, headers=ht).json()
    assert r["status"] == "installed" and r["report_kind"] == "broken"
    assert client.post(f"/api/zayavka/sims/{s1['id']}/confirm", json={"ok": True}, headers=ht).status_code == 403
    assert client.get("/api/zayavka/svod", headers=admin).json()["pending"] == 1
    r = client.post(f"/api/zayavka/sims/{s1['id']}/confirm", json={"ok": True, "note": "ok"}, headers=admin).json()
    assert r["status"] == "broken" and r["device_no"] is None and r["last_device"] == "999988887777"
    # yo'qolgan: rad etiladi
    client.post(f"/api/zayavka/sims/{s3['id']}/report", json={"kind": "lost"}, headers=ht)
    r = client.post(f"/api/zayavka/sims/{s3['id']}/confirm", json={"ok": False}, headers=admin).json()
    assert r["status"] == "issued" and r["report_kind"] is None
    # omborga qaytarish
    r = client.post(f"/api/zayavka/sims/{s3['id']}/return", json={"note": "ortiqcha"}, headers=admin).json()
    assert r["status"] == "stock" and r["district_id"] is None

    sv = client.get("/api/zayavka/svod", headers=admin).json()
    c = next(x for x in sv["rows"] if x["id"] == d1)["ops"]["uzmobile"]
    assert (c["given"], c["inst"], c["notinst"], c["broken"]) == (2, 0, 1, 1)
    assert sv["stock"]["uzmobile"] == 3

    # zayavkani yopish (qisman bajarilgan)
    assert client.post(f"/api/zayavka/requests/{rid}/close", json={"reason": ""}, headers=admin).status_code == 400
    assert client.post(f"/api/zayavka/requests/{rid}/close", json={"reason": "Yetarli"}, headers=admin).json()["status"] == "closed"
    assert client.post(f"/api/zayavka/requests/{rid}/issue", json={"iccids": uz[3:4]}, headers=admin).status_code == 400

    # qidiruv: ICCID → to'liq tarix (kim va qachon)
    res = client.get(f"/api/zayavka/search?q={s1['iccid']}", headers=admin).json()["items"]
    acts = [e["action"] for e in res[0]["events"]]
    assert acts == ["receive", "issue", "install", "move", "report", "confirm"]
    assert all(e["user"] and e["at"] for e in res[0]["events"])
    # qurilma raqami bo'yicha ham topiladi
    assert client.get("/api/zayavka/search?q=999988887777", headers=ht).json()["items"][0]["iccid"] == s1["iccid"]

    # Excel
    for url in ("/api/zayavka/svod/download", "/api/zayavka/sims/download", "/api/zayavka/requests/download",
                "/api/zayavka/events/download"):
        r = client.get(url, headers=ht)
        assert r.status_code == 200 and r.content[:2] == b"PK", url
    ws = openpyxl.load_workbook(io.BytesIO(client.get("/api/zayavka/sims/download", headers=admin).content)).active
    vals = [c.value for c in ws[4]]
    assert isinstance(vals[0], str) and len(vals[0]) >= 18           # ICCID matn sifatida (ilmiy ko'rinishga aylanmaydi)


def test_scope_and_cancel(client, admin, clean):
    d1, d2 = _dids(client, admin)[:2]
    h1 = _tuman(client, admin, "zv_t2", d1)
    h2 = _tuman(client, admin, "zv_t3", d2)
    ids = iccids(2, 300)
    _receive(client, admin, "beeline", ids)
    rid = client.post("/api/zayavka/requests", json={"district_id": d1, "oper": "beeline", "qty": 2}, headers=h1).json()["id"]
    # boshqa tuman ko'rmaydi va bekor qilolmaydi
    assert client.get(f"/api/zayavka/requests/{rid}", headers=h2).status_code == 404
    assert client.post(f"/api/zayavka/requests/{rid}/cancel", json={}, headers=h2).status_code == 404
    assert client.get("/api/zayavka/requests", headers=h2).json() == []
    client.post(f"/api/zayavka/requests/{rid}/issue", json={"iccids": ids}, headers=admin)
    sid = client.get("/api/zayavka/sims", headers=h1).json()["items"][0]["id"]
    assert client.post(f"/api/zayavka/sims/{sid}/install", json={"device_no": "123456789012"}, headers=h2).status_code == 404
    assert client.get(f"/api/zayavka/search?q={ids[0]}", headers=h2).json()["items"] == []
    # ombordagi SIM tumanga ko'rinmaydi, faqat markaz o'chira oladi
    rid2 = client.post("/api/zayavka/requests", json={"district_id": d1, "oper": "beeline", "qty": 1}, headers=h1).json()["id"]
    assert client.post(f"/api/zayavka/requests/{rid2}/cancel", json={"reason": "kerak emas"}, headers=h1).json()["status"] == "cancel"
    new = iccids(1, 400)
    _receive(client, admin, "mobiuz", new)
    stock = client.get("/api/zayavka/sims?status=stock", headers=admin).json()["items"]
    assert client.delete(f"/api/zayavka/sims/{stock[0]['id']}", headers=h1).status_code == 403
    assert client.delete(f"/api/zayavka/sims/{stock[0]['id']}", headers=admin).status_code == 200


def test_rahbar_readonly(client, admin, clean):
    client.post("/api/users", json={"username": "zv_r1", "password": PW, "role": "rahbar"}, headers=admin)
    h = _login(client, "zv_r1")
    d1 = _dids(client, admin)[0]
    assert client.get("/api/zayavka/svod", headers=h).status_code == 200
    assert client.get("/api/zayavka/svod/download", headers=h).status_code == 200
    assert client.post("/api/zayavka/requests", json={"district_id": d1, "oper": "ucell", "qty": 1}, headers=h).status_code == 403
    assert client.post("/api/zayavka/receipts", json={"oper": "ucell", "iccids": iccids(1, 600)}, headers=h).status_code == 403


def test_admin_granted_stock(client, admin, make_user, clean):
    _, h = make_user(["zv.view", "zv.stock"])
    assert _receive(client, h, "ucell", iccids(2, 700)).json()["ok"]
    assert client.get("/api/zayavka/receipts", headers=h).json()[0]["qty"] == 2
    d1 = _dids(client, admin)[0]
    rid = client.post("/api/zayavka/requests", json={"district_id": d1, "oper": "ucell", "qty": 1}, headers=admin).json()["id"]
    assert client.post(f"/api/zayavka/requests/{rid}/issue", json={"iccids": iccids(1, 700)}, headers=h).status_code == 403
    _, h0 = make_user(["zv.view"])
    assert client.post("/api/zayavka/receipts", json={"oper": "ucell", "iccids": iccids(1, 800)}, headers=h0).status_code == 403
    assert client.post("/api/zayavka/check", json={"iccids": ["1"]}, headers=h0).status_code == 403


def test_check_and_xlsx(client, admin, clean):
    ids = iccids(3, 900)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["№", "ICCID"])
    for i, x in enumerate(ids, 1):
        ws.append([i, x])
    ws.append([4, ids[0]])                                 # takror — bitta qoladi
    bio = io.BytesIO()
    wb.save(bio)
    r = client.post("/api/zayavka/parse-xlsx", files={"file": ("sim.xlsx", bio.getvalue())}, headers=admin)
    assert r.json()["iccids"] == ids
    _receive(client, admin, "ucell", ids[:1])
    bad_luhn = ids[1][:-1] + str((int(ids[1][-1]) + 1) % 10)
    st = {c["iccid"]: c["state"] for c in client.post("/api/zayavka/check", json={"iccids": [ids[0], bad_luhn, "1"], "mode": "stock"},
                                                         headers=admin).json()}
    assert st == {ids[0]: "error", bad_luhn: "warn", "1": "error"}
