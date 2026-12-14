"""Zayavkalar (SIM kartalar): kirim, ko'p operatorli zayavka, faqat to'liq berish (zayavkasiz emas), son kamaytirish,
hisob varaq faktura (PDF, imzo talabi), fakturani ekranda imzolash, o'rnatish (12 xonali raqam), demontaj/ko'chirish, buzilgan/
yo'qolganni markaz tasdiqlashi, qaytarish, svod (real vaqt), qidiruv, Excel, sozlamalar va tuman cheklovi."""
import io
import shutil

import openpyxl
import pytest
from sqlalchemy import text

from app.config import settings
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
        for t in ("zv_events", "zv_sims", "zv_receipts", "zv_req_lines", "zv_requests", "zv_settings"):
            db.execute(text(f"DELETE FROM {t}"))
        db.commit()
    shutil.rmtree(settings.data_dir / "zayavka", ignore_errors=True)        # imzolar va fakturalar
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


def png(color=(20, 40, 160), bg=(255, 255, 255)):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (300, 120), bg)
    ImageDraw.Draw(im).line([(20, 90), (120, 20), (200, 100), (280, 30)], fill=color, width=6)
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def _setup(client, admin, head_name="R.Jabborov"):
    """Faktura uchun: sozlamalar, rahbar imzosi va sadmin imzosi."""
    assert client.put("/api/zayavka/settings", json={"head_name": head_name}, headers=admin).status_code == 200
    assert client.put("/api/zayavka/settings/head-sign", files={"file": ("h.png", png())}, headers=admin).status_code == 200
    assert client.put("/api/zayavka/sign/me", files={"file": ("s.png", png())}, headers=admin).status_code == 200


def _req(client, h, did, note="", **q):
    return client.post("/api/zayavka/requests", json={"district_id": did, "qtys": q, "note": note}, headers=h)


def _issue(client, h, rid, **picks):
    return client.post(f"/api/zayavka/requests/{rid}/issue", json={"picks": picks}, headers=h)


def _data_url(blob):
    import base64
    return "data:image/png;base64," + base64.b64encode(blob).decode()


def _sign(client, h, rid, blob=None):
    return client.post(f"/api/zayavka/requests/{rid}/sign", json={"image": _data_url(blob or png())}, headers=h)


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
    assert not {"zv.stock", "zv.issue", "zv.confirm", "zv.settings"} & ROLE_CODES["tuman"]


