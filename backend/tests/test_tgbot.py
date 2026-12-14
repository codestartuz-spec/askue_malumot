"""Telegram bot: /start (mehmon va xodim), raqam bo'yicha avtomatik bog'lash, tasdiqli parol tiklash, sayt manzili,
qurilmani o'chirish."""
import pytest
from sqlalchemy import text

from app.db import engine
from app.services import reg as R
from app.services import telegram as tg
from app.services import tgbot as B


@pytest.fixture
def calls(monkeypatch):
    out = []
    monkeypatch.setattr(tg, "call", lambda method, params=None, *a, **k: out.append((method, params)) or {})
    return out


def _msgs(sent, cid):
    return [m for c, k, m in sent if c == cid and k == "text"]


def test_bot_start_link_and_password(client, admin, make_user, fake_tg, calls):
    name, h = make_user([])
    with engine.begin() as c:
        c.execute(text("UPDATE users SET phone='+998 90 765 43 21', chat_id=NULL WHERE username=:u"), {"u": name})
        c.execute(text("DELETE FROM tg_users WHERE chat_id='812345'"))
    cid = "812345"
    B.handle_text(cid, "Ali", "/start")
    m = _msgs(fake_tg, cid)
    assert "ASKUE" in m[0] and "Chat ID" in m[-1]
    # boshqa odamning kontakti — rad; o'z raqami — xodimga avtomatik bog'lanadi
    R.bot_contact(cid, {"id": 812345}, {"user_id": 812345, "phone_number": "998907654321"})
    assert "bog'landi" in _msgs(fake_tg, cid)[-1]
    with engine.connect() as c:
        assert c.execute(text("SELECT chat_id FROM users WHERE username=:u"), {"u": name}).scalar() == cid
    B.handle_text(cid, "Ali", "/start")
    assert name in _msgs(fake_tg, cid)[-1]
    B.handle_text(cid, "Ali", B.B_PROFILE)
    assert "Lavozim" in _msgs(fake_tg, cid)[-1]
    # parol: avval tasdiq so'raladi, «Bekor» — hech narsa o'zgarmaydi
    B.handle_text(cid, "Ali", B.B_PW)
    assert "berilsinmi" in _msgs(fake_tg, cid)[-1]
    cq = {"id": "q1", "from": {"id": 812345}, "message": {"message_id": 5, "chat": {"id": 812345, "type": "private"}}}
    tg._handle_callback(cq | {"data": "pw:no"})
    assert client.get("/api/auth/me", headers=h).status_code == 200
    # begona chatdan bosilgan tugma — ishlamaydi
    tg._handle_callback({"id": "q2", "data": "pw:yes", "from": {"id": 999}, "message": cq["message"]})
    assert client.get("/api/auth/me", headers=h).status_code == 200
    tg._handle_callback(cq | {"data": "pw:yes"})
    msg = _msgs(fake_tg, cid)[-1]
    pw = msg.split("Parol: <code>")[1].split("</code>")[0]
    assert client.get("/api/auth/me", headers=h).status_code == 401                 # eski sessiyalar yopildi
    lr = client.post("/api/auth/login", json={"username": name, "password": pw, "device_id": "tgbotdev".ljust(20, "x")})
    assert lr.status_code == 200 and lr.json()["user"]["must_change_pw"]
    assert any(m == "answerCallbackQuery" for m, _p in calls)


def test_bot_phone_unknown_and_duplicate(client, admin, make_user, fake_tg, calls):
    B.handle_text("812399", "Vali", "salom")
    assert "Yordam" in _msgs(fake_tg, "812399")[-1]
    R.bot_contact("812399", {"id": 812399}, {"user_id": 812399, "phone_number": "998900000001"})
    assert "topilmadi" in _msgs(fake_tg, "812399")[-1]
    n1, _ = make_user([])
    n2, _ = make_user([])
    with engine.begin() as c:
        c.execute(text("UPDATE users SET phone='+998900000002', chat_id=NULL WHERE username IN (:a,:b)"), {"a": n1, "b": n2})
    R.bot_contact("812398", {"id": 812398}, {"user_id": 812398, "phone_number": "+998900000002"})
    assert "bir nechta" in _msgs(fake_tg, "812398")[-1]


def test_site_url_and_device_delete(client, admin, make_user):
    assert client.put("/api/telegram/site", json={"url": "http://x.uz"}, headers=admin).status_code == 400
    r = client.put("/api/telegram/site", json={"url": "https://askue.example.uz/"}, headers=admin)
    assert r.status_code == 200 and r.json()["site_url"] == "https://askue.example.uz"
    assert B.site_url() == "https://askue.example.uz"
    assert client.get("/api/telegram", headers=admin).json()["site_url"] == "https://askue.example.uz"
    client.put("/api/telegram/site", json={"url": ""}, headers=admin)
    assert B.site_url() == B.DEFAULT_SITE
    # qurilmani o'chirish: ruxsatsiz — 403; o'zingniki — yo'q; bloklangan — yo'q; boshqasi — sessiyalari yopiladi
    name, h = make_user([])
    mine = next(d for d in client.get("/api/devices", headers=admin).json()["items"] if d["active_user"] == name)
    assert client.delete(f"/api/devices/{mine['id']}", headers=h).status_code == 403
    ua = {"User-Agent": "Mozilla/5.0 DelDevice-Test"}
    cl = type(client)(client.app, base_url="http://localhost")           # alohida brauzer (cookie)
    with cl:
        lr = cl.post("/api/auth/login", json={"username": name, "password": "Passw0rd!", "device_id": "d" * 24}, headers=ua)
        assert lr.status_code == 200
        h2 = {"Authorization": f"Bearer {lr.json()['token']}"}
        dev = next(d for d in client.get("/api/devices", headers=admin).json()["items"] if d["ua"] == ua["User-Agent"])
        own = cl.delete(f"/api/devices/{dev['id']}", headers=h2)
        assert own.status_code == 403
        client.post(f"/api/devices/{dev['id']}/block", json={"blocked": True}, headers=admin)
        assert client.delete(f"/api/devices/{dev['id']}", headers=admin).status_code == 400
        client.post(f"/api/devices/{dev['id']}/block", json={"blocked": False}, headers=admin)
        lr = cl.post("/api/auth/login", json={"username": name, "password": "Passw0rd!", "device_id": "d" * 24}, headers=ua)
        h2 = {"Authorization": f"Bearer {lr.json()['token']}"}
        r = client.delete(f"/api/devices/{dev['id']}", headers=admin)
        assert r.status_code == 200 and r.json()["closed"] == 1
        assert cl.get("/api/auth/me", headers=h2).status_code == 401
    assert all(d["id"] != dev["id"] for d in client.get("/api/devices", headers=admin).json()["items"])
