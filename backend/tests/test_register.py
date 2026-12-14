"""Ro'yxatdan o'tish arizasi: Telegram'da raqamni tasdiqlash, ariza, tasdiqlash/rad etish, vaqtinchalik parol,
foydalanish shartlari (versiya, qayta tasdiqlash, jurnal), Tuman muhandisi roli va bot guruhlari."""
import re
from datetime import datetime, timedelta

import pytest
from sqlalchemy import text

from app.db import engine
from app.services import reg as R

PH = "+998901112233"


@pytest.fixture
def bot():
    with engine.begin() as c:
        for k, v in (("tg_bot_username", "askue_test_bot"), ("tg_token", "x")):
            c.execute(text("INSERT INTO kv (k, v) VALUES (:k,:v) ON DUPLICATE KEY UPDATE v=VALUES(v)"), {"k": k, "v": v})
        c.execute(text("DELETE FROM terms_versions"))
        c.execute(text("INSERT INTO terms_versions (version,title,body,minor,note,created_by,created_at) "
                       "VALUES (1,'Shartlar',:b,0,'','t',:n)"), {"b": "Qoidalar matni. " * 10, "n": datetime.now()})
    yield
    with engine.begin() as c:
        c.execute(text("DELETE FROM terms_versions"))


def _did(client, admin, coato):
    items = client.get("/api/districts", headers=admin).json()["items"]
    return next(d["id"] for d in items if any(k["source"] == "coato" and k["key"] == coato for k in d["keys"]))


def _code(sent, cid):
    """Bot shu chatga yuborgan oxirgi tasdiqlash kodi."""
    msg = [m for c, k, m in sent if c == cid and k == "text" and "Tasdiqlash kodi" in m][-1]
    return re.search(r"<code>(\d{5})</code>", msg).group(1)


def _verify(client, phone, cid, tg_phone=None, uid=None, sent=None, enter=True):
    r = client.post("/api/reg/verify", json={"phone": phone})
    assert r.status_code == 200, r.text
    tok = r.json()["token"]
    assert r.json()["link"].endswith(f"?start=reg_{tok}")
    if not r.json()["direct"]:
        assert client.get(f"/api/reg/verify/{tok}").json()["state"] == "wait"
        frm = {"id": uid or int(cid), "first_name": "Ali"}
        R.bot_start(cid, frm, tok)
        assert client.get(f"/api/reg/verify/{tok}").json()["state"] == "opened"
        R.bot_contact(cid, frm, {"user_id": frm["id"], "phone_number": (tg_phone or phone).lstrip("+")})
    st = client.get(f"/api/reg/verify/{tok}").json()
    if enter and st["state"] == "code" and sent is not None:
        r = client.post(f"/api/reg/verify/{tok}/code", json={"code": _code(sent, cid)})
        assert r.status_code == 200 and r.json()["state"] == "ok", r.text
    return tok


def _apply(client, tok, did, **kw):
    body = {"token": tok, "full_name": "Aliyev Vali Karimovich", "tabel": "10301", "role": "tuman", "district_id": did,
            "phone": PH, "terms_version": 1, "agree": True} | kw
    return client.post("/api/reg/apply", json=body)


