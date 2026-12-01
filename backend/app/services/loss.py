"""Yo'qotishlar bo'limi (ASKUE ma'lumotlaridan ALOHIDA): hisoblash, ogohlantirishlar, dashboard, Excel o'qish va Excel/PDF eksport.

Oyning har bir tuman qatorida faqat 5 ta qiymat kiritiladi: 1 (jami iste'mol), 2 (quyosh), 4 (normativ yo'qolish),
7 (aholi), 8 (ulgurji). Qolgani hisoblanadi: 3=1+2, 5=3-4, 6=7+8, 9=5-6. Birlik: ming kVt·soat (3 xona — aniq kVt·soat)."""
import io
import json
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import LossMonth, LossRow, LossSetting

Q = Decimal("0.001")
COLS = ("b", "c", "e", "h", "i")
LABEL = {"b": "Jami iste'mol (1)", "c": "Quyosh paneli (2)", "e": "Normativ yo'qolish (4)", "h": "Aholi (7)", "i": "Ulgurji (8)",
         "d": "Jami resurs (3)", "f": "Foydali uzatish (5)", "g": "Hisob-kitob (6)", "j": "Farq (9)"}
MONTHS = ["", "Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun", "Iyul", "Avgust", "Sentabr", "Oktabr", "Noyabr", "Dekabr"]
MAX_VAL = Decimal("1000000000000")
PERIOD_RE = re.compile(r"^((?:19|20)\d{2})-(0[1-9]|1[0-2])$")

DEFAULT_DISTRICTS = ["Бахористон тумани", "Ғузор тумани", "Деҳқонобод тумани", "Қамаши тумани", "Қарши тумани", "Қарши шаҳар",
                     "Касби тумани", "Китоб тумани", "Косон тумани", "Миришкор тумани", "Муборак тумани", "Нишон тумани",
                     "Чироқчи тумани", "Кўкдала тумани", "Шаҳрисабз тумани", "Шаҳрисабз шаҳри", "Яккабоғ тумани"]
DEFAULT_CFG = {"districts": [{"key": f"d{n + 1:02d}", "name": nm} for n, nm in enumerate(DEFAULT_DISTRICTS)],
               "diff_pct": 10.0, "jump_pct": 30.0, "loss_pct": 20.0, "target_pct": None}
TOTAL_NAME = "ҲЭТ АЖ бўйича жами"


def label(period: str) -> str:
    y, m = period.split("-")
    return f"{MONTHS[int(m)]} {y}"


def prev_period(p: str) -> str:
    y, m = int(p[:4]), int(p[5:])
    return f"{y - 1}-12" if m == 1 else f"{y}-{m - 1:02d}"


def year_back(p: str) -> str:
    return f"{int(p[:4]) - 1}{p[4:]}"


def dec(v, what: str = "qiymat") -> Decimal:
    """Son (vergul yoki nuqta bilan) → Decimal(3 xona). Manfiy mumkin. Xato bo'lsa ValueError."""
    if v is None or isinstance(v, bool) or (isinstance(v, str) and not v.strip()):
        raise ValueError(f"{what}: son kiriting")
    try:
        d = Decimal(str(v).strip().replace(" ", "").replace(" ", "").replace(",", "."))
    except InvalidOperation:
        raise ValueError(f"{what}: son kiriting") from None
    if not d.is_finite() or abs(d) >= MAX_VAL:
        raise ValueError(f"{what}: son juda katta")
    return d.quantize(Q, ROUND_HALF_UP)


def f3(d) -> float:
    return float(Decimal(d).quantize(Q, ROUND_HALF_UP))


def calc(b, c, e, h, i) -> dict:
    """Bir qator: kiritilgan 5 ta qiymatdan hamma ustunlar (Decimal)."""
    b, c, e, h, i = (Decimal(x) for x in (b, c, e, h, i))
    d = b + c
    f = d - e
    g = h + i
    j = f - g
    pc = lambda a, z: (float((a / z * 100).quantize(Decimal("0.01"), ROUND_HALF_UP)) if z else None)  # noqa: E731
    return {"b": b, "c": c, "d": d, "e": e, "f": f, "g": g, "h": h, "i": i, "j": j,
            "loss_pct": pc(e, d), "diff_pct": pc(j, f), "solar_pct": pc(c, d), "pop_pct": pc(h, g)}


def out(c: dict) -> dict:
    """calc() natijasi → JSON (Decimal → float)."""
    return {k: (f3(v) if isinstance(v, Decimal) else v) for k, v in c.items()}


