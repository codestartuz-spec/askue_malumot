"""Rollar (Sadmin/Admin/Rahbar/Tuman rahbari), markaziy «Tumanlar» va tuman bo'yicha cheklash."""
import pytest
from sqlalchemy import text

from app.db import engine
from app.perms import MODULES, PERM_CODES, ROLE_CODES, validate_catalog

PW = "Passw0rd!"


def _login(client, name):
    r = client.post("/api/auth/login", json={"username": name, "password": PW, "device_id": f"dev{name}".ljust(20, "x")})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}, r.json()["user"]


def _new(client, admin, name, role, **kw):
    r = client.post("/api/users", json={"username": name, "password": PW, "role": role, **kw}, headers=admin)
    assert r.status_code == 200, r.text
    return r.json()


def _did(client, admin, coato):
    items = client.get("/api/districts", headers=admin).json()["items"]
    return next(d["id"] for d in items if any(k["source"] == "coato" and k["key"] == coato for k in d["keys"]))


def test_catalog_complete():
    assert validate_catalog() == []
    levels = [c for m in MODULES for lv in ("view", "download", "full", "manage") for c in m.get(lv, [])]
    assert sorted(levels) == sorted(PERM_CODES) and len(levels) == len(set(levels))     # har ruxsat bitta modulda


def test_role_permission_sets():
    r, t = ROLE_CODES["rahbar"], ROLE_CODES["tuman"]
    assert "dynamics.compare" in r and "report.download" in r and "loss.view" in r
    for bad in ("data.upload", "data.delete", "brigade.edit", "telegram.send", "users.manage", "districts.manage", "loss.settings"):
        assert bad not in r and bad not in t, bad
    assert t < r                                       # tuman rahbari — rahbarning qismi
    assert not any(c.startswith(("daily.", "republic.", "nation.", "ag.", "telegram.")) for c in t)
    assert "agq.view" in t and "agq.original" not in t and "agq.original" in r


def test_roles_in_user_out(client, admin):
    _new(client, admin, "rl_rahbar", "rahbar")
    h, u = _login(client, "rl_rahbar")
    assert u["role"] == "rahbar" and set(u["perms"]) == set(ROLE_CODES["rahbar"]) and u["own_perms"] == []
    assert client.post("/api/uploads/cas", headers=h).status_code in (403, 404, 405, 422)


def test_admin_delegation(client, admin):
    # sadmin admin yaratadi va unga faqat users.manage beradi
    _new(client, admin, "rl_adm", "admin", perms=sorted(ROLE_CODES["rahbar"]) + ["users.manage"])
    h, _ = _login(client, "rl_adm")
    # admin: rahbar / tuman yaratishi mumkin, admin yaratolmaydi
    assert client.post("/api/users", json={"username": "rl_x1", "password": PW, "role": "rahbar"}, headers=h).status_code == 200
    assert client.post("/api/users", json={"username": "rl_x2", "password": PW, "role": "admin"}, headers=h).status_code == 403
    # ro'yxatda faqat rahbar/tuman rollari ko'rinadi (sadmin va adminlar yashirin)
    names = {u["username"] for u in client.get("/api/users", headers=h).json()}
    assert "rl_x1" in names and "rl_adm" not in names and "sadmin" not in names
    # boshqa adminga / sadminga tegolmaydi
    uid = next(u["id"] for u in client.get("/api/users", headers=admin).json() if u["username"] == "rl_adm")
    assert client.patch(f"/api/users/{uid}", json={"is_active": False}, headers=h).status_code in (400, 404)
    assert client.delete(f"/api/users/{uid}", headers=h).status_code == 404
    sid = next(u["id"] for u in client.get("/api/users", headers=admin).json() if u["is_super"])
    assert client.patch(f"/api/users/{sid}", json={"full_name": "x"}, headers=h).status_code == 404
    # o'zida yo'q ruxsatni bera olmaydi: faqat users.manage li admin Rahbar/Tuman yarata olmaydi
    _new(client, admin, "rl_poor", "admin", perms=["users.manage"])
    hq, _ = _login(client, "rl_poor")
    assert client.post("/api/users", json={"username": "rl_x3", "password": PW, "role": "rahbar"}, headers=hq).status_code == 403
    assert client.post("/api/users", json={"username": "rl_x4", "password": PW, "role": "tuman"}, headers=hq).status_code == 403
    # users.manage olib tashlansa — bo'lim yopiladi
    assert client.patch(f"/api/users/{uid}", json={"perms": ["dynamics.compare"]}, headers=admin).status_code == 200
    assert client.get("/api/users", headers=h).status_code == 403
    # ruxsatsiz admin
    _new(client, admin, "rl_plain", "admin", perms=["dynamics.compare"])
    hp, _ = _login(client, "rl_plain")
    assert client.get("/api/users", headers=hp).status_code == 403
    assert client.get("/api/districts", headers=hp).status_code == 403


