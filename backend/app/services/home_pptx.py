"""Bosh sahifa dashboardi → bir betli tahrirlanadigan PPTX (1-slayd qora, 2-slayd oq).

Ma'lumot — services.rdash.home() javobi (Bosh sahifa bilan bir xil). Barcha matnlar oddiy matn maydonida, grafiklar
PowerPoint'ning o'z grafiklari (o'ng tugma → «Edit data» — Excel jadvali). Ikonkalar: assets/pptx_icons (lucide, oq PNG)
rangli doira ustida. 75" monitorda ko'rsatish uchun 16:9, barcha 7 jadvaldagi 72 ko'rsatkich bitta slaydda.
"""
from __future__ import annotations

import io
import math

from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from ..config import BASE

ICONS = BASE / "assets" / "pptx_icons"
H = RGBColor.from_string

SEC = {
    1: ('Konsentratorlar', ['Dasturda mavjud TP', 'CAS ga yuklangan', 'Online', 'Offline', '3 kundan ortiq offline', 'Obxod 0%', 'Obxod 1–30%', 'Obxod 30–50%', 'Obxod 50–80%', 'Obxod 80–100%', "Iste'molchi biriktirilmagan"], [0, 1, 1, -1, -1, -1, -1, -1, -1, 1, -1], []),
    2: ('Aloqadan chiqib ketgan', ['Aloqaga chiqqan', 'Aloqadan chiqib ketgan — jami', 'Aloqadan chiqib ketganlar, %', 'Aholi', 'Ulgurji', 'Balans', '7–30 kun', '1–3 oy', '3 oydan ortiq', 'Billingda otkl. status'], [1, -1, -1, -1, -1, -1, -1, -1, -1, -1], [2]),
    3: ('Tarmoqdan uzilgan', ['Aloqaga chiqqan', 'Tarmoqdan uzilgan — jami', 'Tarmoqdan uzilganlar, %', '4–7 kun', '7–30 kun', '30 kundan ortiq', 'Peremichka'], [1, -1, -1, -1, -1, -1, -1], [2]),
    4: ('Balans va yuklama', ['Loyiha doirasida', 'CAS ga yuklangan', 'Bir marta obxod olgan', 'Umuman obxod olmagan', '3 kundan ortiq obxodsiz', 'Muammoli transformatorlar', 'Quvvati kiritilmagan', "TT noto'g'ri / nominal xato", 'Sxema xato yoki cos=0', 'Balans aloqaga chiqmagan', 'TP yuklamasi 0%', 'TP yuklamasi 150%'], [0, 1, 1, -1, -1, -1, -1, -1, -1, -1, -1, -1], []),
    6: ('48 soat obxod', ['Jami hisoblagichlar', 'Obxod olgan', 'Jami: obxod ulushi', 'Aholi — jami', 'Aholi — obxod olgan', 'Aholi: ulush', 'Ulgurji — jami', 'Ulgurji — obxod olgan', 'Ulgurji: ulush', 'Balans — jami', 'Balans — obxod olgan', 'Balans: ulush'], [0, 1, 1, 0, 1, 1, 0, 1, 1, 0, 1, 1], [2, 5, 8, 11]),
    7: ('Balans tafovuti', ['Dasturdagi TP', 'Shundan rezervda', 'Balans hisoblagichli TP', 'Manfiy tafovut', 'Tafovut 0%', 'Tafovut 1–10%', 'Tafovut 10–20%', 'Tafovut 20–50%', 'Tafovut 50–100%'], [0, 0, 1, -1, -1, 1, 1, -1, -1], []),
    8: ('Billing va CAS', ['Billing bilan almashmaydigan', 'Hisob raqami mos emas', "Iste'molchi turi mos emas", 'CAS da mavjud emas', 'ASKUE ga mos emas', 'Shundan aholi', 'Shundan ulgurji', 'Dublikat hisoblagichlar', "CAS da bor, Billingda yo'q", 'Shundan 3 kunda obxod', 'Shundan 30 kunda obxod'], [-1, -1, -1, -1, -1, -1, -1, -1, -1, 1, 1], []),
}
SHORT = {(2, 0): 'Aloqaga chiqqan', (3, 0): 'Aloqaga chiqqan', (3, 6): "Peremichka (to'g'ridan-to'g'ri)", (2, 1): 'Chiqib ketgan — jami',
         (3, 1): 'Uzilgan — jami', (2, 2): 'Chiqib ketganlar ulushi', (3, 2): 'Uzilganlar ulushi', (8, 0): 'Almashmaydigan — jami',
         (7, 0): 'Dasturdagi TP', (7, 2): 'Balans hisoblagichli TP', (1, 4): '3 kundan ortiq offline', (1, 10): "Iste'molchi biriktirilmagan",
         (1, 0): 'Dasturda mavjud TP', (4, 3): 'Umuman obxod olmagan', (4, 4): '3 kundan ortiq obxodsiz', (4, 5): 'Muammoli TP',
         (4, 7): "TT noto'g'ri / nominal xato", (4, 8): 'Sxema xato yoki cos=0', (4, 9): 'Balans aloqaga chiqmagan',
         (8, 1): 'Hisob raqami mos emas', (8, 2): "Iste'molchi turi mos emas", (8, 3): "CAS da yo'q", (8, 4): "ASKUE ga mos emas",
         (8, 8): "CAS da bor, Billingda yo'q", (8, 9): '3 kunda obxod olgan', (8, 10): '30 kunda obxod olgan', (2, 9): 'Billingda otkl. status'}