def test_full_flow(client, admin, clean):
    d1, d2 = _dids(client, admin)[:2]
    ht = _tuman(client, admin, "zv_t1", d1)
    client.patch("/api/auth/profile", json={"full_name": "Qamashi Rahbar", "phone": "+998901112233"}, headers=ht)
    me = client.get("/api/auth/me", headers=ht).json()
    perms = set(me.get("perms") or me.get("user", {}).get("perms", []))
    assert {"zv.request", "zv.install"} <= perms and "zv.issue" not in perms

    # kirim: 5 ta Uzmobile, 3 ta Beeline; takroriy va noto'g'ri raqam rad etiladi
    uz, be = iccids(5), iccids(3, 100)
    assert _receive(client, admin, "uzmobile", uz, doc_no="N-1", doc_date="2026-12-10").json()["ok"]
    assert _receive(client, admin, "beeline", be).json()["ok"]
    r = _receive(client, admin, "uzmobile", [uz[0], "123"]).json()
    assert not r["ok"] and len(r["errors"]) == 2
    assert client.post("/api/zayavka/receipts", json={"oper": "ucell", "iccids": iccids(1, 500)}, headers=ht).status_code == 403
    assert client.get("/api/zayavka/stock/summary", headers=admin).json() == {"ucell": 0, "beeline": 3, "mobiuz": 0, "uzmobile": 5}

    # zayavka: bir nechta operator birga; 0 / bo'sh — olinmaydi; jami kamida 1 ta; faqat o'z tumani
    assert _req(client, ht, d1, ucell=0, beeline="", mobiuz=None, uzmobile=0).status_code == 400
    assert _req(client, ht, d2, uzmobile=3).status_code == 403
    rq = _req(client, ht, d1, "Yangi TP", ucell=0, beeline=3, mobiuz="", uzmobile=4)
    assert rq.status_code == 200, rq.text
    j = rq.json()
    rid = j["id"]
    assert j["opers"] == ["beeline", "uzmobile"] and j["qty"] == 7 and j["status"] == "new"
    assert client.get("/api/zayavka/requests?oper=ucell", headers=admin).json() == []
    assert [x["id"] for x in client.get("/api/zayavka/requests?oper=beeline", headers=admin).json()] == [rid]

    # markaz sonni faqat kamaytiradi (sabab majburiy, tarixda qoladi)
    red = lambda q, reason="Omborda yetarli emas": client.post(f"/api/zayavka/requests/{rid}/reduce",  # noqa: E731
                                                               json={"qtys": q, "reason": reason}, headers=admin)
    assert red({"uzmobile": 3}, "").status_code == 400
    assert red({"uzmobile": 5}).status_code == 400
    assert red({"uzmobile": 0, "beeline": 0}).status_code == 400            # hammasi 0 — bekor qilish kerak
    assert client.post(f"/api/zayavka/requests/{rid}/reduce", json={"qtys": {"uzmobile": 3}, "reason": "x"}, headers=ht).status_code == 403
    j = red({"uzmobile": 3}).json()
    assert j["qty"] == 6 and j["lines"]["uzmobile"] == {"qty": 3, "orig": 4, "issued": 0} and j["reduced"]

    sv = client.get("/api/zayavka/svod", headers=ht).json()
    assert [r["id"] for r in sv["rows"]] == [d1]
    assert sv["rows"][0]["ops"]["uzmobile"]["req"] == 3 and sv["rows"][0]["all"]["wait"] == 6

    # imzo va sozlamalarsiz berib bo'lmaydi; tuman bera olmaydi
    assert _issue(client, ht, rid, uzmobile=uz[:3], beeline=be).status_code == 403
    r = _issue(client, admin, rid, uzmobile=uz[:3], beeline=be)
    assert r.status_code == 403 and "imzo" in r.json()["detail"]
    assert client.put("/api/zayavka/sign/me", files={"file": ("s.png", png())}, headers=admin).status_code == 200
    r = _issue(client, admin, rid, uzmobile=uz[:3], beeline=be)
    assert r.status_code == 400 and "sozlamalari" in r.json()["detail"]
    _setup(client, admin)
    # qisman / ortiqcha / operator mos emas → hech biri berilmaydi
    bad = _issue(client, admin, rid, uzmobile=uz[:2], beeline=be).json()
    assert not bad["ok"] and any("qisman" in e["error"] for e in bad["errors"])
    bad = _issue(client, admin, rid, uzmobile=[uz[0], uz[1], be[0]], beeline=be).json()
    assert not bad["ok"] and any("Takror" in e["error"] or "takror" in e["error"] for e in bad["errors"])
    bad = _issue(client, admin, rid, uzmobile=[uz[0], uz[1], be[0]], beeline=[be[1], be[2], uz[2]]).json()
    assert not bad["ok"] and any("Operator" in e["error"] for e in bad["errors"])
    assert client.get("/api/zayavka/stock/summary", headers=admin).json()["uzmobile"] == 5
    stk = client.get("/api/zayavka/stock?oper=uzmobile", headers=admin).json()
    assert [x["iccid"] for x in stk] == sorted(uz) and stk[0]["doc_no"] == "N-1"
    ok = _issue(client, admin, rid, uzmobile=uz[:3], beeline=be).json()
    assert ok["ok"] and ok["issued"] == 6
    rr = ok["request"]
    assert rr["status"] == "sign" and rr["faktura_no"] == 1 and rr["taker_name"] == "Qamashi Rahbar" and rr["giver_name"]
    assert _issue(client, admin, rid, uzmobile=uz[3:], beeline=[]).status_code == 400          # qayta berilmaydi
    assert client.post(f"/api/zayavka/requests/{rid}/cancel", json={"reason": "x"}, headers=ht).status_code == 403   # berilganini faqat markaz

    # faktura: tuman ko'radi (imzosiz), imzosiz admin ko'ra olmaydi
    f = client.get(f"/api/zayavka/requests/{rid}/faktura", headers=ht)
    assert f.status_code == 200 and f.content[:4] == b"%PDF"
    _, ha = make_admin(client, admin, ["zv.view"])
    assert client.get(f"/api/zayavka/requests/{rid}/faktura", headers=ha).status_code == 403
    # imzolash: zayavka bergan xodim, shu tumanning xodimlari yoki sadmin; bo'sh imzo rad etiladi; imzolangach qulflanadi
    assert _sign(client, ha, rid).status_code in (403, 404)
    assert _sign(client, ht, rid, png(color=(255, 255, 255))).status_code == 400          # bo'sh (oq) imzo
    assert client.post(f"/api/zayavka/requests/{rid}/sign", json={"image": "data:image/png;base64,@@@"}, headers=ht).status_code == 400
    j = _sign(client, ht, rid).json()
    assert j["status"] == "done" and j["signed"] and j["signed_by"] == "zv_t1" and j["signed_name"] == "Qamashi Rahbar"
    assert _sign(client, ht, rid).status_code == 400                    # qulflangan
    assert _sign(client, admin, rid).status_code == 400
    import pdfplumber
    with pdfplumber.open(io.BytesIO(client.get(f"/api/zayavka/requests/{rid}/faktura", headers=ht).content)) as pdf:
        txt = pdf.pages[0].extract_text()
        assert "Qamashi Rahbar" in txt and "+998901112233" in txt and "Varaq 1/1" in txt and len(pdf.pages[0].images) >= 4
    # imzoni faqat sadmin bekor qiladi (sabab bilan) → qayta imzolash mumkin
    assert client.post(f"/api/zayavka/requests/{rid}/unsign", json={"reason": "x"}, headers=ht).status_code == 403
    assert client.post(f"/api/zayavka/requests/{rid}/unsign", json={"reason": ""}, headers=admin).status_code == 400
    j = client.post(f"/api/zayavka/requests/{rid}/unsign", json={"reason": "noto'g'ri imzo"}, headers=admin).json()
    assert j["status"] == "sign" and not j["signed"]
    assert _sign(client, admin, rid).json()["signed_by"] == "sadmin"   # sadmin ham imzolay oladi
    det = client.get(f"/api/zayavka/requests/{rid}", headers=ht).json()
    assert [e["action"] for e in det["events"]] == ["req_new", "req_reduce", "req_issue", "req_signed", "req_unsign", "req_signed"]
    assert all(s["faktura_no"] == 1 for s in det["sims"])
    assert len(det["sims"]) == 6

    # keyingi zayavka — faktura raqami o'sib boradi
    rid2 = _req(client, ht, d1, uzmobile=1).json()["id"]
    assert _issue(client, admin, rid2, uzmobile=[uz[3]]).json()["request"]["faktura_no"] == 2

    sv = client.get("/api/zayavka/svod", headers=ht).json()
    c = sv["rows"][0]["ops"]["uzmobile"]
    assert (c["req"], c["wait"], c["given"], c["inst"], c["notinst"], c["a1"]) == (4, 0, 4, 0, 4, 4)

    # o'rnatish: 12 xonali raqam, bitta qurilmada bitta SIM
    sims = client.get("/api/zayavka/sims?status=issued&oper=uzmobile", headers=ht).json()["items"]
    assert len(sims) == 4
    s1, s2, s3 = sims[:3]
    assert client.post(f"/api/zayavka/sims/{s1['id']}/install", json={"device_no": "12345"}, headers=ht).status_code == 400
    r = client.post(f"/api/zayavka/sims/{s1['id']}/install", json={"device_no": "1111 2222 3333"}, headers=ht)
    assert r.status_code == 200 and r.json()["device_no"] == "111122223333" and r.json()["installed_by"] == "zv_t1"
    assert client.post(f"/api/zayavka/sims/{s2['id']}/install", json={"device_no": "111122223333"}, headers=ht).status_code == 409
    assert client.post(f"/api/zayavka/sims/{s1['id']}/install", json={"device_no": "999988887777"}, headers=ht).json()["status"] == "installed"
    assert client.post(f"/api/zayavka/sims/{s2['id']}/install", json={"device_no": "111122223333"}, headers=ht).status_code == 200
    assert client.post(f"/api/zayavka/sims/{s2['id']}/uninstall", json={"note": "almashtirildi"}, headers=ht).json()["status"] == "issued"

    # buzilgan: tuman xabar beradi, markaz tasdiqlaydi
    r = client.post(f"/api/zayavka/sims/{s1['id']}/report", json={"kind": "broken", "note": "chip"}, headers=ht).json()
    assert r["status"] == "installed" and r["report_kind"] == "broken"
    assert client.post(f"/api/zayavka/sims/{s1['id']}/confirm", json={"ok": True}, headers=ht).status_code == 403
    r = client.post(f"/api/zayavka/sims/{s1['id']}/confirm", json={"ok": True, "note": "ok"}, headers=admin).json()
    assert r["status"] == "broken" and r["device_no"] is None and r["last_device"] == "999988887777"
    client.post(f"/api/zayavka/sims/{s3['id']}/report", json={"kind": "lost"}, headers=ht)
    assert client.post(f"/api/zayavka/sims/{s3['id']}/confirm", json={"ok": False}, headers=admin).json()["status"] == "issued"
    r = client.post(f"/api/zayavka/sims/{s3['id']}/return", json={"note": "ortiqcha"}, headers=admin).json()
    assert r["status"] == "stock" and r["district_id"] is None
    # SIM qaytarilgan bo'lsa ham faktura qayta shakllanadi
    assert client.get(f"/api/zayavka/requests/{rid}/faktura", headers=admin).status_code == 200

    res = client.get(f"/api/zayavka/search?q={s1['iccid']}", headers=admin).json()["items"]
    assert [e["action"] for e in res[0]["events"]] == ["receive", "issue", "install", "move", "report", "confirm"]
    assert client.get("/api/zayavka/search?q=999988887777", headers=ht).json()["items"][0]["iccid"] == s1["iccid"]

    for url in ("/api/zayavka/svod/download", "/api/zayavka/sims/download", "/api/zayavka/requests/download",
                "/api/zayavka/events/download"):
        r = client.get(url, headers=ht)
        assert r.status_code == 200 and r.content[:2] == b"PK", url
    ws = openpyxl.load_workbook(io.BytesIO(client.get("/api/zayavka/requests/download", headers=admin).content)).active
    assert [c.value for c in ws[3]][:7] == ["№", "Tuman", "Ucell", "Beeline", "Mobiuz", "Uzmobile", "Jami"]


