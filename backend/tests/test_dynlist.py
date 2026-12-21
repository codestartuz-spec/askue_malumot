"""v22: Dinamika nomma-nom ro'yxatlari (fayl turini aniqlash, faqat Qashqadaryo, bo'laklab yuklash, ro'yxat/Excel,
mehmon uchun shaxsiy ustunlar) va PDF 5-beti (8-jadval)."""
import hashlib
import io
import os
import time

from openpyxl import Workbook, load_workbook

from app.services import dynlist as L
from app.services import republic as R
from tests.conftest import FIX


def _xlsx(head, rows, sheet="Sheet1") -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = sheet
    ws.append(head)
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


OTKL_H = ["No.", "ESP", "Substation", "Feeder", "TR No.", "Account ID", "Customer Type", "Customer Name", "Meter No.",
          "Communication Type", "Manager Name", "Manager Phone", "Not Collected Period(day)", "Not Collected Period(time)",
          "GPS(X,Y)", "Install Address", "Billing Status"]
OFF_H = ["ESP", "Cus_type", "Meter", "no_daily_day", "2-7 ", "7-30", "30-90", "90 dan katta", "PTES_name"]
CAS_H = ["soato", "meterno", "customertype", "accountid", "cas_customer_type", "cas_account_id", "customer_type_xato",
         "account_id_xato", "casda_mavjud_emas", "is_askue", "Not_askue", "Jami_1", "account_id_xato3", "customer_type_xato3"]
UMU_H = ["SOATO", "INSTALL_METER_NO", "METER_PNT_NO", "CUSTOMER", "COM_TYPE", "DEV_STATUS"]


def _otkl():
    return _xlsx(OTKL_H, [
        [1, "Koson TETK", "NS Koson", "F-1", "12", "411", "Industrial", "Ali Valiyev", "123200000001", "PLC", "Usta", "+998901112233",
         10, "1:00", "38.8,65.8", "Koson sh.", "Отключен"],
        [2, "Dehqonobod ETK", "NS X", "F", "1", "1", "Residential", "Boshqa viloyat", "1", "PLC", "", "", 1, "", "", "", "Отключен"],
        [3, "Qarshi ShETK", "NS Q", "F-2", "7", "412", "Residential", "Hasan", "123200000002", "PLC", "Usta2", "998912223344",
         5, "", ",", "", "Отключен"],
    ])


def _off():
    return _xlsx(OFF_H, [
        ["Koson TETK", "Residential", "121200000001", 12, 0, 1, 0, 0, "Qashqadaryo HETK"],
        ["Koson TETK", "Industrial", "121200000002", 40, 0, 0, 1, 0, "Qashqadaryo HETK"],
        ["Kitob TETK", "Balance Meter", "121200000003", 120, 0, 0, 0, 1, "Qashqadaryo HETK"],
        ["Amudaryo TETK", "Residential", "121200000004", 50, 0, 0, 1, 0, "Qoraqalpoq HETK"],
    ])


def test_detect_and_filter():
    r = L.parse_file(_otkl(), "a.xlsx")
    assert r["kind"] == "otkl" and r["rows_total"] == 3 and [x[0] for x in r["rows"]] == ["Koson t.", "Qarshi sh."]
    r = L.parse_file(_off(), "b.xlsx")
    assert r["kind"] == "offline" and len(r["rows"]) == 3
    b = L.bits("offline")
    assert sum(1 for x in r["rows"] if x[1] & b["d30"]) == 1 and sum(1 for x in r["rows"] if x[1] & b["res"]) == 1
    assert r["rows"][0][2][3] == "7-30 kun"
    # bir xil ustunli uchta CAS fayli — ustun yig'indisi bo'yicha ajratiladi
    kir = _xlsx(CAS_H, [["10229", "1", "P", "1", None, None, 1, 1, 1, 1, 0, 1, 0, 0], ["03202", "2", "P", "2", None, None, 1, 1, 1, 1, 0, 1, 0, 0]])
    mos = _xlsx(CAS_H, [["10229", "1", "J", "1", None, None, 0, 0, 0, 0, 1, 0, 0, 0], ["10401", "2", "P", "2", None, None, 0, 0, 0, 0, 1, 0, 0, 0]])
    nom = _xlsx(CAS_H, [["10229", "1", "P", "1", "P", "9", 0, 1, 0, 1, 0, 1, 1, 0], ["10240", "2", "J", "2", "P", "2", 1, 0, 0, 1, 0, 1, 0, 1],
                        ["10240", "3", "J", "3", "J", "3", 0, 0, 0, 1, 0, 0, 0, 0]])
    assert L.parse_file(kir, "k.xlsx")["kind"] == "kirmagan"
    m = L.parse_file(mos, "m.xlsx")
    assert m["kind"] == "mosemas" and {x[0] for x in m["rows"]} == {"Koson t.", "Qarshi sh."}
    assert L.parse_file(nom, "n.xlsx")["kind"] == "nomut"
    u = L.parse_file(_xlsx(UMU_H, [["10231", "1", "2", "Res", "PLC", "Installed"], ["03236", "3", "4", "Ind", "PLC", "Installed"]],
                           sheet="Aloqaga chiqmagan"), "u.xlsx")
    assert u["kind"] == "umuman" and [x[0] for x in u["rows"]] == ["Baxoriston ETK"]


