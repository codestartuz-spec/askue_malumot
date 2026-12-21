"""Dinamika (Qashqadaryo PDF) nomma-nom ro'yxatlari.

Respublika markazi PDF bilan birga har kuni 11 ta Excel fayl yuboradi (butun respublika bo'yicha). Biz har bir
fayldan faqat Qashqadaryo HETK qatorlarini olib, «oxirgi yuklangan» ro'yxat sifatida saqlaymiz (yangi fayl shu
turdagi eski ro'yxatni to'liq almashtiradi). Jadvaldagi raqam bosilganda shu raqamni tashkil etgan qatorlar
ko'rsatiladi. CAS Dinamika ma'lumotlari bilan aralashtirilmaydi (alohida jadvallar: dyn_list_files/dyn_list_rows)."""
import io
import json
from datetime import date, datetime
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import case, delete as sql_delete, func, insert, select
from sqlalchemy.orm import Session

from ..db import SessionLocal
from ..models import DynListFile, DynListRow, PdfJob
from ..tasks import task
from .districts import nk

JOB_KIND = "dynlist"
REGION = "Qashqadaryo HETK"

# Fayllardagi ESP nomi → SOATO (TP fayli ESP_code ustunidan tekshirilgan). DIQQAT: districts.SEED dagi akt
# kodlarida 10231 va 10233 almashgan — bu fayllar uchun ishlatilmaydi.
ESP = {
    "Baxoriston ETK": "10231", "G‘uzor TETK": "10207", "Dehqonobod TETK": "10212", "Qamashi TETK": "10220",
    "Qarshi ShETK": "10401", "Qarshi TETK": "10224", "Koson TETK": "10229", "Kasbi TETK": "10237",
    "Kitob TETK": "10232", "Mirishkor TETK": "10233", "Muborak TETK": "10234", "Nishon TETK": "10235",
    "Chiroqchi TETK": "10242", "Shahrisabz ShETK": "10246", "Shahrisabz TETK": "10245", "Yakkabog‘ TETK": "10250",
    "Ko‘kdala TETK": "10240",
}


def pdf_name(esp: str) -> str:
    """ESP nomi → PDF jadvalidagi qator nomi («Koson TETK» → «Koson t.», «Qarshi ShETK» → «Qarshi sh.»)."""
    if esp.endswith(" ShETK"):
        return esp[:-6] + " sh."
    if esp.endswith(" TETK"):
        return esp[:-5] + " t."
    return esp


BY_ESP = {nk(k): pdf_name(k) for k in ESP}
BY_SOATO = {v: pdf_name(k) for k, v in ESP.items()}
TUMANS = [pdf_name(k) for k in ESP]


def _one(v) -> bool:
    try:
        return float(v or 0) == 1
    except (TypeError, ValueError):
        return str(v).strip() == "1"


def _has(v) -> bool:
    return v is not None and str(v).strip() not in ("", "-", "nan", "None")


def _eq(col, val):
    return lambda r: str(r.get(col) or "").strip() == val


def _flag1(col):
    return lambda r: _one(r.get(col))