def total(rows: list[dict]) -> dict:
    s = {k: sum((Decimal(r[k]) for r in rows), Decimal(0)) for k in COLS}
    return calc(**s)


# ----------------------------------------------------------------------------- sozlamalar
def get_cfg(db: Session) -> dict:
    row = db.get(LossSetting, "config")
    cfg = json.loads(json.dumps(DEFAULT_CFG))
    if row and row.v:
        try:
            saved = json.loads(row.v)
            for k in ("diff_pct", "jump_pct", "loss_pct"):
                if isinstance(saved.get(k), (int, float)):
                    cfg[k] = float(saved[k])
            if isinstance(saved.get("target_pct"), (int, float)):
                cfg["target_pct"] = float(saved["target_pct"])
            if isinstance(saved.get("districts"), list) and saved["districts"]:
                cfg["districts"] = [{"key": str(d["key"]), "name": str(d["name"]),
                                     "target": float(d["target"]) if isinstance(d.get("target"), (int, float)) else None}
                                    for d in saved["districts"]]
        except (ValueError, KeyError, TypeError):
            pass
    return cfg


def _pct_or_none(v, what: str) -> float | None:
    """Reja (foiz): bo'sh — belgilanmagan; aks holda 0…100 oralig'idagi son."""
    if v is None or str(v).strip() == "":
        return None
    try:
        x = float(str(v).replace(",", "."))
    except ValueError:
        raise ValueError(f"{what}: son kiriting") from None
    if not (0 <= x <= 100):
        raise ValueError(f"{what}: 0 dan 100 gacha bo'lishi kerak")
    return x


def target_of(cfg: dict, key: str) -> float | None:
    """Tuman rejasi: o'ziniki, bo'lmasa umumiy (ikkalasi ham yo'q bo'lsa — None)."""
    for d in cfg["districts"]:
        if d["key"] == key and d.get("target") is not None:
            return d["target"]
    return cfg.get("target_pct")


def clean_cfg(db: Session, body: dict) -> dict:
    """Sozlamalarni tekshiradi (ValueError — foydalanuvchiga xabar)."""
    ds = body.get("districts")
    if not isinstance(ds, list) or not (1 <= len(ds) <= 60):
        raise ValueError("Tumanlar ro'yxati 1 dan 60 gacha bo'lishi kerak")
    old = {d["key"] for d in get_cfg(db)["districts"]}
    used = {k for (k,) in db.execute(select(LossRow.dkey).distinct())}
    seen, names, res = set(), set(), []
    nxt = 1 + max([int(re.sub(r"\D", "", k) or 0) for k in old | used] + [0])
    for d in ds:
        nm = re.sub(r"\s+", " ", str(d.get("name", "")).strip())[:120]
        if not nm:
            raise ValueError("Tuman nomi bo'sh bo'lmasligi kerak")
        if nm.lower() in names:
            raise ValueError(f"Tuman nomi takrorlangan: {nm}")
        key = str(d.get("key") or "")
        if key not in old:                      # yangi tuman
            key = f"d{nxt:02d}"
            nxt += 1
        names.add(nm.lower())
        seen.add(key)
        res.append({"key": key, "name": nm, "target": _pct_or_none(d.get("target"), f"{nm}: reja")})
    gone = [k for k in old - seen if k in used]
    if gone:
        nm = {d["key"]: d["name"] for d in get_cfg(db)["districts"]}
        raise ValueError("Ma'lumoti kiritilgan tumanni o'chirib bo'lmaydi: " + ", ".join(nm[k] for k in gone))
    cfg = {"districts": res, "target_pct": _pct_or_none(body.get("target_pct"), "Umumiy reja")}
    for k, lo, hi in (("diff_pct", 0, 1000), ("jump_pct", 0, 1000), ("loss_pct", 0, 1000)):
        try:
            v = float(body.get(k))
        except (TypeError, ValueError):
            raise ValueError("Chegara qiymatlari son bo'lishi kerak") from None
        if not (lo <= v <= hi):
            raise ValueError(f"Chegara {lo}…{hi} oralig'ida bo'lishi kerak")
        cfg[k] = v
    return cfg


def save_cfg(db: Session, cfg: dict) -> None:
    row = db.get(LossSetting, "config")
    if row:
        row.v = json.dumps(cfg, ensure_ascii=False)
    else:
        db.add(LossSetting(k="config", v=json.dumps(cfg, ensure_ascii=False)))


