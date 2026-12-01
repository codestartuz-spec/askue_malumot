"""Yo'qotishlar bo'limi: hisoblash, Excel o'qish/yozish, saqlash/yangilash/o'chirish, ruxsatlar, dashboard, sozlamalar."""
import io
from decimal import Decimal

import openpyxl
import pytest

from app.services import loss as L
from conftest import FIX

ALL = ["loss.view", "loss.analysis", "loss.add", "loss.edit", "loss.download", "loss.history", "loss.delete", "loss.settings"]


def _cfg():
    return {**L.DEFAULT_CFG}


def _parse(name):
    return L.parse_xlsx((FIX / name).read_bytes(), _cfg())


def _body(parsed, note=""):
    return {"rows": parsed["rows"], "note": note}


def test_calc_and_dec():
    c = L.calc(*(L.dec(x) for x in ("100", "10", "20", "60", "25,5")))
    assert (c["d"], c["f"], c["g"], c["j"]) == (Decimal("110"), Decimal("90"), Decimal("85.5"), Decimal("4.5"))
    assert c["loss_pct"] == 18.18 and c["diff_pct"] == 5.0
    assert L.dec("-5 974,652") == Decimal("-5974.652")          # manfiyga ruxsat
    for bad in ("", None, "abc", "1e999999", True):
        with pytest.raises(ValueError):
            L.dec(bad)


def test_parse_real_files():
    for name, per, tot_b in (("loss_2026-09.xlsx", "2026-09", Decimal("444447.324")), ("loss_2026-10.xlsx", "2026-10", Decimal("331812.714"))):
        p = _parse(name)
        assert p["period"] == per and len(p["rows"]) == 17 and not p["missing"] and not p["errors"] and not p["unknown"]
        assert not p["warnings"]
        assert sum(Decimal(r["b"]) for r in p["rows"]) == tot_b
    # Косон, oktabr — manfiy aholi qiymati o'qiladi
    k = {r["key"]: r for r in _parse("loss_2026-10.xlsx")["rows"]}["d09"]
    assert Decimal(k["h"]) == Decimal("-5974.652")


def test_flags():
    cfg = _cfg()
    c = L.calc(*(Decimal(x) for x in ("24955.072", "828.212", "4984.240", "-5974.652", "8400.060")))
    codes = {f["code"] for f in L.flags(c, None, cfg)}
    assert {"neg", "diff"} <= codes and "loss" not in codes          # 19,3% < 20% chegara
    hi = L.calc(*(Decimal(x) for x in (100, 0, 30, 35, 35)))
    assert any(f["code"] == "loss" for f in L.flags(hi, None, cfg))
    p = L.calc(*(Decimal(x) for x in (100, 0, 10, 50, 50)))
    n = L.calc(*(Decimal(x) for x in (200, 0, 10, 50, 50)))
    assert any(f["code"] == "jump" for f in L.flags(n, p, cfg))


def test_export_roundtrip():
    p = _parse("loss_2026-10.xlsx")
    rows = [{"key": r["key"], "name": next(d["name"] for d in L.DEFAULT_CFG["districts"] if d["key"] == r["key"]),
             **{c: Decimal(r[c]) for c in L.COLS}} for r in p["rows"]]
    blob = L.build_xlsx(rows, "10-2026")
    wb = openpyxl.load_workbook(io.BytesIO(blob))
    ws = wb.active
    assert ws["B5"].value == "=SUM(B6:B22)" and ws["D6"].value == "=B6+C6" and ws["J22"].value == "=F22-G22"
    assert ws["B23"].value == "1=2+3"
    back = L.parse_xlsx(blob, _cfg())
    assert back["period"] == "2026-10" and not back["missing"] and not back["warnings"]
    assert {r["key"]: {c: Decimal(r[c]) for c in L.COLS} for r in back["rows"]} == {r["key"]: {c: r[c] for c in L.COLS} for r in rows}
    pdf = L.build_pdf(rows, "10-2026")
    assert pdf.startswith(b"%PDF") and len(pdf) > 3000