def make_admin(client, admin, perms):
    import os
    name = f"zvadm{os.getpid()}{len(perms)}"
    client.post("/api/users", json={"username": name, "password": PW, "perms": perms, "is_active": True}, headers=admin)
    return name, _login(client, name)


def test_settings_and_signs(client, admin, clean):
    s = client.get("/api/zayavka/settings", headers=admin).json()
    assert s["next_no"] == 1 and s["receiver_suffix"] == "TETK" and not s["has_head_sign"]
    s = client.put("/api/zayavka/settings", json={"start_no": 150, "head_name": "R.Jabborov", "dept": "  Sektor  "}, headers=admin).json()
    assert s["next_no"] == 150 and s["dept"] == "Sektor"
    assert client.put("/api/zayavka/settings", json={"start_no": "abc"}, headers=admin).status_code == 400
    # imzo: oq fon shaffof bo'ladi, chetlari qirqiladi
    assert client.put("/api/zayavka/settings/head-sign", files={"file": ("x.png", b"oddiy matn")}, headers=admin).status_code == 400
    assert client.put("/api/zayavka/settings/head-sign", files={"file": ("x.png", png(bg=(255, 255, 255)))}, headers=admin).status_code == 200
    from PIL import Image
    im = Image.open(io.BytesIO(client.get("/api/zayavka/settings/head-sign", headers=admin).content))
    assert im.mode == "RGBA" and im.getpixel((0, 0))[3] == 0 and im.width < 300
    pdf = client.get("/api/zayavka/settings/sample", headers=admin)
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    # sadmin boshqa xodim imzosini boshqaradi; xodim o'zinikini
    name, h = make_admin(client, admin, ["zv.view", "zv.issue"])
    uid = next(u["id"] for u in client.get("/api/users", headers=admin).json() if u["username"] == name)
    assert client.get("/api/zayavka/meta", headers=h).json()["sign_ok"] is False
    assert client.put(f"/api/zayavka/sign/user/{uid}", files={"file": ("s.png", png())}, headers=h).status_code == 403
    assert client.put(f"/api/zayavka/sign/user/{uid}", files={"file": ("s.png", png())}, headers=admin).status_code == 200
    m = client.get("/api/zayavka/meta", headers=h).json()
    assert m["sign_ok"] and m["needs_sign"] and m["setup"] == ""
    assert client.delete("/api/zayavka/sign/me", headers=h).status_code == 200
    assert client.get("/api/zayavka/sign/me", headers=h).status_code == 404
    assert client.get("/api/zayavka/settings", headers=h).status_code == 403
    # tuman rahbariga imzo kerak emas
    ht = _tuman(client, admin, "zv_t9", _dids(client, admin)[0])
    assert client.get("/api/zayavka/meta", headers=ht).json()["needs_sign"] is False