# ----------------------------------------------------------------------------- ma'lumotni o'qish
def load(db: Session, periods: list[str]) -> dict[str, dict[str, dict]]:
    """{period: {dkey: {name, b, c, e, h, i}}}"""
    res: dict[str, dict] = {p: {} for p in periods}
    if not periods:
        return res
    q = (select(LossMonth.period, LossRow.dkey, LossRow.name, LossRow.b, LossRow.c, LossRow.e, LossRow.h, LossRow.i)
         .join(LossRow, LossRow.month_id == LossMonth.id).where(LossMonth.period.in_(periods)).order_by(LossRow.pos))
    for p, k, nm, b, c, e, h, i in db.execute(q):
        res[p][k] = {"name": nm, "b": Decimal(b), "c": Decimal(c), "e": Decimal(e), "h": Decimal(h), "i": Decimal(i)}
    return res


def all_periods(db: Session) -> list[str]:
    return [p for (p,) in db.execute(select(LossMonth.period).order_by(LossMonth.period))]


def ordered(cfg: dict, data: dict[str, dict]) -> list[tuple[str, str, dict | None]]:
    """Sozlamalardagi tartibda [(kalit, nom, qiymatlar|None)], so'ng sozlamada yo'q (arxiv) tumanlar."""
    res = [(d["key"], d["name"], data.get(d["key"])) for d in cfg["districts"]]
    known = {d["key"] for d in cfg["districts"]}
    res += [(k, v["name"] + " (arxiv)", v) for k, v in data.items() if k not in known]
    return res


# ----------------------------------------------------------------------------- ogohlantirishlar
def flags(c: dict, prev: dict | None, cfg: dict) -> list[dict]:
    """Bir tuman uchun ogohlantirishlar (xato emas — e'tibor uchun)."""
    fl = []
    neg = [LABEL[k] for k in ("b", "c", "e", "h", "i", "d", "f", "g") if c[k] < 0]
    if neg:
        fl.append({"code": "neg", "text": "Manfiy qiymat: " + ", ".join(neg)})
    if c["e"] > c["d"] > 0:
        fl.append({"code": "e_gt_d", "text": "Normativ yo'qolish jami resursdan katta"})
    if c["diff_pct"] is not None and abs(c["diff_pct"]) > cfg["diff_pct"]:
        fl.append({"code": "diff", "text": f"Farq foydali uzatishning {c['diff_pct']:.1f}% i (chegara ±{cfg['diff_pct']:g}%)"})
    if c["loss_pct"] is not None and c["loss_pct"] > cfg["loss_pct"]:
        fl.append({"code": "loss", "text": f"Normativ yo'qolish {c['loss_pct']:.1f}% (chegara {cfg['loss_pct']:g}%)"})
    if prev:
        for k in ("b", "g"):
            a, z = c[k], prev[k]
            if z != 0 and abs((a - z) / abs(z) * 100) > Decimal(str(cfg["jump_pct"])):
                fl.append({"code": "jump", "text": f"{LABEL[k]} oldingi oyga nisbatan {float((a - z) / abs(z) * 100):+.0f}%"})
    return fl


# ----------------------------------------------------------------------------- oy ko'rinishi
def month_view(db: Session, period: str, cfg: dict) -> dict | None:
    m = db.scalar(select(LossMonth).where(LossMonth.period == period))
    if not m:
        return None
    pp = prev_period(period)
    d = load(db, [period, pp])
    prev = d[pp]
    rows, plain = [], []
    for key, name, v in ordered(cfg, d[period]):
        if v is None:
            rows.append({"key": key, "name": name, "empty": True})
            continue
        c = calc(v["b"], v["c"], v["e"], v["h"], v["i"])
        pc = calc(**{k: prev[key][k] for k in COLS}) if key in prev else None
        plain.append(v)
        rows.append({"key": key, "name": name, **out(c), "flags": flags(c, pc, cfg)})
    t = total(plain) if plain else None
    return {"period": period, "label": label(period), "note": m.note, "created_by": m.created_by, "updated_by": m.updated_by,
            "updated_at": m.updated_at.isoformat(), "rows": rows, "total": out(t) if t else None,
            "flag_count": sum(1 for r in rows if r.get("flags"))}


def sum_rows(cfg: dict, datas: list[dict[str, dict]]) -> list[dict]:
    """Bir necha oy qiymatlarini tuman bo'yicha qo'shadi (yil boshidan jamlanma)."""
    acc: dict[str, dict] = {}
    for data in datas:
        for k, v in data.items():
            a = acc.setdefault(k, {"name": v["name"], **{c: Decimal(0) for c in COLS}})
            for c in COLS:
                a[c] += v[c]
    return [{"key": k, "name": n, **v} for k, n, v in ordered(cfg, acc) if v]