def test_api_flow(client, admin, make_user):
    s9, s10 = _parse("loss_2026-09.xlsx"), _parse("loss_2026-10.xlsx")
    _, viewer = make_user(["loss.view", "loss.analysis", "loss.download"])
    _, adder = make_user(["loss.view", "loss.add"])
    _, editor = make_user(["loss.view", "loss.add", "loss.edit", "loss.history", "loss.delete"])
    _, nobody = make_user(["view.obxod"])
    assert client.get("/api/loss/meta", headers=nobody).status_code == 403

    # yangi oy: qo'shish ruxsati kifoya; to'liq bo'lmagan qator rad etiladi
    bad = client.put("/api/loss/months/2026-09", json={"rows": s9["rows"][:10]}, headers=adder)
    assert bad.status_code == 400 and "qator yo'q" in bad.json()["detail"]
    r = client.put("/api/loss/months/2026-09", json=_body(s9, "sentabr"), headers=adder)
    assert r.status_code == 200, r.text
    assert r.json()["total"]["b"] == 444447.324 and r.json()["total"]["j"] == pytest.approx(11568.677, abs=0.001)
    # shu oyni qayta yuklash — faqat yangilash ruxsati bilan
    assert client.put("/api/loss/months/2026-09", json=_body(s9), headers=adder).status_code == 403
    assert client.get("/api/loss/months/2026-09/form", headers=adder).status_code == 403
    # oktabr (manfiy qiymat bilan) kiritiladi, ogohlantirish chiqadi
    pv = client.post("/api/loss/months/2026-10/preview", json=_body(s10), headers=adder).json()
    assert not pv["exists"] and any(f["code"] == "neg" for f in pv["flags"])
    r = client.put("/api/loss/months/2026-10", json=_body(s10), headers=editor)
    assert r.status_code == 200
    kos = next(x for x in r.json()["rows"] if x["key"] == "d09")
    assert kos["h"] == -5974.652 and {f["code"] for f in kos["flags"]} >= {"neg", "diff"}

    # yangilash: bitta qiymat o'zgaradi — tarixda eski/yangi qiymat
    rows = [dict(x) for x in s10["rows"]]
    rows[8]["h"] = "6000,5"
    pv = client.post("/api/loss/months/2026-10/preview", json={"rows": rows}, headers=editor).json()
    assert pv["exists"] and pv["n_changes"] == 1 and pv["changes"][0]["old"] == -5974.652 and pv["changes"][0]["new"] == 6000.5
    assert client.put("/api/loss/months/2026-10", json={"rows": rows, "note": "tuzatildi"}, headers=editor).status_code == 200
    h = client.get("/api/loss/history?period=2026-10", headers=editor).json()
    assert [x["action"] for x in h["items"]] == ["update", "create"] and h["items"][0]["items"][0]["old"] == -5974.652
    assert client.get("/api/loss/history", headers=viewer).status_code == 403
    # bir xil qiymat qayta saqlansa tarixga yozilmaydi
    client.put("/api/loss/months/2026-10", json={"rows": rows}, headers=editor)
    assert client.get("/api/loss/history?period=2026-10", headers=editor).json()["total"] == 2

    # ko'rish va yuklab olish
    m = client.get("/api/loss/months/2026-10", headers=viewer).json()
    assert len(m["rows"]) == 17 and m["note"] == ""
    for fmt, mode in (("xlsx", "month"), ("pdf", "month"), ("xlsx", "ytd"), ("pdf", "ytd")):
        d = client.get(f"/api/loss/months/2026-10/download?fmt={fmt}&mode={mode}", headers=viewer)
        assert d.status_code == 200 and len(d.content) > 3000, (fmt, mode)
    assert client.get("/api/loss/months/2026-10/download?fmt=xlsx", headers=adder).status_code == 403
    # yil boshidan = sentabr + oktabr
    ytd = openpyxl.load_workbook(io.BytesIO(client.get("/api/loss/months/2026-10/download?fmt=xlsx&mode=ytd", headers=viewer).content)).active
    assert ytd["B6"].value == pytest.approx(2233.805 + 1636.367, abs=0.001)

    # dashboard
    dm = client.get("/api/loss/dashboard?mode=month&period=2026-10", headers=viewer).json()
    assert dm["cur"]["b"] == pytest.approx(331812.714 , abs=0.001) and dm["prev"]["b"] == 444447.324 and len(dm["series"]) == 2
    dy = client.get("/api/loss/dashboard?mode=ytd&period=2026-10", headers=viewer).json()
    assert dy["included"] == ["2026-09", "2026-10"] and len(dy["months"]) == 2 and dy["heat"]["months"] == ["Sen", "Okt"]
    assert dy["cur"]["b"] == pytest.approx(444447.324 + 331812.714, abs=0.001) and len(dy["missing"]) == 8   # yanvar–avgust kiritilmagan
    assert client.get("/api/loss/dashboard", headers=adder).status_code == 403
    cp = client.get("/api/loss/compare?a=2026-09&b=2026-10", headers=viewer).json()
    assert len(cp["rows"]) == 17 and cp["ta"]["b"] == 444447.324

    # o'chirish
    assert client.delete("/api/loss/months/2026-09", headers=viewer).status_code == 403
    assert client.delete("/api/loss/months/2026-09", headers=editor).status_code == 200
    assert client.get("/api/loss/months/2026-09", headers=viewer).status_code == 404
    assert client.get("/api/loss/history?period=2026-09", headers=editor).json()["items"][0]["action"] == "delete"
    assert len(client.get("/api/loss/dashboard?mode=ytd&period=2026-10", headers=viewer).json()["missing"]) == 9
    client.delete("/api/loss/months/2026-10", headers=editor)


