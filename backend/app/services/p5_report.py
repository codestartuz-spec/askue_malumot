"""8-jadval (Dinamika PDF 5-beti) — yuklab olinadigan PDF uchun bitta yotiq sahifa va Excel varag'i.

Sahifa asl PDF 5-betidagidek tuzilgan: doira (jami → aloqaga chiqqan / chiqmagan), tumanlar bo'yicha aloqaga
chiqmagan ustunlari, top-4 jadvallar, muammoli transformatorlar chizig'i va kunlik ustunli grafik. Solishtirish
sanasi berilsa (base) — har bir qiymat yonida ↑↓ o'zgarish."""
import math

from reportlab.lib import colors
from reportlab.pdfbase.pdfmetrics import stringWidth

from .reports import _fonts, dmy

BLUE = colors.HexColor("#5B9BD5")
ORANGE = colors.HexColor("#ED7D31")
RED = colors.HexColor("#E00000")
DBLUE = colors.HexColor("#1D4ED8")
GRID = colors.HexColor("#D9E1EC")
TXT = colors.HexColor("#404040")
MUT = colors.HexColor("#59667A")
MON = ["янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]


def _n(v) -> str:
    if v is None:
        return ""
    return f"{int(round(v)):,}".replace(",", " ")


def _d(v) -> str:
    if not v:
        return ""
    return f"↑{_n(v)}" if v > 0 else f"↓{_n(abs(v))}"


def _dcol(v, bad=True):
    return (RED if bad else DBLUE) if v > 0 else (DBLUE if bad else RED)


def _nice(mx: float, parts: int = 4) -> float:
    """Shkala yuqori chegarasi: «chiroyli» qadam × parts (qadam 1/2/2.5/5 × 10^n)."""
    raw = (mx or 1) / parts
    st = 10 ** math.floor(math.log10(raw))
    for k in (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if k * st >= raw:
            return k * st * parts
    return mx


def _txt(c, x, y, s, font="CA", size=9, col=TXT, anchor="l", rot=0):
    c.saveState()
    c.setFillColor(col)
    c.setFont(font, size)
    c.translate(x, y)
    if rot:
        c.rotate(rot)
    if anchor == "c":
        c.drawCentredString(0, 0, s)
    elif anchor == "r":
        c.drawRightString(0, 0, s)
    else:
        c.drawString(0, 0, s)
    c.restoreState()


def _grid(c, x0, x1, y0, y1, mx, parts=4, fmt=_n):
    c.setLineWidth(0.5)
    for k in range(parts + 1):
        y = y0 + (y1 - y0) * k / parts
        c.setStrokeColor(GRID)
        c.line(x0, y, x1, y)
        _txt(c, x0 - 3, y - 2.5, fmt(mx * k / parts), size=6.5, col=MUT, anchor="r")


PINK = colors.HexColor("#E0457B")
GRAY = colors.HexColor("#A5A5A5")


def _pie2(c, pie, bpie, x, y):
    """Bosh sahifadagidek doira: 48 soatda aloqaga chiqqanlar (ko'k) va ustunda qolgan uchtasi — aloqaga chiqmay
    qolganlar, umuman aloqaga chiqmagan, Billingda otkl."""
    J = pie.get("jami") or 1
    parts = [(pie.get("qol") or 0, ORANGE, "qol", colors.white), (pie.get("um") or 0, PINK, "um", colors.white),
             (pie.get("otkl") or 0, GRAY, "otkl", colors.white)]
    rest = sum(max(v, 0) for v, *_ in parts) or 1
    r = 52
    ang = max(rest / J * 360, 4)
    c.setStrokeColor(colors.white)
    c.setLineWidth(1)
    c.setFillColor(BLUE)
    c.wedge(x - r, y - r, x + r, y + r, ang / 2, 360 - ang, stroke=1, fill=1)
    c.setFillColor(ORANGE)
    c.wedge(x - r + 5, y - r, x + r + 5, y + r, -ang / 2, ang, stroke=1, fill=1)
    bx, bw, by, bh = x + 100, 44, y - 58, 112
    a1, a2 = math.radians(ang / 2), math.radians(-ang / 2)
    c.setStrokeColor(colors.HexColor("#A6A6A6"))
    c.setLineWidth(0.6)
    c.line(x + 5 + r * math.cos(a1), y + r * math.sin(a1), bx, by + bh)
    c.line(x + 5 + r * math.cos(a2), y + r * math.sin(a2), bx, by)
    top = by + bh
    for v, col, k, tc in parts:
        h = bh * max(v, 0) / rest
        c.setFillColor(col)
        c.setStrokeColor(colors.white)
        c.rect(bx, top - h, bw, h, stroke=1, fill=1)
        if h >= 9:
            _txt(c, bx + bw / 2, top - h / 2 - 3, _n(v), "CA-B", 9.5 if h >= 16 else 7.5, tc, "c")
        if bpie and bpie.get(k) is not None:
            dv = v - bpie[k]
            if dv:
                _txt(c, bx + bw + 4, top - h / 2 - 3, _d(dv), "CA-B", 7, _dcol(dv, True))
        top -= h
    _txt(c, bx + bw / 2, by + bh + 16, _n(J), "CA-B", 14, colors.HexColor("#1F6FE5"), "c")
    _txt(c, x + r + 12, y - 4, f"{rest / J * 100:.1f}%".replace(".", ","), "CA-B", 13, RED)
    _txt(c, x - 10, y - 30, _n(pie.get("h48")), "CA-B", 11, colors.HexColor("#14305E"), "c")
    if bpie:
        for xx, yy, v, bad in ((bx + bw / 2, by + bh + 4, J - (bpie.get("jami") or 0), False),
                               (x - 10, y - 42, (pie.get("h48") or 0) - (bpie.get("h48") or 0), False)):
            if v:
                _txt(c, xx, yy, _d(v), "CA-B", 8, _dcol(v, bad), "c")
    ly = y - r - 18
    for i, (col, lab) in enumerate(((BLUE, "48 soatda aloqaga chiqqanlar"), (ORANGE, "Aloqaga chiqmay qolganlar"),
                                    (PINK, "Umuman aloqaga chiqmagan"), (GRAY, "Billingda otkl."))):
        lx, yy = x - 62 + (i % 2) * 118, ly - (i // 2) * 11
        c.setFillColor(col)
        c.rect(lx, yy, 7, 7, stroke=0, fill=1)
        _txt(c, lx + 10, yy, lab, size=7, col=MUT)


def _pie(c, cur, base, x, y):
    """Doira markazi (x, y)."""
    if cur.get("pie"):
        return _pie2(c, cur["pie"], (base or {}).get("pie"), x, y)
    ch, nc = cur.get("chiqqan") or 0, cur.get("chiqmagan") or 0
    allv = (ch + nc) or 1
    r = 52
    ang = max(nc / allv * 360, 3)
    c.setStrokeColor(colors.white)
    c.setLineWidth(1)
    c.setFillColor(BLUE)
    c.wedge(x - r, y - r, x + r, y + r, ang / 2, 360 - ang, stroke=1, fill=1)
    c.setFillColor(ORANGE)
    c.wedge(x - r + 5, y - r, x + r + 5, y + r, -ang / 2, ang, stroke=1, fill=1)
    bx, bw, by, bh = x + 100, 40, y - 55, 110
    a1, a2 = math.radians(ang / 2), math.radians(-ang / 2)
    c.setStrokeColor(colors.HexColor("#A6A6A6"))
    c.setLineWidth(0.6)
    c.line(x + 5 + r * math.cos(a1), y + r * math.sin(a1), bx, by + bh)
    c.line(x + 5 + r * math.cos(a2), y + r * math.sin(a2), bx, by)
    c.setFillColor(ORANGE)
    c.rect(bx, by, bw, bh, stroke=0, fill=1)
    _txt(c, bx + bw / 2, by + bh / 2 - 4, _n(nc), "CA-B", 11, colors.HexColor("#1B2B44"), "c")
    _txt(c, bx + bw / 2, by + bh + 16, _n(cur.get("total")), "CA-B", 14, colors.HexColor("#1F6FE5"), "c")
    pct = str(cur.get("pct") or "")
    if "," in pct:
        a, b = pct.rstrip("%").split(",")
        pct = f"{a},{b[:1]}%"
    _txt(c, x + r + 12, y - 4, pct, "CA-B", 13, RED)
    _txt(c, x - 10, y - 30, _n(ch), "CA-B", 11, colors.HexColor("#14305E"), "c")
    if base:
        for xx, yy, v, bad in ((bx + bw / 2, by + bh + 4, (cur.get("total") or 0) - (base.get("total") or 0), False),
                               (bx + bw / 2, by - 11, nc - (base.get("chiqmagan") or 0), True),
                               (x - 10, y - 42, ch - (base.get("chiqqan") or 0), False)):
            if v:
                _txt(c, xx, yy, _d(v), "CA-B", 8, _dcol(v, bad), "c")
    # izoh
    ly = y - r - 22
    for i, (col, lab) in enumerate(((BLUE, "Aloqaga chiqqan"), (ORANGE, "Aloqaga chiqmagan"))):
        lx = x - 50 + i * 95
        c.setFillColor(col)
        c.rect(lx, ly, 7, 7, stroke=0, fill=1)
        _txt(c, lx + 10, ly, lab, size=7.5, col=MUT)


def _bars(c, rows, bm, x0, x1, y0, y1):
    vals = [t.get("nc") or 0 for t in rows]
    mx = _nice(max(vals + [1]) * 1.3)
    _grid(c, x0, x1, y0, y1, mx)
    gw = (x1 - x0) / len(rows)
    bw = gw * 0.42
    for i, t in enumerate(rows):
        v = t.get("nc") or 0
        cx = x0 + gw * i + gw / 2
        h = (y1 - y0) * v / mx
        c.setFillColor(BLUE)
        c.rect(cx - bw / 2, y0, bw, h, stroke=0, fill=1)
        s = _n(v)
        _txt(c, cx + 3, y0 + h + 3, s, "CA", 8.5, TXT, rot=90)
        dv = (v - bm[t["name"]]) if t["name"] in bm and bm[t["name"]] is not None else None
        if dv:
            _txt(c, cx + 3, y0 + h + 6 + stringWidth(s, "CA", 8.5), _d(dv), "CA-B", 6.5, _dcol(dv), rot=90)
        _txt(c, cx + 2.5, y0 - 4, t["name"], "CA", 6.5, MUT, "r", rot=90)


def _line(c, rows, bm, x0, x1, y0, y1):
    vals = [t.get("mu") or 0 for t in rows]
    mx = _nice(max(vals + [1]) * 1.3, 5)
    _grid(c, x0, x1, y0, y1, mx, 5)
    gw = (x1 - x0) / len(rows)
    pts = [(x0 + gw * i + gw / 2, y0 + (y1 - y0) * v / mx) for i, v in enumerate(vals)]
    c.setStrokeColor(BLUE)
    c.setLineWidth(1.6)
    p = c.beginPath()
    p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    c.drawPath(p, stroke=1, fill=0)
    for (px, py), t, v in zip(pts, rows, vals):
        c.setFillColor(colors.white)
        c.setLineWidth(1)
        c.circle(px, py, 2, stroke=1, fill=1)
        _txt(c, px, py + 5, _n(v), "CA-B", 8.5, colors.black, "c")
        dv = (v - bm[t["name"]]) if t["name"] in bm and bm[t["name"]] is not None else None
        if dv:                                        # qiymat ustida — pastdagi nomlar bilan to'qnashmasin
            _txt(c, px, py + 15, _d(dv), "CA-B", 6.5, _dcol(dv), "c")
        _txt(c, px + 2.5, y0 - 4, t["name"], "CA", 6.5, MUT, "r", rot=90)


def _top(c, t, x, y, w):
    """y — sarlavha asosi; jadval pastga."""
    title = "Aloqadan chiqib ketgan hisoblagichlar bo'yicha" if t.get("key") == "off" else "Uzoq vaqt o'chiq turgan hisoblagichlar bo'yicha"
    _txt(c, x, y, title, "CA-B", 8.5, colors.HexColor("#1A5FD0"))
    cw = [w * 0.56, w * 0.22, w * 0.22]
    rh = 13
    yy = y - 5
    c.setStrokeColor(colors.HexColor("#1B2B44"))
    c.setLineWidth(0.6)
    rows = [("Past ko'rsatkichli hududlar", "soni", "↑↓", None)] + [(r["name"], _n(r.get("v")), _d(r.get("d")) if r.get("d") else "", r.get("d")) for r in t.get("rows", [])]
    for k, (a, b, d, dv) in enumerate(rows):
        top = yy - rh * k
        if k == 0:
            c.setFillColor(colors.HexColor("#F2F2F2"))
            c.rect(x, top - rh, w, rh, stroke=0, fill=1)
        xx = x
        for j, wj in enumerate(cw):
            c.rect(xx, top - rh, wj, rh, stroke=1, fill=0)
            xx += wj
        f = "CA-B" if k == 0 else "CA"
        _txt(c, x + 3, top - rh + 4, a, f, 7 if k == 0 else 8, colors.black)
        _txt(c, x + cw[0] + cw[1] - 3, top - rh + 4, b, "CA-B", 7 if k == 0 else 8, colors.black, "r")
        if k == 0:
            _txt(c, x + cw[0] + cw[1] + cw[2] / 2 - 4, top - rh + 4, "↑", "CA-B", 8, RED, "c")
            _txt(c, x + cw[0] + cw[1] + cw[2] / 2 + 4, top - rh + 4, "↓", "CA-B", 8, DBLUE, "c")
        elif dv:
            _txt(c, x + w - 3, top - rh + 4, d, "CA", 8, RED if dv > 0 else DBLUE, "r")


def _days(c, days, x0, x1, y0, y1):
    mx = _nice(max([d.get("long") or 0 for d in days] + [d.get("off") or 0 for d in days] + [1]) * 1.05, 4)
    _grid(c, x0, x1, y0, y1, mx, 4, lambda v: _n(v) if v else "-")
    gw = (x1 - x0) / len(days)
    bw = min(14, gw * 0.34)
    lo, hi = colors.HexColor("#F59E3B"), colors.HexColor("#1F6FE5")
    for i, d in enumerate(days):
        cx = x0 + gw * i + gw / 2
        for v, xl, col, tc in ((d.get("long"), cx - bw - 0.5, lo, colors.HexColor("#B40000")), (d.get("off"), cx + 0.5, hi, colors.white)):
            if v is None:
                continue
            h = (y1 - y0) * v / mx
            c.saveState()
            p = c.beginPath()
            p.rect(xl, y0, bw, h)
            c.clipPath(p, stroke=0, fill=0)
            c.linearGradient(xl, y0 + h, xl, y0, (col, colors.HexColor("#FFF6D0") if col is lo else colors.HexColor("#D6E6FF")), extend=False)
            c.restoreState()
            _txt(c, xl + bw / 2 + 3, y0 + 3, _n(v), "CA-B", 7.5, tc, rot=90)
        iso = d["d"]
        _txt(c, cx, y0 - 10, f"{iso[8:10]} {MON[int(iso[5:7]) - 1]}", "CA", 7, MUT, "c")
    # izoh
    for k, (col, lab) in enumerate(((hi, "Aloqadan chiqib ketgan"), (lo, "Uzoq muddatdan beri o'chiq"))):
        lx = x1 - 290 + k * 150
        c.setFillColor(col)
        c.rect(lx, y1 + 6, 7, 7, stroke=0, fill=1)
        _txt(c, lx + 10, y1 + 6, lab, "CA-B", 8, colors.HexColor("#1B2B44"))


def draw_page(c, cur: dict, base: dict | None, scope: str, base_date: str | None, start: str | None, end: str) -> None:
    """Bitta yotiq sahifa (792×612 pt) — asl PDF 5-beti tuzilishida."""
    _fonts()
    W, H = 792, 612
    c.setFillColor(colors.white)
    c.rect(0, 0, W, H, stroke=0, fill=1)
    _txt(c, 40, H - 40, f"{scope}dagi jami hisoblagichlar soni", "CA-B", 12, colors.black)
    _txt(c, W - 40, H - 40, f"Hisobot sanasi: {dmy(cur.get('date') or end)}", "CA", 9.5, colors.black, "r")
    if start:
        _txt(c, 26, 220, f"Dinamika: {dmy(start)} - {dmy(end)}", "CA", 7.5, MUT, "c", rot=90)
    _pie(c, cur, base, 105, 470)
    rows = cur.get("tumans") or []
    bm = {t["name"]: t.get("nc") for t in (base or {}).get("tumans", [])}
    mm = {t["name"]: t.get("mu") for t in (base or {}).get("tumans", [])}
    _txt(c, 330, 552, "Aloqaga chiqmagan hisoblagichlar soni", "CA-B", 10.5, MUT)
    _txt(c, W - 40, 552, f"{_n(cur.get('chiqmagan'))} ({cur.get('pct') or ''})", "CA-B", 13, RED, "r")
    tops = cur.get("tops") or []
    lx = 335 if tops else 62                                        # top-4 yo'q (R-Dinamika) — chiziq to'liq kenglikda
    if rows:
        _bars(c, rows, bm, 335, W - 40, 446, 540)
        _txt(c, lx - 5, 366, "Muammoli transformatorlar", "CA-B", 10.5, MUT)
        _txt(c, W - 40, 366, _n(sum(t.get("mu") or 0 for t in rows)), "CA-B", 11, colors.black, "r")
        _line(c, rows, mm, lx, W - 40, 262, 348)
    for k, t in enumerate(tops[:2]):
        _top(c, t, 40, 372 - k * 84, 235)
    days = cur.get("days") or []
    if days:
        _days(c, days, 62, W - 40, 42, 160)
    if base_date:
        _txt(c, 40, 18, f"↑↓ — {dmy(base_date)} holatiga nisbatan o'zgarish (PDF 5-betlari solishtirildi)", "CA-I", 7.5, MUT)
    _txt(c, W - 40, 18, "8-jadval · PDF 5-bet", "CA-I", 7.5, MUT, "r")


def add_sheet(wb, cur: dict, base: dict | None, scope: str, base_date: str | None) -> None:
    """Excel: 8-jadval varag'i — tumanlar jadvali (↑↓ bilan), top-4, kunlik qiymatlar va Excel'ning o'z grafiklari."""
    ws = wb.add_worksheet("8-jadval (5-bet)")
    F = lambda **kw: wb.add_format({"font_name": "Calibri", "font_size": 11, "valign": "vcenter", **kw})  # noqa: E731
    h = F(bold=True, bg_color="#DDEBF7", border=1, align="center", text_wrap=True)
    b = F(border=1)
    nb = F(border=1, num_format="#,##0", bold=True)
    tot = F(border=1, bold=True, bg_color="#FFE699")
    totn = F(border=1, bold=True, bg_color="#FFE699", num_format="#,##0")
    up, dn = F(border=1, font_color="#E00000", bold=True), F(border=1, font_color="#1D4ED8", bold=True)
    ws.write(0, 0, f"{scope}dagi jami hisoblagichlar va umuman aloqaga chiqmagan hisoblagichlar", F(bold=True, font_size=14))
    ws.write(1, 0, f"Hisobot sanasi: {dmy(cur.get('date'))}" + (f" · ↑↓ — {dmy(base_date)} holatiga nisbatan" if base_date else ""), F(italic=True, font_color="#59667A"))
    pie, bpie = cur.get("pie"), (base or {}).get("pie") or {}
    if pie:
        kp = [(l, pie.get(k), bpie.get(k)) for l, k in (("Jami hisoblagichlar", "jami"), ("48 soatda aloqaga chiqqanlar", "h48"),
              ("Aloqaga chiqmay qolganlar", "qol"), ("Umuman aloqaga chiqmagan", "um"), ("Billingda otkl.", "otkl"))]
    else:
        kp = [("Jami hisoblagichlar", cur.get("total"), (base or {}).get("total")), ("Aloqaga chiqqan", cur.get("chiqqan"), (base or {}).get("chiqqan")),
              ("Umuman aloqaga chiqmagan", cur.get("chiqmagan"), (base or {}).get("chiqmagan"))]
    for i, (l, v, bv) in enumerate(kp):
        ws.write(3 + i, 0, l, b)
        ws.write_number(3 + i, 1, v or 0, nb)
        d = (v or 0) - bv if bv is not None else None
        ws.write(3 + i, 2, _d(d) if d else "", (up if (d or 0) > 0 else dn))
    if not pie:
        ws.write(5, 3, cur.get("pct") or "", F(bold=True, font_color="#E00000"))
    else:
        ws.write(3 + len(kp), 0, "Aloqaga chiqmay qolganlar = Jami − 48 soatda aloqaga chiqqanlar − Umuman aloqaga chiqmagan − Billingda otkl.", F(italic=True, font_color="#59667A"))
    r0 = 4 + len(kp) + 2
    for j, t in enumerate(["Viloyat nomi" if cur.get("unit") == "viloyat" else "Tuman nomi", "Umuman aloqaga chiqmagan", "↑↓", "Ulushi", "Muammoli transformatorlar", "↑↓"]):
        ws.write(r0, j, t, h)
    rows = cur.get("tumans") or []
    bm = {t["name"]: t for t in (base or {}).get("tumans", [])}
    tnc = sum(t.get("nc") or 0 for t in rows)
    tmu = sum(t.get("mu") or 0 for t in rows)
    bnc = sum(t.get("nc") or 0 for t in bm.values()) if base else None
    bmu = sum(t.get("mu") or 0 for t in bm.values()) if base else None
    ws.write(r0 + 1, 0, "Jami", tot)
    ws.write_number(r0 + 1, 1, tnc, totn)
    ws.write(r0 + 1, 2, _d(tnc - bnc) if base and tnc != bnc else "", tot)
    ws.write(r0 + 1, 3, "100%", tot)
    ws.write_number(r0 + 1, 4, tmu, totn)
    ws.write(r0 + 1, 5, _d(tmu - bmu) if base and tmu != bmu else "", tot)
    for i, t in enumerate(rows):
        r = r0 + 2 + i
        o = bm.get(t["name"]) or {}
        dn_ = (t.get("nc") or 0) - o["nc"] if o.get("nc") is not None else None
        dm_ = (t.get("mu") or 0) - o["mu"] if o.get("mu") is not None else None
        ws.write(r, 0, t["name"], b)
        ws.write_number(r, 1, t.get("nc") or 0, nb)
        ws.write(r, 2, _d(dn_) if dn_ else "", up if (dn_ or 0) > 0 else dn)
        ws.write(r, 3, f"{(t.get('nc') or 0) / tnc * 100:.2f}%".replace(".", ",") if tnc else "", b)
        ws.write_number(r, 4, t.get("mu") or 0, nb)
        ws.write(r, 5, _d(dm_) if dm_ else "", up if (dm_ or 0) > 0 else dn)
    last = r0 + 1 + len(rows)
    rt = last + 3
    for k, t in enumerate(cur.get("tops") or []):
        c0 = k * 4
        ws.write(rt, c0, "Aloqadan chiqib ketgan (past ko'rsatkichli)" if t.get("key") == "off" else "Uzoq vaqt o'chiq turgan (past ko'rsatkichli)", F(bold=True, font_color="#1A5FD0"))
        for j, l in enumerate(["Hudud", "soni", "↑↓"]):
            ws.write(rt + 1, c0 + j, l, h)
        for i, r in enumerate(t.get("rows", [])):
            ws.write(rt + 2 + i, c0, r["name"], b)
            ws.write_number(rt + 2 + i, c0 + 1, r.get("v") or 0, nb)
            ws.write(rt + 2 + i, c0 + 2, _d(r.get("d")) if r.get("d") else "", up if (r.get("d") or 0) > 0 else dn)
    rd = rt + 8
    days = cur.get("days") or []
    ws.write(rd, 0, "Kunlar kesimida", F(bold=True))
    for j, l in enumerate(["Sana", "Uzoq muddatdan beri o'chiq", "Aloqadan chiqib ketgan"]):
        ws.write(rd + 1, j, l, h)
    for i, d in enumerate(days):
        ws.write(rd + 2 + i, 0, dmy(d["d"]), b)
        ws.write_number(rd + 2 + i, 1, d.get("long") or 0, nb)
        ws.write_number(rd + 2 + i, 2, d.get("off") or 0, nb)
    ws.set_column(0, 0, 24)
    ws.set_column(1, 5, 15)
    sh = ws.name
    if rows:
        ch = wb.add_chart({"type": "column"})
        ch.add_series({"name": "Aloqaga chiqmagan", "categories": [sh, r0 + 2, 0, last, 0], "values": [sh, r0 + 2, 1, last, 1],
                       "fill": {"color": "#5B9BD5"}, "data_labels": {"value": True, "num_format": "#,##0"}})
        ch.set_title({"name": "Aloqaga chiqmagan hisoblagichlar soni"})
        ch.set_legend({"none": True})
        ch.set_size({"width": 760, "height": 320})
        ws.insert_chart(r0, 7, ch)
        ln = wb.add_chart({"type": "line"})
        ln.add_series({"name": "Muammoli transformatorlar", "categories": [sh, r0 + 2, 0, last, 0], "values": [sh, r0 + 2, 4, last, 4],
                       "line": {"color": "#5B9BD5", "width": 2.25}, "marker": {"type": "circle"}, "data_labels": {"value": True}})
        ln.set_title({"name": "Muammoli transformatorlar"})
        ln.set_legend({"none": True})
        ln.set_size({"width": 760, "height": 300})
        ws.insert_chart(r0 + 17, 7, ln)
    if days:
        dc = wb.add_chart({"type": "column"})
        n = rd + 1 + len(days)
        dc.add_series({"name": "Uzoq muddatdan beri o'chiq", "categories": [sh, rd + 2, 0, n, 0], "values": [sh, rd + 2, 1, n, 1], "fill": {"color": "#F59E3B"}})
        dc.add_series({"name": "Aloqadan chiqib ketgan", "categories": [sh, rd + 2, 0, n, 0], "values": [sh, rd + 2, 2, n, 2], "fill": {"color": "#1F6FE5"}})
        dc.set_title({"name": "Kunlar kesimida"})
        dc.set_legend({"position": "top"})
        dc.set_size({"width": 1000, "height": 320})
        ws.insert_chart(rd, 4, dc)
    ws.set_landscape()
    ws.fit_to_pages(1, 0)
    ws.set_paper(9)