def test_registration_flow(client, admin, make_user, fake_tg, bot):
    did = _did(client, admin, "10233")
    # telefon mos kelmasa — tasdiqlanmaydi
    tok = _verify(client, PH, "700001", tg_phone="+998909999999", sent=fake_tg)
    st = client.get(f"/api/reg/verify/{tok}").json()
    assert st["state"] == "mismatch" and "99" in st["tg_phone"]
    assert _apply(client, tok, did).status_code == 400
    # boshqa odamning kontakti qabul qilinmaydi
    tok = _verify(client, PH, "700001", uid=1)
    R.bot_contact("700001", {"id": 700001}, {"user_id": 5, "phone_number": PH})
    # o'z raqami — bot 5 xonali kod yuboradi; noto'g'ri kod — urinish kamayadi
    tok = _verify(client, PH, "700001", sent=fake_tg, enter=False)
    st = client.get(f"/api/reg/verify/{tok}").json()
    assert st["state"] == "code" and st["tries_left"] == 5 and st["resend_in"] > 0
    good = _code(fake_tg, "700001")
    bad = "00000" if good != "00000" else "11111"
    r = client.post(f"/api/reg/verify/{tok}/code", json={"code": bad})
    assert r.status_code == 400 and "4 ta urinish" in r.text
    assert client.post(f"/api/reg/verify/{tok}/resend").status_code == 429                    # 60 soniya o'tmagan
    r = client.post(f"/api/reg/verify/{tok}/code", json={"code": good})
    assert r.status_code == 200 and r.json()["state"] == "ok"
    assert any(c == "700001" and "tasdiqlandi" in m for c, k, m in fake_tg)
    assert _apply(client, tok, did, agree=False).status_code == 400              # «Tanishdim»siz — qabul qilinmaydi
    assert _apply(client, tok, did, phone="+998901112244").status_code == 400    # raqam o'zgargan
    r = _apply(client, tok, did)
    assert r.status_code == 200, r.text
    aid = r.json()["id"]
    # takroriy ariza (shu telefon / tabel) — qabul qilinmaydi
    assert client.post("/api/reg/verify", json={"phone": PH}).status_code == 400
    tok2 = _verify(client, "+998901112255", "700002", sent=fake_tg)
    assert _apply(client, tok2, did, phone="+998901112255").status_code == 400    # tabel band
    # Arizalar: ruxsatsiz — 403; users.apply li admin — hammasini ko'radi
    _n, h0 = make_user(["zv.view"])
    assert client.get("/api/reg/apps", headers=h0).status_code == 403
    _n, ha = make_user(["users.apply"])
    lst = client.get("/api/reg/apps?status=new", headers=ha).json()
    assert lst["counts"]["new"] == 1 and lst["items"][0]["district_id"] == did
    # tahrirlash: F.I.Sh. va tabel to'g'rilanadi, tarix saqlanadi; band tabel — rad etiladi; ruxsatsiz — 403
    a0 = lst["items"][0]
    body = {"full_name": a0["full_name"], "tabel": a0["tabel"], "role": a0["role"], "district_id": did}
    assert client.put(f"/api/reg/apps/{aid}", json=body, headers=h0).status_code == 403
    assert client.put(f"/api/reg/apps/{aid}", json=body, headers=ha).status_code == 400          # o'zgarish yo'q
    assert client.put(f"/api/reg/apps/{aid}", json={**body, "full_name": "Ali"}, headers=ha).status_code == 400
    r = client.put(f"/api/reg/apps/{aid}", json={**body, "full_name": "  Aliyev   Valijon  Karimovich ", "tabel": "10399"}, headers=ha)
    assert r.status_code == 200, r.text
    e = r.json()["app"]
    assert e["full_name"] == "Aliyev Valijon Karimovich" and e["tabel"] == "10399"
    assert [c["field"] for c in e["edits"][0]["changes"]] == ["F.I.Sh.", "Tabel raqami"] and e["edits"][0]["by"]
    r = client.put(f"/api/reg/apps/{aid}", json={**body, "full_name": "Aliyev Vali Karimovich", "tabel": "10301"}, headers=ha)
    assert r.status_code == 200 and len(r.json()["app"]["edits"]) == 2
    # tasdiqlash: lavozim muhandisga o'zgartirildi; login = tabel + bosh harflar, parol 8 belgi, botga yuboriladi
    fake_tg.clear()
    r = client.post(f"/api/reg/apps/{aid}/approve", json={"role": "muhandis"}, headers=ha)
    assert r.status_code == 200, r.text
    app = r.json()["app"]
    assert app["status"] == "approved" and app["username"] == "10301_avk" and app["role"] == "muhandis"
    assert r.json()["password"] == ""                                                  # bot orqali yuborildi
    msg = next(m for c, k, m in fake_tg if c == "700001")
    pw = msg.split("Parol: <code>")[1].split("</code>")[0]
    assert len(pw) == 8 and "10301_avk" in msg
    assert client.post(f"/api/reg/apps/{aid}/approve", json={}, headers=ha).status_code == 400   # qayta — yo'q
    # birinchi kirish: faqat parol almashtirish ochiq
    lr = client.post("/api/auth/login", json={"username": "10301_avk", "password": pw, "device_id": "devreg1".ljust(20, "x")})
    assert lr.status_code == 200 and lr.json()["user"]["must_change_pw"]
    h = {"Authorization": f"Bearer {lr.json()['token']}"}
    assert client.get("/api/meta/bootstrap", headers=h).status_code == 200
    r = client.get("/api/zayavka/meta", headers=h)
    assert r.status_code == 403 and "PAROL" in r.json()["detail"]
    assert client.post("/api/auth/change-password", json={"old_password": pw, "new_password": "NewPass123"}, headers=h).status_code == 200
    me = client.get("/api/auth/me", headers=h).json()
    assert not me["must_change_pw"] and not me["terms_pending"] and me["role"] == "muhandis" and me["tabel"] == "10301"
    assert "republic.view" in me["perms"] and "agq.original" in me["perms"] and "zv.request" in me["perms"]
    assert me["districts"] == [did]
    assert client.get("/api/republic/compare", headers=h).status_code not in (401, 403)
    # shartlar yangilandi — qayta tasdiqlamaguncha yopiq; kichik tuzatish — so'ralmaydi
    _n, ht = make_user(["terms.manage"])
    body = "Yangi qoidalar matni, ikkinchi versiya. " * 5
    assert client.post("/api/terms", json={"body": body, "minor": True}, headers=ht).json()["required"] == 1
    assert client.get("/api/zayavka/meta", headers=h).status_code != 403
    assert client.post("/api/terms", json={"body": body + " Qo'shimcha.", "minor": False}, headers=ht).json()["required"] == 3
    r = client.get("/api/zayavka/meta", headers=h)
    assert r.status_code == 403 and "SHARTLAR" in r.json()["detail"]
    t = client.get("/api/auth/terms", headers=h).json()
    assert t["pending"] and t["terms"]["version"] == 3
    assert client.post("/api/auth/terms/accept", json={"version": 3, "agree": False}, headers=h).status_code == 400
    assert client.post("/api/auth/terms/accept", json={"version": 2, "agree": True}, headers=h).status_code == 409
    assert client.post("/api/auth/terms/accept", json={"version": 3, "agree": True}, headers=h).status_code == 200
    assert client.get("/api/zayavka/meta", headers=h).status_code == 200
    jr = client.get("/api/terms/log", headers=ht).json()
    places = {(i["version"], i["place"]) for i in jr["items"] if i["username"] == "10301_avk"}
    assert places == {(1, "ariza"), (3, "kirish")}
    assert all(p["username"] != "10301_avk" for p in jr["pending"])
    # rad etish: sabab majburiy, natija botga; rad etilgan qayta ariza bera oladi
    tok3 = _verify(client, "+998901112266", "700003", sent=fake_tg)
    aid3 = _apply(client, tok3, did, phone="+998901112266", tabel="10302", full_name="Karimov Bobur", terms_version=3).json()["id"]
    assert client.post(f"/api/reg/apps/{aid3}/reject", json={"reason": ""}, headers=ha).status_code == 400
    fake_tg.clear()
    r = client.post(f"/api/reg/apps/{aid3}/reject", json={"reason": "Tabel noto'g'ri"}, headers=ha)
    assert r.status_code == 200 and r.json()["app"]["status"] == "rejected"
    assert any(c == "700003" and "rad etildi" in m for c, k, m in fake_tg)
    tok4 = _verify(client, "+998901112266", "700003", sent=fake_tg)
    assert _apply(client, tok4, did, phone="+998901112266", tabel="10302", full_name="Karimov Bobur", terms_version=3).status_code == 200


