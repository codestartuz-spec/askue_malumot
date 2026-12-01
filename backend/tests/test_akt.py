"""Elektron aktlar: Excel o'qish, yuklash (qo'shish/yangilash/o'chirish), svod, o'sha kundagi holat, solishtirish,
ro'yxat va Excel eksport, ruxsatlar va tuman bo'yicha cheklash."""
import io
from datetime import datetime

import openpyxl
import pytest
from sqlalchemy import text

from app.db import SessionLocal
from app.services import akt as A

HEAD = ["№", "COATO", "Seriya raqami", "Abonent raqami", "Korxona nomi", "Pasport ma`lumotlari / STIR", " Shaxsh FIO", " Turi", " Manba",
        " Yaratilgan sana", " Muddati ", " Yuborilgan (rad etilgan sana)", " kVt/s", " Summa(so'm", "Huquqbuzarlik", " Holati",
        "Billingga kelib tushgan sanasi", "Billingdagi holati", "Izoh", "Manzil", " Inspektor FIO", "Qoidabuzarlik tafsiloti"]


def _row(i, serial, coato, turi, status, created="05.11.2026 10:00:00", kwt="1 000.000", summa="1 800 000.00", art="133-A"):
    return [i, coato, serial, "A1", "-", "AA1", "FIO", turi, "HET", created, "3", "06.11.2026 10:00:00" if status != "Yaratildi" else "",
            kwt, summa, art, status, "", "", "", "Manzil", "INSP", "tafsilot"]


def _xlsx(rows, stamp="01.12.2026 16:27:37", with_footer=True):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws["B1"], ws["C1"] = "Login:", "X"
    ws["B10"], ws["C10"] = "Yuklash sanasi:", stamp
    ws["H11"] = "Elektron Aktlar"
    for j, h in enumerate(HEAD, 1):                       # 14-qator sarlavha (1-13 — metama'lumot)
        ws.cell(14, j, h)
    r = 14
    for row in rows:
        r += 1
        for j, v in enumerate(row, 1):
            ws.cell(r, j, v)
    if with_footer:
        ws.cell(r + 3, 2, "Начальник ЭСП:  ")
    bio = io.BytesIO()
    wb.save(bio)
    return bio.getvalue()


@pytest.fixture()
def clean():
    with SessionLocal() as db:
        for t in ("akt_snapshots", "akt_acts", "akt_uploads", "akt_user_scope", "akt_districts"):
            db.execute(text(f"DELETE FROM {t}"))
        db.commit()
    yield


def _up(client, hdr, rows, stamp="01.12.2026 16:27:37", name="a.xlsx"):
    return client.post("/api/akt/upload", files={"file": (name, _xlsx(rows, stamp))}, headers=hdr)


def test_parse_header_stamp_numbers():
    p = A.parse_xlsx(_xlsx([_row(1, "S1", "10207", "Jismoniy", "Yuborildi", summa="4 665 600.00", kwt="1.5"),
                            _row(2, "S1", "10207", "Jismoniy", "Rad etildi"), _row(3, "S2", "10212", "Yuridik", "Yaratildi")]))
    assert p["stamp"] == datetime(2026, 12, 1, 16, 27, 37)
    assert len(p["rows"]) == 2 and p["dup"] == 1                     # takroriy seriya: oxirgisi qoladi, imzo qatori o'tkazib yuboriladi
    s1 = next(r for r in p["rows"] if r["serial"] == "S1")
    assert s1["status"] == "Rad etildi"
    assert str(A._dec("4 665 600.00", "0.01")) == "4665600.00"
    with pytest.raises(ValueError):
        A.parse_xlsx(_xlsx([]))
    bad = openpyxl.Workbook()
    bad.active.append(["a", "b"])
    bio = io.BytesIO()
    bad.save(bio)
    with pytest.raises(ValueError):
        A.parse_xlsx(bio.getvalue())


