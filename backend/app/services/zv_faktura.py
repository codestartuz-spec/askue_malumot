"""Zayavkalar: bo'lim sozlamalari, imzo rasmlari va hisob varaq faktura (PDF).

Fayllar data_dir/zayavka ichida: signs/u<id>.png (xodim imzosi), signs/head.png (rahbar imzosi), faktura/<no>.pdf
(berishda avtomatik shakllangan faktura — keyin o'zgarmaydi), signed/<zayavka id>.pdf (tuman imzolab yuklagan nusxa)."""
import io
from datetime import datetime
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import BASE, settings
from ..models import User, ZvEvent, ZvRequest, ZvSetting, ZvSim
from .zayavka import OPERS, dnames

ROOT = "zayavka"
MAX_SIGN = 2 * 1048576            # imzo rasmi (yuklashda)
MAX_SIGNED = 2 * 1048576          # imzolangan faktura PDF — 2 MB gacha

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


def save_signed_pdf(rid: int, blob: bytes) -> str:
    if len(blob) > MAX_SIGNED:
        raise HTTPException(413, "PDF fayl 2 MB dan oshmasin (skanerda sifatni pasaytiring)")
    if not blob.startswith(b"%PDF"):
        raise HTTPException(400, "Faqat PDF fayl qabul qilinadi")
    (_dir("signed") / f"{int(rid)}.pdf").write_bytes(blob)
    return f"{ROOT}/signed/{int(rid)}.pdf"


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
        _fonts_ok = True