def ytd_periods(db: Session, period: str) -> list[str]:
    y = period[:4]
    return [p for p in all_periods(db) if p.startswith(y) and p <= period]


# ----------------------------------------------------------------------------- dashboard
def _kpi(t: dict | None) -> dict | None:
    return out(t) if t else None


def rank_map(items: list[dict]) -> dict[str, int]:
    """Yo'qolish % bo'yicha o'rin: 1 — eng kam yo'qolish (eng yaxshi). Hisoblab bo'lmaydiganlar o'rinsiz."""
    ok = sorted((i for i in items if i.get("loss_pct") is not None), key=lambda i: (i["loss_pct"], i["name"]))
    return {i["key"]: n for n, i in enumerate(ok, start=1)}


def _decorate(dist: list[dict], prev_items: list[dict] | None, cfg: dict) -> None:
    """Tumanlarga o'rin, oldingi davrdagi o'rin va rejaga nisbatan farq qo'shadi."""
    rk = rank_map(dist)
    prk = rank_map(prev_items) if prev_items else {}
    for r in dist:
        r["rank"] = rk.get(r["key"])
        r["prev_rank"] = prk.get(r["key"])
        r["rank_delta"] = (r["prev_rank"] - r["rank"]) if r["rank"] and r["prev_rank"] else None   # + : yaxshilandi
        t = target_of(cfg, r["key"])
        r["target"] = t
        r["target_gap"] = round(r["loss_pct"] - t, 1) if t is not None and r["loss_pct"] is not None else None


def _items(cfg: dict, data: dict[str, dict]) -> list[dict]:
    return [{"key": k, "name": n, **calc(**{c: v[c] for c in COLS})} for k, n, v in ordered(cfg, data) if v]


def dashboard(db: Session, cfg: dict, mode: str, period: str) -> dict:
    ps = all_periods(db)
    if mode == "ytd":
        return _dash_ytd(db, cfg, period)
    pp, py = prev_period(period), year_back(period)
    d = load(db, [period, pp, py])
    cur = d[period]
    if not cur:
        return {"empty": True}
    cur_t = total(list(cur.values()))
    prev_t = total(list(d[pp].values())) if d[pp] else None
    py_t = total(list(d[py].values())) if d[py] else None
    last12 = [p for p in ps if p <= period][-12:]
    ser = load(db, last12)
    series = []
    for p in last12:
        t = total(list(ser[p].values())) if ser[p] else None
        series.append({"period": p, "label": f"{p[5:]}.{p[2:4]}", **(out(t) if t else {})})
    dist = []
    for key, name, v in ordered(cfg, cur):
        if v is None:
            continue
        c = calc(v["b"], v["c"], v["e"], v["h"], v["i"])
        pc = calc(**{k: d[pp][key][k] for k in COLS}) if key in d[pp] else None
        dist.append({"key": key, "name": name, **out(c), "flags": flags(c, pc, cfg),
                     "prev_loss_pct": pc["loss_pct"] if pc else None, "prev_diff": f3(pc["j"]) if pc else None})
    _decorate(dist, _items(cfg, d[pp]) if d[pp] else None, cfg)
    return {"mode": "month", "target": cfg.get("target_pct"), "period": period, "label": label(period), "cur": out(cur_t), "prev": _kpi(prev_t),
            "prev_label": label(pp) if prev_t else None, "year_ago": _kpi(py_t), "year_ago_label": label(py) if py_t else None,
            "series": series, "districts": dist, "flagged": [x for x in dist if x["flags"]], "periods": ps}