def test_parse_endpoint_and_settings(client, admin, make_user):
    _, adder = make_user(["loss.view", "loss.add"])
    blob = (FIX / "loss_2026-09.xlsx").read_bytes()
    r = client.post("/api/loss/parse", files={"file": ("a.xlsx", blob, "application/octet-stream")}, headers=adder)
    assert r.status_code == 200 and r.json()["period"] == "2026-09" and len(r.json()["rows"]) == 17
    assert client.post("/api/loss/parse", files={"file": ("a.csv", b"x", "text/csv")}, headers=adder).status_code == 400
    assert client.post("/api/loss/parse", files={"file": ("a.xlsx", b"not-excel", "x")}, headers=adder).status_code == 400

    _, cfgu = make_user(["loss.view", "loss.settings", "loss.add"])
    st = client.get("/api/loss/settings", headers=cfgu).json()
    assert len(st["districts"]) == 17 and st["diff_pct"] == 10
    ds = [{"key": d["key"], "name": d["name"]} for d in st["districts"]]
    # yangi tuman qo'shish, nomini o'zgartirish, chegara
    ds[0]["name"] = "Бахористон тумани (янги)"
    ds.append({"key": "", "name": "Янги туман"})
    r = client.put("/api/loss/settings", json={"districts": ds, "diff_pct": 12, "jump_pct": 25, "loss_pct": 18}, headers=cfgu)
    assert r.status_code == 200 and len(r.json()["districts"]) == 18 and r.json()["districts"][-1]["key"] == "d18"
    # takroriy nom rad etiladi
    dup = [*ds, {"key": "", "name": "янги туман"}]
    assert client.put("/api/loss/settings", json={"districts": dup, "diff_pct": 12, "jump_pct": 25, "loss_pct": 18}, headers=cfgu).status_code == 400
    # forma endi 18 qator talab qiladi; ma'lumot kiritilgach tumanni o'chirib bo'lmaydi
    p = _parse("loss_2026-09.xlsx")
    rows = p["rows"] + [{"key": "d18", "b": "1", "c": "0", "e": "0", "h": "1", "i": "0"}]
    assert client.put("/api/loss/months/2026-08", json={"rows": p["rows"]}, headers=cfgu).status_code == 400
    assert client.put("/api/loss/months/2026-08", json={"rows": rows}, headers=cfgu).status_code == 200
    back = [d for d in ds if d["key"] != "d18"]
    r = client.put("/api/loss/settings", json={"districts": back, "diff_pct": 12, "jump_pct": 25, "loss_pct": 18}, headers=cfgu)
    assert r.status_code == 400 and "o'chirib bo'lmaydi" in r.json()["detail"]
    # sozlamani qayta tiklash (boshqa testlar uchun) va oyni tozalash
    client.put("/api/loss/settings", json={"districts": ds[:17], "diff_pct": 10, "jump_pct": 30, "loss_pct": 20}, headers=admin) if False else None
    assert client.delete("/api/loss/months/2026-08", headers=admin).status_code == 200
    ok = client.put("/api/loss/settings", json={"districts": ds[:17], "diff_pct": 10, "jump_pct": 30, "loss_pct": 20}, headers=admin)
    assert ok.status_code == 200 and len(ok.json()["districts"]) == 17