TABS = {"republic": ("Qashqadaryo Dinamika", "Qashqadaryo (jami)", "tumanlar kesimida"),
        "nation": ("R-Dinamika", "Respublika (jami)", "viloyatlar kesimida")}
PER = {"d7": ("7 kun", "7 kunda"), "d30": ("30 kun", "30 kunda"), "m12": ("12 oy", "12 oyda")}
TH = {'dark': dict(BG='07071F', CARD='15143F', CARD2='1D1B52', LINE='34307A', TX='EEF0FF', MUT='A9B0E8', HEAD='12113A',
                   WBG='2A0F2E', WLN='6B2340', BBG='0B2A28', BLN='1F5E52', FOOT='6B6FA8', TOT='6366F1'),
      'light': dict(BG='EEF2F9', CARD='FFFFFF', CARD2='F4F7FC', LINE='D6E0EE', TX='0F2C5C', MUT='5B6B8C', HEAD='FFFFFF',
                    WBG='FFF1F3', WLN='F9C4CE', BBG='ECFDF5', BLN='A7E3CC', FOOT='8A97B3', TOT='6366F1')}
GREEN, RED, BLUE, ORANGE, PINK, GRAY, VIO, CYAN, YEL, SKY, TEAL = ('10B981', 'F43F5E', '3B82F6', 'F59E0B', 'EC4899', '94A3B8',
                                                                    '8B5CF6', '06B6D4', 'EAB308', '38BDF8', '14B8A6')