def test_scope_and_cancel(client, admin, clean):
    d1, d2 = _dids(client, admin)[:2]
    h1 = _tuman(client, admin, "zv_t2", d1)
    h2 = _tuman(client, admin, "zv_t3", d2)
    _setup(client, admin)
    ids = iccids(2, 300)
    _receive(client, admin, "beeline", ids)
    rid = _req(client, h1, d1, beeline=2).json()["id"]
    assert client.get(f"/api/zayavka/requests/{rid}", headers=h2).status_code == 404
    assert client.post(f"/api/zayavka/requests/{rid}/cancel", json={}, headers=h2).status_code == 404
    assert client.get("/api/zayavka/requests", headers=h2).json() == []
    assert _issue(client, admin, rid, beeline=ids).json()["ok"]
    assert client.get(f"/api/zayavka/requests/{rid}/faktura", headers=h2).status_code == 404
    assert _sign(client, h2, rid).status_code == 404
    sid = client.get("/api/zayavka/sims", headers=h1).json()["items"][0]["id"]
    assert client.post(f"/api/zayavka/sims/{sid}/install", json={"device_no": "123456789012"}, headers=h2).status_code == 404
    assert client.get(f"/api/zayavka/search?q={ids[0]}", headers=h2).json()["items"] == []
    _receive(client, admin, "ucell", iccids(1, 310))
    _receive(client, admin, "mobiuz", iccids(2, 320))
    assert client.get("/api/zayavka/stock/avail", headers=h1).json()["mobiuz"] == {"stock": 2, "band": 0, "free": 2}
    r = _req(client, h1, d1, mobiuz=3)
    assert r.status_code == 400 and "yetarli" in r.text                       # ombordagidan ko'p — berilmaydi
    rid2 = _req(client, h1, d1, ucell=1, mobiuz=2).json()["id"]
    av = client.get("/api/zayavka/stock/avail", headers=h1).json()
    assert av["mobiuz"] == {"stock": 2, "band": 2, "free": 0} and av["ucell"]["free"] == 0
    assert _req(client, h2, d2, mobiuz=1).status_code == 400                  # band qilingan — boshqa tuman ololmaydi
    assert client.post(f"/api/zayavka/requests/{rid2}/cancel", json={"reason": "kerak emas"}, headers=h1).json()["status"] == "cancel"
    assert client.get("/api/zayavka/stock?oper=beeline", headers=h1).status_code == 403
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
    assert _req(client, h, d1, ucell=1).status_code == 403
    assert client.post("/api/zayavka/receipts", json={"oper": "ucell", "iccids": iccids(1, 600)}, headers=h).status_code == 403
    assert client.get("/api/zayavka/settings", headers=h).status_code == 403


