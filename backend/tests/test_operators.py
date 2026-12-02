"""Aloqa operatorlari: Online Device Monitoring faylini o'qish (katak o'rni bilan, tilga bog'liq emas), sinxronlash
(qo'shish/yangilash/o'chirish), jadval, bugun offline bo'lganlar, nomma-nom ro'yxat, Excel, arxiv, solishtirish, ruxsatlar."""
import io
from datetime import datetime

import openpyxl
import pytest
from sqlalchemy import text

from app.db import SessionLocal
from app.services import operators as O

HEAD_EN = ["ESP", "Substation", "Feeder", "TP", "Device type", "Device No", "Status", "Online/Offline time", "Operator", "Lat", "Lon",
           "IP", "Port", "Server IP", "SIM", "Manager", "Manager phone", "Phone", "Account"]
HEAD_RU = ["ЭСП", "Подстанция", "Фидер", "ТП", "Тип устройства", "№ Устройства", "Статус", "Время онлайна/офлайна", "Оператор связи",
           "Широта", "Долгота", "IP-адрес устройства", "Порт оборудования", "Сервер IP", "Номер сим карты", "Имя менеджера",
           "Телефон менеджера", "Телефон", "Лицевой счет потребителя"]
G, K, Q = "G‘uzor TETK", "Koson TETK", "Qarshi ShETK"


def dev(no, esp, kind, st, t, oper, mgr="MGR"):
    return [esp, "NS 1", "F 10 kV", "12", kind, str(no), st, t, oper, 39.1, 66.1, "10.0.0.1", "5000", "srv", None, mgr, "3070", None, None]


def xlsx(rows, head=HEAD_EN, title="Report"):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append([title] * 19)
    ws.append(["Region / TR:Qashqadaryo HETK"] + [" "] * 18)
    ws.append(head)
    for r in rows:
        ws.append(r)
    bio = io.BytesIO()
    wb.save(bio)
    return bio.getvalue()


@pytest.fixture()
def clean():
    with SessionLocal() as db:
        for t in ("op_snapshots", "op_devices", "op_uploads"):
            db.execute(text(f"DELETE FROM {t}"))
        db.commit()
    yield


def up(client, hdr, rows, name="Online_Device_Monitroing_Report_02122026_085541.xlsx", **kw):
    return client.post("/api/operators/upload", files={"file": (name, xlsx(rows, **kw))}, headers=hdr)


def base_rows():
    return [dev(1, G, "DCU", "Online", "02/12/2026 08:00:00", "Ucell"),
            dev(2, G, "DCU", "Offline", "02/12/2026 03:00:00", "UMS"),             # bugun offline: faqat «Offline jami»
            dev(3, K, "DCU", "Offline", "30/11/2026 03:00:00", "Beeline"),         # 2 kun
            dev(4, K, "Meter", "Offline", "02/11/2026 03:00:00", "UZMOBILE"),      # 30 kun -> 1-30
            dev(5, K, "Meter", "Offline", "01/11/2026 03:00:00", None),            # 31 kun -> 30-90
            dev(6, Q, "Meter", "Offline", "01/01/2026 03:00:00", "Ucell"),         # 90+
            dev(7, Q, "Meter", "Online", "02/12/2026 08:00:00", "")]


def test_parse_by_position_and_language():
    p = O.parse_xlsx(xlsx(base_rows()))
    assert {k: len(v) for k, v in p["kinds"].items()} == {"dcu": 3, "meter": 4}
    ru = O.parse_xlsx(xlsx(base_rows(), head=HEAD_RU, title="Отчет по мониторингу сетевых устройств"))
    assert ru["kinds"]["dcu"][0]["devno"] == "1" and ru["kinds"]["meter"][2]["oper"] == "Ucell"
    ru_st = [dev(9, G, "Концентратор", "Оффлайн", "02/12/2026 08:00:00", "Билайн"), dev(10, G, "Счетчик", "Онлайн", "02/12/2026 08:00:00", "UMS")]
    r = O.parse_xlsx(xlsx(ru_st))
    assert r["kinds"]["dcu"][0]["online"] is False and r["kinds"]["dcu"][0]["oper"] == "Beeline" and r["kinds"]["meter"][0]["online"] is True
    assert O.stamp_from_name("Online_Device_Monitroing_Report_02122026_090436.xlsx") == datetime(2026, 12, 2, 9, 4, 36)
    with pytest.raises(ValueError):
        O.parse_xlsx(xlsx([]))
    assert O.label("Baxoriston ETK") == "Bahoriston ET" and O.label("Qarshi ShETK") == "Qarshi SHET" and O.label("G‘uzor TETK") == "G'uzor TET"