def test_upload_diff_snapshots_and_stale(client, admin, clean):
    r1 = _up(client, admin, [_row(1, "S1", "10207", "Jismoniy", "Yaratildi"), _row(2, "S2", "10207", "Yuridik", "Yuborildi"),
                              _row(3, "S3", "10212", "Jismoniy", "Yuborildi")], stamp="01.12.2026 10:00:00")
    assert r1.status_code == 200, r1.text
    assert (r1.json()["new"], r1.json()["changed"], r1.json()["removed"]) == (3, 0, 0)
    # ikkinchi yuklash: S1 holati o'zgardi, S3 yo'q, S4 yangi
    r2 = _up(client, admin, [_row(1, "S1", "10207", "Jismoniy", "Yuborildi"), _row(2, "S2", "10207", "Yuridik", "Yuborildi"),
                              _row(4, "S4", "77777", "Jismoniy", "Rad etildi")], stamp="02.12.2026 10:00:00")
    j = r2.json()
    assert (j["new"], j["changed"], j["removed"]) == (1, 1, 1) and j["changes"]["status"] == {"Yaratildi → Yuborildi": 1}
    assert "77777" in j["changes"]["new_districts"]
    # eski fayl rad etiladi
    assert _up(client, admin, [_row(1, "S1", "10207", "Jismoniy", "Yaratildi")], stamp="01.12.2026 09:00:00").status_code == 409
    # svod (yaratilgan sana): S1, S2, S4
    s = client.get("/api/akt/svod?mode=created", headers=admin).json()
    assert s["cells"]["10207"]["Jismoniy"]["Yuborildi"][0] == 1 and "10212" not in s["cells"]
    assert s["cells"]["77777"]["Jismoniy"]["Rad etildi"][0] == 1
    # o'sha kundagi holat: 01.12 — S1 hali «Yaratildi», S3 bor
    a1 = client.get("/api/akt/svod?mode=asof&date=2026-12-01", headers=admin).json()
    assert a1["cells"]["10207"]["Jismoniy"]["Yaratildi"][0] == 1 and "10212" in a1["cells"] and a1["current"] is False
    a2 = client.get("/api/akt/svod?mode=asof&date=2026-12-02&cmp=2026-12-01", headers=admin).json()
    assert a2["current"] is True and a2["cmp"]["cells"]["10212"]["Jismoniy"]["Yuborildi"][0] == 1
    assert client.get("/api/akt/svod?mode=asof&date=2026-11-01", headers=admin).json()["empty"] is True
    assert client.get("/api/akt/svod?mode=asof", headers=admin).status_code == 400
    assert client.get("/api/akt/svod?mode=created&from=xx", headers=admin).status_code == 400
    # tarix
    up = client.get("/api/akt/uploads", headers=admin).json()["items"]
    assert len(up) == 2 and up[0]["new"] == 1


def test_dashboard_list_and_export(client, admin, clean):
    rows = [_row(i, f"S{i}", "10207" if i % 2 else "10212", "Jismoniy" if i % 3 else "Yuridik",
                 "Rad etildi" if i % 4 == 0 else "Yuborildi", created=f"{(i % 27) + 1:02d}.10.2026 10:00:00", summa="1 000.00") for i in range(1, 41)]
    assert _up(client, admin, rows).status_code == 200
    d = client.get("/api/akt/dashboard", headers=admin).json()
    assert d["total"]["n"] == 40 and d["rej"]["n"] == 10 and d["rej"]["pct"] == 25.0 and d["total"]["summa"] == 40000.0
    assert sum(m["n"] for m in d["months"]) == 40 and {x["code"] for x in d["districts"]} == {"10207", "10212"}
    d2 = client.get("/api/akt/dashboard?from=2026-10-01&to=2026-10-05", headers=admin).json()
    assert 0 < d2["total"]["n"] < 40
    # ro'yxat: filtr, tartib, sahifa
    r = client.get("/api/akt/acts?coato=10207&status=Rad etildi", headers=admin).json()
    assert r["total"] == 0 or all(x["status"] == "Rad etildi" and x["coato"] == "10207" for x in r["rows"])
    r = client.get("/api/akt/acts?sort=summa&dir=asc&size=5&page=2", headers=admin).json()
    assert r["total"] == 40 and len(r["rows"]) == 5 and r["page"] == 2
    r = client.get("/api/akt/acts?q=S12", headers=admin).json()
    assert {x["serial"] for x in r["rows"]} >= {"S12"}
    # Excel eksport
    x = client.get("/api/akt/acts/download?status=Rad etildi&sort=serial", headers=admin)
    assert x.status_code == 200 and "attachment" in x.headers["content-disposition"]
    ws = openpyxl.load_workbook(io.BytesIO(x.content)).active
    assert ws.max_row == 11 and ws["A1"].value == "Seriya raqami" and ws["O2"].value == "Rad etildi"