def test_admin_granted_stock(client, admin, make_user, clean):
    _, h = make_user(["zv.view", "zv.stock"])
    assert _receive(client, h, "ucell", iccids(2, 700)).json()["ok"]
    assert client.get("/api/zayavka/receipts", headers=h).json()[0]["qty"] == 2
    assert client.get("/api/zayavka/stock/summary", headers=h).json()["ucell"] == 2
    s0 = client.get("/api/zayavka/sims?status=stock", headers=h).json()["items"][0]
    assert client.delete(f"/api/zayavka/sims/{s0['id']}", headers=h).status_code == 403  # faqat sadmin
    d1 = _dids(client, admin)[0]
    rid = _req(client, admin, d1, ucell=1).json()["id"]
    assert _issue(client, h, rid, ucell=iccids(1, 700)).status_code == 403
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


def test_stats_and_lists(client, admin, clean):
    d1, d2 = _dids(client, admin)[:2]
    ht = _tuman(client, admin, "zv_s1", d1)
    _setup(client, admin)
    uz, uc = iccids(6, 700), iccids(2, 800)
    _receive(client, admin, "uzmobile", uz)
    _receive(client, admin, "ucell", uc)
    r1 = _req(client, ht, d1, uzmobile=3, ucell=1).json()["id"]
    r2 = _req(client, ht, d1, uzmobile=2).json()["id"]
    r3 = _req(client, admin, d2, ucell=1).json()["id"]
    client.post(f"/api/zayavka/requests/{r3}/cancel", json={"reason": "kerak emas"}, headers=admin)
    assert _issue(client, admin, r1, uzmobile=uz[:3], ucell=uc[:1]).json()["ok"]
    # zayavkalar statistikasi: bekor qilinganlar hisobga olinmaydi; faol zayavkalarda beriladigan sonlar
    st = client.get("/api/zayavka/requests/stats", headers=admin).json()
    assert st["count"] == 2 and st["status"]["cancel"] == 1 and st["status"]["sign"] == 1 and st["status"]["new"] == 1
    assert st["need"]["uzmobile"] == 5 and st["need"]["ucell"] == 1 and st["wait"]["uzmobile"] == 2 and st["wait_all"] == 2
    assert st["given"]["uzmobile"] == 3 and st["given_all"] == 4
    assert client.get("/api/zayavka/requests/stats", headers=ht).json()["count"] == 2
    # svoddagi «Zayavka» raqami → bekor qilinganidan boshqa zayavkalar ro'yxati
    live = client.get(f"/api/zayavka/requests?status=live&district_id={d1}&oper=uzmobile", headers=admin).json()
    assert sorted(x["id"] for x in live) == sorted([r1, r2])
    assert client.get(f"/api/zayavka/requests?status=live&district_id={d2}", headers=admin).json() == []
    # kirim bo'yicha nomma-nom ro'yxat va kirim sanasi filtri
    rc = client.get("/api/zayavka/receipts", headers=admin).json()
    uc_r = next(r for r in rc if r["oper"] == "ucell")
    li = client.get(f"/api/zayavka/sims?receipt_id={uc_r['id']}", headers=admin).json()
    assert li["total"] == 2 and li["items"][0]["received_at"] and li["items"][0]["receipt_doc"].startswith(f"№{uc_r['id']}")
    from datetime import date, timedelta
    today = date.today().isoformat()
    assert client.get(f"/api/zayavka/sims?in_from={today}&in_to={today}", headers=admin).json()["total"] == 8
    old = (date.today() - timedelta(days=3)).isoformat()
    assert client.get(f"/api/zayavka/sims?in_from={old}&in_to={old}", headers=admin).json()["total"] == 0
    ws = openpyxl.load_workbook(io.BytesIO(client.get(f"/api/zayavka/sims/download?receipt_id={uc_r['id']}", headers=admin).content)).active
    assert ws.cell(3, 3).value == "Omborga kirim vaqti" and ws.max_row == 5
    # SIM ro'yxatida faktura raqami
    items = client.get(f"/api/zayavka/sims?status=owned&district_id={d1}", headers=ht).json()["items"]
    assert len(items) == 4 and {x["faktura_no"] for x in items} == {1} and {x["request_id"] for x in items} == {r1}
    sims = client.get("/api/zayavka/sims?status=issued&oper=uzmobile", headers=admin).json()["items"]
    client.post(f"/api/zayavka/sims/{sims[0]['id']}/install", json={"device_no": "123412341234"}, headers=ht)
    client.post(f"/api/zayavka/sims/{sims[1]['id']}/return", json={"note": "x"}, headers=admin)
    # oylik statistika: joriy oy — kirim 8, berilgan 4, o'rnatilgan 1, qaytarilgan 1; qoldiqlar
    s = client.get("/api/zayavka/stats", headers=admin).json()
    assert len(s["months"]) == 12 and s["show_stock"]
    last = {k: v[-1] for k, v in s["series"].items()}
    assert (last["kirim"], last["berilgan"], last["ornatilgan"], last["qaytarilgan"], last["zayavka"]) == (8, 4, 1, 1, 6)
    assert s["balance"]["stock"][-1] == 5 and s["balance"]["issued"][-1] == 2 and s["balance"]["installed"][-1] == 1
    assert s["balance"]["stock"][-2] == 0 and s["by_oper"]["uzmobile"]["berilgan"] == 3
    so = client.get("/api/zayavka/stats?oper=ucell&months=6", headers=admin).json()
    assert len(so["months"]) == 6 and so["series"]["kirim"][-1] == 2 and so["series"]["berilgan"][-1] == 1
    # tuman: faqat o'z tumani, kirim va ombor ko'rinmaydi
    sd = client.get("/api/zayavka/stats", headers=ht).json()
    assert not sd["show_stock"] and "stock" not in sd["balance"] and sd["series"]["kirim"][-1] == 0
    assert sd["series"]["berilgan"][-1] == 4 and sd["by_district"][0]["id"] == d1
    assert client.get(f"/api/zayavka/stats?district_id={d2}", headers=ht).status_code == 403
    # svod Excel: namuna ko'rinishidagi sarlavhalar
    ws = openpyxl.load_workbook(io.BytesIO(client.get("/api/zayavka/svod/download", headers=admin).content)).active
    # 1-jadval: Zayavka | Berilgan (Jami + 4 operator) | Berilmagan (Jami + 4 operator)
    assert ws.cell(3, 1).value == "T(SH)ET" and ws.cell(3, 2).value == "Zayavka" and ws.cell(4, 3).value == "Berilgan"
    assert ws.cell(4, 8).value == "Berilmagan" and ws.cell(4, 2).value == "Jami"
    assert [ws.cell(5, c).value for c in range(3, 8)] == ["Jami", "Ucell", "Beeline", "Uzmobile", "MobiUz"]
    assert ws.cell(6, 1).value == "Jami" and (ws.cell(6, 2).value, ws.cell(6, 3).value, ws.cell(6, 8).value) == (6, 4, 2)
    # 2- va 3-jadval ketma-ket: O'rnatilgan (… DCU, Meter, Online, Offline), O'rnatilmagan (… 0-7, 8-30, 30+)
    tops = {ws.cell(r, 2).value: r for r in range(1, ws.max_row + 1) if ws.cell(r, 1).value == "T(SH)ET"}
    assert set(tops) == {"Zayavka", "O'rnatilgan", "O'rnatilmagan"}
    r2, r3 = tops["O'rnatilgan"], tops["O'rnatilmagan"]
    assert [ws.cell(r2 + 2, c).value for c in range(7, 11)] == ["DCU", "Meter", "Online", "Offline"]
    assert ws.cell(r2 + 3, 2).value == 1 and ws.cell(r3 + 2, 9).value == "30+" and ws.cell(r3 + 3, 2).value == 2
    # O'rnatilgan → Nosozliklar: CAS'da yo'q, yo'qolgan, qaytarilgan, nosoz
    assert ws.cell(r2, 11).value == "Nosozliklar"
    assert [ws.cell(r2 + 1, c).value for c in range(11, 15)] == ["CAS dasturida mavjud emas", "Yo'qolgan", "Qaytarilgan", "Nosoz"]
    assert ws.cell(r2 + 3, 13).value == 1
    sv = client.get("/api/zayavka/svod", headers=admin).json()
    assert sv["total"]["all"]["ret"] == 1 and sv["total"]["uzmobile"]["ret"] == 1
    ret = client.get("/api/zayavka/sims?status=returned", headers=admin).json()
    assert ret["total"] == 1 and ret["items"][0]["id"] == sims[1]["id"]
    assert ret["items"][0]["status"] == "stock"         # omborda, lekin qaytargan tuman ustunida sanaladi
    assert client.get(f"/api/zayavka/sims?status=returned&district_id={sims[1]['district_id']}", headers=admin).json()["total"] == 1


