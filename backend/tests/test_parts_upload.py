"""Generator bo'lgan qismlar (…part001-of-008.csv.gz): bir yuklashda hammasini qabul qilish va ketma-ket o'qish."""
import gzip
import os

from app.config import settings
from app.services import ingest

HDR = "a,b,c"


def _gz(lines, header=True):
    t = (HDR + "\n" if header else "") + "\n".join(lines)          # oxirida \n yo'q — qism chegarasi qator ichida bo'lishi mumkin
    return gzip.compress(t.encode())


def _parts(n, base="Details_Qashqadaryo HETK-29-11-2026"):
    rows = [f"{i},x{i},y{i}" for i in range(90)]
    k = 90 // n
    out = []
    for i in range(n):
        chunk = rows[i * k:(i + 1) * k] if i < n - 1 else rows[i * k:]
        out.append(("details", (f"{base}.part{i + 1:03d}-of-{n:03d}.csv.gz", _gz(chunk, header=i % 2 == 0), "application/gzip")))
    return out


def test_open_csv_reads_parts_as_one_file(tmp_path):
    for i, f in enumerate(_parts(3)):
        (tmp_path / f"part{i + 1:03d}.csv.gz").write_bytes(f[1][1])
    raw, rd = ingest.open_csv(str(tmp_path))
    with raw:
        rows = list(rd)
    assert rows[0] == ["a", "b", "c"] and len(rows) == 91 and rows[-1] == ["89", "x89", "y89"]
    assert [r[0] for r in rows[1:]] == [str(i) for i in range(90)]


def test_multi_part_upload_and_validation(client, make_user):
    _, h = make_user(["data.upload", "data.delete"])
    parts = _parts(3)
    # yetishmayotgan qism
    r = client.post("/api/uploads", files=[parts[0], parts[2]], headers=h)
    assert r.status_code == 400 and "002" in r.json()["detail"]
    # 3 qismdan bittasi
    r = client.post("/api/uploads", files=[parts[1]], headers=h)
    assert r.status_code == 400 and "qismdan biri" in r.json()["detail"]
    # aralash fayllar
    other = ("details", ("Details_Boshqa-29-11-2026.part002-of-003.csv.gz", _gz(["1,2,3"]), "application/gzip"))
    r = client.post("/api/uploads", files=[parts[0], other, parts[2]], headers=h)
    assert r.status_code == 400 and "aralash" in r.json()["detail"]
    # oddiy bir nechta fayl (qism emas)
    r = client.post("/api/uploads", files=[("details", ("A.csv.gz", _gz(["1,2,3"]), "x")), ("details", ("B.csv.gz", _gz(["1,2,3"]), "x"))], headers=h)
    assert r.status_code == 400 and "qism" in r.json()["detail"]
    assert not list((settings.data_dir / "uploads").glob("*_parts"))          # xatoda qoldiq yo'q
    # to'liq (tartibsiz yuborilsa ham) — qabul qilinadi
    r = client.post("/api/uploads", files=[parts[2], parts[0], parts[1]], headers=h)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["details_name"].endswith("(3 qism)") and j["snap_date"] == "2026-11-29"
    folders = list((settings.data_dir / "uploads").glob("*_details_parts"))
    assert len(folders) == 1 and sorted(p.name for p in folders[0].iterdir()) == ["part001.csv.gz", "part002.csv.gz", "part003.csv.gz"]
    # o'chirilganda papka ham o'chadi
    assert client.delete(f"/api/uploads/jobs/{j['id']}", headers=h).status_code == 200
    assert not os.path.exists(folders[0])


def test_parts_tell_for_progress(tmp_path):
    for i, f in enumerate(_parts(3)):
        (tmp_path / f"part{i + 1:03d}.csv.gz").write_bytes(f[1][1])
    total = sum(p.stat().st_size for p in tmp_path.iterdir())
    raw, rd = ingest.open_csv(str(tmp_path))
    last = 0
    with raw:
        for _ in rd:
            t = raw.tell()
            assert t >= last
            last = t
    assert last <= total