def test_unknown_file_rejected():
    import pytest
    from fastapi import HTTPException
    with pytest.raises(HTTPException):
        L.parse_file(_xlsx(["a", "b"], [[1, 2]]), "x.xlsx")


def _upload(client, h, files, day="2026-11-23"):
    st = client.post("/api/dynlist/upload/start", json={"date": day, "files": [{"name": n, "size": len(b)} for n, b in files]}, headers=h)
    assert st.status_code == 200, st.text
    st = st.json()
    cs = st["chunk_size"]
    for idx, (_n, b) in enumerate(files):
        for i in range(st["files"][idx]["chunks"]):
            c = b[i * cs:(i + 1) * cs]
            r = client.put(f"/api/dynlist/upload/{st['token']}/{idx}/{i}", content=c,
                           headers={**h, "x-chunk-sha256": hashlib.sha256(c).hexdigest(), "content-type": "application/octet-stream"})
            assert r.status_code == 200, r.text
    j = client.post(f"/api/dynlist/upload/{st['token']}/finish", json={}, headers=h)
    assert j.status_code == 200, j.text
    j = j.json()
    for _ in range(100):
        if j["status"] in ("done", "error"):
            break
        time.sleep(0.2)
        j = client.get(f"/api/dynlist/jobs/{j['id']}", headers=h).json()
    return j


def test_upload_list_excel_and_guest(client, admin, make_user):
    j = _upload(client, admin, [("otkl.xlsx", _otkl()), ("off.xlsx", _off())])
    assert j["status"] == "done", j
    assert {d["kind"] for d in j["result"]["done"]} == {"otkl", "offline"}
    meta = client.get("/api/dynlist/meta", headers=admin).json()
    assert meta["files"]["otkl"]["date"] == "2026-11-23" and meta["files"]["offline"]["rows"] == 3
    assert meta["spec"]["2:9"] == ["otkl"]
    r = client.get("/api/dynlist/list?page=2&col=1&row=Koson%20t.", headers=admin).json()
    assert r["secs"][0]["total"] == 2 and {t["name"]: t["n"] for t in r["tumans"]} == {"Koson t.": 2, "Kitob t.": 1}
    r = client.get("/api/dynlist/list?page=2&col=7", headers=admin).json()          # 1-3 oy
    assert r["secs"][0]["total"] == 1 and r["secs"][0]["rows"][0]["d"][0] == "121200000002"
    r = client.get("/api/dynlist/list?page=2&col=1&q=0003", headers=admin).json()
    assert r["secs"][0]["total"] == 1
    r = client.get("/api/dynlist/list?page=2&col=9", headers=admin).json()
    cols = [c["k"] for c in r["secs"][0]["cols"]]
    rows = r["secs"][0]["rows"]
    assert [x["t"] for x in rows] == ["Qarshi sh.", "Koson t."]                       # PDF dagi tuman tartibida
    assert rows[1]["d"][cols.index("Telefon")] == "+998901112233"
    x = client.get("/api/dynlist/list.xlsx?page=2&col=9", headers=admin)
    assert x.status_code == 200
    ws = load_workbook(io.BytesIO(x.content)).active
    assert ws.max_row == 3 + 2 and ws.cell(row=5, column=2).value == "Koson t."
    assert client.get("/api/dynlist/list?page=3&col=1", headers=admin).status_code == 404     # 3-jadvalda ro'yxat yo'q
    # ruxsatlar
    _, hv = make_user(["republic.view"])
    assert client.get("/api/dynlist/list?page=2&col=1", headers=hv).status_code == 200
    assert client.get("/api/dynlist/list.xlsx?page=2&col=1", headers=hv).status_code == 403
    assert client.post("/api/dynlist/upload/start", json={"files": [{"name": "a.xlsx", "size": 1}]}, headers=hv).status_code == 403
    _, hn = make_user(["nation.view"])
    assert client.get("/api/dynlist/list?page=2&col=1", headers=hn).status_code == 403
    # mehmon: ism/telefon ustunlari yashirin
    name = f"mehdl_{os.getpid()}"
    from datetime import date, timedelta
    assert client.post("/api/users", json={"username": name, "password": "Mehm0n!pass", "full_name": "M", "role": "mehmon",
                                           "expires": (date.today() + timedelta(days=3)).isoformat()}, headers=admin).status_code == 200
    from tests.conftest import login
    lr = login(client, name, "Mehm0n!pass", device=f"dv{name}".ljust(20, "x"))
    hg = {"Authorization": f"Bearer {lr.json()['token']}"}
    client.post("/api/auth/terms/accept", headers=hg)
    g = client.get("/api/dynlist/list?page=2&col=9", headers=hg)
    assert g.status_code == 200, g.text
    gc = [c["k"] for c in g.json()["secs"][0]["cols"]]
    assert "Telefon" not in gc and "Iste'molchi" not in gc and g.json()["secs"][0]["hidden"] == 5
    # yangi yuklash shu turni to'liq almashtiradi
    j = _upload(client, admin, [("off2.xlsx", _xlsx(OFF_H, [["Nishon TETK", "Residential", "9", 8, 0, 1, 0, 0, "Qashqadaryo HETK"]]))], "2026-11-24")
    assert j["status"] == "done"
    meta = client.get("/api/dynlist/meta", headers=admin).json()
    assert meta["files"]["offline"]["rows"] == 1 and meta["files"]["offline"]["date"] == "2026-11-24"
    assert meta["files"]["otkl"]["date"] == "2026-11-23"
    # tanib bo'lmaydigan fayl — xato
    j = _upload(client, admin, [("bad.xlsx", _xlsx(["x"], [[1]]))])
    assert j["status"] == "error" and "aniqlanmadi" in (j["error"] or "")