# Har bir tur: sarlavha (aniqlash uchun), hudud ustuni, ko'rsatiladigan ustunlar (sarlavha, nom, tur, maxfiy),
# bayroqlar (jadval ustuniga mos keladigan shartlar). Ustun turlari: s — matn, n — son, d — sana.
KINDS: dict[str, dict] = {
    "tp": {
        "title": "TP Konsentratorlar obxodi", "need": {"DCU", "Status", "more_3day", "no_cust", "ESP_code"}, "reg": "ptes",
        "cols": [("TR", "TP raqami", "s"), ("Installed", "O'rnatilgan", "n"), ("Commissioned", "Ishga tushgan", "n"),
                 ("DCU", "Konsentrator (DCU)", "s"), ("Status", "Holati", "s"), ("off_day", "O'chiq kunlar", "n"),
                 ("@obx", "Obxod", "s"), ("no_cust", "Hisoblagichsiz", "n")],
        "flags": [("dcu", lambda r: _has(r.get("DCU"))), ("on", _flag1("Online")), ("off", _flag1("Offline")),
                  ("m3", _flag1("more_3day")), ("o0", _flag1("0%")), ("o1", _flag1("1-30%")), ("o2", _flag1("30-50%")),
                  ("o3", _flag1("50-80%")), ("o4", _flag1("80-100%")), ("nc", _flag1("no_cust"))],
        "search": ["TR", "DCU"],
    },
    "offline": {
        "title": "Aloqadan chiqib ketgan hisoblagichlar", "need": {"Cus_type", "Meter", "no_daily_day"}, "reg": "ptes",
        "cols": [("Meter", "Hisoblagich raqami", "s"), ("Cus_type", "Iste'molchi turi", "s"),
                 ("no_daily_day", "Aloqasiz kunlar", "n"), ("@per", "Davr", "s")],
        "flags": [("res", _eq("Cus_type", "Residential")), ("ind", _eq("Cus_type", "Industrial")),
                  ("bal", _eq("Cus_type", "Balance Meter")), ("d7", _flag1("7-30")), ("d30", _flag1("30-90")),
                  ("d90", _flag1("90 dan katta"))],
        "search": ["Meter"],
    },
    "otkl": {
        "title": "Billingda «Отключен» statusidagi hisoblagichlar", "need": {"Billing Status", "Meter No.", "Manager Phone"},
        "reg": "esp",
        "cols": [("Substation", "Podstansiya", "s"), ("Feeder", "Fider", "s"), ("TR No.", "TP", "s"),
                 ("Account ID", "Hisob raqami", "s"), ("Customer Type", "Turi", "s"), ("Customer Name", "Iste'molchi", "s", 1),
                 ("Meter No.", "Hisoblagich raqami", "s"), ("Communication Type", "Aloqa turi", "s"),
                 ("Manager Name", "Mas'ul xodim", "s", 1), ("Manager Phone", "Telefon", "s", 1),
                 ("Not Collected Period(day)", "Aloqasiz kunlar", "n"), ("Install Address", "Manzil", "s", 1),
                 ("GPS(X,Y)", "GPS", "s", 1)],
        "flags": [],
        "search": ["Meter No.", "Account ID", "Customer Name", "TR No.", "Manager Name", "Substation", "Feeder"],
    },
    "muammoli": {
        "title": "Muammoli transformatorlar", "need": {"Muammoli", "TR_lp_0", "cosPhi xato", "BM_more3day"}, "reg": "ptes",
        "cols": [("TR", "TP raqami", "s"), ("Count_MN", "Hisoblagichlar", "n"), ("kVA", "Quvvati, kVA", "n"),
                 ("Balance_MN", "Balans hisoblagich", "s"), ("TT", "TT", "n"), ("yester_kVA", "Kecha, kVA", "n"),
                 ("today_kVA", "Bugun, kVA", "n"), ("cosPhi", "cosφ", "n"), ("TR_load", "Yuklama", "n"),
                 ("Last_daily", "Oxirgi kunlik", "d"), ("@mu", "Muammo", "s")],
        "flags": [("bm3", _flag1("BM_more3day")), ("mu", _flag1("Muammoli")), ("kva0", _flag1("Қуввати 0")),
                  ("tt", _flag1("TT xato")), ("cos", _flag1("cosPhi xato")), ("net", _flag1("no_network")),
                  ("lp0", _flag1("TR_lp_0")), ("lp150", _flag1("TR_lp150"))],
        "search": ["TR", "Balance_MN"],
    },
    "balans": {
        "title": "Balans tafovutlar", "need": {"Loss_minus", "TP_Rezerv", "Different", "loss_50_100"}, "reg": "ptes",
        "cols": [("TR", "TP raqami", "s"), ("DCU", "DCU", "s"), ("Balance", "Balans hisoblagich", "s"),
                 ("installed_all", "Hisoblagichlar", "n"), ("Collected", "Ma'lumot bergan", "n"), ("Coll_perc", "Obxod, %", "n"),
                 ("Bal_m_consup", "Balans iste'mol", "n"), ("Cus_m_consup", "Abonentlar iste'mol", "n"),
                 ("Different", "Tafovut", "n"), ("Different_perc", "Tafovut, %", "n")],
        "flags": [("rez", _flag1("TP_Rezerv")), ("bal", lambda r: _has(r.get("Balance"))), ("lm", _flag1("Loss_minus")),
                  ("l0", _flag1("Loss_0")), ("l10", _flag1("loss_0_10")), ("l20", _flag1("loss_10_20")),
                  ("l50", _flag1("loss_20_50")), ("l100", _flag1("loss_50_100"))],
        "search": ["TR", "DCU", "Balance"],
    },
    "nomut": {
        "title": "CAS va Billing nomutanosibligi", "need": None, "reg": "soato", "soato": "soato",
        "cols": [("meterno", "Hisoblagich raqami", "s"), ("customertype", "Turi (Billing)", "s"),
                 ("accountid", "Hisob raqami (Billing)", "s"), ("cas_customer_type", "Turi (CAS)", "s"),
                 ("cas_account_id", "Hisob raqami (CAS)", "s")],
        "flags": [("acc", _flag1("account_id_xato3")), ("ct", _flag1("customer_type_xato3"))],
        "search": ["meterno", "accountid", "cas_account_id"],
    },
    "kirmagan": {
        "title": "CAS dasturiga kiritilmagan", "need": None, "reg": "soato", "soato": "soato",
        "cols": [("meterno", "Hisoblagich raqami", "s"), ("customertype", "Turi", "s"), ("accountid", "Hisob raqami", "s")],
        "flags": [], "search": ["meterno", "accountid"],
    },
    "mosemas": {
        "title": "ASKUE ga mos kelmagan", "need": None, "reg": "soato", "soato": "soato",
        "cols": [("meterno", "Hisoblagich raqami", "s"), ("customertype", "Turi", "s"), ("accountid", "Hisob raqami", "s")],
        "flags": [("p", _eq("customertype", "P")), ("j", _eq("customertype", "J"))],
        "search": ["meterno", "accountid"],
    },
    "dublikat": {
        "title": "Dublikat hisoblagichlar", "need": None, "reg": "soato", "soato": "soato",
        "cols": [("meterno", "Hisoblagich raqami", "s"), ("customertype", "Turi", "s"), ("accountid", "Hisob raqami", "s")],
        "flags": [], "search": ["meterno", "accountid"],
    },
    "casbor": {
        "title": "CAS da bor, Billingda yo'q", "need": {"last_3_day_pok_bor", "last_30_day_pok_bor", "freeze_date"},
        "reg": "soato", "soato": "soato",
        "cols": [("meter_no", "Hisoblagich raqami", "s"), ("account_id", "Hisob raqami", "s"), ("customer_type", "Turi", "s"),
                 ("phase", "Faza", "s"), ("freeze_date", "Oxirgi ko'rsatkich", "d"), ("last_3_day_pok_bor", "3 kunda", "n"),
                 ("last_30_day_pok_bor", "30 kunda", "n")],
        "flags": [("l3", _flag1("last_3_day_pok_bor")), ("l30", _flag1("last_30_day_pok_bor"))],
        "search": ["meter_no", "account_id"],
    },
    "umuman": {
        "title": "Umuman aloqaga chiqmagan hisoblagichlar", "need": {"INSTALL_METER_NO", "METER_PNT_NO", "DEV_STATUS"},
        "reg": "soato", "soato": "SOATO",
        "cols": [("INSTALL_METER_NO", "Hisoblagich raqami", "s"), ("METER_PNT_NO", "Nuqta raqami", "s"),
                 ("CUSTOMER", "Turi", "s"), ("COM_TYPE", "Aloqa turi", "s"), ("DEV_STATUS", "Holati", "s")],
        "flags": [], "search": ["INSTALL_METER_NO", "METER_PNT_NO"],
    },
}
ORDER = ["tp", "offline", "otkl", "muammoli", "balans", "nomut", "kirmagan", "mosemas", "dublikat", "casbor", "umuman"]
CAS3 = {"casda_mavjud_emas", "Not_askue", "account_id_xato3", "customer_type_xato3", "meterno"}
DUBL = {"soato", "customertype", "accountid", "meterno"}