def _dash_ytd(db: Session, cfg: dict, period: str) -> dict:
    ps = ytd_periods(db, period)
    if not ps:
        return {"empty": True}
    y = period[:4]
    d = load(db, ps)
    sums = sum_rows(cfg, [d[p] for p in ps])
    cur_t = total(sums)
    # o'tgan yilning xuddi shu davri
    ly = [p for p in all_periods(db) if p.startswith(str(int(y) - 1)) and p[5:] <= period[5:]]
    dl = load(db, ly)
    ly_t = total(sum_rows(cfg, [dl[p] for p in ly])) if ly else None
    months, cum = [], {k: Decimal(0) for k in COLS}
    for p in ps:
        t = total(list(d[p].values()))
        for k in COLS:
            cum[k] += t[k]
        ct = calc(**cum)
        months.append({"period": p, "label": MONTHS[int(p[5:])][:3], **{f"m_{k}": v for k, v in out(t).items()},
                       **{f"c_{k}": v for k, v in out(ct).items()}})
    dist = []
    for r in sums:
        c = calc(r["b"], r["c"], r["e"], r["h"], r["i"])
        dist.append({"key": r["key"], "name": r["name"], **out(c), "flags": []})
    prev_items = None
    if len(ps) > 1:
        pr = sum_rows(cfg, [d[p] for p in ps[:-1]])
        prev_items = [{"key": r["key"], "name": r["name"], **calc(**{c: r[c] for c in COLS})} for r in pr]
    _decorate(dist, prev_items, cfg)
    heat = {"months": [MONTHS[int(p[5:])][:3] for p in ps], "rows": []}
    for key, name, _ in ordered(cfg, {r["key"]: r for r in sums}):
        vals = []
        for p in ps:
            v = d[p].get(key)
            vals.append(calc(v["b"], v["c"], v["e"], v["h"], v["i"])["loss_pct"] if v else None)
        heat["rows"].append({"name": name, "vals": vals})
    missing = [f"{y}-{m:02d}" for m in range(1, int(period[5:]) + 1) if f"{y}-{m:02d}" not in ps]
    return {"mode": "ytd", "target": cfg.get("target_pct"), "period": period, "label": f"{y}-yil, yanvar–{MONTHS[int(period[5:])].lower()}", "cur": out(cur_t),
            "prev": _kpi(ly_t), "prev_label": f"{int(y) - 1}-yil shu davri" if ly_t else None, "months": months, "districts": dist,
            "heat": heat, "included": ps, "missing": [label(p) for p in missing], "periods": all_periods(db)}


def district_series(db: Session, cfg: dict, key: str, year: str) -> dict | None:
    """Bitta tuman: tanlangan yil bo'yicha oyma-oy dinamika, o'rin, jamlanma va rejaga nisbatan holat."""
    names = {d["key"]: d["name"] for d in cfg["districts"]}
    ps = [p for p in all_periods(db) if p.startswith(year)]
    d = load(db, ps)
    nm = names.get(key) or next((v[key]["name"] for v in d.values() if key in v), None)
    if not nm or not ps:
        return None
    months, cum = [], {c: Decimal(0) for c in COLS}
    tcum = {c: Decimal(0) for c in COLS}
    last = int(ps[-1][5:])
    for m in range(1, last + 1):
        p = f"{year}-{m:02d}"
        row = d.get(p, {}).get(key) if p in d else None
        item = {"period": p, "label": MONTHS[m][:3], "have": row is not None}
        if row is not None:
            c = calc(**{k: row[k] for k in COLS})
            for k in COLS:
                cum[k] += row[k]
            item.update(out(c))
            item["rank"] = rank_map(_items(cfg, d[p])).get(key)
            item["n"] = len([1 for v in d[p].values() if v])
            t = total(list(d[p].values()))
            for k in COLS:
                tcum[k] += t[k]
            item["t_loss_pct"] = t["loss_pct"]
            item["cum_loss_pct"] = calc(**cum)["loss_pct"]
            item["t_cum_loss_pct"] = calc(**tcum)["loss_pct"]
        months.append(item)
    have = [m for m in months if m["have"]]
    if not have:
        return None
    ytd = calc(**cum)
    sums = sum_rows(cfg, [d[p] for p in ps])
    ytd_rank = rank_map([{"key": r["key"], "name": r["name"], **calc(**{c: r[c] for c in COLS})} for r in sums]).get(key)
    valid = [m for m in have if m.get("loss_pct") is not None]
    best = min(valid, key=lambda m: m["loss_pct"]) if valid else None
    worst = max(valid, key=lambda m: m["loss_pct"]) if valid else None
    t = target_of(cfg, key)
    return {"key": key, "name": nm, "year": year, "months": months, "ytd": out(ytd), "ytd_rank": ytd_rank,
            "n": len(sums), "target": t, "target_gap": round(ytd["loss_pct"] - t, 1) if t is not None and ytd["loss_pct"] is not None else None,
            "best": {"label": label(best["period"]), "loss_pct": best["loss_pct"]} if best else None,
            "worst": {"label": label(worst["period"]), "loss_pct": worst["loss_pct"]} if worst else None,
            "years": sorted({p[:4] for p in all_periods(db)}, reverse=True), "count": len(have)}