def test_bot_groups(client, admin, make_user, fake_tg, bot):
    with engine.begin() as c:
        for i in ("800001", "800002", "800003"):
            c.execute(text("INSERT INTO tg_users (chat_id,name,username,last_seen) VALUES (:i,:n,NULL,:t) "
                           "ON DUPLICATE KEY UPDATE name=VALUES(name)"), {"i": i, "n": f"U{i}", "t": datetime.now()})
    _n, h0 = make_user(["telegram.message"])
    assert client.get("/api/tgbot/users", headers=h0).status_code == 403
    _n, h = make_user(["telegram.bot"])
    ids = {u["chat_id"] for u in client.get("/api/tgbot/users", headers=h).json()}
    assert {"800001", "800002", "800003"} <= ids
    g = client.post("/api/tgbot/groups", json={"name": "Muhandislar", "chat_ids": ["800001", "800002", "999"]}, headers=h).json()
    gid = next(x["id"] for x in g if x["name"] == "Muhandislar")
    assert next(x for x in g if x["id"] == gid)["members"] == 2
    assert client.post("/api/tgbot/groups", json={"name": "Muhandislar"}, headers=h).status_code == 400
    g = client.post(f"/api/tgbot/groups/{gid}/members", json={"chat_ids": ["800003"]}, headers=h).json()
    assert next(x for x in g if x["id"] == gid)["members"] == 3
    r = client.post("/api/tgbot/send", data={"chat_ids": str(gid), "message": "Salom", "ack": "true"}, headers=h)
    assert r.status_code == 200, r.text
    import time
    for _ in range(50):
        j = client.get(f"/api/tgbot/send/{r.json()['id']}", headers=h).json()
        if j["status"] != "running":
            break
        time.sleep(0.1)
    assert j["status"] == "done" and j["log"].count("✓") == 3
    assert {c for c, k, _n in fake_tg if k == "msg"} == {"800001", "800002", "800003"}
    # o'chirish — guruhdan ham chiqadi; /start bossa qaytadi
    assert client.post("/api/tgbot/users/delete", json={"chat_ids": ["800003"]}, headers=h).json()["deleted"] == 1
    g = client.get("/api/tgbot/groups", headers=h).json()
    assert next(x for x in g if x["id"] == gid)["members"] == 2
    assert client.delete(f"/api/tgbot/groups/{gid}", headers=h).status_code == 200