def test_parse_p5_fixtures():
    for f, nc, total in (("republic_2026-11-20.pdf", 8425, 832366), ("republic_2026-11-23.pdf", 8078, 832403)):
        data = (FIX / f).read_bytes()
        p = R.parse_p5(data)
        assert p and p["chiqmagan"] == nc and p["total"] == total and len(p["tumans"]) == 17
        assert sum(t["nc"] for t in p["tumans"]) == nc
        rep = R.parse_report(data)
        pages = {x["n"]: x for x in rep["pages"]}
        assert sum(t["mu"] for t in p["tumans"]) == pages[4]["cells"][5]["v"]
        last = p["days"][-1]
        assert last["d"] == f[9:19] and last["off"] == pages[2]["cells"][1]["v"] and last["long"] == pages[3]["cells"][1]["v"]
        assert [len(t["rows"]) for t in p["tops"]] == [4, 4] and rep["p5"] == p


def test_p5_endpoints(client, admin, make_user):
    for f in ("republic_2026-11-20.pdf", "republic_2026-11-23.pdf"):
        r = client.post("/api/republic/upload", files={"file": (f, (FIX / f).read_bytes(), "application/pdf")}, headers=admin)
        assert r.status_code == 200, r.text
    r = client.get("/api/republic/p5?b=2026-11-23&mode=kun", headers=admin).json()
    assert r["cur"]["chiqmagan"] == 8078 and r["a"] == "2026-11-20" and r["base"]["chiqmagan"] == 8425
    assert [h["d"] for h in r["hist"]][-2:] == ["2026-11-20", "2026-11-23"]
    _, hu = make_user([])                                     # Bosh sahifa bloki — hamma ko'radi
    h = client.get("/api/rdash/p5", headers=hu)
    assert h.status_code == 200 and h.json()["cur"]["chiqmagan"] is not None
    assert client.get("/api/republic/p5", headers=hu).status_code == 403


def test_p5_pie_and_downloads(client, admin):
    """v23: 8-jadval doirasi — Jami = 48 soatda chiqqanlar + chiqmay qolganlar + umuman + otkl.; PDF/Excel'da sahifa."""
    for f in ("republic_2026-11-20.pdf", "republic_2026-11-23.pdf"):
        client.post("/api/republic/upload", files={"file": (f, (FIX / f).read_bytes(), "application/pdf")}, headers=admin)
    pie = client.get("/api/republic/p5?b=2026-11-23&mode=kun", headers=admin).json()["cur"]["pie"]
    assert pie["jami"] == pie["h48"] + pie["qol"] + pie["um"] + pie["otkl"] and pie["um"] == 8078
    pdf = client.get("/api/republic/download?fmt=pdf&b=2026-11-23&a=2026-11-20", headers=admin)
    assert pdf.status_code == 200
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(pdf.content)
    assert tuple(round(x) for x in doc[len(doc) - 1].get_size()) == (792, 612)          # oxirgi sahifa — 8-jadval (yotiq)
    xl = client.get("/api/republic/download?fmt=xlsx&b=2026-11-23&a=2026-11-20", headers=admin)
    assert xl.status_code == 200
    import io
    import openpyxl
    assert "8-jadval (5-bet)" in openpyxl.load_workbook(io.BytesIO(xl.content)).sheetnames