def _num(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def fmt(v, pc=False):
    if v is None:
        return '—'
    if pc:
        return f'{v:.1f}%'.replace('.', ',')
    return f'{int(round(v)):,}'.replace(',', ' ')


def dmy(s):
    return f'{s[8:10]}.{s[5:7]}.{s[:4]}' if s and len(s) >= 10 else (s or '')


class _Data:
    def __init__(self, home: dict):
        self.h = home
        self.lab = [p.get('label') or p.get('date') for p in home.get('points', [])]

    def page(self, n):
        reg = self.h.get('reg') or {}
        return reg.get(str(n)) or reg.get(n) or {}

    def ser(self, n, i):
        pg = self.page(n)
        vv, pp = pg.get('v') or [], pg.get('p') or []
        out = []
        for k in range(len(vv)):
            v = vv[k][i] if i < len(vv[k]) else None
            if v is None and k < len(pp) and i < len(pp[k]):
                v = pp[k][i]
            out.append(_num(v))
        return out or [None]

    def last(self, n, i):
        return self.ser(n, i)[-1]


def label(d: _Data, n, i):
    if (n, i) in SHORT:
        return SHORT[(n, i)]
    lb = d.page(n).get('labels') or []
    return lb[i] if i < len(lb) else SEC[n][1][i]


def moves(d: _Data):
    """Yomonlashgan / yaxshilangan 4 tadan ko'rsatkich (Bosh sahifadagi bilan bir xil hisob: davr boshi → oxiri)."""
    out = []
    for n, (short, labs, dirs, pcs) in SEC.items():
        for c, l in enumerate(labs):
            dr = dirs[c] if c < len(dirs) else 0
            if not dr:
                continue
            s = d.ser(n, c)
            a, b = s[-1], s[0]
            if a is None or b is None:
                continue
            isp = c in pcs
            rel = (a - b) / 10 if isp else (a - b) / max(abs(b), 20)
            if abs(a - b) < (0.05 if isp else 3):
                continue
            sg = '+' if a - b >= 0 else '−'
            dd = f'{sg}{abs(a - b):.1f}%' if isp else f'{sg}{abs(rel) * 100:.1f}%'
            out.append(dict(l=l, t=f'{short} · {fmt(a, isp)}', sc=rel * dr, d=dd.replace('.', ',')))
    out.sort(key=lambda m: m['sc'])
    worse = [m for m in out if m['sc'] < 0][:4]
    better = list(reversed([m for m in out if m['sc'] > 0][-4:]))
    return worse, better


def build(home: dict, kind: str, per: str) -> bytes:
    d = _Data(home)
    p = Presentation()
    p.slide_width, p.slide_height = Inches(13.333), Inches(7.5)
    worse, better = moves(d)
    for th in ('dark', 'light'):
        _slide(p, TH[th], d, kind, per, worse, better)
    buf = io.BytesIO()
    p.save(buf)
    return buf.getvalue()


def _slide(p, T, d: _Data, kind, per, worse, better):
    s = p.slides.add_slide(p.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = H(T['BG'])
    TX, MUT = T['TX'], T['MUT']
    LAB = d.lab
    ser = d.ser
    L = lambda n, i: label(d, n, i)  # noqa: E731
    title, jami_name, cut = TABS.get(kind, TABS['republic'])
    per_l, per_lab = PER.get(per, PER['d7'])
    region = home_region = d.h.get('region') or 'Jami'
    region = jami_name if home_region == 'Jami' else home_region

    def box(x, y, w, h, fill=None, line=None, rad=0.05):
        sh = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
        sh.fill.solid()
        sh.fill.fore_color.rgb = H(fill or T['CARD'])
        sh.line.color.rgb = H(line or T['LINE'])
        sh.line.width = Pt(.5)
        sh.adjustments[0] = rad
        sh.shadow.inherit = False
        return sh

    def txt(x, y, w, h, parts, al=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
        tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = Inches(.02)
        tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = anchor
        for li, line in enumerate(parts):
            para = tf.paragraphs[0] if li == 0 else tf.add_paragraph()
            para.alignment = al
            for t, sz, col, b in line:
                r = para.add_run()
                r.text = t
                r.font.size = Pt(sz)
                r.font.color.rgb = H(col)
                r.font.bold = b
                r.font.name = 'Calibri'
        return tb

    def icon(x, y, dm, name, col):
        o = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(dm), Inches(dm))
        o.fill.solid()
        o.fill.fore_color.rgb = H(col)
        o.line.fill.background()
        o.shadow.inherit = False
        f = ICONS / f'{name}.png'
        if f.exists():
            k = dm * 0.56
            s.shapes.add_picture(str(f), Inches(x + (dm - k) / 2), Inches(y + (dm - k) / 2), Inches(k), Inches(k))

    def dlt(vals, dr, pc=False):
        a, b = vals[0], vals[-1]
        if a is None or b is None or round(a, 2) == round(b, 2):
            return ('', MUT)
        dd = b - a
        col = MUT if dr == 0 else (GREEN if (dd > 0) == (dr > 0) else RED)
        return (('▲ ' if dd > 0 else '▼ ') + (f'{abs(dd):.1f}%'.replace('.', ',') if pc else fmt(abs(dd))), col)

    def dirof(n, i):
        dirs = SEC[n][2]
        return dirs[i] if i < len(dirs) else 0

    def chart(kind_, x, y, w, h, cats, series):
        cd = CategoryChartData()
        cd.categories = cats
        for nm, v in series:
            cd.add_series(nm, v)
        c = s.shapes.add_chart(kind_, Inches(x), Inches(y), Inches(w), Inches(h), cd).chart
        c.has_title = False
        c.has_legend = False
        c.font.size = Pt(6)
        c.font.color.rgb = H(MUT)
        c.font.name = 'Calibri'
        return c

    def nogrid(c):
        c.value_axis.visible = False
        c.value_axis.has_major_gridlines = False
        c.category_axis.format.line.color.rgb = H(T['LINE'])
        c.category_axis.tick_labels.font.size = Pt(6)
        c.category_axis.tick_labels.font.color.rgb = H(TX)
        ca = c.category_axis._element
        if ca.find(qn('c:tickLblSkip')) is None:
            etree.SubElement(ca, qn('c:tickLblSkip')).set('val', '1')

    def paint(c, cols):
        se = c.plots[0].series[0]
        for k, col in enumerate(cols):
            pt = se.points[k]
            pt.format.fill.solid()
            pt.format.fill.fore_color.rgb = H(col)
            pt.format.line.fill.background()

    def bars(x, y, w, h, cats, vals, cols, horiz=True, pc=False, gap=45):
        vv = [v or 0 for v in vals]
        c = chart(XL_CHART_TYPE.BAR_CLUSTERED if horiz else XL_CHART_TYPE.COLUMN_CLUSTERED, x, y, w, h, cats, [('qiymat', vv)])
        nogrid(c)
        paint(c, cols)
        c.plots[0].gap_width = gap
        pl = c.plots[0]
        pl.has_data_labels = True
        dl = pl.data_labels
        big = max(len(fmt(v)) for v in vv) if vv else 0
        dl.font.size = Pt(6.5 if big <= 6 else 5.5)
        dl.font.bold = True
        dl.font.color.rgb = H(TX)
        dl.number_format = '0.0"%"' if pc else '# ##0'
        dl.number_format_is_linked = False
        dl.position = XL_LABEL_POSITION.OUTSIDE_END
        if horiz:
            c.category_axis.reverse_order = True
            if len(cats) > 6:                       # ko'p bandli gorizontal grafik: barcha nomlar ko'rinsin
                c.category_axis.tick_labels.font.size = Pt(5)
        mx = max(vv) or 1
        c.value_axis.maximum_scale = mx * ((1.32 if big <= 6 else 1.55) if horiz else 1.25)
        c.value_axis.minimum_scale = 0
        return c

    def donut(x, y, w, h, cats, vals, cols, hole=58):
        c = chart(XL_CHART_TYPE.DOUGHNUT, x, y, w, h, cats, [('qiymat', [v or 0 for v in vals])])
        paint(c, cols)
        dn = c._chartSpace.find('.//' + qn('c:doughnutChart'))
        hs = dn.find(qn('c:holeSize'))
        if hs is None:
            hs = etree.SubElement(dn, qn('c:holeSize'))
        hs.set('val', str(hole))
        return c

    def chip(x, y, w, h, ic, col, n, i):
        vals, pc, dr = ser(n, i), i in SEC[n][3], dirof(n, i)
        box(x, y, w, h, T['CARD2'], T['CARD2'], rad=0.18)
        dm = min(h - 0.08, 0.3)
        icon(x + 0.05, y + (h - dm) / 2, dm, ic, col)
        tx, tw = x + 0.1 + dm, w - 0.14 - dm
        dd, dc = dlt(vals, dr, pc)
        vt = fmt(vals[-1], pc)
        if len(vt) + len(dd) <= 14:
            txt(tx, y + 0.03, tw, 0.13, [[(L(n, i), 5.5, MUT, False)]])
            txt(tx, y + 0.16, tw * 0.68, h - 0.18, [[(vt, 9 if len(vt) <= 7 else 8, TX, True)]], anchor=MSO_ANCHOR.MIDDLE)
            txt(tx + tw * 0.55, y + 0.16, tw * 0.45, h - 0.18, [[(dd, 5.5, dc, True)]], al=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE)
        else:                                       # katta raqam (R-Dinamika): o'zgarish yuqori o'ng burchakda, qiymat butun kenglikda
            txt(tx, y + 0.03, tw * 0.58, 0.13, [[(L(n, i), 5.5, MUT, False)]])
            txt(tx + tw * 0.5, y + 0.03, tw * 0.5, 0.13, [[(dd, 5.5, dc, True)]], al=PP_ALIGN.RIGHT)
            txt(tx, y + 0.16, tw, h - 0.18, [[(vt, 9 if len(vt) <= 9 else 8, TX, True)]], anchor=MSO_ANCHOR.MIDDLE)

    def cat(n, i, name=None):
        dd, _ = dlt(ser(n, i), dirof(n, i), i in SEC[n][3])
        return (name or L(n, i)) + (f'  ({dd})' if dd else '')

    def panel(x, y, w, h, no, ttl, col, ic, cnt):
        box(x, y, w, h)
        bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x + 0.08), Inches(y + 0.012), Inches(w - 0.16), Inches(0.028))
        bar.fill.solid()
        bar.fill.fore_color.rgb = H(col)
        bar.line.fill.background()
        icon(x + 0.07, y + 0.07, 0.24, ic, col)
        txt(x + 0.35, y + 0.07, w - 0.4, 0.24, [[(f'{no}-jadval  ', 6.5, col, True), (ttl, 8, TX, True),
                                                  (f"  ·  {cnt} ko'rsatkich", 6, MUT, False)]], anchor=MSO_ANCHOR.MIDDLE)

    def sub(x, y, w, t):
        txt(x, y, w, 0.13, [[(t, 6, MUT, True)]])

    pts = d.h.get('points') or []
    rng = f"{pts[0].get('label')} – {pts[-1].get('label')}" if pts else ''
    # sarlavha
    box(0.15, 0.1, 13.03, 0.42, T['HEAD'], rad=0.15)
    icon(0.24, 0.15, 0.32, 'chart-column', BLUE)
    txt(0.62, 0.12, 8, 0.38, [[(title, 15, TX, True), (f'   ·  {region}  ·  {cut}', 9.5, MUT, False)]], anchor=MSO_ANCHOR.MIDDLE)
    txt(8.3, 0.12, 4.75, 0.38, [[(f"Holat: {dmy(d.h.get('last_date'))}  ·  Davr: {per_l} ({rng})", 9.5, GREEN, True)]],
        al=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE)

    # Jami hisoblagichlar bloki: Jami = 48 soatda chiqqan + chiqmay qolgan + umuman + otkl.
    jami, h48, otkl = ser(6, 0), ser(6, 1), ser(2, 9)
    um = [_num(x) for x in ((d.h.get('um') or {}).get('reg') or [None])]
    J, Hh, O, U = jami[-1] or 0, h48[-1] or 0, otkl[-1] or 0, um[-1] or 0
    Q = J - Hh - U - O
    box(0.15, 0.6, 4.0, 1.82)
    txt(0.25, 0.64, 3.8, 0.18, [[('JAMI HISOBLAGICHLAR', 7, MUT, True), (f'  ·  {region}', 8, TX, True)]])
    donut(0.18, 0.84, 1.45, 1.5, ['48 soatda aloqaga chiqqanlar', 'Aloqaga chiqmay qolganlar', 'Umuman aloqaga chiqmagan', 'Billingda otkl.'],
          [Hh, max(Q, 0), U, O], [BLUE, ORANGE, PINK, GRAY], hole=70)
    txt(0.3, 1.33, 1.2, 0.5, [[(fmt(Hh / J * 100 if J else None, True), 13, TX, True)], [('48 soatda chiqqan', 5.5, MUT, False)]],
        al=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    rows = [('gauge', T['TOT'], 'Jami hisoblagichlar', J, dlt(jami, 0)), ('circle-check', BLUE, '48 soatda aloqaga chiqqanlar', Hh, dlt(h48, 1)),
            ('hourglass', ORANGE, 'Aloqaga chiqmay qolganlar', Q, ('', MUT)), ('ban', PINK, 'Umuman aloqaga chiqmagan', um[-1], dlt(um, -1)),
            ('power-off', GRAY, 'Billingda otkl.', O, dlt(otkl, -1))]
    for i, (ic, c, lb, v, (dd, dc)) in enumerate(rows):
        y = 0.86 + i * 0.305
        box(1.66, y, 2.42, 0.27, T['CARD2'], T['LINE'] if i == 0 else T['CARD2'], rad=0.25)
        icon(1.7, y + 0.035, 0.2, ic, c)
        txt(1.94, y, 1.15, 0.27, [[(lb, 6.5, TX, False)]], anchor=MSO_ANCHOR.MIDDLE)
        txt(3.0, y, 0.6, 0.27, [[(fmt(v), 8.5, TX, True)]], al=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE)
        txt(3.58, y, 0.47, 0.27, [[(dd, 5.5, dc, True)]], al=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE)

    # 4 ta asosiy karta
    heads = [('radio', 'Online konsentratorlar', ser(1, 2), 1, GREEN), ('wifi-off', 'Aloqadan chiqib ketgan (7 kundan ortiq)', ser(2, 1), -1, RED),
             ('unplug', 'Tarmoqdan uzilgan', ser(3, 1), -1, YEL), ('triangle-alert', 'Muammoli transformatorlar', ser(4, 5), -1, VIO)]
    for i, (ic, lb, vals, dr, col) in enumerate(heads):
        x = 4.25 + i * 1.53
        box(x, 0.6, 1.47, 1.82)
        icon(x + 0.07, 0.67, 0.3, ic, col)
        txt(x + 0.42, 0.65, 1.02, 0.34, [[(lb, 6, MUT, True)]], anchor=MSO_ANCHOR.MIDDLE)
        dd, dc = dlt(vals, dr)
        txt(x + 0.08, 1.01, 1.35, 0.3, [[(fmt(vals[-1]), 14, TX, True)]])
        txt(x + 0.08, 1.3, 1.35, 0.15, [[(f'{dd} · {per_lab}' if dd else '', 6.5, dc, True)]])
        cc = chart(XL_CHART_TYPE.COLUMN_CLUSTERED, x + 0.04, 1.47, 1.39, 0.9, LAB, [(lb, [v or 0 for v in vals])])
        nogrid(cc)
        cc.category_axis.tick_labels.font.size = Pt(5)
        cc.category_axis.tick_labels.font.color.rgb = H(MUT)
        if len(LAB) > 8:
            cc.category_axis._element.find(qn('c:tickLblSkip')).set('val', str(math.ceil(len(LAB) / 7)))
        vv = [v for v in vals if v]
        if vv:
            cc.value_axis.minimum_scale = min(vv) * 0.9
        se = cc.series[0]
        se.format.fill.solid()
        se.format.fill.fore_color.rgb = H(col)
        cc.plots[0].gap_width = 40

    # yomonlashgan / yaxshilangan
    def alerts(y, ttl, ic, col, bg, ln, items):
        box(10.4, y, 2.78, 0.88, bg, ln)
        icon(10.46, y + 0.05, 0.18, ic, col)
        txt(10.68, y + 0.04, 2.45, 0.2, [[(ttl, 7, col, True)]], anchor=MSO_ANCHOR.MIDDLE)
        if not items:
            txt(10.48, y + 0.32, 2.6, 0.3, [[("Sezilarli o'zgarish yo'q", 6, MUT, False)]])
        for k, m in enumerate(items):
            cy = y + 0.27 + k * 0.148
            txt(10.48, cy, 2.1, 0.14, [[(m['l'], 6, TX, True), ('  ' + m['t'], 5, col, False)]], anchor=MSO_ANCHOR.MIDDLE)
            txt(12.5, cy, 0.62, 0.14, [[(m['d'], 6.5, col, True)]], al=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE)
    alerts(0.6, f"Yomonlashgan ko'rsatkichlar · {per_lab}", 'trending-up', RED, T['WBG'], T['WLN'], worse)
    alerts(1.54, f"Yaxshilangan ko'rsatkichlar · {per_lab}", 'trending-down', GREEN, T['BBG'], T['BLN'], better)

    # ===== 7 ta jadval (72 ko'rsatkich)
    Y1, Y2, PH = 2.5, 4.95, 2.4
    x, w, c = 0.15, 3.17, '60A5FA'
    panel(x, Y1, w, PH, 1, 'Konsentratorlar holati', c, 'radio', 11)
    for k, (i, ic, cl) in enumerate([(3, 'power-off', RED), (4, 'timer-off', ORANGE), (10, 'user-x', GRAY)]):
        chip(x + 0.07, Y1 + 0.38 + k * 0.66, 1.27, 0.6, ic, cl, 1, i)
    sub(x + 1.42, Y1 + 0.36, 1.7, 'Dastur → CAS → Online (TP)')
    bars(x + 1.39, Y1 + 0.48, 1.73, 0.78, [cat(1, i) for i in (0, 1, 2)], [d.last(1, i) for i in (0, 1, 2)], ['3B82F6', '60A5FA', GREEN])
    sub(x + 1.42, Y1 + 1.27, 1.7, 'Obxod olish darajasi (online TP)')
    bars(x + 1.39, Y1 + 1.38, 1.73, 0.98, [cat(1, i) for i in range(5, 10)], [d.last(1, i) for i in range(5, 10)], [RED, 'FB923C', YEL, SKY, GREEN], gap=30)

    x, w, c = 3.39, 3.17, 'F87171'
    panel(x, Y1, w, PH, 2, 'Aloqadan chiqib ketgan hisoblagichlar', c, 'wifi-off', 10)
    for k, (i, ic, cl) in enumerate([(0, 'signal', GREEN), (1, 'wifi-off', RED), (2, 'percent', ORANGE), (9, 'file-x', GRAY)]):
        chip(x + 0.07, Y1 + 0.38 + k * 0.495, 1.27, 0.45, ic, cl, 2, i)
    sub(x + 1.42, Y1 + 0.36, 1.7, "Iste'molchi turi bo'yicha")
    donut(x + 1.37, Y1 + 0.47, 0.88, 0.88, ['Aholi', 'Ulgurji', 'Balans'], [d.last(2, i) for i in (3, 4, 5)], [SKY, VIO, TEAL], hole=55)
    for k, (i, cl) in enumerate([(3, SKY), (4, VIO), (5, TEAL)]):
        q = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x + 2.3), Inches(Y1 + 0.66 + k * 0.22), Inches(0.08), Inches(0.08))
        q.fill.solid()
        q.fill.fore_color.rgb = H(cl)
        q.line.fill.background()
        dd, dc = dlt(ser(2, i), dirof(2, i))
        txt(x + 2.42, Y1 + 0.6 + k * 0.22, 0.72, 0.2, [[(L(2, i) + '  ', 6, MUT, False), (fmt(d.last(2, i)), 7, TX, True)], [(dd, 5, dc, True)]])
    sub(x + 1.42, Y1 + 1.37, 1.7, 'Aloqasiz qolish muddati')
    bars(x + 1.39, Y1 + 1.48, 1.73, 0.88, [cat(2, i) for i in (6, 7, 8)], [d.last(2, i) for i in (6, 7, 8)], [YEL, 'FB923C', RED])

    x, w, c = 6.63, 3.17, 'FBBF24'
    panel(x, Y1, w, PH, 3, 'Tarmoqdan uzilgan hisoblagichlar', c, 'unplug', 7)
    for k, (i, ic, cl) in enumerate([(0, 'signal', GREEN), (1, 'unplug', YEL), (2, 'percent', ORANGE), (6, 'cable', PINK)]):
        chip(x + 0.07, Y1 + 0.38 + k * 0.495, 1.27, 0.45, ic, cl, 3, i)
    sub(x + 1.42, Y1 + 0.36, 1.7, "Uzilish muddati bo'yicha")
    bars(x + 1.39, Y1 + 0.5, 1.73, 1.86, [cat(3, i) for i in (3, 4, 5)], [d.last(3, i) for i in (3, 4, 5)], ['FDE68A', YEL, 'D97706'], horiz=False, gap=60)

    x, w, c = 9.87, 3.31, 'A78BFA'
    panel(x, Y1, w, PH, 4, 'Balans hisoblagichlar va TP yuklamasi', c, 'scale', 12)
    for k, (i, ic, cl) in enumerate([(0, 'layers', VIO), (1, 'cloud-upload', SKY), (2, 'circle-check', GREEN)]):
        chip(x + 0.07, Y1 + 0.38 + k * 0.66, 1.27, 0.6, ic, cl, 4, i)
    sub(x + 1.42, Y1 + 0.36, 1.85, 'Muammolar (TP soni)')
    bars(x + 1.39, Y1 + 0.47, 1.88, 1.9, [cat(4, i) for i in range(3, 12)], [d.last(4, i) for i in range(3, 12)],
         ['C4B5FD', 'A78BFA', VIO, '7C3AED', ORANGE, YEL, PINK, GRAY, RED], gap=35)

    x, w, c = 0.15, 4.85, '34D399'
    panel(x, Y2, w, PH, 5, '48 soat ichida obxod bergan hisoblagichlar', c, 'activity', 12)
    ch5 = [(0, 'gauge', T['TOT']), (1, 'circle-check', GREEN), (3, 'house', SKY), (4, 'circle-check', SKY),
           (6, 'factory', YEL), (7, 'circle-check', YEL), (9, 'zap', VIO), (10, 'circle-check', VIO)]
    for k, (i, ic, cl) in enumerate(ch5):
        chip(x + 0.07 + (k % 2) * 1.3, Y2 + 0.38 + (k // 2) * 0.495, 1.25, 0.45, ic, cl, 6, i)
    sub(x + 2.72, Y2 + 0.36, 2, 'Obxod ulushi, %')
    bars(x + 2.68, Y2 + 0.48, 2.1, 1.88, [cat(6, i, nm) for i, nm in ((2, 'Jami'), (5, 'Aholi'), (8, 'Ulgurji'), (11, 'Balans'))],
         [d.last(6, i) for i in (2, 5, 8, 11)], [GREEN, SKY, YEL, VIO], pc=True, gap=40)

    x, w, c = 5.07, 3.6, 'F472B6'
    panel(x, Y2, w, PH, 6, "Balans va iste'molchi hisoblagichlari tafovuti", c, 'arrow-left-right', 9)
    for k, (i, ic, cl) in enumerate([(0, 'server', T['TOT']), (1, 'archive', GRAY), (2, 'zap', PINK)]):
        chip(x + 0.07, Y2 + 0.38 + k * 0.66, 1.27, 0.6, ic, cl, 7, i)
    sub(x + 1.42, Y2 + 0.36, 2.1, 'Tafovut guruhlari (TP soni)')
    bars(x + 1.39, Y2 + 0.48, 2.16, 1.88, [cat(7, i, nm) for i, nm in ((3, 'Manfiy'), (4, '0%'), (5, '1–10%'), (6, '10–20%'), (7, '20–50%'), (8, '50–100%'))],
         [d.last(7, i) for i in range(3, 9)], [VIO, GRAY, GREEN, SKY, YEL, RED], horiz=False, gap=35)

    x, w, c = 8.74, 4.44, '22D3EE'
    panel(x, Y2, w, PH, 7, 'Billing va CAS dasturlaridagi tafovutlar', c, 'receipt', 11)
    for k, (i, ic, cl) in enumerate([(0, 'link-2-off', CYAN), (9, 'clock', GREEN), (10, 'calendar-clock', TEAL)]):
        chip(x + 0.07, Y2 + 0.38 + k * 0.66, 1.27, 0.6, ic, cl, 8, i)
    sub(x + 1.42, Y2 + 0.36, 2.9, 'Tafovut turlari (hisoblagich soni)')
    bars(x + 1.39, Y2 + 0.47, 2.99, 1.9, [cat(8, i) for i in range(1, 9)], [d.last(8, i) for i in range(1, 9)],
         [CYAN, SKY, BLUE, '6366F1', '93C5FD', 'A5B4FC', PINK, ORANGE], gap=30)
    txt(0.15, 7.37, 13.03, 0.12, [[("ASKUE ma'lumot · HET AJ Qashqadaryo · barcha matn va grafiklar PowerPoint'da tahrirlanadi "
                                    "(grafik: o'ng tugma → Edit data)", 6, T['FOOT'], False)]], al=PP_ALIGN.RIGHT)