# PDF jadval katagi (sahifa, katak tartibi) → ro'yxat manbalari [(tur, bayroq yoki None)]. 5 — PDF 5-beti (8-jadval).
SPEC: dict[tuple[int, int], list[tuple[str, str | None]]] = {
    (1, 0): [("balans", None)], (1, 1): [("tp", "dcu")], (1, 2): [("tp", "on")], (1, 3): [("tp", "off")],
    (1, 4): [("tp", "m3")], (1, 5): [("tp", "o0")], (1, 6): [("tp", "o1")], (1, 7): [("tp", "o2")], (1, 8): [("tp", "o3")],
    (1, 9): [("tp", "o4")], (1, 10): [("tp", "nc")],
    (2, 1): [("offline", None)], (2, 3): [("offline", "res")], (2, 4): [("offline", "ind")], (2, 5): [("offline", "bal")],
    (2, 6): [("offline", "d7")], (2, 7): [("offline", "d30")], (2, 8): [("offline", "d90")], (2, 9): [("otkl", None)],
    (4, 4): [("muammoli", "bm3")], (4, 5): [("muammoli", "mu")], (4, 6): [("muammoli", "kva0")], (4, 7): [("muammoli", "tt")],
    (4, 8): [("muammoli", "cos")], (4, 9): [("muammoli", "net")], (4, 10): [("muammoli", "lp0")], (4, 11): [("muammoli", "lp150")],
    (7, 0): [("balans", None)], (7, 1): [("balans", "rez")], (7, 2): [("balans", "bal")], (7, 3): [("balans", "lm")],
    (7, 4): [("balans", "l0")], (7, 5): [("balans", "l10")], (7, 6): [("balans", "l20")], (7, 7): [("balans", "l50")],
    (7, 8): [("balans", "l100")],
    (8, 0): [("nomut", "acc"), ("nomut", "ct"), ("kirmagan", None)], (8, 1): [("nomut", "acc")], (8, 2): [("nomut", "ct")],
    (8, 3): [("kirmagan", None)], (8, 4): [("mosemas", None)], (8, 5): [("mosemas", "p")], (8, 6): [("mosemas", "j")],
    (8, 7): [("dublikat", None)], (8, 8): [("casbor", None)], (8, 9): [("casbor", "l3")], (8, 10): [("casbor", "l30")],
    (5, 0): [("umuman", None)], (5, 1): [("muammoli", "mu")],
}
NAMES = {  # oyna sarlavhasi uchun qisqa nom
    (1, 0): "Dasturdagi transformatorlar", (1, 1): "CAS ga yuklangan konsentratorlar", (1, 2): "Online konsentratorlar",
    (1, 3): "Offline konsentratorlar", (1, 4): "3 kundan ortiq offline", (1, 5): "Obxod 0%", (1, 6): "Obxod 1-30%",
    (1, 7): "Obxod 30-50%", (1, 8): "Obxod 50-80%", (1, 9): "Obxod 80-100%", (1, 10): "Hisoblagichi biriktirilmagan TP",
    (2, 1): "Aloqadan chiqib ketgan hisoblagichlar", (2, 3): "Aloqadan chiqib ketgan — aholi",
    (2, 4): "Aloqadan chiqib ketgan — ulgurji", (2, 5): "Aloqadan chiqib ketgan — balans", (2, 6): "Aloqadan chiqib ketgan — 7-30 kun",
    (2, 7): "Aloqadan chiqib ketgan — 1-3 oy", (2, 8): "Aloqadan chiqib ketgan — 3 oydan ortiq", (2, 9): "Billingda «Отключен» status",
    (4, 4): "3 kundan ortiq obxod olmagan balans", (4, 5): "Muammoli transformatorlar", (4, 6): "Quvvati kiritilmagan",
    (4, 7): "TT noto'g'ri yoki nominali xato", (4, 8): "Sxema xato yoki cos=0", (4, 9): "Balans hisoblagich aloqaga chiqmagan",
    (4, 10): "TP yuklamasi 0%", (4, 11): "TP yuklamasi 150%",
    (7, 0): "Dasturdagi transformatorlar", (7, 1): "Rezervdagi TP", (7, 2): "Balans hisoblagich o'rnatilgan TP",
    (7, 3): "Manfiy tafovut", (7, 4): "Tafovut 0%", (7, 5): "Tafovut 1-10%", (7, 6): "Tafovut 10-20%", (7, 7): "Tafovut 20-50%",
    (7, 8): "Tafovut 50-100%",
    (8, 0): "Billing bilan ma'lumot almashmaydigan", (8, 1): "Hisob raqami mos emas", (8, 2): "Iste'molchi turi mos emas",
    (8, 3): "CAS da mavjud bo'lmagan", (8, 4): "ASKUE ga mos bo'lmagan", (8, 5): "ASKUE ga mos bo'lmagan — aholi",
    (8, 6): "ASKUE ga mos bo'lmagan — ulgurji", (8, 7): "Dublikat hisoblagichlar", (8, 8): "CAS da bor, Billingga kiritilmagan",
    (8, 9): "CAS da bor — 3 kunda obxod olgan", (8, 10): "CAS da bor — 30 kunda obxod olgan",
    (5, 0): "Umuman aloqaga chiqmagan hisoblagichlar", (5, 1): "Muammoli transformatorlar",
}
OBX = [("0%", "0%"), ("1-30%", "1-30%"), ("30-50%", "30-50%"), ("50-80%", "50-80%"), ("80-100%", "80-100%")]
PER = [("2-7 ", "2-7 kun"), ("7-30", "7-30 kun"), ("30-90", "1-3 oy"), ("90 dan katta", "3 oydan ortiq")]
MU = [("BM_more3day", "Balans 3+ kun"), ("Қуввати 0", "Quvvat 0"), ("TT xato", "TT xato"), ("cosPhi xato", "cosφ xato"),
      ("no_network", "Aloqa yo'q"), ("TR_lp_0", "Yuklama 0%"), ("TR_lp150", "Yuklama 150%")]