def test_nation_p5(client, admin, make_user):
    """R-Dinamika «umuman aloqaga chiqmagan» sahifasi: 14 viloyat, yig'indilar va 8-jadval endpoint."""
    from app.services import nation as N
    data = (FIX / "nation_2026-11-27.pdf").read_bytes()
    rep = N.parse_report(data)
    p = rep["p5"]
    pages = {x["n"]: x for x in rep["pages"]}
    assert p["chiqmagan"] == 59077 and len(p["tumans"]) == 14 and sum(t["nc"] for t in p["tumans"]) == 59077
    assert sum(t["mu"] for t in p["tumans"]) == pages[4]["cells"][5]["v"] and p["days"][-1]["d"] == "2026-11-27"
    for f in ("nation_2026-11-26.pdf", "nation_2026-11-27.pdf"):
        r = client.post("/api/nation/upload", files={"file": (f, (FIX / f).read_bytes(), "application/pdf")}, headers=admin)
        assert r.status_code == 200, r.text
    r = client.get("/api/nation/p5?b=2026-11-27&mode=kun", headers=admin).json()
    assert r["a"] == "2026-11-26" and r["cur"]["pie"]["um"] == 59077 and r["cur"]["pie"]["otkl"] == pages[2]["cells"][9]["v"]
    _, hu = make_user([])
    assert client.get("/api/nation/p5", headers=hu).status_code == 403
    h = client.get("/api/rdash/home?kind=nation", headers=hu).json()
    assert h["um"]["jam"][-1] == 59077
    assert client.get("/api/nation/download?fmt=xlsx&b=2026-11-27", headers=admin).status_code == 200


def test_send_lists_to_telegram(client, admin, make_user, fake_tg):
    """v25: belgilangan ro'yxatlar — har biri alohida Excel (faqat Qashqadaryo qatorlari, to'liq ustunlar)."""
    from sqlalchemy import text
    from app.db import engine, upsert_kv
    from app.services import telegram as tgs
    j = _upload(client, admin, [("otkl.xlsx", _otkl()), ("off.xlsx", _off())])
    assert j["status"] == "done", j
    with engine.begin() as c:
        upsert_kv(c, "tg_token", "x")
    tgs.upsert_chat({"id": -100777, "title": "Royxat guruh", "type": "supergroup"}, source="manual")
    with engine.begin() as c:
        cid = c.execute(text("SELECT id FROM tg_chats WHERE chat_id='-100777'")).scalar()
    assert client.post("/api/dynlist/send", json={"kinds": [], "chat_ids": [cid]}, headers=admin).status_code == 400
    assert client.post("/api/dynlist/send", json={"kinds": ["tp"], "chat_ids": [cid]}, headers=admin).status_code == 400   # yuklanmagan
    _, hv = make_user(["republic.view"])
    assert client.post("/api/dynlist/send", json={"kinds": ["otkl"], "chat_ids": [cid]}, headers=hv).status_code == 403
    r = client.post("/api/dynlist/send", json={"kinds": ["offline", "otkl"], "chat_ids": [cid], "ack": True}, headers=admin)
    assert r.status_code == 200, r.text
    for _ in range(60):
        st = client.get(f"/api/reports/send/{r.json()['id']}", headers=admin).json()
        if st["status"] != "running":
            break
        time.sleep(0.2)
    assert st["status"] == "done", st
    sent = [s for s in fake_tg if s[0] == "-100777"]
    assert [s[1] for s in sent] == ["Aloqadan chiqib ketgan hisoblagichlar (23.11.2026).xlsx",          # ORDER tartibida
                                    "Billingda Отключен statusidagi hisoblagichlar (23.11.2026).xlsx"]
    name, blob = L.kind_file(__import__("app.db", fromlist=["SessionLocal"]).SessionLocal(), "otkl", "Qashqadaryo HETK")
    ws = load_workbook(io.BytesIO(blob)).active
    heads = [c.value for c in ws[3]]
    assert "Telefon" in heads and "Iste'molchi" in heads and ws.max_row == 3 + 2
    assert ws.cell(row=4, column=2).value == "Qarshi sh."