def compare(db: Session, cfg: dict, a: str, b: str) -> dict:
    d = load(db, [a, b])
    rows = []
    for key, name, _ in ordered(cfg, {**d[a], **d[b]}):
        ca = calc(**{k: d[a][key][k] for k in COLS}) if key in d[a] else None
        cb = calc(**{k: d[b][key][k] for k in COLS}) if key in d[b] else None
        rows.append({"key": key, "name": name, "a": out(ca) if ca else None, "b": out(cb) if cb else None})
    ta = total(list(d[a].values())) if d[a] else None
    tb = total(list(d[b].values())) if d[b] else None
    return {"a": a, "b": b, "a_label": label(a), "b_label": label(b), "rows": rows, "ta": _kpi(ta), "tb": _kpi(tb)}


# ----------------------------------------------------------------------------- Excel o'qish
def _norm(s) -> str:
    return re.sub(r"[\s‘’ʻʼ'`´ʻʼ.\-]+", "", str(s or "")).lower()


def parse_xlsx(blob: bytes, cfg: dict) -> dict:
    """Oylik Excel (hozirgi shakl): tuman nomi bo'yicha 5 ta kiritish ustunini o'qiydi; hisoblangan ustunlar solishtiriladi."""
    import openpyxl
    try:
        wb = openpyxl.load_workbook(io.BytesIO(blob), data_only=True)
    except Exception:  # noqa: BLE001
        raise ValueError("Excel faylni o'qib bo'lmadi (.xlsx kerak)") from None
    ws = wb.worksheets[0]
    names = {_norm(d["name"]): d for d in cfg["districts"]}
    period = None
    for cand in (ws["B1"].value, ws.title):
        m = re.search(r"(0[1-9]|1[0-2])\D+((?:19|20)\d{2})", str(cand or ""))
        if m:
            period = f"{m[2]}-{m[1]}"
            break
    col = {"b": 2, "c": 3, "d": 4, "e": 5, "f": 6, "g": 7, "h": 8, "i": 9, "j": 10}
    found, unknown, warn, errors = {}, [], [], []
    report: dict[str, dict] = {}
    file_total = None
    for r in range(1, min(ws.max_row, 300) + 1):
        a = ws.cell(r, 1).value
        if not isinstance(a, str) or not a.strip():
            continue
        n = _norm(a)
        if "жами" in n or "jami" in n:
            try:
                file_total = {k: dec(ws.cell(r, c).value) for k, c in col.items() if k in ("b", "c", "e", "h", "i")}
            except ValueError:
                file_total = None
            continue
        dm = names.get(n)
        raw = {k: ws.cell(r, c).value for k, c in col.items()}
        if not dm:
            if isinstance(raw["b"], (int, float)) and not isinstance(raw["b"], bool):
                unknown.append(a.strip())
            continue
        try:
            vals = {k: dec(raw[k], f"{dm['name']}, {LABEL[k]}") for k in COLS}
        except ValueError as ex:
            errors.append(str(ex))
            report[dm["key"]] = {"key": dm["key"], "name": dm["name"], "status": "err", "notes": [str(ex)]}
            continue
        found[dm["key"]] = vals
        c = calc(**vals)
        notes, st = [], "ok"
        for k in ("d", "f", "g", "j"):
            try:
                if raw[k] is not None and abs(dec(raw[k]) - c[k]) > Decimal("0.01"):
                    msg = f"{dm['name']}: faylda {LABEL[k]} = {raw[k]}, hisoblangani {f3(c[k])}"
                    warn.append(msg)
                    notes.append(f"{LABEL[k]}: faylda {raw[k]}, hisoblangani {f3(c[k])}")
                    st = "warn"
            except ValueError:
                pass
        fl = flags(out(c), None, cfg)
        for f in fl:
            if f["code"] != "jump":
                notes.append(f["text"])
                st = "warn" if st == "ok" else st
        report[dm["key"]] = {"key": dm["key"], "name": dm["name"], "status": st, "notes": notes}
    missing = [d["name"] for d in cfg["districts"] if d["key"] not in found and d["key"] not in report]
    for d in cfg["districts"]:
        if d["key"] not in report:
            report[d["key"]] = {"key": d["key"], "name": d["name"], "status": "miss", "notes": ["Faylda topilmadi"]}
    # faylning «жами» qatori bilan o'zimiz yig'gan jamini solishtiramiz
    total_check = None
    if file_total and found:
        ours = {k: sum((v[k] for v in found.values()), Decimal(0)) for k in COLS}
        diffs = [{"col": LABEL[k], "file": f3(file_total[k]), "ours": f3(ours[k])} for k in COLS
                 if abs(file_total[k] - ours[k]) > Decimal("0.01")]
        total_check = {"ok": not diffs, "diffs": diffs}
    rep = [report[d["key"]] for d in cfg["districts"]]
    summary = {"expected": len(cfg["districts"]), "found": len(found), "ok": sum(1 for x in rep if x["status"] == "ok"),
               "warn": sum(1 for x in rep if x["status"] == "warn"), "err": sum(1 for x in rep if x["status"] == "err"),
               "missing": len(missing), "unknown": len(unknown)}
    return {"period": period, "rows": [{"key": k, **{c: str(v[c]) for c in COLS}} for k, v in found.items()],
            "missing": missing, "unknown": unknown, "warnings": warn[:20], "errors": errors[:20],
            "report": rep, "summary": summary, "total_check": total_check}


