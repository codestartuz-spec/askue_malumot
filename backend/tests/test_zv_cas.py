"""Zayavkalar → CAS tekshiruvi: CAS «Online Device Monitoring» fayllari (konsentrator / GPRS hisoblagich) katak o'rni bo'yicha
o'qiladi, ICCID aynan mos kelsa berilgan SIM avtomatik o'rnatiladi, qo'lda kiritilgan qurilma o'zgarmaydi, ogohlantirishlar
(boshqa tuman, boshqa qurilma, band qurilma, CAS'da yo'q), eski fayl rad etiladi, filtr, Excel va ruxsatlar."""
import io
from datetime import datetime, timedelta

import openpyxl
import pytest
from sqlalchemy import text

from app.db import SessionLocal
from app.services import zv_cas as C
from app.services.districts import SEED
from tests.test_zayavka import _dids, _issue, _login, _receive, _req, _setup, _tuman, clean, iccids  # noqa: F401

HEAD_RU = ["ЭСП", "Подстанция", "Фидер", "ТП", "Тип устройства", "№ Устройства", "Статус", "Время онлайна/офлайна", "Оператор связи",
           "Широта", "Долгота", "IP-адрес устройства", "Порт оборудования", "Сервер IP", "Номер сим карты", "Имя менеджера",
           "Телефон менеджера", "Телефон", "Лицевой счет потребителя"]


def cas_xlsx(rows):
    """rows: (esp, turi, raqam, holat, vaqt, sim, hisob) — CAS faylidagidek: 2 qator sarlavha + ustun nomlari."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Online Device Monitroing Report"] * 19)
    ws.append(["Region / TR:Qashqadaryo HETK"] + [" "] * 18)
    ws.append(HEAD_RU)
    for esp, kind, no, st, t, sim, acc in rows:
        ws.append([esp, "NS Test 35/10 kV", "Fider-1 10 kV", "TP-77", kind, no, st, t.strftime("%d/%m/%Y %H:%M:%S"), "UZMOBILE",
                   None, None, "1.2.3.4", "100", "srv", sim, "Mas'ul", None, None, acc])
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


@pytest.fixture()
def cas_clean(clean):
    with SessionLocal() as db:
        for t in ("zv_cas_devices", "zv_cas_uploads"):
            db.execute(text(f"DELETE FROM {t}"))
        db.commit()
    yield


class Res:
    def __init__(self, code, body):
        self.status_code, self._b = code, body

    def json(self):
        return self._b


def _wait(client, h, job):
    """Orqa fondagi vazifa tugashini kutadi; foiz o'sib boradi, oxiri 100."""
    import time
    for _ in range(300):
        j = client.get(f"/api/zayavka/cas/jobs/{job['id']}", headers=h).json()
        if j["status"] in ("done", "error"):
            return j
        time.sleep(0.1)
    raise AssertionError("vazifa tugamadi")


def _up(client, h, name, blob):
    r = client.post("/api/zayavka/cas/upload", files={"file": (name, blob)}, headers=h)
    if r.status_code != 200:
        return r
    j = _wait(client, h, r.json())
    if j["status"] == "error":
        return Res(409, {"detail": j["error"]})
    assert j["progress"] == 100 and j["stage"] == "Tayyor"
    return Res(200, j["result"])


def _esp(client, admin, did):
    name = next(d["name"] for d in client.get("/api/zayavka/meta", headers=admin).json()["districts"] if d["id"] == did)
    return next(nom for n, nom, *_ in SEED if n == name)


