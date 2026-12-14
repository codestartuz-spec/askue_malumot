"""Zayavkalar: bo'lim sozlamalari, imzo rasmlari va hisob varaq faktura (PDF).

Fayllar data_dir/zayavka ichida: signs/u<id>.png (xodim imzosi), signs/head.png (rahbar imzosi),
faktura/<no>_<id>.pdf (berishda shakllanadi, imzolanganda qayta yoziladi), rsign/<zayavka id>.png (zayavka bergan
xodim ekranda chizgan imzo — fakturaning «Oldim» va «...zimmamga olaman ____» joylariga qo'yiladi)."""
import io
import shutil
from datetime import datetime
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..config import BASE, settings
from ..models import User, ZvEvent, ZvReceipt, ZvReqLine, ZvRequest, ZvSetting, ZvSim
from .zayavka import OPERS, REQ_STATUS, _req_event, dnames

ROOT = "zayavka"
MAX_SIGN = 2 * 1048576            # imzo rasmi (yuklashda)
FILE_DIRS = ("faktura", "signed", "rsign")       # arxivni tozalashda o'chiriladigan papkalar (signs — saqlanadi)
FAK_OPS = ("ucell", "beeline", "mobiuz", "uzmobile")   # faktura «Shundan» qatorlari tartibi (qog'oz namunadagidek)

DEFAULTS = {
    "supplier": "\"Qashqadaryo HET\" AJ",
    "dept": "Elektr energiyasini hisobga olish va nazoratga olishning avtomatlashtirilgan tizimini (EEXO va NKAT) "
            "tadbiq qilish sektori",
    "head_post": "EEXO va NKAT tadbiq qilish sektori boshlig'i",
    "head_name": "",
    "receiver_suffix": "TETK",
    "purpose": "Konsentratorlar va GPRS hisoblagichlar uchun",
    "footer": "Yuqoridagi qabul qilib olingan SIM kartalarning to'liq o'rnatilishini ta'minlayman. SIM kartalarni faqat "
              "konsentrator (GPRS hisoblagich)lar uchun ekanligi va boshqa maqsadlarda foydalanib bo'lmasligi to'g'risida "
              "ogohlantirildim, SIM kartalarning boshqa maqsadlarda foydalanilishi uchun javobgarlikni o'z zimmamga olaman.",
    "start_no": "1",
}
LIMITS = {"supplier": 150, "dept": 300, "head_post": 200, "head_name": 120, "receiver_suffix": 30, "purpose": 200,
          "footer": 1500}


# ----------------------------------------------------------------------------- fayllar
def _dir(sub: str) -> Path:
    d = settings.data_dir / ROOT / sub
    d.mkdir(parents=True, exist_ok=True)
    return d


def abs_path(rel: str | None) -> Path | None:
    if not rel:
        return None
    p = (settings.data_dir / rel).resolve()
    if settings.data_dir.resolve() not in p.parents or not p.is_file():
        return None
    return p


def _sign_file(uid: int | None) -> Path:
    return _dir("signs") / ("head.png" if uid is None else f"u{int(uid)}.png")


def has_sign(uid: int | None) -> bool:
    return _sign_file(uid).is_file()


def get_sign(uid: int | None) -> bytes | None:
    f = _sign_file(uid)
    return f.read_bytes() if f.is_file() else None


def clean_sign(blob: bytes) -> bytes:
    """Imzo rasmi: oq/och fon shaffof qilinadi, chetlari qirqiladi, kengligi 900 px gacha kichraytiriladi → PNG."""
    from PIL import Image, UnidentifiedImageError
    if len(blob) > MAX_SIGN:
        raise HTTPException(413, "Imzo rasmi 2 MB dan oshmasin")
    try:
        im = Image.open(io.BytesIO(blob))
        im.load()
    except (UnidentifiedImageError, OSError):
        raise HTTPException(400, "Rasmni o'qib bo'lmadi (PNG yoki JPG bo'lishi kerak)") from None
    if im.format not in ("PNG", "JPEG"):
        raise HTTPException(400, "Imzo PNG (yoki JPG) rasm bo'lishi kerak")
    im = im.convert("RGBA")
    px = [(r, g, b, 0 if (a < 20 or (r > 215 and g > 215 and b > 215)) else a) for r, g, b, a in im.getdata()]
    im.putdata(px)
    box = im.getbbox()
    if not box:
        raise HTTPException(400, "Rasmda imzo topilmadi (bo'sh yoki butunlay oq)")
    im = im.crop(box)
    if im.width > 900:
        im = im.resize((900, max(1, round(im.height * 900 / im.width))))
    out = io.BytesIO()
    im.save(out, "PNG", optimize=True)
    return out.getvalue()