# ----------------------------------------------------------------------------- eksport
HEAD = [("Электр таъминоти корхоналарининг номи", None), ("Жами истеъмол ", "b"), ("Қуёш панелидан олинган электр энергияси миқдори", "c"),
        ("Жами ресурс", "d"), ("норматив йўқолиш", "e"), ("Жами фойдали узатиш", "f"), ("Амалга оширилган ҳисоб-китоб", "g")]
LEGEND = {1: "1=2+3", 5: "5=1-4", 6: "6=7+8", 9: "9=5-6"}


def build_xlsx(rows: list[dict], period_text: str) -> bytes:
    """Hozirgi Excel shakli: sarlavhalar, 0..9 raqamlash, jami qator (SUM) va hisoblanadigan ustunlarda haqiqiy formulalar."""
    import xlsxwriter
    buf = io.BytesIO()
    wb = xlsxwriter.Workbook(buf, {"in_memory": True})
    ws = wb.add_worksheet(re.sub(r"[\[\]:*?/\\]", "-", period_text)[:31] or "Yo'qotishlar")
    base = {"font_name": "Calibri", "font_size": 11, "valign": "vcenter"}
    hd = wb.add_format({**base, "bold": True, "align": "center", "text_wrap": True, "border": 1, "bg_color": "#DDEBF7"})
    num = wb.add_format({**base, "border": 1, "num_format": "#,##0.000"})
    nam = wb.add_format({**base, "border": 1})
    tot = wb.add_format({**base, "border": 1, "bold": True, "num_format": "#,##0.000", "bg_color": "#FFF2CC"})
    totn = wb.add_format({**base, "border": 1, "bold": True, "bg_color": "#FFF2CC"})
    idx = wb.add_format({**base, "border": 1, "align": "center", "italic": True, "font_size": 10})
    leg = wb.add_format({**base, "italic": True, "font_size": 10})
    ws.set_column(0, 0, 36)
    ws.set_column(1, 9, 17)
    ws.merge_range(0, 0, 2, 0, HEAD[0][0], hd)
    ws.merge_range(0, 1, 0, 9, period_text, hd)
    for c, (txt, k) in enumerate(HEAD[1:], start=1):
        ws.merge_range(1, c, 2, c, txt, hd)
    ws.merge_range(1, 7, 1, 8, "шундан", hd)
    ws.write(2, 7, "аҳоли", hd)
    ws.write(2, 8, "улгуржи", hd)
    ws.write(1, 9, "Фарқи", hd)
    ws.write(2, 9, "минг.кВт.соат", hd)
    ws.set_row(1, 48)
    for c in range(10):
        ws.write(3, c, str(c), idx)
    n = len(rows)
    first, last = 5, 4 + n                 # Excel qatorlari (1-asosli): jami = 5, tumanlar 6..
    ws.write(4, 0, TOTAL_NAME, totn)
    t = total(rows) if rows else None
    for c, k in enumerate("bcdefghij", start=1):
        L = chr(65 + c)
        ws.write_formula(4, c, f"=SUM({L}{first + 1}:{L}{last + 1})", tot, f3(t[k]) if t else 0)
    for r, row in enumerate(rows):
        x = 5 + r
        e = x + 1
        cc = calc(row["b"], row["c"], row["e"], row["h"], row["i"])
        ws.write(x, 0, row["name"], nam)
        ws.write_number(x, 1, f3(cc["b"]), num)
        ws.write_number(x, 2, f3(cc["c"]), num)
        ws.write_formula(x, 3, f"=B{e}+C{e}", num, f3(cc["d"]))
        ws.write_number(x, 4, f3(cc["e"]), num)
        ws.write_formula(x, 5, f"=D{e}-E{e}", num, f3(cc["f"]))
        ws.write_formula(x, 6, f"=H{e}+I{e}", num, f3(cc["g"]))
        ws.write_number(x, 7, f3(cc["h"]), num)
        ws.write_number(x, 8, f3(cc["i"]), num)
        ws.write_formula(x, 9, f"=F{e}-G{e}", num, f3(cc["j"]))
    for k, txt in LEGEND.items():
        ws.write(5 + n, k, txt, leg)
    ws.freeze_panes(5, 1)
    ws.set_landscape()
    ws.fit_to_pages(1, 0)
    wb.close()
    return buf.getvalue()