def test_upload_table_buckets(client, admin, clean):
    r = up(client, admin, base_rows())
    assert r.status_code == 200, r.text
    assert {i["kind"]: i["rows"] for i in r.json()["items"]} == {"dcu": 3, "meter": 4}
    t = client.get("/api/operators/table?kind=dcu", headers=admin).json()
    assert len(t["rows"]) == 17 and t["rows"][0]["name"] == "G'uzor TET" and t["rows"][-1]["name"] == "Qarshi SHET"
    g = next(x for x in t["rows"] if x["key"] == "g'uzor tetk")["v"]
    assert (g["j"], g["on"], g["off"], g["b1"], g["b2"], g["b3"]) == (2, 1, 1, 0, 0, 0)      # bugun offline faqat jamiga
    assert g["uc"] == 1 and g["mo"] == 1
    m = client.get("/api/operators/table?kind=meter", headers=admin).json()["total"]
    assert (m["j"], m["on"], m["off"], m["b1"], m["b2"], m["b3"]) == (4, 1, 3, 1, 1, 1)
    assert m["uz"] == 1 and m["nm"] == 2 and m["uc"] == 1
    a = client.get("/api/operators/table?kind=all", headers=admin).json()["total"]
    assert a["j"] == 7 and a["off"] == 5 and a["b1"] == 2 and a["b2"] == 1 and a["b3"] == 1


def test_sync_add_update_remove_and_order(client, admin, clean):
    assert up(client, admin, base_rows()).status_code == 200
    rows2 = [dev(1, G, "DCU", "Offline", "02/12/2026 10:00:00", "Ucell"),            # online -> offline
             dev(2, G, "DCU", "Offline", "02/12/2026 03:00:00", "UMS"),              # o'zgarmagan
             dev(8, G, "DCU", "Online", "02/12/2026 10:00:00", "Ucell")]             # yangi; 3 — faylda yo'q (o'chadi)
    r = up(client, admin, rows2, name="Online_Device_Monitroing_Report_03122026_090000.xlsx")
    assert r.status_code == 200, r.text
    it = {i["kind"]: i for i in r.json()["items"]}
    assert it["dcu"]["new"] == 1 and it["dcu"]["changed"] == 1 and it["dcu"]["removed"] == 1
    assert it["dcu"]["changes"]["status"] == {"Online → Offline": 1}
    assert "meter" not in it                                          # faylda hisoblagich yo'q — ularga tegilmaydi
    assert client.get("/api/operators/table?kind=meter", headers=admin).json()["total"]["j"] == 4
    lst = client.get("/api/operators/list?kind=dcu", headers=admin).json()
    assert sorted(x["devno"] for x in lst["rows"]) == ["1", "2", "8"]
    # eski fayl rad etiladi
    old = up(client, admin, rows2, name="Online_Device_Monitroing_Report_01122026_090000.xlsx")
    assert old.status_code == 409
    assert up(client, admin, [["x"] * 19]).status_code == 400
    assert client.post("/api/operators/upload", files={"file": ("a.txt", b"x")}, headers=admin).status_code == 400


def test_list_filters_download_and_sorting(client, admin, clean):
    up(client, admin, base_rows())
    L = lambda **k: client.get("/api/operators/list", params=k, headers=admin).json()  # noqa: E731
    assert L(kind="meter", status="off", bucket="b1")["rows"][0]["devno"] == "4"
    assert [x["devno"] for x in L(kind="meter", bucket="b2")["rows"]] == ["5"]
    assert [x["devno"] for x in L(kind="meter", bucket="b3")["rows"]] == ["6"]
    assert [x["devno"] for x in L(kind="dcu", bucket="today")["rows"]] == ["2"]
    assert L(kind="all", oper="Nomolum")["total"] == 2 and L(q="Koson")["total"] == 3 and L(esp="koson tetk")["total"] == 3
    r = L(kind="dcu", status="off", sort="days", dir="desc")["rows"]
    assert [x["devno"] for x in r] == ["3", "2"] and r[0]["days"] == 2 and r[1]["days"] == 0
    blob = client.get("/api/operators/list/download?kind=meter&status=off", headers=admin)
    assert blob.status_code == 200 and "Hisoblagich_Offline" in blob.headers["content-disposition"]
    ws = openpyxl.load_workbook(io.BytesIO(blob.content)).active
    assert ws.max_row == 4 and ws["E2"].value in ("4", "5", "6") and ws["A1"].value == "ESP"
    tb = client.get("/api/operators/table/download?kind=all", headers=admin)
    w2 = openpyxl.load_workbook(io.BytesIO(tb.content)).active
    assert w2["A1"].value == "T(SH)ET" and w2["B4"].value == "=C4+D4" and w2.max_row >= 21