def test_districts_crud_and_keys(client, admin):
    r = client.post("/api/districts", json={"name": "Yangi tuman"}, headers=admin)
    assert r.status_code == 200
    did = r.json()["id"]
    assert client.post("/api/districts", json={"name": "yangi tuman"}, headers=admin).status_code == 400
    assert client.put(f"/api/districts/{did}/keys", json={"keys": [{"source": "nom", "key": "Yangi ETK"},
                                                                 {"source": "zzz", "key": "1"}]}, headers=admin).status_code == 400
    assert client.put(f"/api/districts/{did}/keys", json={"keys": [{"source": "nom", "key": "Yangi ETK"}]}, headers=admin).status_code == 200
    d = next(x for x in client.get("/api/districts", headers=admin).json()["items"] if x["id"] == did)
    assert d["keys"] == [{"source": "nom", "key": "yangi etk"}]
    assert "nom" in client.get("/api/districts/sources", headers=admin).json()
    _new(client, admin, "rl_t_del", "tuman", district_mode="selected", districts=[did])
    r = client.delete(f"/api/districts/{did}", headers=admin)
    assert r.status_code == 200 and r.json()["users"] == 1
    # tuman o'chirildi → xodimda tuman qolmadi (hech narsa ko'rinmaydi)
    u = next(x for x in client.get("/api/users", headers=admin).json() if x["username"] == "rl_t_del")
    assert u["districts"] == [] and u["district_mode"] == "selected"


@pytest.fixture
def esps2():
    with engine.begin() as c:
        c.execute(text("DELETE FROM esps WHERE name IN ('Baxoriston ETK','Yakkabog\\' TETK')"))
        c.execute(text("INSERT INTO esps (name, code, label, sort) VALUES ('Baxoriston ETK','','Baxoriston',1),('Yakkabog\\' TETK','','Yakkabog',2)"))
        ids = [r[0] for r in c.execute(text("SELECT id FROM esps WHERE name IN ('Baxoriston ETK','Yakkabog\\' TETK') ORDER BY sort"))]
    yield ids


def test_tuman_scope_cas(client, admin, esps2):
    a, b = esps2
    did = _did(client, admin, "10233")                       # Baxoriston
    _new(client, admin, "rl_t1", "tuman", district_mode="selected", districts=[did])
    h, u = _login(client, "rl_t1")
    assert "data.upload" not in u["perms"] and u["districts"] == [did]
    boot = client.get("/api/meta/bootstrap", headers=h).json()
    assert [e["id"] for e in boot["esps"]] == [a]
    assert client.get(f"/api/dynamics?table=konsentrator&esp_id={a}", headers=h).status_code == 200
    assert client.get(f"/api/dynamics?table=konsentrator&esp_id={b}", headers=h).status_code == 403
    assert client.get("/api/brigades", headers=h).status_code == 200
    assert {x["esp_id"] for x in client.get("/api/brigades", headers=h).json()["items"]} <= {a}
    assert client.get(f"/api/brigades/trs?esp_id={b}", headers=h).status_code == 403
    assert client.post("/api/brigades", json={"esp_id": a, "name": "x"}, headers=h).status_code == 403
    # sadmin hammasini ko'radi
    assert {e["id"] for e in client.get("/api/meta/bootstrap", headers=admin).json()["esps"]} >= {a, b}
    # «hamma tuman» rejimi
    uid = next(x["id"] for x in client.get("/api/users", headers=admin).json() if x["username"] == "rl_t1")
    assert client.patch(f"/api/users/{uid}", json={"district_mode": "all"}, headers=admin).status_code == 200
    assert client.get(f"/api/dynamics?table=konsentrator&esp_id={b}", headers=h).status_code == 200


def test_tuman_no_restricted_modules(client, admin):
    did = _did(client, admin, "10233")
    _new(client, admin, "rl_t2", "tuman", district_mode="selected", districts=[did])
    h, _ = _login(client, "rl_t2")
    for url in ("/api/daily", "/api/users", "/api/districts"):
        assert client.get(url, headers=h).status_code in (403, 404), url
    # Dinamika, R-Dinamika va R-AG — tuman xodimlari Rahbar kabi ko'radi (ma'lumot yo'q — 400, lekin 403 emas)
    for url in ("/api/republic/compare", "/api/ag/compare", "/api/nation/compare", "/api/agq/compare"):
        assert client.get(url, headers=h).status_code not in (401, 403), url
    assert client.get("/api/loss/meta", headers=h).status_code == 200
    ds = [d["key"] for d in client.get("/api/loss/meta", headers=h).json()["districts"]]
    assert ds == ["d01"]                                      # faqat o'z tumani
    assert client.get("/api/loss/district/d17", headers=h).status_code == 403
    assert client.get("/api/akt/meta", headers=h).json()["scope"] == ["10233"]


def test_validations(client, admin):
    assert client.post("/api/users", json={"username": "rl_bad", "password": PW, "role": "zzz"}, headers=admin).status_code == 400
    r = client.post("/api/users", json={"username": "rl_fix", "password": PW, "role": "rahbar", "perms": ["data.delete"]}, headers=admin)
    assert r.status_code == 200 and r.json()["own_perms"] == []          # rahbar ruxsatlari rol bilan belgilanadi
    assert "data.delete" not in r.json()["perms"]


def test_user_detail_and_audit(client, admin):
    _new(client, admin, "rl_det", "rahbar")
    uid = next(x["id"] for x in client.get("/api/users", headers=admin).json() if x["username"] == "rl_det")
    h, _ = _login(client, "rl_det")                                   # kirish jurnalga yoziladi
    d = client.get(f"/api/users/{uid}", headers=admin).json()
    assert d["username"] == "rl_det" and d["role"] == "rahbar"
    a = client.get(f"/api/users/{uid}/audit", headers=admin).json()
    assert a["total"] >= 1 and "kirish" in a["actions"] and all("detail" in r for r in a["items"])
    assert client.get(f"/api/users/{uid}/audit?action=yo_q", headers=admin).json()["total"] == 0
    assert client.get(f"/api/users/{uid}", headers=h).status_code == 403                   # rahbarda users.manage yo'q
    assert client.get("/api/users/999999", headers=admin).status_code == 404