def test_parse_and_stamp():
    t = datetime(2026, 12, 12, 23, 0, 0)
    blob = cas_xlsx([("Koson TETK", "DCU", "129205035035", "Online", t, "899989900357611956", None),
                     ("Koson TETK", "DCU", "129205035035", "Offline", t - timedelta(days=1), "1", None),   # takror: kechrog'i olinadi
                     ("Koson TETK", "Meter", "121206484515", "Offline", t, None, "0310095"),
                     ("Koson TETK", "Meter", "12345", "Online", t, None, "1")])                              # 12 xonali emas — o'tkaziladi
    k = C.parse_xlsx(blob)
    assert len(k["dcu"]) == 1 and k["dcu"][0]["online"] and k["dcu"][0]["iccid"] == "899989900357611956"
    assert len(k["meter"]) == 1 and k["meter"][0]["account"] == "0310095" and not k["meter"][0]["online"]
    assert C.stamp_from_name("Online_Device_Monitroing_Report_12122026_231313.xlsx") == datetime(2026, 12, 12, 23, 13, 13)


def test_cas_flow(client, admin, cas_clean):
    d1, d2 = _dids(client, admin)[:2]
    ht = _tuman(client, admin, "zv_c1", d1)
    ht2 = _tuman(client, admin, "zv_c2", d2)
    _setup(client, admin)
    a, b, c, d, e, f = iccids(6, 900)
    assert _receive(client, admin, "uzmobile", [a, b, c, d, e, f]).status_code == 200
    rid = _req(client, ht, d1, uzmobile=5).json()["id"]
    assert _issue(client, admin, rid, uzmobile=[a, b, c, d, e]).json()["ok"]
    sims = {s["iccid"]: s for s in client.get("/api/zayavka/sims?status=issued", headers=admin).json()["items"]}
    # tuman qo'lda o'rnatadi: c → D3 (konsentrator), d → X (CAS'da yo'q), e → M1 (hisoblagich)
    for ic, dev in ((c, "129200000003"), (d, "999999999999"), (e, "121200000001")):
        assert client.post(f"/api/zayavka/sims/{sims[ic]['id']}/install", json={"device_no": dev}, headers=ht).status_code == 200
    esp1, esp2 = _esp(client, admin, d1), _esp(client, admin, d2)
    t = datetime(2026, 12, 12, 23, 0, 0)
    dcu = cas_xlsx([(esp2, "DCU", "129200000001", "Online", t, a, None),          # a → avto o'rnatiladi, lekin boshqa tumanda
                    (esp1, "DCU", "129200000003", "Offline", t - timedelta(days=4), b, None),   # b: qurilmada c turibdi → busy
                    (esp1, "DCU", "129200000009", "Online", t, f, None)])          # f omborda — tegilmaydi
    # ruxsat: tuman rahbari yuklay olmaydi
    assert _up(client, ht, "Online_Device_Monitroing_Report_12122026_230000.xlsx", dcu).status_code == 403
    r = _up(client, admin, "Online_Device_Monitroing_Report_12122026_230000.xlsx", dcu)
    assert r.status_code == 200, r.text
    res = r.json()
    assert res["auto"] == 1 and not res["both"] and res["uploads"][0]["kind"] == "dcu" and res["uploads"][0]["rows"] == 3
    one = lambda ic: client.get(f"/api/zayavka/sims?q={ic}", headers=admin).json()["items"][0]  # noqa: E731
    sa = one(a)
    assert sa["status"] == "installed" and sa["device_no"] == "129200000001" and sa["auto"] and sa["installed_by"] == C.AUTO_BY
    assert sa["cas_state"] == "on" and sa["cas_warn"] == ["dist"] and esp2 in sa["cas_note"]
    assert sa["cas"]["kind"] == "dcu" and sa["cas"]["feeder"] == "Fider-1 10 kV" and sa["cas"]["tr"] == "TP-77"
    sb = one(b)
    assert sb["status"] == "issued" and sb["cas_warn"] == ["busy"] and c in sb["cas_note"]
    sc = one(c)
    assert sc["cas_state"] == "off" and sc["cas"]["days"] == 4 and sc["device_no"] == "129200000003"     # qo'lda kiritilgani qoladi
    assert one(d)["cas_state"] is None                       # faqat bitta fayl yuklangan — «CAS'da yo'q» deyilmaydi
    assert one(f)["status"] == "stock" and one(f)["cas_state"] is None
    # tarix: avtomatik o'rnatish
    hist = client.get(f"/api/zayavka/search?q={a}", headers=admin).json()["items"][0]["events"]
    assert any(ev["action"] == "cas_install" for ev in hist)
    # GPRS hisoblagichlar fayli
    met = cas_xlsx([(esp1, "Meter", "121200000001", "Offline", t - timedelta(days=2), None, "0310095")])
    r = _up(client, admin, "Online_Device_Monitroing_Report_12122026_231000.xlsx", met)
    assert r.status_code == 200 and r.json()["both"]
    se = one(e)
    assert se["cas_state"] == "off" and se["cas"]["account"] == "0310095" and se["cas"]["kind"] == "meter"
    sd = one(d)
    assert sd["cas_state"] == "none"                          # ikkala faylda ham yo'q
    # eski fayl rad etiladi
    r = _up(client, admin, "Online_Device_Monitroing_Report_11122026_100000.xlsx", met)
    assert r.status_code == 409 and "eski" in r.json()["detail"]
    # filtrlar va xulosa
    ids = lambda cas, h=admin: {s["iccid"] for s in client.get(f"/api/zayavka/sims?cas={cas}", headers=h).json()["items"]}  # noqa: E731
    assert ids("warn") == {a, b, d} and ids("none") == {d} and ids("off") == {c, e} and ids("on") == {a}
    assert ids("dist") == {a} and ids("busy") == {b} and ids("auto") == {a}
    sm = client.get("/api/zayavka/cas", headers=admin).json()
    assert sm["counts"]["installed"] == 4 and sm["counts"]["on"] == 1 and sm["counts"]["off"] == 2 and sm["counts"]["none"] == 1
    assert sm["counts"]["warn"] == 3 and sm["both"] and len(sm["history"]) == 2 and sm["devices"] == {"dcu": 3, "meter": 1}
    sv = client.get("/api/zayavka/svod", headers=admin).json()
    assert sv["cas"]["counts"]["auto"] == 1
    t1 = sv["total"]["all"]
    assert (t1["inst"], t1["dcu"], t1["meter"], t1["on"], t1["off"]) == (4, 2, 1, 1, 2)
    assert ids("dcu") == {a, c} and ids("meter") == {e}
    # tuman cheklovi: boshqa tuman rahbari hech narsa ko'rmaydi, tarixni ham ko'rmaydi
    s2 = client.get("/api/zayavka/cas", headers=ht2).json()
    assert s2["counts"]["installed"] == 0 and s2["history"] == [] and ids("warn", ht2) == set()
    assert ids("warn", ht) == {a, b, d}
    # Excel'da CAS ustunlari
    x = client.get("/api/zayavka/sims/download?cas=off", headers=admin)
    ws = openpyxl.load_workbook(io.BytesIO(x.content)).active
    heads = [c.value for c in ws[3]]
    assert "CAS holati" in heads and "CAS: hisob raqami" in heads and ws.max_row == 5
    # qidiruv qurilma raqami bo'yicha: CAS'dagi qurilma ma'lumoti
    sr = client.get("/api/zayavka/search?q=121200000001", headers=admin).json()
    assert sr["cas_device"]["account"] == "0310095" and sr["items"][0]["iccid"] == e
    assert client.get("/api/zayavka/search?q=121200000001", headers=ht2).json()["cas_device"] is None   # boshqa tuman
    # demontaj — CAS holati tozalanadi
    assert client.post(f"/api/zayavka/sims/{sa['id']}/uninstall", json={"note": "test"}, headers=admin).status_code == 200
    sa2 = one(a)
    assert sa2["status"] == "issued" and sa2["cas_state"] is None and sa2["cas_warn"] == []
    # qayta tekshiruv — a yana CAS bo'yicha avtomatik o'rnatiladi
    rr = _wait(client, admin, client.post("/api/zayavka/cas/recheck", headers=admin).json())
    assert rr["status"] == "done" and rr["result"]["auto"] == 1 and one(a)["status"] == "installed"
    assert len(client.get("/api/zayavka/cas", headers=admin).json()["jobs"]) == 4