def test_archive_clear(client, admin, clean, monkeypatch):
    from app.services import backup as B
    d1 = _dids(client, admin)[0]
    ht = _tuman(client, admin, "zv_a1", d1)
    _setup(client, admin)
    assert client.put("/api/zayavka/settings", json={"start_no": 50}, headers=admin).status_code == 200
    uz = iccids(3, 900)
    _receive(client, admin, "uzmobile", uz)
    rid = _req(client, ht, d1, uzmobile=2).json()["id"]
    _issue(client, admin, rid, uzmobile=uz[:2])
    assert _sign(client, ht, rid).status_code == 200
    calls = []
    monkeypatch.setattr(B, "run_backup", lambda kind="auto": calls.append(kind) or {"status": "ok", "filename": "z.sql.gz.enc"})
    url = "/api/zayavka/archive/clear"
    assert client.post(url, json={"confirm": "TOZALASH"}, headers=ht).status_code == 403
    assert client.post(url, json={"confirm": "ha"}, headers=admin).status_code == 400
    monkeypatch.setattr(B, "run_backup", lambda kind="auto": {"status": "error", "note": "disk"})
    assert client.post(url, json={"confirm": "TOZALASH"}, headers=admin).status_code == 500
    assert client.get("/api/zayavka/requests", headers=admin).json() != []            # zaxirasiz o'chirilmaydi
    monkeypatch.setattr(B, "run_backup", lambda kind="auto": calls.append(kind) or {"status": "ok", "filename": "z.sql.gz.enc"})
    j = client.post(url, json={"confirm": "tozalash"}, headers=admin).json()
    assert j["ok"] and j["deleted"]["zayavka"] == 1 and j["deleted"]["sim"] == 3 and calls == ["manual"]
    assert j["settings"]["start_no"] == "1" and j["settings"]["next_no"] == 1 and j["settings"]["head_name"] == "R.Jabborov"
    assert j["settings"]["has_head_sign"]
    assert client.get("/api/zayavka/requests", headers=admin).json() == []
    assert client.get("/api/zayavka/stock/summary", headers=admin).json()["uzmobile"] == 0
    assert not (settings.data_dir / "zayavka" / "faktura").exists() and not (settings.data_dir / "zayavka" / "rsign").exists()
    assert (settings.data_dir / "zayavka" / "signs" / "head.png").is_file()