def save_sign(uid: int | None, blob: bytes) -> None:
    _sign_file(uid).write_bytes(clean_sign(blob))


def del_sign(uid: int | None) -> None:
    _sign_file(uid).unlink(missing_ok=True)


# ----------------------------------------------------------------------------- sozlamalar
def get_settings(db: Session) -> dict:
    cur = {k: v for k, v in db.execute(select(ZvSetting.k, ZvSetting.v))}
    return {k: cur.get(k, d) for k, d in DEFAULTS.items()}


def next_no(db: Session, cfg: dict | None = None) -> int:
    cfg = cfg or get_settings(db)
    try:
        start = max(1, int(cfg["start_no"]))
    except ValueError:
        start = 1
    last = db.scalar(select(func.max(ZvRequest.faktura_no))) or 0
    return max(start, last + 1)


def settings_out(db: Session) -> dict:
    cfg = get_settings(db)
    return {**cfg, "has_head_sign": has_sign(None), "next_no": next_no(db, cfg),
            "last_no": db.scalar(select(func.max(ZvRequest.faktura_no))) or 0}


def put_settings(db: Session, body: dict) -> dict:
    for k, v in body.items():
        if k not in DEFAULTS:
            continue
        v = str(v if v is not None else "").strip()
        if k == "start_no":
            try:
                n = int(v or "1")
            except ValueError:
                raise HTTPException(400, "Faktura raqami butun son bo'lishi kerak") from None
            if not 1 <= n <= 10_000_000:
                raise HTTPException(400, "Faktura raqami 1 dan katta bo'lishi kerak")
            v = str(n)
        else:
            v = " ".join(v.split())[:LIMITS[k]]
        row = db.get(ZvSetting, k)
        if row:
            row.v = v
        else:
            db.add(ZvSetting(k=k, v=v))
    db.flush()
    return settings_out(db)


def ready(db: Session) -> str:
    """Faktura shakllantirish uchun sozlamalar to'liqmi: bo'sh satr — ha, aks holda nima yetishmasligi."""
    cfg = get_settings(db)
    miss = [t for k, t in (("supplier", "ta'minotchi"), ("dept", "bo'lim nomi"), ("head_post", "rahbar lavozimi"),
                           ("head_name", "rahbar F.I.Sh.")) if not cfg[k].strip()]
    if not has_sign(None):
        miss.append("rahbar imzosi")
    return ", ".join(miss)


# ----------------------------------------------------------------------------- PDF
_fonts_ok = False