def test_permissions_and_scope(client, admin, make_user, clean):
    assert _up(client, admin, [_row(1, "S1", "10207", "Jismoniy", "Yuborildi"), _row(2, "S2", "10212", "Yuridik", "Rad etildi")]).status_code == 200
    _, nobody = make_user([])
    _, view = make_user(["akt.view"])
    _, ana = make_user(["akt.analysis"])
    _, lst = make_user(["akt.list"])
    _, dl = make_user(["akt.download"])          # zanjir: akt.list ham qo'shiladi
    _, upl = make_user(["akt.upload"])
    _, stg = make_user(["akt.settings"])
    chk = [("get", "/api/akt/meta", [view, ana, lst, dl, upl, stg], [nobody]),
           ("get", "/api/akt/svod?mode=created", [view], [nobody, ana, lst, upl, stg]),
           ("get", "/api/akt/dashboard", [ana], [nobody, view, lst, upl, stg]),
           ("get", "/api/akt/acts", [lst, dl], [nobody, view, ana, upl, stg]),
           ("get", "/api/akt/acts/download", [dl], [nobody, view, ana, lst, upl, stg]),
           ("get", "/api/akt/uploads", [upl, stg], [nobody, view, ana, lst]),
           ("get", "/api/akt/settings", [stg], [nobody, view, upl])]
    for m, url, ok, no in chk:
        for h in ok:
            assert getattr(client, m)(url, headers=h).status_code == 200, (url, h)
        for h in no:
            assert getattr(client, m)(url, headers=h).status_code == 403, (url, h)
    assert client.post("/api/akt/upload", files={"file": ("a.xlsx", _xlsx([]))}, headers=view).status_code == 403
    # tuman bo'yicha cheklash (markaziy «Tumanlar»: Tuman rahbari roli)
    items = client.get("/api/districts", headers=admin).json()["items"]
    did = next(d["id"] for d in items if any(k["source"] == "coato" and k["key"] == "10207" for k in d["keys"]))
    r = client.post("/api/users", json={"username": "akt_tuman", "password": "Tuman@1234", "role": "tuman",
                                        "district_mode": "selected", "districts": [did]}, headers=admin)
    assert r.status_code == 200, r.text
    uid = r.json()["id"]
    only = {"Authorization": "Bearer " + client.post("/api/auth/login", json={"username": "akt_tuman", "password": "Tuman@1234"}).json()["token"]}
    s = client.get("/api/akt/svod?mode=created", headers=only).json()
    assert set(s["cells"]) == {"10207"} and [d["code"] for d in s["districts"]] == ["10207"]
    assert client.get("/api/akt/dashboard", headers=only).json()["total"]["n"] == 1
    assert client.get("/api/akt/acts?coato=10212", headers=only).json()["total"] == 0        # boshqa tuman — ko'rinmaydi
    assert client.get("/api/akt/acts", headers=only).json()["total"] == 1
    assert client.get("/api/akt/meta", headers=only).json()["scope"] == ["10207"]
    assert client.get("/api/akt/acts", headers=admin).json()["total"] == 2                   # sadmin — hamma
    # «hamma tuman»ga qaytarish
    client.patch(f"/api/users/{uid}", json={"district_mode": "all"}, headers=admin)
    assert client.get("/api/akt/acts", headers=only).json()["total"] == 2


def test_settings_districts(client, admin, clean):
    assert _up(client, admin, [_row(1, "S1", "10207", "Jismoniy", "Yuborildi"), _row(2, "S2", "77777", "Jismoniy", "Yuborildi")]).status_code == 200
    st = client.get("/api/akt/settings", headers=admin).json()["districts"]
    assert len(st) == 18 and next(d for d in st if d["code"] == "77777")["name"] == ""          # yangi kod bo'sh nom bilan
    st[0]["name"] = "Yangi nom"
    new = [{"code": d["code"], "name": d["name"] if d["code"] != "77777" else "Sinov tumani", "active": d["active"]} for d in st]
    r = client.put("/api/akt/settings", json={"districts": new}, headers=admin)
    assert r.status_code == 200 and next(d for d in r.json()["districts"] if d["code"] == "77777")["name"] == "Sinov tumani"
    assert client.get("/api/akt/acts", headers=admin).json()["rows"][0]["district"] in ("Sinov tumani", "G'uzor tumani", "Yangi nom")
    # takroriy nom / kod, aktli tumanni o'chirish
    assert client.put("/api/akt/settings", json={"districts": [*new, {"code": "88888", "name": "sinov tumani"}]}, headers=admin).status_code == 400
    assert client.put("/api/akt/settings", json={"districts": [*new, {"code": "10207", "name": "x"}]}, headers=admin).status_code == 400
    assert client.put("/api/akt/settings", json={"districts": [d for d in new if d["code"] != "77777"]}, headers=admin).status_code == 400
    # aktsiz yangi kod qo'shiladi va o'chiriladi
    ok = client.put("/api/akt/settings", json={"districts": [*new, {"code": "55555", "name": "Vaqtincha"}]}, headers=admin)
    assert ok.status_code == 200 and len(ok.json()["districts"]) == 19
    assert client.put("/api/akt/settings", json={"districts": new}, headers=admin).status_code == 200


def test_svod_download_xlsx_pdf(client, admin, clean):
    _up(client, admin, [_row(1, "S1", "10207", "Jismoniy", "Yaratildi"), _row(2, "S2", "10207", "Yuridik", "Yuborildi")], stamp="01.12.2026 10:00:00")
    for fmt, magic in (("xlsx", b"PK"), ("pdf", b"%PDF")):
        r = client.get(f"/api/akt/svod/download?fmt={fmt}&metric=summa&view=all", headers=admin)
        assert r.status_code == 200 and r.content[:4].startswith(magic), r.text[:200]
    r = client.get("/api/akt/svod/download?fmt=pdf&mode=asof&date=2026-12-02", headers=admin)
    assert r.status_code == 200