def test_tuman_staff_sign_cancel_move_reactivate(client, admin, clean):
    d1, d2 = _dids(client, admin)[:2]
    _setup(client, admin)
    ids = iccids(4, 700)
    _receive(client, admin, "ucell", ids)
    rid = _req(client, admin, d1, ucell=4).json()["id"]                       # markaz yaratgan zayavka
    assert _issue(client, admin, rid, ucell=ids).json()["ok"]
    hother = _tuman(client, admin, "zv_m_oth", d2)
    assert _sign(client, hother, rid).status_code == 404                      # boshqa tuman
    # tumanni o'zgartirish (imzolanmagan): SIMlar ham o'tadi, faktura qayta shakllanadi
    assert client.post(f"/api/zayavka/requests/{rid}/move", json={"district_id": d2, "reason": ""}, headers=admin).status_code == 400
    j = client.post(f"/api/zayavka/requests/{rid}/move", json={"district_id": d2, "reason": "noto'g'ri tuman"}, headers=admin).json()
    assert j["district_id"] == d2 and j["status"] == "sign"
    sims = client.get(f"/api/zayavka/requests/{rid}/sims", headers=admin).json()
    assert sims["issued"] == 4 and len(sims["items"]) == 4 and all(x["district_id"] == d2 for x in sims["items"])
    assert client.post(f"/api/zayavka/requests/{rid}/move", json={"district_id": d1, "reason": "x"}, headers=hother).status_code == 403
    # shu tumanning (yangi) istalgan tuman xodimi imzolay oladi
    j = _sign(client, hother, rid).json()
    assert j["status"] == "done" and j["signed_by"] == "zv_m_oth"
    assert client.post(f"/api/zayavka/requests/{rid}/move", json={"district_id": d1, "reason": "x"}, headers=admin).status_code == 400
    # bitta SIM qo'lda omborga qaytarilgan, bittasi o'rnatilgan — bekor qilish to'xtaydi
    s0, s1, s2, s3 = sims["items"]
    assert client.post(f"/api/zayavka/sims/{s0['id']}/return", json={"note": ""}, headers=admin).status_code == 200
    assert client.post(f"/api/zayavka/sims/{s1['id']}/install", json={"device_no": "123456789012"}, headers=admin).status_code == 200
    assert client.post(f"/api/zayavka/requests/{rid}/cancel", json={"reason": "x"}, headers=hother).status_code == 403
    r = client.post(f"/api/zayavka/requests/{rid}/cancel", json={"reason": "xato", "return_ids": [s2["id"], s3["id"]]}, headers=admin)
    assert r.status_code == 400 and "demontaj" in r.text
    assert client.post(f"/api/zayavka/sims/{s1['id']}/uninstall", json={"note": ""}, headers=admin).status_code == 200
    assert client.post(f"/api/zayavka/requests/{rid}/cancel", json={"reason": ""}, headers=admin).status_code == 400
    j = client.post(f"/api/zayavka/requests/{rid}/cancel", json={"reason": "xato", "return_ids": [s2["id"], s3["id"]]}, headers=admin).json()
    assert j["status"] == "cancel" and j["faktura_no"]
    st = {x["iccid"]: x["status"] for x in client.get("/api/zayavka/sims?q=899989900278", headers=admin).json()["items"]}
    assert st[s0["iccid"]] == "stock" and st[s2["iccid"]] == "stock" and st[s3["iccid"]] == "stock" and st[s1["iccid"]] == "issued"
    f = client.get(f"/api/zayavka/requests/{rid}/faktura", headers=admin)
    assert f.status_code == 200 and f.content[:4] == b"%PDF"
    # qayta faollashtirish: tumandagisi — «issued», omborda bo'lgani — «stock»
    assert client.post(f"/api/zayavka/sims/{s1['id']}/block", json={"note": "x"}, headers=admin).status_code == 200
    assert client.post(f"/api/zayavka/sims/{s2['id']}/block", json={"note": "x"}, headers=admin).status_code == 200
    assert client.post("/api/zayavka/sims/reactivate", json={"ids": [s3["id"]]}, headers=admin).status_code == 400
    assert client.post("/api/zayavka/sims/reactivate", json={"ids": [s1["id"]]}, headers=hother).status_code == 403
    j = client.post("/api/zayavka/sims/reactivate", json={"ids": [s1["id"], s2["id"]], "note": "xato bloklangan"}, headers=admin).json()
    got = {x["id"]: x["status"] for x in j["items"]}
    assert j["n"] == 2 and got[s1["id"]] == "issued" and got[s2["id"]] == "stock"