def test_year_table(client, admin, make_user):
    _, u = make_user(["loss.view", "loss.add"])
    for n, per in (("loss_2026-09.xlsx", "2026-09"), ("loss_2026-10.xlsx", "2026-10")):
        assert client.put(f"/api/loss/months/{per}", json=_body(_parse(n)), headers=u).status_code == 200
    r = client.get("/api/loss/year/2026", headers=u)
    assert r.status_code == 200
    j = r.json()
    assert j["periods"] == ["2026-09", "2026-10"] and j["to"] == "2026-10" and len(j["missing"]) == 8
    assert len(j["rows"]) == 17 and j["label"].endswith("yanvar–oktabr")
    a = client.get("/api/loss/months/2026-09", headers=u).json()["total"]
    b = client.get("/api/loss/months/2026-10", headers=u).json()["total"]
    assert abs(j["total"]["b"] - (a["b"] + b["b"])) < 0.01 and abs(j["total"]["j"] - (a["j"] + b["j"])) < 0.01
    r9 = client.get("/api/loss/year/2026?to=2026-09", headers=u).json()
    assert r9["periods"] == ["2026-09"] and abs(r9["total"]["b"] - a["b"]) < 0.01
    assert client.get("/api/loss/year/2025", headers=u).status_code == 404
    assert client.get("/api/loss/year/abcd", headers=u).status_code == 400


def test_rank_target_district_history(client, admin, make_user):
    _, u = make_user(["loss.view", "loss.analysis", "loss.add", "loss.edit", "loss.history", "loss.settings"])
    for n, per in (("loss_2026-09.xlsx", "2026-09"), ("loss_2026-10.xlsx", "2026-10")):
        assert client.put(f"/api/loss/months/{per}", json=_body(_parse(n)), headers=u).status_code == 200
    st = client.get("/api/loss/settings", headers=u).json()
    # reja: umumiy 15%, bitta tuman uchun 12%
    st["districts"][0]["target"] = 12
    body = {"districts": [{"key": d["key"], "name": d["name"], "target": d.get("target")} for d in st["districts"]],
            "diff_pct": st["diff_pct"], "jump_pct": st["jump_pct"], "loss_pct": st["loss_pct"], "target_pct": 15}
    assert client.put("/api/loss/settings", json=body, headers=u).status_code == 200
    body["target_pct"] = 150
    assert client.put("/api/loss/settings", json=body, headers=u).status_code == 400
    d = client.get("/api/loss/dashboard?mode=month&period=2026-10", headers=u).json()
    rk = sorted(r["rank"] for r in d["districts"] if r["rank"])
    assert rk == list(range(1, len(rk) + 1))
    first = d["districts"][0]
    assert first["target"] == 12 and first["target_gap"] == round(first["loss_pct"] - 12, 1)
    assert d["districts"][1]["target"] == 15 and d["target"] == 15
    assert all(r["prev_rank"] for r in d["districts"]) and any(r["rank_delta"] is not None for r in d["districts"])
    y = client.get("/api/loss/dashboard?mode=ytd&period=2026-10", headers=u).json()
    assert all(r["rank"] for r in y["districts"]) and y["districts"][0]["prev_rank"]
    k = first["key"]
    r = client.get(f"/api/loss/district/{k}?year=2026", headers=u)
    assert r.status_code == 200
    j = r.json()
    assert j["name"] == first["name"] and j["count"] == 2 and j["ytd_rank"] and j["target"] == 12
    assert [m["have"] for m in j["months"]][-2:] == [True, True] and j["best"] and j["worst"]
    assert client.get("/api/loss/district/zz99?year=2026", headers=u).status_code == 404
    h = client.get("/api/loss/history?sort=by&dir=asc", headers=u).json()
    assert h["total"] >= 2
    h2 = client.get("/api/loss/history?sort=period&dir=asc", headers=u).json()
    assert [x["period"] for x in h2["items"]] == sorted(x["period"] for x in h2["items"])


def test_parse_report(client, admin, make_user):
    from pathlib import Path
    _, u = make_user(["loss.view", "loss.add"])
    blob = (Path(__file__).parent / "fixtures" / "loss_2026-10.xlsx").read_bytes()
    r = client.post("/api/loss/parse", files={"file": ("a.xlsx", blob)}, headers=u)
    assert r.status_code == 200
    j = r.json()
    s = j["summary"]
    assert s["found"] + s["missing"] == s["expected"] and s["found"] >= 16        # sozlamalar boshqa test tomonidan o'zgargan bo'lishi mumkin
    assert s["ok"] + s["warn"] + s["err"] + s["missing"] == s["expected"] and len(j["report"]) == s["expected"]
    assert j["total_check"] is not None