def build_pdf(rows: list[dict], period_text: str) -> bytes:
    """A4 gorizontal: hozirgi jadval, manfiy sonlar qizil, jami qator sariq."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from . import reports as RP
    RP._fonts()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=10 * mm, rightMargin=10 * mm, topMargin=10 * mm,
                            bottomMargin=10 * mm, title=f"Yo'qotishlar {period_text}")
    cell = ParagraphStyle("c", fontName="CA", fontSize=7.6, leading=9)
    head = ParagraphStyle("h", parent=cell, fontName="CA-B", alignment=1)
    ttl = ParagraphStyle("t", fontName="CA-B", fontSize=14, leading=17, alignment=1)
    sub = ParagraphStyle("s", fontName="CA", fontSize=9, leading=11, alignment=1, textColor=colors.HexColor("#475569"))
    P = lambda s, st=cell: Paragraph(s, st)  # noqa: E731
    fmt = lambda v: f"{v:,.3f}".replace(",", " ").replace(".", ",")  # noqa: E731
    n = len(rows)
    data = [[P(HEAD[0][0], head), P(period_text, head)] + [""] * 8,
            ["", P(HEAD[1][0], head), P(HEAD[2][0], head), P(HEAD[3][0], head), P(HEAD[4][0], head), P(HEAD[5][0], head),
             P(HEAD[6][0], head), P("шундан", head), "", P("Фарқи", head)],
            ["", "", "", "", "", "", "", P("аҳоли", head), P("улгуржи", head), P("минг.кВт.соат", head)],
            [P(str(c), head) for c in range(10)]]
    t = total(rows) if rows else None
    red = ParagraphStyle("r", parent=cell, textColor=colors.HexColor("#c81e1e"), alignment=2)
    nrm = ParagraphStyle("n", parent=cell, alignment=2)
    bold = ParagraphStyle("b", parent=nrm, fontName="CA-B")
    boldr = ParagraphStyle("br", parent=bold, textColor=colors.HexColor("#c81e1e"))

    def line(name, c, st_n, st_r, st_name):
        return [P(name, st_name)] + [P(fmt(c[k]), st_r if c[k] < 0 else st_n) for k in "bcdefghij"]
    data.append(line(TOTAL_NAME, t, bold, boldr, ParagraphStyle("tn", parent=cell, fontName="CA-B")) if t else [""] * 10)
    for row in rows:
        data.append(line(row["name"], calc(row["b"], row["c"], row["e"], row["h"], row["i"]), nrm, red, cell))
    data.append([""] + [P(LEGEND.get(c, ""), ParagraphStyle("l", parent=cell, fontName="CA-I", fontSize=7, alignment=1)) for c in range(1, 10)])
    w = doc.width
    cw = [w * 0.20] + [w * 0.08889] * 9
    tb = Table(data, colWidths=cw, repeatRows=4)
    st = [("GRID", (0, 0), (-1, -2), 0.5, colors.HexColor("#94a3b8")), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
          ("BACKGROUND", (0, 0), (-1, 3), colors.HexColor("#DDEBF7")), ("BACKGROUND", (0, 4), (-1, 4), colors.HexColor("#FFF2CC")),
          ("SPAN", (0, 0), (0, 2)), ("SPAN", (1, 0), (9, 0)), ("SPAN", (7, 1), (8, 1)),
          ("TOPPADDING", (0, 0), (-1, -1), 2.2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2)]
    st += [("SPAN", (c, 1), (c, 2)) for c in (1, 2, 3, 4, 5, 6)]
    tb.setStyle(TableStyle(st))
    doc.build([P("Yo'qotishlar: elektr energiyasi balansi", ttl), P(f"{period_text} • birlik: ming kVt·soat", sub), Spacer(1, 6), tb])
    return buf.getvalue()