def bits(kind: str) -> dict[str, int]:
    return {f: 1 << i for i, (f, _) in enumerate(KINDS[kind]["flags"])}


# ------------------------------------------------------------------------------------------- o'qish
def _val(v, t: str):
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.strftime("%d.%m.%Y") if t == "d" or not (v.hour or v.minute) else v.strftime("%d.%m.%Y %H:%M")
    if isinstance(v, date):
        return v.strftime("%d.%m.%Y")
    if isinstance(v, float):
        if v != v:                                  # NaN
            return None
        return int(v) if v.is_integer() else round(v, 3)
    if isinstance(v, str):
        v = v.strip()
        return v or None
    return v


def _detect(head: set[str]) -> str | None:
    for k in ORDER:
        need = KINDS[k]["need"]
        if need and need <= head:
            return k
    if CAS3 <= head:
        return "cas3"
    if head == DUBL:
        return "dublikat"
    return None


def _tuman(kind: str, r: dict) -> str | None:
    cfg = KINDS[kind]
    if cfg["reg"] == "ptes":
        if str(r.get("PTES_name") or "").strip() != REGION:
            return None
        return BY_ESP.get(nk(r.get("ESP")), str(r.get("ESP") or "").strip() or "—")
    if cfg["reg"] == "esp":
        return BY_ESP.get(nk(r.get("ESP")))
    s = str(r.get(cfg["soato"]) or "").strip()
    if s.isdigit():
        s = s.zfill(5)
    return BY_SOATO.get(s[:5])