def test_permission_matrix(client, admin, make_user):
    """Har bir endpoint faqat o'z ruxsati bilan ochiladi; ruxsatsiz — 403."""
    _, full = make_user(["loss.view", "loss.analysis", "loss.add", "loss.edit", "loss.download", "loss.history", "loss.delete", "loss.settings"])
    for n, per in (("loss_2026-09.xlsx", "2026-09"), ("loss_2026-10.xlsx", "2026-10")):
        assert client.put(f"/api/loss/months/{per}", json=_body(_parse(n)), headers=full).status_code == 200
    key = client.get("/api/loss/meta", headers=full).json()["districts"][0]["key"]
    body = _body(_parse("loss_2026-10.xlsx"))
    st = client.get("/api/loss/settings", headers=full).json()
    blob = (FIX / "loss_2026-10.xlsx").read_bytes()
    calls = {   # ruxsat -> [(usul, yo'l, kwargs)]
        "loss.view": [("get", "/api/loss/meta", {}), ("get", "/api/loss/months/2026-10", {}), ("get", "/api/loss/year/2026", {})],
        "loss.analysis": [("get", "/api/loss/dashboard?mode=month&period=2026-10", {}), ("get", "/api/loss/compare?a=2026-09&b=2026-10", {}),
                          ("get", f"/api/loss/district/{key}?year=2026", {})],
        "loss.add": [("get", "/api/loss/months/2026-12/form", {}), ("post", "/api/loss/months/2026-12/preview", {"json": body}),
                     ("post", "/api/loss/parse", {"files": {"file": ("a.xlsx", blob)}})],
        "loss.history": [("get", "/api/loss/history", {})],
        "loss.download": [("get", "/api/loss/months/2026-10/download?fmt=xlsx", {})],
        "loss.settings": [("get", "/api/loss/settings", {}), ("put", "/api/loss/settings", {"json": {k: st[k] for k in ("districts", "diff_pct", "jump_pct", "loss_pct", "target_pct")}})],
    }
    every = ["loss.view", "loss.analysis", "loss.add", "loss.edit", "loss.download", "loss.history", "loss.delete", "loss.settings"]
    _, nobody = make_user([])
    for perm, lst in calls.items():
        _, only = make_user([perm])                                  # faqat shu ruxsat (+ zanjir bo'yicha bog'liqlari)
        for m, url, kw in lst:
            assert getattr(client, m)(url, headers=nobody, **kw).status_code == 403, (perm, url)
            assert getattr(client, m)(url, headers=only, **kw).status_code == 200, (perm, url)
            for other in every:                                      # boshqa ruxsat bu yo'lni ochmaydi
                if other == perm or other in ("loss.view",) or other in _chain(perm):
                    continue
                _, o = make_user([other])
                if perm in _chain(other):
                    continue
                assert getattr(client, m)(url, headers=o, **kw).status_code == 403, (other, url)
    # yangi oy — add, mavjud oy — edit; o'chirish — delete
    _, adder = make_user(["loss.add"])
    assert client.put("/api/loss/months/2026-10", json=body, headers=adder).status_code == 403
    assert client.get("/api/loss/months/2026-10/form", headers=adder).status_code == 403
    assert client.put("/api/loss/months/2026-11", json=body, headers=adder).status_code == 200
    _, editor = make_user(["loss.edit"])
    assert client.put("/api/loss/months/2026-10", json=body, headers=editor).status_code == 200
    assert client.delete("/api/loss/months/2026-11", headers=editor).status_code == 403
    _, deleter = make_user(["loss.delete"])
    assert client.delete("/api/loss/months/2026-11", headers=deleter).status_code == 200
    assert client.delete("/api/loss/months/2026-11", headers=nobody).status_code in (403, 404)


def _chain(perm):
    from app.perms import needs_closure
    return needs_closure([perm])


def test_perm_closure_and_user_api(client, admin, make_user):
    from app.perms import needs_closure
    assert {"loss.view", "loss.add", "loss.edit"} <= needs_closure(["loss.edit"])
    assert {"loss.view", "loss.add", "loss.edit", "loss.delete"} <= needs_closure(["loss.delete"])
    name, _h = make_user(["loss.delete"])
    me = [u for u in client.get("/api/users", headers=admin).json() if u["username"] == name][0]
    assert {"loss.view", "loss.add", "loss.edit", "loss.delete"} <= set(me["perms"])
    r = client.patch(f"/api/users/{me['id']}", json={"perms": ["loss.edit"]}, headers=admin)
    assert r.status_code == 200 and {"loss.view", "loss.add"} <= set(r.json()["perms"])
