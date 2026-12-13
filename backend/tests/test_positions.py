"""Lavozimlar: tizim/bo'lim lavozimlari, umumiy ruxsatlar, alohida istisno, tuman doirasi va ruxsatlar jurnali."""
from app.perms import TUMAN_ALLOWED, default_codes

PW = "Passw0rd!"


def _login(client, name):
    r = client.post("/api/auth/login", json={"username": name, "password": PW, "device_id": f"dev{name}".ljust(20, "x")})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}, r.json()["user"]


def _pos(client, admin, key=None, name=None):
    items = client.get("/api/positions", headers=admin).json()["items"]
    return next(p for p in items if (key and p["key"] == key) or (name and p["name"] == name))


def test_seeded_positions(client, admin):
    d = client.get("/api/positions", headers=admin).json()
    keys = {p["key"]: p for p in d["items"]}
    assert {"rahbar", "tuman", "muhandis", "askue", "ork", "noqonuniy"} <= set(keys)
    assert set(keys["rahbar"]["perms"]) == default_codes("rahbar")
    assert keys["askue"]["perms"] == [] and keys["askue"]["kind"] == "bolim" and keys["tuman"]["scope"] == "tuman"
    assert keys["askue"]["new"] == []
    assert set(d["tuman_allowed"]) == TUMAN_ALLOWED


def test_bolim_position_flow(client, admin):
    r = client.post("/api/positions", json={"name": "Test bo'limi"}, headers=admin)
    assert r.status_code == 200, r.text
    p = r.json()
    r = client.post("/api/users", json={"username": "bolim_x1", "password": PW, "role": "bolim"}, headers=admin)
    assert r.status_code == 400                                         # lavozim tanlanmagan
    u = client.post("/api/users", json={"username": "bolim_x1", "password": PW, "role": "bolim", "position_id": p["id"],
                                        "full_name": "Bo'lim Xodim"}, headers=admin).json()
    assert u["position_name"] == "Test bo'limi" and u["perms"] == []
    pv = client.post(f"/api/positions/{p['id']}/preview", json={"perms": ["loss.edit"]}, headers=admin).json()
    assert set(pv["added"]) == {"loss.edit", "loss.add", "loss.view"} and pv["users"] == 1     # bog'liqlar bilan
    r = client.patch(f"/api/positions/{p['id']}", json={"perms": ["loss.edit"]}, headers=admin)
    assert r.status_code == 200 and r.json()["users"] == 1
    h, me = _login(client, "bolim_x1")
    assert set(me["perms"]) == {"loss.edit", "loss.add", "loss.view"}
    # alohida istisno: + loss.download, − loss.edit
    r = client.patch(f"/api/users/{u['id']}", json={"perm_add": ["loss.download", "loss.view"], "perm_del": ["loss.edit"]},
                     headers=admin)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["perm_add"] == ["loss.download"] and j["perm_del"] == ["loss.edit"]          # lavozimdagisi qo'shilmaydi
    assert set(j["perms"]) == {"loss.add", "loss.view", "loss.download"}
    # o'chirish: xodim bor — mumkin emas
    assert client.delete(f"/api/positions/{p['id']}", headers=admin).status_code == 400
    # jurnal
    log = client.get("/api/positions/log", headers=admin).json()
    acts = {(x["target"], x["action"]) for x in log["items"]}
    assert {("position", "create"), ("position", "perms"), ("user", "role"), ("user", "exception")} <= acts
    ul = client.get(f"/api/users/{u['id']}/permlog", headers=admin).json()
    assert ul["total"] >= 2
    x = client.get("/api/positions/log?export=true", headers=admin)
    assert x.status_code == 200 and x.content[:2] == b"PK"
    client.delete(f"/api/users/{u['id']}", headers=admin)
    assert client.delete(f"/api/positions/{p['id']}", headers=admin).status_code == 200
    assert client.delete(f"/api/positions/{_pos(client, admin, 'rahbar')['id']}", headers=admin).status_code == 400


def test_tuman_scope_and_sadmin_only(client, admin, make_user):
    t = _pos(client, admin, "muhandis")
    r = client.patch(f"/api/positions/{t['id']}", json={"perms": t["perms"] + ["telegram.send", "data.upload", "loss.history"]},
                     headers=admin)
    assert r.status_code == 200
    got = set(r.json()["perms"])
    assert "telegram.send" not in got and "data.upload" not in got and "loss.history" in got     # tuman doirasi
    client.patch(f"/api/positions/{t['id']}", json={"perms": t["perms"]}, headers=admin)
    _n, h = make_user(["users.manage"])
    assert client.get("/api/positions", headers=h).status_code == 200
    assert client.patch(f"/api/positions/{t['id']}", json={"perms": []}, headers=h).status_code == 403
    assert client.post("/api/positions", json={"name": "X bo'lim"}, headers=h).status_code == 403
    assert client.get("/api/positions/log", headers=h).status_code == 403


def test_new_codes_not_auto_granted(client, admin):
    from sqlalchemy import text
    from app.db import engine
    p = _pos(client, admin, "ork")
    with engine.begin() as cn:
        cn.execute(text("UPDATE positions SET seen='[]' WHERE id=:i"), {"i": p["id"]})
    p2 = _pos(client, admin, "ork")
    assert len(p2["new"]) > 50 and p2["perms"] == []
    client.patch(f"/api/positions/{p['id']}", json={"perms": []}, headers=admin)
    assert _pos(client, admin, "ork")["new"] == []