def _derived(kind: str, key: str, r: dict):
    if key == "@obx":
        return next((lab for c, lab in OBX if _one(r.get(c))), None)
    if key == "@per":
        return next((lab for c, lab in PER if _one(r.get(c))), None)
    if key == "@mu":
        return ", ".join(lab for c, lab in MU if _one(r.get(c))) or None
    return None


def parse_file(blob: bytes, filename: str = "", progress=None) -> dict:
    """Bitta Excel: turini aniqlaydi va faqat Qashqadaryo qatorlarini qaytaradi.
    Qaytaradi: {kind, rows_total, rows: [(tuman, flags, data, q)]}"""
    import openpyxl
    try:
        wb = openpyxl.load_workbook(io.BytesIO(blob), read_only=True, data_only=True)
    except Exception:  # noqa: BLE001
        raise HTTPException(400, f"«{filename}» — Excel (.xlsx) fayl sifatida o'qib bo'lmadi") from None
    try:
        for ws in wb.worksheets:
            it = ws.iter_rows(values_only=True)
            head = next(it, None)
            if not head:
                continue
            names = [str(h).strip() if h is not None else "" for h in head]
            kind = _detect(set(n for n in names if n))
            if not kind:
                continue
            total_est = max(1, (ws.max_row or 1) - 1)
            raw: list[dict] = []
            stats = {"casda": 0, "notaskue": 0}
            n = 0
            for row in it:
                n += 1
                if progress and n % 5000 == 0:
                    progress(min(0.95, n / total_est))
                if row is None or all(v is None for v in row):
                    n -= 1
                    continue
                r = {names[i]: row[i] for i in range(min(len(names), len(row))) if names[i]}
                if kind == "cas3":
                    stats["casda"] += _one(r.get("casda_mavjud_emas"))
                    stats["notaskue"] += _one(r.get("Not_askue"))
                    if str(r.get("soato") or "").strip().zfill(5).startswith("10"):
                        raw.append(r)      # tur (va hudud) yakunda aniqlanadi — xotirada faqat viloyat qatorlari
                    continue
                t = _tuman(kind, r)
                if t:
                    raw.append(r)
            if kind == "cas3":
                kind = "kirmagan" if stats["casda"] >= n * 0.95 else "mosemas" if stats["notaskue"] >= n * 0.95 else "nomut"
                raw = [r for r in raw if _tuman(kind, r)]
            return {"kind": kind, "rows_total": n, "rows": [_pack(kind, r) for r in raw], "sheet": ws.title}
    finally:
        wb.close()
    raise HTTPException(400, f"«{filename}» — fayl turi aniqlanmadi (ustun nomlari tanish emas)")


def _pack(kind: str, r: dict) -> tuple:
    cfg = KINDS[kind]
    fl = 0
    for i, (_, fn) in enumerate(cfg["flags"]):
        if fn(r):
            fl |= 1 << i
    data = [(_derived(kind, c[0], r) if c[0].startswith("@") else _val(r.get(c[0]), c[2])) for c in cfg["cols"]]
    q = " ".join(str(r.get(c) or "").strip() for c in cfg["search"]).lower()[:250]
    return (_tuman(kind, r), fl, data, q)


# ------------------------------------------------------------------------------------------- saqlash
def store(db: Session, kind: str, parsed: dict, list_date: date, filename: str, user: str, progress=None) -> dict:
    rows = parsed["rows"]
    db.execute(sql_delete(DynListRow).where(DynListRow.kind == kind))
    B = 2000
    for i in range(0, len(rows), B):
        db.execute(insert(DynListRow), [{"kind": kind, "tuman": t, "flags": f, "data": d, "q": q} for t, f, d, q in rows[i:i + B]])
        if progress:
            progress(min(1.0, (i + B) / max(1, len(rows))))
    counts: dict[str, dict[str, int]] = {}
    b = bits(kind)
    for t, f, _, _ in rows:
        c = counts.setdefault(t, {"_": 0})
        c["_"] += 1
        for name, bit in b.items():
            if f & bit:
                c[name] = c.get(name, 0) + 1
    meta = db.get(DynListFile, kind)
    if not meta:
        meta = DynListFile(kind=kind)
        db.add(meta)
    meta.list_date, meta.filename, meta.rows_total, meta.rows = list_date, filename[:200], parsed["rows_total"], len(rows)
    meta.uploaded_by, meta.uploaded_at, meta.counts = user, datetime.now(), counts
    db.flush()
    return {"kind": kind, "title": KINDS[kind]["title"], "rows": len(rows), "rows_total": parsed["rows_total"],
            "filename": filename}


