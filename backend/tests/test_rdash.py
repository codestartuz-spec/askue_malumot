"""R-Dinamika → Dashboard: kunlik (oxirgi 7 kun, oraliq 7–30 kun) va oylik (oyning oxirgi kuni, oxirgi 12 oy) rejimlar,
hudud tanlash (Respublika / viloyat), ruxsat."""
import copy
from datetime import date, timedelta
from pathlib import Path

import pytest
from sqlalchemy import delete

from app.db import SessionLocal
from app.models import NationReport

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture()
def reports():
    from app.services import nation
    base = nation.parse_report((FIX / "nation_2026-11-27.pdf").read_bytes())
    days = [date(2026, 11, 1) + timedelta(days=i) for i in range(40)] + [date(2025, 10, 31), date(2026, 3, 15), date(2026, 3, 20)]
    with SessionLocal() as db:
        db.execute(delete(NationReport))
        for k, d in enumerate(sorted(days)):
            data = copy.deepcopy({"pages": base["pages"]})
            data["pages"][0]["cells"][2]["v"] = 100000 + k                      # Jami Online — kun tartibi
            for r in data["pages"][0]["rows"]:
                if r["name"] == "Qashqadaryo HETK":
                    r["cells"][2]["v"] = 1000 + k
            db.add(NationReport(end_date=d, start_date=d.replace(day=1), filename=f"r{d}.pdf", data=data))
        db.commit()
    yield sorted(days)
    with SessionLocal() as db:
        db.execute(delete(NationReport))
        db.commit()


def test_daily_default_and_range(client, make_user, reports):
    _, h = make_user(["nation.view"])
    j = client.get("/api/rdash", headers=h).json()
    assert j["mode"] == "kun" and j["region"] == "Qashqadaryo HETK" and len(j["points"]) == 7
    assert j["points"][-1]["date"] == "2026-12-10" and j["points"][0]["label"] == "04.12"
    assert [r[2] for r in j["pages"]["1"]["v"]][-1] == 1000 + len(reports) - 1
    assert j["regions"][0] == "Jami" and "Toshkent shahar ETK" in j["regions"]
    assert len(j["rank"]["1"]) == 14 and j["pages"]["2"]["labels"][-1].startswith("Billingda")
    jr = client.get("/api/rdash?region=Jami", headers=h).json()
    assert jr["region"] == "Jami" and jr["pages"]["1"]["v"][-1][2] == 100000 + len(reports) - 1
    assert jr["pages"]["2"]["p"][-1][2] == 3.6
    r = client.get("/api/rdash?date_from=2026-11-01&date_to=2026-11-30", headers=h).json()
    assert len(r["points"]) == 30 and r["custom"]
    for a, b in (("2026-11-01", "2026-11-06"), ("2026-11-01", "2026-12-01"), ("2026-11-01", "")):
        assert client.get(f"/api/rdash?date_from={a}&date_to={b}", headers=h).status_code == 400
    assert client.get("/api/rdash?region=Nomalum", headers=h).json()["region"] == "Qashqadaryo HETK"


def test_monthly(client, make_user, reports):
    _, h = make_user(["nation.view"])
    j = client.get("/api/rdash?mode=oy", headers=h).json()
    assert j["available_months"] == ["2025-10", "2026-03", "2026-11", "2026-12"]
    assert j["months"] == ["2026-03", "2026-11", "2026-12"]                              # oxirgi 12 oy
    assert [p["date"] for p in j["points"]] == ["2026-03-20", "2026-11-30", "2026-12-10"]   # oyning oxirgi kuni
    assert j["points"][1]["label"] == "Noy 2026"
    m = client.get("/api/rdash?mode=oy&months=2025-10,2026-11,2030-01", headers=h).json()
    assert [p["date"] for p in m["points"]] == ["2025-10-31", "2026-11-30"]
    assert client.get("/api/rdash?mode=oy&months=2030-01", headers=h).status_code == 400


def test_permission_and_empty(client, make_user):
    _, h = make_user(["report.download"])
    assert client.get("/api/rdash", headers=h).status_code == 403
    _, h2 = make_user(["nation.view"])
    with SessionLocal() as db:
        db.execute(delete(NationReport))
        db.commit()
    assert client.get("/api/rdash", headers=h2).json()["empty"]


