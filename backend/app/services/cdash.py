"""CAS Dinamika → «Dashboard»: har kuni yuklangan snapshotlardan (konsentratorlar, aloqadan chiqib ketgan va
48 soat obxod) vaqt qatorlari. Javob shakli R-Dinamika dashboardi bilan bir xil (pages / rank / points), shuning
uchun frontendda bitta RDash komponenti ishlatiladi.

Hudud: «Jami» — viloyat (reyting tumanlar kesimida); tuman tanlansa — o'sha tuman (reyting brigadalar kesimida).
Kunlik rejim — oxirgi 7 yuklangan kun (yoki 7–30 kunlik oraliq), oylik — har oyning oxirgi yuklangan kuni.
Faqat o'qiydi."""
from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

from .rdash import JAMI, MONTHS, _pick, nk

# (sarlavha, ustun) — ustun: metrika nomi yoki ("%", surat, maxraj)
PAGES = {
    1: ("Konsentratorlar holati", "view.konsentrator", [
        ("Dasturdagi TP", "tp_total"), ("CAS ga yuklangan", "cas_loaded"), ("Online", "online"), ("Offline (jami)", "offline"),
        ("3 kundan ortiq offline", "offline3"), ("Obxod 0%", "lv0"), ("Obxod 1–30%", "lv1"), ("Obxod 30–50%", "lv2"),
        ("Obxod 50–80%", "lv3"), ("Obxod 80–100%", "lv4"), ("Iste'molchi biriktirilmagan", "unattached")]),
    2: ("Aloqadan chiqib ketgan hisoblagichlar", "view.aloqa", [
        ("Jami hisoblagichlar", "m_total"), ("Aloqadan chiqib ketgan", "out_total"), ("%", ("out_total", "m_total")),
        ("Aholi", "out_aholi"), ("Ulgurji", "out_ulgurji"), ("Balans", "out_balans"), ("2–7 kun", "out_2_7"),
        ("7–30 kun", "out_7_30"), ("1–3 oy", "out_30_90"), ("3 oydan ortiq", "out_90p"),
        ("Umuman aloqaga chiqmagan", "m_nopoll"), ("To'g'ridan-to'g'ri (peremichka)", "m_direct")]),
    3: ("48 soat ichida obxod bergan hisoblagichlar", "view.obxod", [
        ("Jami hisoblagichlar", "m_total"), ("Obxod olgan", "polled"), ("%", ("polled", "m_total")),
        ("Aholi: jami", "a_total"), ("Aholi: obxod olgan", "a_polled"), ("%", ("a_polled", "a_total")),
        ("Ulgurji: jami", "u_total"), ("Ulgurji: obxod olgan", "u_polled"), ("%", ("u_polled", "u_total")),
        ("Balans: jami", "b_total"), ("Balans: obxod olgan", "b_polled"), ("%", ("b_polled", "b_total"))]),
}
METRICS = sorted({c for _, _, cols in PAGES.values() for _, c in cols if isinstance(c, str)})


def _cells(vals: dict, cols) -> tuple[list, list]:
    v, p = [], []
    for _, c in cols:
        if isinstance(c, tuple):
            a, b = vals.get(c[0], 0), vals.get(c[1], 0)
            v.append(None)
            p.append(round(a * 100 / b, 1) if b else None)
        else:
            v.append(int(vals.get(c, 0)))
            p.append(None)
    return v, p


def dashboard(db: Session, perms: set[str], esps: list[int] | None, mode: str = "kun", frm: str | None = None,
              to: str | None = None, months: str | None = None, region: str | None = None) -> dict:
    mode = "oy" if mode == "oy" else "kun"
    pages_ok = {n: x for n, x in PAGES.items() if x[1] in perms}
    allowed = "" if esps is None else (f" AND esp_id IN ({','.join(str(int(e)) for e in esps)})" if esps else " AND 1=0")
    dates = [r[0] for r in db.execute(text(f"SELECT DISTINCT snap_date FROM snapshots WHERE 1=1{allowed} ORDER BY snap_date"))]
    esp_rows = [r for r in db.execute(text("SELECT id, label FROM esps ORDER BY sort, label")) if esps is None or r[0] in esps]
    if not dates or not pages_ok:
        return {"empty": True, "mode": mode, "regions": [], "points": [], "pages": {}}
    sel, info = _pick(dates, mode, frm, to, months)
    esp_id, reg_name = None, JAMI
    if region and nk(region) not in (nk(JAMI), "jami", "viloyat"):
        hit = next((r for r in esp_rows if nk(r[1]) == nk(region)), None)
        if hit:
            esp_id, reg_name = hit[0], hit[1]
    cond = f" AND esp_id={int(esp_id)}" if esp_id else allowed
    sums = ", ".join(f"SUM({m}) AS {m}" for m in METRICS)
    by_day: dict[date, dict] = {}
    if sel:
        ph = ",".join(f"'{d.isoformat()}'" for d in sel)
        for r in db.execute(text(f"SELECT snap_date, {sums} FROM snapshots WHERE snap_date IN ({ph}){cond} GROUP BY snap_date")).mappings():
            by_day[r["snap_date"]] = {m: int(r[m] or 0) for m in METRICS}
    sel = [d for d in sel if d in by_day]
    pages: dict[int, dict] = {}
    for n, (title, _, cols) in pages_ok.items():
        vv, pp = [], []
        for d in sel:
            v, p = _cells(by_day[d], cols)
            vv.append(v)
            pp.append(p)
        pages[n] = {"title": title, "labels": [c[0] for c in cols], "v": vv, "p": pp}
    rank: dict[int, list] = {}
    if sel:
        last = sel[-1].isoformat()
        if esp_id:
            names = {b: nm for b, nm in db.execute(text("SELECT id, name FROM brigades WHERE esp_id=:e"), {"e": esp_id})}
            names[0] = "Biriktirilmagan"
            q = f"SELECT brigade_id AS k, {sums} FROM snapshots WHERE snap_date='{last}' AND esp_id={int(esp_id)} GROUP BY brigade_id"
        else:
            names = {r[0]: r[1] for r in esp_rows}
            q = f"SELECT esp_id AS k, {sums} FROM snapshots WHERE snap_date='{last}'{allowed} GROUP BY esp_id"
        rows = list(db.execute(text(q)).mappings())
        for n, (_, _, cols) in pages_ok.items():
            out = []
            for r in rows:
                v, p = _cells({m: int(r[m] or 0) for m in METRICS}, cols)
                out.append({"name": names.get(r["k"], str(r["k"])), "v": v, "p": p})
            rank[n] = out

    def lab(d: date) -> str:
        return f"{MONTHS[d.month - 1]} {d.year}" if mode == "oy" else d.strftime("%d.%m")
    return {"empty": False, "mode": mode, **info, "region": reg_name, "regions": [JAMI] + [r[1] for r in esp_rows],
            "unit": "Brigadalar" if esp_id else "Tumanlar",
            "points": [{"date": d.isoformat(), "label": lab(d)} for d in sel], "pages": pages, "rank": rank,
            "first_date": dates[0].isoformat(), "last_date": dates[-1].isoformat(), "uploaded": len(dates)}