def files_meta(db: Session) -> dict:
    out = {}
    for m in db.scalars(select(DynListFile)):
        out[m.kind] = {"date": m.list_date.isoformat() if m.list_date else None, "rows": m.rows, "rows_total": m.rows_total,
                       "filename": m.filename, "by": m.uploaded_by, "at": m.uploaded_at.isoformat() if m.uploaded_at else None,
                       "title": KINDS.get(m.kind, {}).get("title", m.kind)}
    return out


def spec_json() -> dict:
    return {f"{n}:{i}": sorted({k for k, _ in src}) for (n, i), src in SPEC.items()}


def _src(page: int, col: int) -> list[tuple[str, str | None]]:
    src = SPEC.get((page, col))
    if not src:
        raise HTTPException(404, "Bu ustun uchun nomma-nom ro'yxat yo'q")
    return src


def query(db: Session, page: int, col: int, row: str, q: str, off: int, lim: int, hide_pii: bool, everything: bool = False) -> dict:
    """Bosilgan katak ro'yxati. Bir nechta manba (masalan 8-jadval «jami») bo'lsa — har biri alohida bo'lim (sec)."""
    src = _src(page, col)
    metas = {m.kind: m for m in db.scalars(select(DynListFile).where(DynListFile.kind.in_({k for k, _ in src})))}
    secs = []
    for kind, flag in src:
        m = metas.get(kind)
        cfg = KINDS[kind]
        cols = [{"k": c[1], "t": c[2], **({"pii": True} if len(c) > 3 and c[3] else {})} for c in cfg["cols"]]
        sec = {"kind": kind, "flag": flag, "title": cfg["title"], "cols": cols, "date": m.list_date.isoformat() if m else None,
               "total": 0, "rows": [], "label": _flag_label(kind, flag)}
        if m:
            qq = select(DynListRow).where(DynListRow.kind == kind)
            if flag:
                qq = qq.where(DynListRow.flags.op("&")(bits(kind)[flag]) != 0)
            if row and row != "Jami":
                qq = qq.where(DynListRow.tuman == row)
            if q:
                like = f"%{q.strip().lower()[:60]}%"
                qq = qq.where(DynListRow.q.like(like))
            sec["total"] = db.scalar(select(func.count()).select_from(qq.subquery())) or 0
            qq = qq.order_by(case({t: i for i, t in enumerate(TUMANS)}, value=DynListRow.tuman, else_=99), DynListRow.id)
            if not everything:
                qq = qq.offset(off).limit(lim)
            sec["rows"] = [{"t": r.tuman, "d": r.data} for r in db.scalars(qq)]
        if hide_pii:
            keep = [i for i, c in enumerate(cols) if not c.get("pii")]
            sec["cols"] = [cols[i] for i in keep]
            sec["rows"] = [{"t": r["t"], "d": [r["d"][i] for i in keep]} for r in sec["rows"]]
            sec["hidden"] = len(cols) - len(keep)
        secs.append(sec)
    by_tuman = _by_tuman(db, src, metas)
    return {"name": NAMES.get((page, col), ""), "row": row or "Jami", "secs": secs, "tumans": by_tuman}


def _flag_label(kind: str, flag: str | None) -> str:
    if not flag:
        return "hammasi"
    labs = {"acc": "hisob raqami mos emas", "ct": "turi mos emas"}
    return labs.get(flag, flag)


def _by_tuman(db: Session, src, metas) -> list[dict]:
    """Tumanlar bo'yicha soni (oynadagi tuman tanlash chiplari uchun) — saqlangan hisobdan."""
    tot: dict[str, int] = {}
    for kind, flag in src:
        m = metas.get(kind)
        if not m:
            continue
        for t, c in (m.counts or {}).items():
            tot[t] = tot.get(t, 0) + c.get(flag or "_", 0)
    order = {t: i for i, t in enumerate(TUMANS)}
    return [{"name": t, "n": n} for t, n in sorted(tot.items(), key=lambda x: order.get(x[0], 99)) if n]


def export_xlsx(res: dict, region: str) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    wb = Workbook()
    wb.remove(wb.active)
    thin = Side(style="thin", color="C9D3E3")
    for si, sec in enumerate(res["secs"]):
        ws = wb.create_sheet((sec["title"] if len(res["secs"]) > 1 else res["name"] or sec["title"])[:28].replace("/", "-") or f"R{si + 1}")
        heads = ["№", "Tuman"] + [c["k"] for c in sec["cols"]]
        title = f"{region} — {res['name']}" + ("" if res["row"] == "Jami" else f" ({res['row']})")
        if len(res["secs"]) > 1:
            title += f": {sec['title']}"
        ws.append([title])
        ws.append([f"Ro'yxat holati: {_dmy(sec['date'])} · Jami: {sec['total']} ta"])
        ws.append(heads)
        ws["A1"].font = Font(bold=True, size=13, color="0B2A5B")
        ws["A2"].font = Font(italic=True, color="5B6B86")
        for j in range(1, len(heads) + 1):
            c = ws.cell(row=3, column=j)
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="1F4E9E")
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = Border(top=thin, bottom=thin, left=thin, right=thin)
        for i, r in enumerate(sec["rows"], 1):
            ws.append([i, r["t"]] + list(r["d"]))
        widths = [6, 16] + [max(10, min(40, len(c["k"]) + 4)) for c in sec["cols"]]
        for j, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(j)].width = w
        ws.freeze_panes = "C4"
        ws.auto_filter.ref = f"A3:{get_column_letter(len(heads))}{3 + len(sec['rows'])}"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _dmy(iso: str | None) -> str:
    if not iso:
        return "—"
    y, m, d = iso.split("-")
    return f"{d}.{m}.{y}"