def test_reg_code_direct_resend_and_limits(client, fake_tg, bot):
    ph = "+998901117788"
    with engine.begin() as c:                      # raqami botda avval tasdiqlangan foydalanuvchi
        c.execute(text("DELETE FROM tg_users WHERE chat_id='700077'"))
        c.execute(text("INSERT INTO tg_users (chat_id,name,username,last_seen,phone,blocked) VALUES ('700077','Ali',NULL,:t,:p,0)"),
                  {"t": datetime.now(), "p": ph})
    r = client.post("/api/reg/verify", json={"phone": ph}).json()
    assert r["direct"] is True                     # botni ochmasdan kod darhol yuborildi
    tok = r["token"]
    st = client.get(f"/api/reg/verify/{tok}").json()
    assert st["state"] == "code" and st["code_len"] == 5
    first = _code(fake_tg, "700077")
    # 5 ta noto'g'ri urinish — kod bekor bo'ladi, to'g'ri kod ham endi o'tmaydi
    bad = "00000" if first != "00000" else "11111"
    for _ in range(5):
        assert client.post(f"/api/reg/verify/{tok}/code", json={"code": bad}).status_code == 400
    assert client.get(f"/api/reg/verify/{tok}").json()["state"] == "code_expired"
    assert client.post(f"/api/reg/verify/{tok}/code", json={"code": first}).status_code == 400
    # 60 soniyadan keyin qayta yuborish — yangi kod ishlaydi
    with engine.begin() as c:
        c.execute(text("UPDATE reg_apps SET code_at=:t WHERE token=:k"), {"t": datetime.now() - timedelta(seconds=61), "k": tok})
    assert client.post(f"/api/reg/verify/{tok}/resend").json()["state"] == "code"
    new = _code(fake_tg, "700077")
    # muddati o'tgan kod (5 daqiqa) qabul qilinmaydi
    with engine.begin() as c:
        c.execute(text("UPDATE reg_apps SET code_at=:t WHERE token=:k"), {"t": datetime.now() - timedelta(minutes=6), "k": tok})
    assert client.post(f"/api/reg/verify/{tok}/code", json={"code": new}).status_code == 400
    with engine.begin() as c:
        c.execute(text("UPDATE reg_apps SET code_at=:t WHERE token=:k"), {"t": datetime.now(), "k": tok})
    assert client.post(f"/api/reg/verify/{tok}/code", json={"code": new}).json()["state"] == "ok"
    with engine.begin() as c:
        c.execute(text("DELETE FROM tg_users WHERE chat_id='700077'"))
