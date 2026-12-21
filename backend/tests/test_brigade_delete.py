"""v25b: bo'sh UB bo'limini (TP va hisoblagich biriktirilmagan) faqat sadmin o'chiradi."""
from sqlalchemy import text

from app.db import engine


def _esp():
    with engine.begin() as c:
        e = c.execute(text("SELECT id FROM esps ORDER BY id LIMIT 1")).scalar()
        if not e:
            c.execute(text("INSERT INTO esps (name, code, label, sort) VALUES ('Test TETK','99999','Test t.',99)"))
            e = c.execute(text("SELECT id FROM esps ORDER BY id LIMIT 1")).scalar()
    return e


def test_delete_empty_brigade(client, admin, make_user):
    e = _esp()
    r = client.post("/api/brigades", json={"esp_id": e, "name": "O'chiriladigan", "members": [{"full_name": "TEST X"}]}, headers=admin)
    assert r.status_code == 200, r.text
    bid = r.json()["id"]
    _, hu = make_user(["brigade.view", "brigade.edit"])
    assert client.delete(f"/api/brigades/{bid}", headers=hu).status_code == 403          # faqat sadmin
    with engine.begin() as c:                                                               # hisoblagich biriktirilgandek
        m = c.execute(text("SELECT meter_no, brigade_id FROM meters LIMIT 1")).first()
        if m:
            c.execute(text("UPDATE meters SET brigade_id=:b WHERE meter_no=:m"), {"b": bid, "m": m[0]})
    if m:
        assert client.delete(f"/api/brigades/{bid}", headers=admin).status_code == 409
        with engine.begin() as c:
            c.execute(text("UPDATE meters SET brigade_id=:o WHERE meter_no=:m"), {"o": m[1], "m": m[0]})
    assert client.delete(f"/api/brigades/{bid}", headers=admin).status_code == 200
    with engine.begin() as c:
        assert not c.execute(text("SELECT COUNT(*) FROM brigades WHERE id=:b"), {"b": bid}).scalar()
        assert not c.execute(text("SELECT COUNT(*) FROM brigade_members WHERE brigade_id=:b"), {"b": bid}).scalar()
    assert client.delete(f"/api/brigades/{bid}", headers=admin).status_code == 404