# ------------------------------------------------------------------------------------------- fon vazifa
def pending_dir() -> Path:
    from ..config import settings
    p = Path(settings.data_dir) / "dynlist"
    p.mkdir(parents=True, exist_ok=True)
    return p


def job_out(j: PdfJob) -> dict:
    try:
        res = json.loads(j.message) if j.status == "done" and j.message else None
    except ValueError:
        res = None
    return {"id": j.id, "status": j.status, "progress": round(j.progress or 0, 1), "stage": j.stage,
            "error": j.message if j.status == "error" else None, "result": res, "filename": j.filename, "by": j.created_by,
            "at": j.created_at.isoformat(), "finished_at": j.finished_at.isoformat() if j.finished_at else None,
            "end": j.end_date.isoformat() if j.end_date else None}


def active_job(db: Session) -> PdfJob | None:
    j = db.scalar(select(PdfJob).where(PdfJob.kind == JOB_KIND, PdfJob.status.in_(("queued", "running")))
                  .order_by(PdfJob.id.desc()).limit(1))
    if j and (datetime.now() - j.created_at).total_seconds() > 1800:
        j.status, j.stage, j.message, j.finished_at = "error", "Xatolik", "Vazifa tugamay qoldi (server qayta ishga tushgan bo'lishi mumkin)", datetime.now()
        db.commit()
        return None
    return j


def jobs(db: Session, limit: int = 6) -> list[dict]:
    return [job_out(j) for j in db.scalars(select(PdfJob).where(PdfJob.kind == JOB_KIND).order_by(PdfJob.id.desc()).limit(limit))]


def start_job(db: Session, user: str, folder: Path, names: list[str], list_date: date) -> PdfJob:
    from ..tasks import submit
    j = PdfJob(kind=JOB_KIND, filename=(", ".join(names))[:200], path=str(folder), created_by=user, end_date=list_date,
               status="queued", progress=2, stage="Navbatda", pages=len(names))
    db.add(j)
    db.commit()
    submit("dynlist.run", j.id)
    return j


@task("dynlist.run")
def run_job(job_id: int) -> None:
    """Orqa fonda: har bir faylni o'qish (turini aniqlash, faqat Qashqadaryo) va shu tur ro'yxatini almashtirish."""
    import shutil
    with SessionLocal() as db:
        j = db.get(PdfJob, job_id)
        if not j:
            return
        folder = Path(j.path or "")
        by, ld = j.created_by, j.end_date or date.today()
        db.expunge(j)
        last = [0.0, ""]

        def st(p: float, stage: str, force: bool = False) -> None:
            p = round(max(last[0], min(p, 99.0)), 1)
            if force or p - last[0] >= 1 or stage != last[1]:
                last[0], last[1] = p, stage
                with SessionLocal() as s2:
                    s2.query(PdfJob).filter(PdfJob.id == job_id).update({"progress": p, "stage": stage[:200], "status": "running"})
                    s2.commit()

        try:
            meta = json.loads((folder / "meta.json").read_text("utf-8"))
            files = meta["files"]
            done, errors, seen = [], [], {}
            share = 96 / max(1, len(files))
            for idx, f in enumerate(files):
                base = 3 + share * idx
                path = folder / f"{idx}.xlsx"
                st(base, f"«{f['name']}» o'qilmoqda…", True)
                try:
                    parsed = parse_file(path.read_bytes(), f["name"], lambda x: st(base + share * 0.8 * x, f"«{f['name']}» o'qilmoqda…"))
                    k = parsed["kind"]
                    if k in seen:
                        raise HTTPException(400, f"«{f['name']}» — «{KINDS[k]['title']}» fayli ikki marta tanlangan ({seen[k]})")
                    seen[k] = f["name"]
                    st(base + share * 0.8, f"«{KINDS[k]['title']}» bazaga yozilmoqda…", True)
                    done.append(store(db, k, parsed, ld, f["name"], by, lambda x: st(base + share * (0.8 + 0.2 * x), "Bazaga yozilmoqda…")))
                    db.commit()
                except HTTPException as e:
                    db.rollback()
                    errors.append(str(e.detail))
                finally:
                    path.unlink(missing_ok=True)
            from ..deps import log
            log(db, by, "royxat_yuklash", f"{_dmy(ld.isoformat())}: " + ", ".join(f"{d['title']} {d['rows']}" for d in done) +
                (f"; xato: {len(errors)}" if errors else ""))
            db.commit()
            res = {"done": done, "errors": errors, "date": ld.isoformat()}
            with SessionLocal() as s2:
                s2.query(PdfJob).filter(PdfJob.id == job_id).update({
                    "status": "done" if done else "error", "progress": 100, "stage": "Tayyor" if done else "Xatolik",
                    "finished_at": datetime.now(),
                    "message": json.dumps(res, ensure_ascii=False) if done else ("; ".join(errors) or "Fayl topilmadi")[:2000]})
                s2.commit()
        except Exception as e:  # noqa: BLE001
            db.rollback()
            with SessionLocal() as s2:
                s2.query(PdfJob).filter(PdfJob.id == job_id).update({"status": "error", "stage": "Xatolik",
                                                                     "message": f"Kutilmagan xato: {str(e)[:200]}", "finished_at": datetime.now()})
                s2.commit()
        finally:
            shutil.rmtree(folder, ignore_errors=True)