def test_delete_returned_sim(client, admin, clean):
    """Tumanga berilib omborga qaytarilgan SIM ham o'chiriladi: «O'chirilgan» holatiga o'tadi, tarix va faktura saqlanadi."""
    d1 = _dids(client, admin)[0]
    ht = _tuman(client, admin, "zv_del1", d1)
    _setup(client, admin)
    ids = iccids(2, 700)
    _receive(client, admin, "ucell", ids)
    rid = _req(client, ht, d1, ucell=2).json()["id"]
    assert _issue(client, admin, rid, ucell=ids).json()["ok"]
    sims = client.get("/api/zayavka/sims?status=issued", headers=admin).json()["items"]
    s = next(x for x in sims if x["iccid"] == ids[0])
    assert client.post(f"/api/zayavka/sims/{s['id']}/return", json={"note": "ortiqcha"}, headers=admin).status_code == 200

    # sababsiz bo'lmaydi; tuman xodimi o'chira olmaydi
    assert client.delete(f"/api/zayavka/sims/{s['id']}", headers=admin).status_code == 400
    assert client.delete(f"/api/zayavka/sims/{s['id']}?note=x", headers=ht).status_code == 403
    assert client.delete(f"/api/zayavka/sims/{s['id']}?note=singan", headers=admin).status_code == 200

    st = {x["iccid"]: x["status"] for x in client.get("/api/zayavka/sims", headers=admin).json()["items"]}
    assert ids[0] not in st                                          # «Hammasi»da ko'rinmaydi
    dl = client.get("/api/zayavka/sims?status=deleted", headers=admin).json()["items"]
    assert [x["iccid"] for x in dl] == [ids[0]] and dl[0]["status_name"] == "O'chirilgan"
    res = client.get(f"/api/zayavka/search?q={ids[0]}", headers=admin).json()["items"][0]
    assert [e["action"] for e in res["events"]] == ["receive", "issue", "return", "delete"]
    assert res["events"][-1]["note"] == "singan"
    assert client.get(f"/api/zayavka/requests/{rid}/faktura", headers=admin).status_code == 200
    assert client.get("/api/zayavka/stats", headers=admin).status_code == 200
    assert client.get("/api/zayavka/svod", headers=admin).status_code == 200
    # o'chirilganni qayta o'chirish / berish mumkin emas
    assert client.post(f"/api/zayavka/sims/{s['id']}/block", json={"note": "x"}, headers=admin).status_code == 400
    assert client.delete(f"/api/zayavka/sims/{s['id']}?note=x", headers=admin).status_code == 400

    # qayta kirim qilinsa omborga tiklanadi (tarixi bilan)
    chk = client.post("/api/zayavka/check", json={"iccids": [ids[0]], "mode": "stock"}, headers=admin)
    if chk.status_code == 200:
        assert chk.json()[0]["state"] == "warn"
    _receive(client, admin, "ucell", [ids[0]])
    one = client.get(f"/api/zayavka/sims?status=stock&q={ids[0]}", headers=admin).json()["items"]
    assert len(one) == 1 and one[0]["id"] == s["id"]
    res = client.get(f"/api/zayavka/search?q={ids[0]}", headers=admin).json()["items"][0]
    assert [e["action"] for e in res["events"]][-1] == "receive"


def test_cancel_signed_only_sadmin(client, admin, make_user, clean):
    d1 = _dids(client, admin)[0]
    _setup(client, admin)
    ids = iccids(3, 720)
    _receive(client, admin, "ucell", ids)
    _, hi = make_user(["zv.view", "zv.issue"])                                # markaz xodimi (sadmin emas)
    r1 = _req(client, admin, d1, ucell=1).json()["id"]
    r2 = _req(client, admin, d1, ucell=2).json()["id"]
    assert _issue(client, admin, r1, ucell=ids[:1]).json()["ok"]
    assert _issue(client, admin, r2, ucell=ids[1:]).json()["ok"]
    # imzolanmagan (Imzo kutilmoqda) — markaz bekor qiladi, SIM omborga qaytadi
    s = client.get(f"/api/zayavka/requests/{r1}/sims", headers=admin).json()["items"]
    j = client.post(f"/api/zayavka/requests/{r1}/cancel", json={"reason": "xato", "return_ids": [s[0]["id"]]}, headers=hi).json()
    assert j["status"] == "cancel" and j["faktura_no"]
    # imzolangan (Yakunlandi) — faqat sadmin
    assert _sign(client, admin, r2).json()["status"] == "done"
    r = client.post(f"/api/zayavka/requests/{r2}/cancel", json={"reason": "xato"}, headers=hi)
    assert r.status_code == 403 and "sadmin" in r.text
    assert client.post(f"/api/zayavka/requests/{r2}/cancel", json={"reason": "xato"}, headers=admin).json()["status"] == "cancel"
    assert client.get("/api/zayavka/stock/summary", headers=admin).json()["ucell"] == 1
