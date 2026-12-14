"""Mehmon roli: faqat ko'rish (yuklab olish / Telegram / asl PDF yo'q), shartlarga rozilik, parolni o'zgartira olmaydi,
muddat tugagach avtomatik bloklanadi va sadmin muddatni uzaytiradi."""
import os
from datetime import date, datetime, timedelta

from sqlalchemy import text

from app.db import engine
from app.perms import GUEST_ALLOWED
from tests.conftest import login

PW = "Mehm0n!pass"


def _mk(client, admin, n, days=5, **kw):
    name = f"meh{n}_{os.getpid()}"
    body = {"username": name, "password": PW, "full_name": "Mehmon", "role": "mehmon",
            "expires": (date.today() + timedelta(days=days)).isoformat(), **kw}
    return name, client.post("/api/users", json=body, headers=admin)


def _login(client, name):
    r = login(client, name, PW, device=f"dv{name}".ljust(20, "x"))
    return r, ({"Authorization": f"Bearer {r.json()['token']}"} if r.status_code == 200 else None)


def test_guest_view_only_and_password(client, admin, make_user):
    name, r = _mk(client, admin, 1, perm_add=["report.download", "telegram.send"])
    assert r.status_code == 200, r.text
    u = r.json()
    assert u["role"] == "mehmon" and set(u["perms"]) == GUEST_ALLOWED and u["expires_at"] and not u["expired"]
    _, r2 = _mk(client, admin, 2, expires="")
    assert r2.status_code == 400
    lr, h = _login(client, name)
    assert lr.status_code == 200
    me = client.get("/api/auth/me", headers=h).json()
    assert "report.download" not in me["perms"] and "map.view" in me["perms"]
    for url in ("/api/nation/download?fmt=xlsx", "/api/republic/download?fmt=pdf", "/api/ag/download",
                "/api/drill/tr?metric=online&export=true", "/api/drill/meters?metric=m_total&export=true",
                "/api/nation/1/file"):
        assert client.get(url, headers=h).status_code == 403, url
    assert client.post("/api/nation/send", json={}, headers=h).status_code in (403, 422)
    assert client.get("/api/nation/compare", headers=h).status_code in (200, 400, 404)
    # parolni faqat sadmin o'zgartiradi
    r = client.post("/api/auth/change-password", json={"old_password": PW, "new_password": "Yangi123!"}, headers=h)
    assert r.status_code == 403
    assert client.post("/api/auth/forgot", json={"username": name}).status_code == 403
    # users.manage li admin mehmonni ocholmaydi va ko'rmaydi
    _, ah = make_user(["users.manage", "view.konsentrator"])
    assert client.post("/api/users", json={"username": f"x{name}", "password": PW, "role": "mehmon",
                                           "expires": date.today().isoformat()}, headers=ah).status_code == 403
    assert name not in [x["username"] for x in client.get("/api/users", headers=ah).json()]


def test_guest_terms_and_expiry(client, admin):
    name, r = _mk(client, admin, 3)
    uid = r.json()["id"]
    with engine.begin() as c:
        c.execute(text("INSERT INTO terms_versions (version,title,body,minor,note,created_by,created_at) "
                       "VALUES (1,'Shartlar','Matn',0,'','t',:n)"), {"n": datetime.now()})
    _, h = _login(client, name)
    assert client.get("/api/auth/me", headers=h).json()["terms_pending"] is True
    r = client.get("/api/nation/compare", headers=h)
    assert r.status_code == 403 and "SHARTLAR" in r.json()["detail"]
    assert client.post("/api/auth/terms/accept", json={"version": 1, "agree": True}, headers=h).status_code == 200
    assert client.get("/api/nation/compare", headers=h).status_code in (200, 400, 404)
    # muddat tugadi -> sessiya yopiladi, kirish rad etiladi
    with engine.begin() as c:
        c.execute(text("UPDATE users SET expires_at=:t WHERE id=:i"), {"t": datetime.now() - timedelta(minutes=1), "i": uid})
    r = client.get("/api/auth/me", headers=h)
    assert r.status_code == 401 and "muddati tugagan" in r.json()["detail"]
    lr, _ = _login(client, name)
    assert lr.status_code == 403 and "muddati tugagan" in lr.json()["detail"]
    assert client.get("/api/users", headers=admin).json() and \
        next(x for x in client.get("/api/users", headers=admin).json() if x["id"] == uid)["expired"] is True
    # sadmin muddatni uzaytiradi
    bad = client.patch(f"/api/users/{uid}", json={"expires": (date.today() - timedelta(days=1)).isoformat()}, headers=admin)
    assert bad.status_code == 400
    ok = client.patch(f"/api/users/{uid}", json={"expires": (date.today() + timedelta(days=30)).isoformat()}, headers=admin)
    assert ok.status_code == 200 and ok.json()["expired"] is False
    lr, _ = _login(client, name)
    assert lr.status_code == 200
    with engine.connect() as c:
        acts = [a for (a,) in c.execute(text("SELECT action FROM audit WHERE username=:u"), {"u": name})]
    assert "mehmon_muddat" in acts