def _fonts() -> None:
    global _fonts_ok
    if not _fonts_ok:
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        d = BASE / "assets" / "fonts"
        pdfmetrics.registerFont(TTFont("ZV", str(d / "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("ZV-B", str(d / "DejaVuSans-Bold.ttf")))
        pdfmetrics.registerFont(TTFont("ZVS", str(d / "LiberationSerif-Regular.ttf")))       # Times New Roman o'lchamida
        pdfmetrics.registerFont(TTFont("ZVS-B", str(d / "LiberationSerif-Bold.ttf")))
        _fonts_ok = True


def build_pdf(d: dict) -> bytes:
    """Qog'oz namunadagi «Hisob varaq faktura». d: no, date, district, receiver, cfg, items [(operator, iccid)],
    counts {oper: n}, giver, giver_sign, head_sign, taker (imzolagan F.I.Sh.), taker_sign, taker_phone, sign_date, year, rid.
    SIMlar ko'p bo'lsa — bir necha varaq: jadval sarlavhasi har varaqda takrorlanadi, pastida «Varaq x/y»;
    jami, imzolar va yakuniy matn oxirgi varaqda (bo'linmaydi)."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas as rl_canvas
    from reportlab.platypus import Flowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from xml.sax.saxutils import escape as esc
    _fonts()
    cfg = d["cfg"]
    F, FB = "ZVS", "ZVS-B"
    st = ParagraphStyle("n", fontName=F, fontSize=11, leading=13.5)
    stc = ParagraphStyle("c", parent=st, alignment=1)
    stb = ParagraphStyle("b", parent=stc, fontName=FB)
    W = A4[0] - 28 * mm
    grid = colors.black
    green = colors.HexColor("#2e7d32")
    P = lambda t, s=st: Paragraph(esc("" if t is None else str(t)), s)  # noqa: E731

    def img_size(blob, w, h):
        from PIL import Image as PI
        im = PI.open(io.BytesIO(blob))
        k = min(w / im.width, h / im.height)
        return im.width * k, im.height * k

    class SignLine(Flowable):
        """Imzo chizig'i: pastda chiziq, ustida (chiziqni kesib o'tib) imzo rasmi yoki matn (F.I.Sh. / sana)."""
        def __init__(self, w, sign=None, text="", h=11 * mm, bold=False, line=True):
            super().__init__()
            self.w, self.sign, self.text, self.h, self.bold, self.line = w, sign, text, h, bold, line

        def wrap(self, *_a):
            return self.w, 6 * mm

        def draw(self):
            c = self.canv
            if self.line:
                c.setLineWidth(.6)
                c.line(1, 1.2 * mm, self.w - 1, 1.2 * mm)
            if self.sign:
                iw, ih = img_size(self.sign, self.w - 2, self.h)
                from reportlab.lib.utils import ImageReader
                c.drawImage(ImageReader(io.BytesIO(self.sign)), (self.w - iw) / 2, -1.5 * mm, iw, ih, mask="auto")
            if self.text:
                c.setFont(FB if self.bold else F, 11)
                c.drawCentredString(self.w / 2, 2.2 * mm, self.text)

    class VText(Flowable):
        """Vertikal (90° burilgan) yozuv — «Shundan:» katagi."""
        def __init__(self, text, h):
            super().__init__()
            self.text, self.h = text, h

        def wrap(self, *_a):
            return 5 * mm, self.h

        def draw(self):
            c = self.canv
            c.saveState()
            c.setFont(F, 10.5)
            c.translate(3.6 * mm, self.h / 2)
            c.rotate(90)
            c.drawCentredString(0, 0, self.text)
            c.restoreState()

    story = [P(f"HISOB VARAQ FAKTURA № {d['no']}", ParagraphStyle("t", parent=stb, fontSize=12.5, leading=15)),
             P(d["date"], ParagraphStyle("r", parent=st, alignment=2)), Spacer(1, 1 * mm)]
    head = Table([[P("«TA'MINOTCHI»", stb), P("«QABUL QILUVCHI»", stb)],
                  [P(cfg["supplier"], stb), P(d["receiver"], stb)],
                  [P(cfg["dept"], stc), P(cfg["purpose"], stc)]], colWidths=[W / 2, W / 2])
    head.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), .7, grid), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                              ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    story += [head, Spacer(1, 4 * mm)]
    cw = [W * .055, W * .445, W * .5]
    rows = [[P("№", stb), P("Aloqa operatori nomi", stb), P("ICC (SIM karta raqami)", stb)]]
    rows += [[P(i, stc), P(op), P(ic, stc)] for i, (op, ic) in enumerate(d["items"], 1)]
    t = Table(rows, colWidths=cw, repeatRows=1)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), .6, grid), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("TOPPADDING", (0, 0), (-1, -1), .6), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.6),
                           ("LEFTPADDING", (0, 0), (-1, -1), 3)]))
    story += [t, Spacer(1, 6 * mm)]
    stn = ParagraphStyle("nr", parent=st, alignment=2)
    ops = [op for op in FAK_OPS if op in OPERS]
    cnt = [[P("Jami:", stb), "", P(len(d["items"]), ParagraphStyle("nb", parent=stn, fontName=FB))]]
    cnt += [["", P(OPERS[op]), P(d["counts"].get(op, 0), stn)] for op in ops]
    rh = 5.6 * mm
    cnt[1][0] = VText("Shundan:", rh * len(ops))
    ct = Table(cnt, colWidths=cw, rowHeights=[rh] * len(cnt))
    ct.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), .6, grid), ("SPAN", (0, 0), (1, 0)), ("SPAN", (0, 1), (0, len(ops))),
                            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 0),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5), ("LEFTPADDING", (0, 1), (0, -1), 0),
                            ("RIGHTPADDING", (0, 1), (0, -1), 0), ("LEFTPADDING", (1, 0), (-1, -1), 3)]))
    half = W / 2
    lw = 34 * mm

    def pair(a, b, wa=lw, wb=48 * mm):
        x = Table([[a, b]], colWidths=[wa + 4 * mm, wb])
        x.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                               ("VALIGN", (0, 0), (-1, -1), "BOTTOM"), ("ALIGN", (0, 0), (-1, -1), "CENTER")]))
        return x

    left = [P(cfg["head_post"], stc), Spacer(1, 4 * mm),
            pair(SignLine(lw, d.get("head_sign")), SignLine(48 * mm, None, cfg["head_name"], line=False)),
            Spacer(1, 8 * mm), P("Berib yubordim:", stc), Spacer(1, 4 * mm),
            pair(SignLine(lw, d.get("giver_sign")), SignLine(48 * mm, None, d["giver"], line=False))]
    sd = d.get("sign_date")
    phone = d.get("taker_phone") or ""
    oldim = Table([[P("Oldim:", st), SignLine(26 * mm, d.get("taker_sign")),
                    SignLine(40 * mm, None, d.get("taker") or "")]], colWidths=[14 * mm, 30 * mm, 42 * mm])
    oldim.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                               ("VALIGN", (0, 0), (-1, -1), "BOTTOM")]))
    when = f"{sd} y." if sd else f"«____» __________ {d['year']} y."
    right = [P(d["receiver"], stb), Spacer(1, 4 * mm), oldim, Spacer(1, 8 * mm),
             P(f"{when}  Tel: {phone or '________________'}", stc)]
    sig = Table([[left, right]], colWidths=[half, half])
    sig.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                             ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    foot_st = ParagraphStyle("ft", parent=st, alignment=4, leading=15)
    tmp = None
    if d.get("taker_sign"):                    # imzo «...zimmamga olaman. ______» chizig'i ustiga (matn ichida)
        import tempfile
        tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        tmp.write(_on_line(d["taker_sign"]))
        tmp.close()
        tail = f' <img src="{tmp.name}" width="{28 * mm:.1f}" height="{9.3 * mm:.1f}" valign="{-3.2 * mm:.1f}"/>'
    else:
        tail = "  " + "_" * 16
    box = Table([[Paragraph(esc(cfg["footer"]) + tail, foot_st)]], colWidths=[W])
    box.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1.4, green), ("LEFTPADDING", (0, 0), (-1, -1), 4 * mm),
                             ("RIGHTPADDING", (0, 0), (-1, -1), 4 * mm), ("TOPPADDING", (0, 0), (-1, -1), 2.5 * mm),
                             ("BOTTOMPADDING", (0, 0), (-1, -1), 3 * mm)]))
    story.append(KeepTogether([ct, Spacer(1, 8 * mm), sig, Spacer(1, 7 * mm), box]))

    no = d["no"]
    cancelled = bool(d.get("cancelled"))

    class NumCanvas(rl_canvas.Canvas):
        """Har varaq pastida «Varaq x/y» (jami varaqlar soni oxirida ma'lum bo'ladi)."""
        def __init__(self, *a, **kw):
            super().__init__(*a, **kw)
            self._pages = []

        def showPage(self):
            self._pages.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            n = len(self._pages)
            for i, p in enumerate(self._pages, 1):
                self.__dict__.update(p)
                self.setFont(F, 9)
                self.setFillColor(colors.HexColor("#444444"))
                self.drawCentredString(A4[0] / 2, 8 * mm, f"Varaq {i}/{n}")
                if i > 1:
                    self.drawRightString(A4[0] - 14 * mm, A4[1] - 9 * mm, f"Hisob varaq faktura № {no} (davomi)")
                if cancelled:                       # bekor qilingan zayavka fakturasi — har varaqda qiya qizil yozuv
                    self.saveState()
                    self.setFillColor(colors.Color(0.86, 0.1, 0.1, alpha=0.22))
                    self.setFont(F, 64)
                    self.translate(A4[0] / 2, A4[1] / 2)
                    self.rotate(40)
                    self.drawCentredString(0, 0, "BEKOR QILINGAN")
                    self.restoreState()
                super().showPage()
            super().save()

    bio = io.BytesIO()
    doc = SimpleDocTemplate(bio, pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=13 * mm, bottomMargin=15 * mm,
                            title=f"Hisob varaq faktura №{no}", author="ASKUE ma'lumot")
    try:
        doc.build(story, canvasmaker=NumCanvas)
    finally:
        if tmp:
            Path(tmp.name).unlink(missing_ok=True)
    return bio.getvalue()


def _on_line(blob: bytes) -> bytes:
    """Imzo rasmi + uning ostidan o'tgan chiziq (qog'ozdagi «______» ustiga qo'yilgandek), 3:1 nisbatda."""
    from PIL import Image as PI, ImageDraw
    W, H = 600, 200
    sig = PI.open(io.BytesIO(blob)).convert("RGBA")
    k = min((W - 20) / sig.width, (H - 10) / sig.height)
    sig = sig.resize((max(1, int(sig.width * k)), max(1, int(sig.height * k))))
    im = PI.new("RGBA", (W, H), (255, 255, 255, 0))
    ImageDraw.Draw(im).line([(0, int(H * .78)), (W, int(H * .78))], fill=(0, 0, 0, 255), width=3)
    im.alpha_composite(sig, ((W - sig.width) // 2, (H - sig.height) // 2))
    out = io.BytesIO()
    im.save(out, "PNG")
    return out.getvalue()


def _user(db: Session, username: str | None) -> User | None:
    return db.scalar(select(User).where(User.username == username)) if username else None


def faktura_data(db: Session, r: ZvRequest) -> dict:
    cfg = get_settings(db)
    dist = dnames(db).get(r.district_id, r.district_name)
    order = {op: i for i, op in enumerate(FAK_OPS)}
    # Faktura — berilgan paytdagi ro'yxat («issue» yozuvlari): keyin omborga qaytarilgan, boshqa tumanga o'tkazilgan
    # yoki zayavka bekor qilingan bo'lsa ham o'zgarmaydi. Yozuvi yo'q eski (v1) zayavkalarda — hozirgi SIMlar.
    evs = db.execute(select(ZvEvent.iccid, ZvSim.oper).join(ZvSim, ZvSim.iccid == ZvEvent.iccid)
                     .where(ZvEvent.request_id == r.id, ZvEvent.action == "issue")).all()
    if evs:
        items = sorted({(op, ic) for ic, op in evs}, key=lambda x: (order.get(x[0], 9), x[1]))
    else:
        sims = db.scalars(select(ZvSim).where(ZvSim.request_id == r.id)).all()
        items = sorted(((s.oper, s.iccid) for s in sims), key=lambda x: (order.get(x[0], 9), x[0], x[1]))
    counts = {op: 0 for op in OPERS}
    for op, _ in items:
        counts[op] = counts.get(op, 0) + 1
    giver = _user(db, r.issued_by)
    signer = _user(db, r.signed_by) if r.signed_at else None
    at = r.issued_at or datetime.now()
    return {"no": r.faktura_no, "date": at.strftime("%d.%m.%Y"), "year": at.year, "district": dist,
            "receiver": f"{dist} {cfg['receiver_suffix']}".strip(), "cfg": cfg,
            "items": [(OPERS.get(op, op), ic) for op, ic in items], "counts": counts,
            "giver": r.giver_name or (giver.full_name if giver and giver.full_name else r.issued_by or ""),
            "giver_sign": get_sign(giver.id) if giver else None, "head_sign": get_sign(None),
            "taker": ((signer.full_name or "").strip() or signer.username) if signer else (r.signed_by or "" if r.signed_at else ""),
            "taker_phone": (signer.phone or "").strip() if signer else "",
            "taker_sign": req_sign(r), "sign_date": r.signed_at.strftime("%d.%m.%Y") if r.signed_at else None,
            "rid": r.id, "cancelled": r.status == "cancel"}


def make_faktura(db: Session, r: ZvRequest) -> str:
    """Faktura raqamini beradi (bo'lmasa) va PDF ni faylga yozadi; nisbiy yo'lni qaytaradi."""
    if not r.faktura_no:
        r.faktura_no = next_no(db)
        db.flush()
    blob = build_pdf(faktura_data(db, r))
    rel = f"{ROOT}/faktura/{r.faktura_no}_{r.id}.pdf"
    (_dir("faktura") / f"{r.faktura_no}_{r.id}.pdf").write_bytes(blob)
    r.faktura_path = rel
    return rel


def sample_pdf(db: Session, user: User) -> bytes:
    """Sozlamalarni tekshirish uchun namuna faktura (bazaga yozilmaydi)."""
    cfg = get_settings(db)
    items = [(OPERS["uzmobile"], f"89998990027815{45608 + i}") for i in range(5)]
    now = datetime.now()
    return build_pdf({"no": next_no(db, cfg), "date": now.strftime("%d.%m.%Y"), "year": now.year,
                      "district": "Namuna tuman", "receiver": f"Namuna tuman {cfg['receiver_suffix']}", "cfg": cfg,
                      "items": items, "counts": {"uzmobile": 5}, "giver": user.full_name or user.username,
                      "giver_sign": get_sign(user.id), "head_sign": get_sign(None), "taker": "", "taker_phone": "",
                      "taker_sign": None, "sign_date": None, "rid": 0})


# ----------------------------------------------------------------------------- imzolash (ekranda chizilgan imzo)
def _rsign_file(rid: int) -> Path:
    return _dir("rsign") / f"{int(rid)}.png"


def req_sign(r: ZvRequest) -> bytes | None:
    if not r.signed_at:
        return None
    p = abs_path(r.signed_path)
    return p.read_bytes() if p and p.suffix == ".png" else None


def decode_png(data: str) -> bytes:
    """«data:image/png;base64,...» (canvas.toDataURL) → baytlar."""
    import base64
    import binascii
    raw = (data or "").split(",", 1)[-1].strip()
    if not raw or len(raw) > MAX_SIGN * 4 // 3 + 16:
        raise HTTPException(400, "Imzo topilmadi yoki juda katta")
    try:
        return base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(400, "Imzo rasmi buzilgan") from None


def sign_request(db: Session, user: User, rid: int, blob: bytes, tuman_ok: bool = False) -> ZvRequest:
    """Fakturani zayavka bergan xodim, shu tumanga biriktirilgan tuman xodimlari (tuman_ok) yoki sadmin imzolaydi. Imzo fakturaning ikki joyiga qo'yiladi,
    «Oldim» sanasi — imzolangan kun, F.I.Sh. va telefon — imzolagan login profilidan. Imzolangach faktura qulflanadi."""
    r = db.scalar(select(ZvRequest).where(ZvRequest.id == rid).with_for_update())
    if not r:
        raise HTTPException(404, "Zayavka topilmadi")
    if not (user.is_super or tuman_ok or (r.created_by and r.created_by == user.username)):
        raise HTTPException(403, "Fakturani zayavka bergan xodim, shu tumanning xodimlari yoki sadmin imzolay oladi")
    if r.status == "done" and r.signed_at:
        raise HTTPException(400, "Faktura allaqachon imzolangan. Qayta imzolash uchun sadmin imzoni bekor qilishi kerak")
    if r.status != "sign":
        raise HTTPException(400, f"Faktura imzolanmaydi: zayavka holati — {REQ_STATUS.get(r.status, r.status)}")
    png = clean_sign(blob)
    _rsign_file(r.id).write_bytes(png)
    r.signed_path, r.signed_by, r.signed_at, r.status = f"{ROOT}/rsign/{int(r.id)}.png", user.username, datetime.now(), "done"
    _req_event(db, r, "req_signed", user.username, f"faktura №{r.faktura_no}")
    make_faktura(db, r)
    return r


def unsign_request(db: Session, user: User, rid: int, reason: str) -> ZvRequest:
    """Sadmin imzoni bekor qiladi: faktura «Imzo kutilmoqda» holatiga qaytadi va qayta imzolash mumkin bo'ladi."""
    r = db.scalar(select(ZvRequest).where(ZvRequest.id == rid).with_for_update())
    if not r:
        raise HTTPException(404, "Zayavka topilmadi")
    if r.status != "done" or not r.signed_at:
        raise HTTPException(400, "Bu faktura imzolanmagan")
    reason = " ".join((reason or "").split())[:250]
    if not reason:
        raise HTTPException(400, "Imzoni bekor qilish sababini yozing")
    _rsign_file(r.id).unlink(missing_ok=True)
    who = r.signed_by
    r.signed_path = r.signed_by = r.signed_at = None
    r.status = "sign"
    _req_event(db, r, "req_unsign", user.username, f"{who} imzosi. Sabab: {reason}")
    make_faktura(db, r)
    return r


# ----------------------------------------------------------------------------- arxivni tozalash
def clear_archive(db: Session) -> dict:
    """Barcha zayavkalar, SIMlar (ombordagilar ham), kirimlar va tarix o'chiriladi, faktura raqamlash 1 dan boshlanadi.
    Sozlamalar va imzo rasmlari saqlanadi. Fayllar — wipe_files() bilan (commit dan keyin)."""
    out = {}
    for name, m in (("zayavka", ZvRequest), ("sim", ZvSim), ("kirim", ZvReceipt), ("tarix", ZvEvent), ("qator", ZvReqLine)):
        out[name] = db.scalar(select(func.count()).select_from(m)) or 0
        db.execute(delete(m))
    put_settings(db, {"start_no": "1"})
    return out


def wipe_files() -> None:
    for sub in FILE_DIRS:
        d = settings.data_dir / ROOT / sub
        if d.is_dir():
            shutil.rmtree(d, ignore_errors=True)