def test_archive_compare_delete(client, admin, clean):
    up(client, admin, base_rows())
    up(client, admin, base_rows()[:3], name="Online_Device_Monitroing_Report_03122026_090000.xlsx")
    m = client.get("/api/operators/meta", headers=admin).json()
    assert m["days"]["dcu"] == ["2026-12-02", "2026-12-03"] and m["days"]["meter"] == ["2026-12-02"]
    t1 = client.get("/api/operators/table?kind=dcu&date=2026-12-02", headers=admin).json()
    t2 = client.get("/api/operators/table?kind=dcu&date=2026-12-03", headers=admin).json()
    assert t1["total"]["j"] == 3 and t2["total"]["j"] == 3 and t1["asof"]["dcu"]["day"] == "2026-12-02"
    assert client.get("/api/operators/table?kind=all&date=2026-12-05", headers=admin).json()["asof"]["meter"]["day"] == "2026-12-02"
    assert client.get("/api/operators/table?kind=all&date=2025-01-01", headers=admin).json()["empty"] is True
    h = client.get("/api/operators/uploads", headers=admin).json()["items"]
    assert len(h) == 3
    last_dcu = max((x for x in h if x["kind"] == "dcu"), key=lambda x: x["stamp"])
    first_dcu = min((x for x in h if x["kind"] == "dcu"), key=lambda x: x["stamp"])
    assert client.delete(f"/api/operators/uploads/{last_dcu['id']}", headers=admin).status_code == 409
    assert client.delete(f"/api/operators/uploads/{first_dcu['id']}", headers=admin).status_code == 200
    assert client.get("/api/operators/meta", headers=admin).json()["days"]["dcu"] == ["2026-12-03"]
    assert client.delete("/api/operators/uploads/999999", headers=admin).status_code == 404


def test_permissions_and_scope(client, admin, make_user, clean):
    up(client, admin, base_rows())
    _, view = make_user(["op.view"])
    _, lst = make_user(["op.view", "op.list", "op.download"])
    _, upl = make_user(["op.upload"])
    _, none = make_user([])
    assert client.get("/api/operators/table", headers=view).status_code == 200
    assert client.get("/api/operators/list", headers=view).status_code == 403
    assert client.get("/api/operators/table?date=2026-12-02", headers=view).status_code == 403     # solishtirish ruxsati yo'q
    assert client.get("/api/operators/list", headers=lst).status_code == 200
    assert client.get("/api/operators/list/download", headers=lst).status_code == 200
    assert client.get("/api/operators/table/download", headers=view).status_code == 403
    assert client.get("/api/operators/meta", headers=upl).status_code == 200
    assert client.get("/api/operators/table", headers=upl).status_code == 403
    assert up(client, view, base_rows()).status_code == 403 and up(client, upl, base_rows()).status_code == 200
    assert client.get("/api/operators/meta", headers=none).status_code == 403
    assert client.delete("/api/operators/uploads/1", headers=lst).status_code == 403
    # tuman bo'yicha cheklash
    items = client.get("/api/districts", headers=admin).json()["items"]
    did = next(d["id"] for d in items if any(k["source"] == "nom" and k["key"] == "koson tetk" for k in d["keys"]))
    r = client.post("/api/users", json={"username": "op_tuman", "password": "Tuman@1234", "role": "tuman",
                                        "district_mode": "selected", "districts": [did]}, headers=admin)
    assert r.status_code == 200, r.text
    only = {"Authorization": "Bearer " + client.post("/api/auth/login", json={"username": "op_tuman", "password": "Tuman@1234"}).json()["token"]}
    t = client.get("/api/operators/table?kind=all", headers=only).json()
    assert [x["key"] for x in t["rows"]] == ["koson tetk"] and t["total"]["j"] == 3
    assert client.get("/api/operators/list", headers=only).json()["total"] == 3
    assert client.get("/api/operators/list?esp=qarshi%20shetk", headers=only).json()["total"] == 0
    assert up(client, only, base_rows()).status_code == 403
    assert client.get("/api/operators/meta", headers=only).json()["scope"] == ["koson tetk"]


def test_wrong_declared_dimension():
    """CAS fayli ba'zan o'lchamini A1 deb yozadi: read_only rejimida faqat 1-qator o'qilib qolmasligi kerak."""
    import zipfile
    src = xlsx(base_rows())
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(src)) as zi, zipfile.ZipFile(out, "w") as zo:
        for it in zi.infolist():
            data = zi.read(it.filename)
            if it.filename.startswith("xl/worksheets/sheet"):
                import re
                data = re.sub(rb'<dimension ref="[^"]*"/>', b'<dimension ref="A1"/>', data)
            zo.writestr(it, data)
    p = O.parse_xlsx(out.getvalue())
    assert {k: len(v) for k, v in p["kinds"].items()} == {"dcu": 3, "meter": 4}


def test_shrink_warning_and_force(client, admin, clean):
    many = [dev(1000 + i, G, "DCU", "Online", "02/12/2026 08:00:00", "Ucell") for i in range(300)]
    assert up(client, admin, many).status_code == 200
    part = [dev(1000 + i, G, "DCU", "Offline", "02/12/2026 08:00:00", "Ucell") for i in range(10)]
    r = up(client, admin, part, name="Online_Device_Monitroing_Report_03122026_090000.xlsx")
    assert r.status_code == 409 and r.json()["detail"].startswith("Ogohlantirish")
    assert client.get("/api/operators/list?kind=dcu", headers=admin).json()["total"] == 300      # hech narsa o'zgarmadi
    r = client.post("/api/operators/upload?force=true", files={"file": ("Online_Device_Monitroing_Report_03122026_090000.xlsx", xlsx(part))}, headers=admin)
    assert r.status_code == 200 and r.json()["items"][0]["removed"] == 290