def test_tuman_dashboard(client, make_user):
    """Dinamika (Qashqadaryo) → Dashboard: tumanlar kesimida, standart hudud — viloyat jami; ruxsat republic.view."""
    from app.models import RepublicReport
    from app.services import republic
    base = republic.parse_report((FIX / "republic_2026-11-23.pdf").read_bytes())
    with SessionLocal() as db:
        db.execute(delete(RepublicReport))
        for k in range(9):
            d = date(2026, 11, 15) + timedelta(days=k)
            data = copy.deepcopy({"pages": base["pages"]})
            data["pages"][0]["cells"][2]["v"] = 11000 + k
            db.add(RepublicReport(end_date=d, start_date=d.replace(day=1), filename=f"q{d}.pdf", data=data))
        db.commit()
    try:
        _, h = make_user(["republic.view"])
        j = client.get("/api/rdash/tuman", headers=h).json()
        assert j["region"] == "Jami" and len(j["points"]) == 7 and j["pages"]["1"]["v"][-1][2] == 11008
        assert "Qamashi t." in j["regions"] and len(j["rank"]["1"]) == 17
        q = client.get("/api/rdash/tuman?region=Qamashi t.", headers=h).json()
        assert q["region"] == "Qamashi t." and q["pages"]["1"]["v"][-1][0] == base["pages"][0]["rows"][3]["cells"][0]["v"]
        _, h2 = make_user(["nation.view"])
        assert client.get("/api/rdash/tuman", headers=h2).status_code == 403
    finally:
        with SessionLocal() as db:
            db.execute(delete(RepublicReport))
            db.commit()


def test_home_dashboard_for_everyone(client, make_user, reports):
    """Bosh sahifa dashboardi: hech qanday ruxsati yo'q xodim ham ko'radi; hudud + jami qatori + reyting."""
    from app.services import rdash
    rdash._home_cache.clear()
    _, h = make_user([])
    j = client.get("/api/rdash/home", headers=h).json()
    assert j["kind"] == "nation" and j["region"] == "Jami" and len(j["points"]) == 7 and j["per"] == "d7"
    assert j["reg"]["1"]["v"][-1][2] == 100000 + len(reports) - 1 and j["jam"] == j["reg"]
    assert len(j["rank"]["1"]) == 14 and j["uploaded"] == len(reports) and j["last_date"] == "2026-12-10"
    q = client.get("/api/rdash/home?per=d30&region=Qashqadaryo%20HETK", headers=h).json()
    assert q["region"] == "Qashqadaryo HETK" and len(q["points"]) == 30
    assert q["reg"]["1"]["v"][-1][2] == 1000 + len(reports) - 1 and q["jam"]["1"]["v"][-1][2] == 100000 + len(reports) - 1
    m = client.get("/api/rdash/home?per=m12", headers=h).json()
    assert m["mode"] == "oy" and [p["date"] for p in m["points"]] == ["2026-03-20", "2026-11-30", "2026-12-10"]
    assert client.get("/api/rdash/home?kind=xyz", headers=h).status_code == 400
    assert client.get("/api/rdash/home").status_code == 401


def test_home_pptx(client, make_user, reports):
    """Bosh sahifa → bir betli PPTX: 2 slayd (qora + oq), grafiklar tahrirlanadigan (o'z grafiklari), hamma yuklab oladi."""
    import io
    from pptx import Presentation
    from app.services import rdash
    rdash._home_cache.clear()
    _, h = make_user([])
    r = client.get("/api/rdash/pptx?kind=nation&per=d7", headers=h)
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/vnd.openxmlformats-officedocument.presentationml")
    assert "attachment" in r.headers["content-disposition"] and ".pptx" in r.headers["content-disposition"]
    prs = Presentation(io.BytesIO(r.content))
    assert len(prs.slides) == 2
    for sl in prs.slides:
        charts = [sh for sh in sl.shapes if sh.has_chart]
        text = " ".join(sh.text_frame.text for sh in sl.shapes if sh.has_text_frame)
        online = f"{100000 + len(reports) - 1:,}".replace(",", " ")
        assert len(charts) == 14 and online in text and "R-Dinamika" in text and "Respublika (jami)" in text and "7-jadval" in text
    q = client.get("/api/rdash/pptx?kind=nation&per=d30&region=Qashqadaryo%20HETK", headers=h)
    assert q.status_code == 200 and "Qashqadaryo" in Presentation(io.BytesIO(q.content)).slides[0].shapes[0].text_frame.text + " ".join(
        sh.text_frame.text for sh in Presentation(io.BytesIO(q.content)).slides[0].shapes if sh.has_text_frame)
    assert client.get("/api/rdash/pptx").status_code == 401


def test_season_toggle(client, make_user, admin):
    sadmin_headers = admin
    _, h = make_user([])
    assert client.get("/api/meta/bootstrap", headers=h).json()["season_fx"] is True
    assert client.put("/api/meta/season", json={"on": False}, headers=h).status_code == 403
    assert client.put("/api/meta/season", json={"on": False}, headers=sadmin_headers).json() == {"season_fx": False}
    assert client.get("/api/meta/bootstrap", headers=h).json()["season_fx"] is False
    client.put("/api/meta/season", json={"on": True}, headers=sadmin_headers)
    assert client.get("/api/meta/bootstrap", headers=h).json()["season_fx"] is True