# ------------------------------------------------------------------------------------------- Telegramga yuborish
def kind_file(db: Session, kind: str, region: str) -> tuple[str, bytes]:
    """Bitta ro'yxat turining to'liq Excel fayli (faqat saqlangan Qashqadaryo qatorlari, barcha ustunlar)."""
    cfg = KINDS.get(kind)
    m = db.get(DynListFile, kind)
    if not cfg or not m:
        raise HTTPException(404, "Bu ro'yxat hali yuklanmagan")
    order = case({t: i for i, t in enumerate(TUMANS)}, value=DynListRow.tuman, else_=99)
    rows = [{"t": r.tuman, "d": r.data} for r in
            db.scalars(select(DynListRow).where(DynListRow.kind == kind).order_by(order, DynListRow.id))]
    d = m.list_date.isoformat() if m.list_date else None
    sec = {"title": cfg["title"], "cols": [{"k": c[1], "t": c[2]} for c in cfg["cols"]], "date": d,
           "total": len(rows), "rows": rows}
    blob = export_xlsx({"name": cfg["title"], "row": "Jami", "secs": [sec]}, region)
    name = f"{cfg['title']} ({_dmy(d)}).xlsx".replace("/", "-").replace("«", "").replace("»", "")
    return name, blob


@task("dynlist.send")
def run_send(job_id: int, kinds: list[str], chats, region: str, post_id: int = 0, pitems: dict | None = None,
             ack: bool = False) -> None:
    """Belgilangan har bir ro'yxat alohida Excel fayl bo'lib har bir guruhga yuboriladi.
    «Tanishdim» tugmasi har bir guruhga yuborilgan oxirgi faylga qo'yiladi."""
    import time
    from ..config import settings
    from . import posts as P
    from . import sendjobs
    from . import telegram as tg
    pitems = pitems or {}
    chat_err: dict[str, str] = {}
    last_mid: dict[str, int | None] = {}
    lines: list[str] = []
    done = fails = 0
    total = len(kinds) * len(chats)

    def flush(st="running"):
        sendjobs.flush(job_id, st, done, total, lines)

    try:
        for ki, kind in enumerate(kinds):
            is_last = ki == len(kinds) - 1
            try:
                with SessionLocal() as db:
                    name, blob = kind_file(db, kind, region)
            except HTTPException as e:
                lines.append(f"✗ {KINDS.get(kind, {}).get('title', kind)}: {e.detail}")
                fails += len(chats)
                done += len(chats)
                flush()
                continue
            if post_id:
                P.add_file(post_id, name)
            for chat_id, title in chats:
                iid = pitems.get(str(chat_id))
                try:
                    res = tg.send_file(chat_id, name, blob, P.markup(iid) if (ack and is_last and iid) else None)
                    last_mid[str(chat_id)] = res.get("message_id")
                    lines.append(f"✓ {name} → {title}")
                except tg.TgError as e:
                    lines.append(f"✗ {name} → {title}: {e}")
                    chat_err[str(chat_id)] = str(e)
                    fails += 1
                done += 1
                flush()
                time.sleep(settings.send_delay_sec)
        for chat_id, _t in chats:
            iid = pitems.get(str(chat_id))
            if iid:
                ok = str(chat_id) not in chat_err and str(chat_id) in last_mid
                P.item_done(iid, ok, last_mid.get(str(chat_id)), chat_err.get(str(chat_id), "" if ok else "Fayl tayyorlanmadi"))
        flush("error" if fails and fails >= total else "done")
    except Exception as e:  # noqa: BLE001
        lines.append(f"✗ Kutilmagan xato: {e}")
        flush("error")