def build_pdf(d: dict) -> bytes:
    """d: no, date, district, receiver, cfg, items [(operator, iccid)], counts {oper: n}, giver, giver_sign, taker,
    taker_phone, head_sign, rid."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from xml.sax.saxutils import escape as esc
    _fonts()
    cfg = d["cfg"]
    st = ParagraphStyle("n", fontName="ZV", fontSize=9, leading=11.5)
    stc = ParagraphStyle("c", parent=st, alignment=1)
    stb = ParagraphStyle("b", parent=stc, fontName="ZV-B")
    sts = ParagraphStyle("s", parent=st, fontSize=7.8, leading=9.6, textColor=colors.HexColor("#333333"))
    W = A4[0] - 30 * mm
    grid = colors.HexColor("#555555")
    stl = ParagraphStyle("bl", parent=st, fontName="ZV-B")
    P = lambda t, s=st: Paragraph(esc("" if t is None else str(t)), s)  # noqa: E731

    def sign_img(blob, w=34 * mm, h=13 * mm):
        if not blob:
            return ""
        from PIL import Image as PI
        im = PI.open(io.BytesIO(blob))
        k = min(w / im.width, h / im.height)
        return Image(io.BytesIO(blob), width=im.width * k, height=im.height * k)

    story = []
    title = Table([[Paragraph(f"HISOB VARAQ FAKTURA № {d['no']}", ParagraphStyle("t", parent=stb, fontSize=13, leading=16)),
                    P(d["date"], ParagraphStyle("r", parent=st, alignment=2, fontName="ZV-B"))]], colWidths=[W * .8, W * .2])
    title.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "BOTTOM"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                               ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    story += [title, Spacer(1, 3 * mm)]
    head = Table([[P("«TA'MINOTCHI»", stb), P("«QABUL QILUVCHI»", stb)],
                  [P(cfg["supplier"], stb), P(d["receiver"], stb)],
                  [P(cfg["dept"], stc), P(cfg["purpose"], stc)]], colWidths=[W / 2, W / 2])
    head.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), .6, grid), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                              ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef3fb"))]))
    story += [head, Spacer(1, 2 * mm)]
    rows = [[P("№", stb), P("Aloqa operatori nomi", stb), P("ICC (SIM karta raqami)", stb)]]
    rows += [[P(i, stc), P(op), P(ic, stc)] for i, (op, ic) in enumerate(d["items"], 1)]
    t = Table(rows, colWidths=[W * .1, W * .42, W * .48], repeatRows=1)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), .5, grid), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef3fb")),
                           ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 1.6),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 1.6)]))
    story += [t, Spacer(1, 2 * mm)]
    cnt = [[P("Jami:", stb), "", P(len(d["items"]), stb)]]
    cnt += [[P("Shundan:", stc) if i == 0 else "", P(OPERS[op]), P(d["counts"].get(op, 0), stc)] for i, op in enumerate(OPERS)]
    ct = Table(cnt, colWidths=[W * .16, W * .36, W * .48])
    ct.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), .5, grid), ("SPAN", (0, 0), (1, 0)), ("SPAN", (0, 1), (0, len(OPERS))),
                            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#fff6d6"))]))
    story += [ct, Spacer(1, 6 * mm)]
    line = "_" * 18
    left = Table([[P(cfg["head_post"], st)], [Table([[sign_img(d["head_sign"]), P(cfg["head_name"], stl)]], colWidths=[40 * mm, None])],
                  [P(line + " (imzo)", sts)], [Spacer(1, 3 * mm)], [P("Berib yubordim:", stl)],
                  [Table([[sign_img(d["giver_sign"]), P(d["giver"], stl)]], colWidths=[40 * mm, None])],
                  [P(line + " (F.I.Sh.)", sts)]], colWidths=[W / 2 - 4 * mm])
    right = Table([[P(d["receiver"], stb)], [Spacer(1, 6 * mm)], [P("Oldim: " + line, st)], [P(d["taker"], stl)],
                   [P("(F.I.Sh.)", sts)], [Spacer(1, 3 * mm)],
                   [P(f"«____» __________ {d['year']} y.    Tel: {d['taker_phone'] or '______________'}", st)]],
                  colWidths=[W / 2 - 4 * mm])
    for x in (left, right):
        x.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 1),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 1), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    sig = Table([[left, right]], colWidths=[W / 2, W / 2])
    sig.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    story += [sig, Spacer(1, 5 * mm), P(cfg["footer"], sts), Spacer(1, 3 * mm),
              P(f"Zayavka №{d['rid']} · {d['district']} · ASKUE ma'lumot", ParagraphStyle("f", parent=sts, textColor=colors.grey))]
    bio = io.BytesIO()
    doc = SimpleDocTemplate(bio, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=12 * mm, bottomMargin=12 * mm,
                            title=f"Hisob varaq faktura №{d['no']}", author="ASKUE ma'lumot")

    def page_no(c, dc):
        c.setFont("ZV", 7.5)
        c.drawRightString(A4[0] - 15 * mm, 7 * mm, f"Faktura №{d['no']} · {dc.page}-bet")
    doc.build(story, onFirstPage=page_no, onLaterPages=page_no)
    return bio.getvalue()


def _user(db: Session, username: str | None) -> User | None:
    return db.scalar(select(User).where(User.username == username)) if username else None


def faktura_data(db: Session, r: ZvRequest) -> dict:
    cfg = get_settings(db)
    dist = dnames(db).get(r.district_id, r.district_name)
    sims = db.scalars(select(ZvSim).where(ZvSim.request_id == r.id)).all()
    order = {op: i for i, op in enumerate(OPERS)}
    items = sorted(((s.oper, s.iccid) for s in sims), key=lambda x: (order.get(x[0], 9), x[0], x[1]))
    if not items:          # SIM omborga qaytarilgan bo'lsa ham faktura berilgan holatni ko'rsatadi
        evs = db.execute(select(ZvEvent.iccid, ZvSim.oper).join(ZvSim, ZvSim.id == ZvEvent.sim_id)
                         .where(ZvEvent.request_id == r.id, ZvEvent.action == "issue")).all()
        items = sorted(((op, ic) for ic, op in evs), key=lambda x: (order.get(x[0], 9), x[1]))
    counts = {op: 0 for op in OPERS}
    for op, _ in items:
        counts[op] = counts.get(op, 0) + 1
    giver, taker = _user(db, r.issued_by), _user(db, r.created_by)
    at = r.issued_at or datetime.now()
    return {"no": r.faktura_no, "date": at.strftime("%d.%m.%Y"), "year": at.year, "district": dist,
            "receiver": f"{dist} {cfg['receiver_suffix']}".strip(), "cfg": cfg,
            "items": [(OPERS.get(op, op), ic) for op, ic in items], "counts": counts,
            "giver": r.giver_name or (giver.full_name if giver and giver.full_name else r.issued_by or ""),
            "giver_sign": get_sign(giver.id) if giver else None,
            "taker": r.taker_name or (taker.full_name if taker and taker.full_name else r.created_by or ""),
            "taker_phone": taker.phone if taker else "", "head_sign": get_sign(None), "rid": r.id}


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
    items = [(OPERS["uzmobile"], f"89998990027815{4325 + i:04d}") for i in range(3)] + [(OPERS["beeline"], "8999801000914503509")]
    return build_pdf({"no": next_no(db, cfg), "date": datetime.now().strftime("%d.%m.%Y"), "year": datetime.now().year,
                      "district": "Namuna tuman", "receiver": f"Namuna tuman {cfg['receiver_suffix']}", "cfg": cfg,
                      "items": items, "counts": {"uzmobile": 3, "beeline": 1}, "giver": user.full_name or user.username,
                      "giver_sign": get_sign(user.id), "taker": "Tuman rahbari F.I.Sh.", "taker_phone": "",
                      "head_sign": get_sign(None), "rid": 0})

