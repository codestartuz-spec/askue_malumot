"""Ro'yxatdan o'tish arizalari (tuman xodimlari): telefonni Telegram bot orqali tasdiqlash, ariza, ko'rib chiqish.

Jarayon: forma → «Kod olish» (draft ariza + bir martalik havola t.me/<bot>?start=reg_<token>) → botda «Start» va
«Raqamni yuborish» (Telegram faqat egasining o'z raqamini yuboradi) → raqam formadagi bilan mos kelsa bot 5 xonali kod
yuboradi → xodim kodni formaga kiritadi (5 daqiqa, 5 urinish, 60 soniyadan keyin qayta yuborish). Raqami botda avval
tasdiqlangan bo'lsa (tg_users.phone), kod darhol yuboriladi — botni ochish shart emas. → ariza
yuboriladi (shartlar bilan tanishdim — majburiy) → «Arizalar» sahifasida tasdiqlanadi (login/parol botga) yoki rad etiladi."""
import hashlib
import hmac
import html
import json
import re
import secrets
from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import delete, func, or_, select, text, update
from sqlalchemy.orm import Session

from ..config import settings
from ..db import engine
from ..models import District, RegApp, TermsLog, User, UserDistrict
from ..perms import ROLES, TUMAN_ROLES
from ..security import hash_password
from . import telegram as tg
from . import terms as T

TOKEN_TTL = timedelta(hours=2)          # tasdiqlash havolasi amal qilish muddati
CODE_LEN = 5                            # bot yuboradigan tasdiqlash kodi
CODE_TTL = timedelta(minutes=5)
CODE_TRIES = 5                          # noto'g'ri kiritishlar soni — so'ng kod bekor bo'ladi
RESEND_SEC = 60                         # «Kodni qayta yuborish» oralig'i
MAX_SENDS = 6                           # bitta tasdiqlashda jami yuboriladigan kodlar
DRAFT_KEEP = timedelta(days=2)
STATUS = {"new": "Ko'rib chiqilmoqda", "approved": "Tasdiqlangan", "rejected": "Rad etilgan"}


# ----------------------------------------------------------------------------- yordamchilar
def norm_phone(s: str | None) -> str:
    """+998XXXXXXXXX ko'rinishiga keltiradi; noto'g'ri bo'lsa ''."""
    d = re.sub(r"\D", "", s or "")
    if len(d) == 9:
        d = "998" + d
    return f"+{d}" if len(d) == 12 and d.startswith("998") else ""


def fmt_phone(p: str) -> str:
    d = re.sub(r"\D", "", p or "")
    return f"+{d[:3]} {d[3:5]} {d[5:8]} {d[8:10]} {d[10:12]}" if len(d) == 12 else (p or "")


def mask_phone(p: str) -> str:
    d = re.sub(r"\D", "", p or "")
    return f"+{d[:3]} {d[3:5]} *** ** {d[10:12]}" if len(d) == 12 else "—"


def clean_tabel(s: str | None) -> str:
    t = re.sub(r"\s+", "", s or "")
    if not re.fullmatch(r"[0-9A-Za-z\-]{2,20}", t):
        raise HTTPException(400, "Tabel raqami 2–20 ta raqam/harfdan iborat bo'lsin")
    return t


_CYR = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюяўқғҳ",
                ["a", "b", "v", "g", "d", "e", "yo", "j", "z", "i", "y", "k", "l", "m", "n", "o", "p", "r", "s", "t", "u",
                 "f", "x", "ts", "ch", "sh", "sh", "", "i", "", "e", "yu", "ya", "o", "q", "g", "h"]))


def _lat(s: str) -> str:
    return "".join(_CYR.get(ch, ch) for ch in (s or "").lower())


def initials(full_name: str) -> str:
    words = [re.sub(r"[^a-z]", "", _lat(w)) for w in (full_name or "").split()]
    return "".join(w[0] for w in words if w)[:3] or "x"


def make_username(db: Session, tabel: str, full_name: str) -> str:
    base = f"{re.sub(r'[^0-9a-z]', '', tabel.lower())}_{initials(full_name)}"[:60]
    name, n = base, 1
    while db.scalar(select(User.id).where(User.username == name)):
        n += 1
        name = f"{base}{n}"
    return name


_PW = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ23456789"


def make_password(n: int = 8) -> str:
    while True:
        pw = "".join(secrets.choice(_PW) for _ in range(n))
        if re.search(r"\d", pw) and re.search(r"[a-z]", pw) and re.search(r"[A-Z]", pw):
            return pw


def _bot_ok(db: Session) -> str:
    bot = db.execute(text("SELECT v FROM kv WHERE k='tg_bot_username'")).scalar() or ""
    if not bot or not db.execute(text("SELECT v FROM kv WHERE k='tg_token'")).scalar():
        raise HTTPException(503, "Telegram bot hali ulanmagan — ro'yxatdan o'tish vaqtincha ishlamaydi")
    return bot


def _dup(db: Session, phone: str = "", tabel: str = "", chat_id: str = "", app_id: int | None = None) -> None:
    """Mavjud xodim yoki ko'rib chiqilayotgan arizada shu telefon / tabel / Telegram bo'lsa — ariza qabul qilinmaydi."""
    if phone:
        digits = re.sub(r"\D", "", phone)
        for (p,) in db.execute(select(User.phone).where(User.phone.is_not(None))):
            if norm_phone(p) and re.sub(r"\D", "", norm_phone(p)) == digits:
                raise HTTPException(400, "Bu telefon raqami bilan xodim tizimda allaqachon ro'yxatdan o'tgan")
        if db.scalar(select(RegApp.id).where(RegApp.status == "new", RegApp.phone == phone, RegApp.id != (app_id or 0))):
            raise HTTPException(400, "Bu telefon raqami bilan ariza allaqachon yuborilgan va ko'rib chiqilmoqda")
    if tabel:
        if db.scalar(select(User.id).where(func.lower(User.tabel) == tabel.lower())):
            raise HTTPException(400, "Bu tabel raqami bilan xodim tizimda allaqachon ro'yxatdan o'tgan")
        if db.scalar(select(RegApp.id).where(RegApp.status == "new", func.lower(RegApp.tabel) == tabel.lower(),
                                             RegApp.id != (app_id or 0))):
            raise HTTPException(400, "Bu tabel raqami bilan ariza allaqachon yuborilgan va ko'rib chiqilmoqda")
    if chat_id:
        u = db.scalar(select(User).where(User.chat_id == chat_id))
        if u:
            raise HTTPException(400, "Bu Telegram akkaunt tizimdagi boshqa xodimga bog'langan")


# ----------------------------------------------------------------------------- ommaviy forma
def meta(db: Session) -> dict:
    ds = [{"id": d.id, "name": d.name} for d in db.scalars(select(District).where(District.active.is_(True)).order_by(District.pos, District.name))]
    bot = db.execute(text("SELECT v FROM kv WHERE k='tg_bot_username'")).scalar() or ""
    return {"districts": ds, "roles": [{"key": k, "title": ROLES[k]["title"]} for k in TUMAN_ROLES],
            "terms": T.public(db), "bot_username": bot}


# ----------------------------------------------------------------------------- tasdiqlash kodi
def _hash(token: str, code: str) -> str:
    return hmac.new(settings.secret_key.encode(), f"reg|{token}|{code}".encode(), hashlib.sha256).hexdigest()


def _new_code(token: str) -> tuple[str, str]:
    code = "".join(secrets.choice("0123456789") for _ in range(CODE_LEN))
    return code, _hash(token, code)


def _code_msg(code: str) -> str:
    return (f"🔐 <b>Tasdiqlash kodi: <code>{code}</code></b>\n\n"
            "Bu kodni ro'yxatdan o'tish formasidagi <b>«Tasdiqlash kodi»</b> katagiga kiriting.\n"
            f"Kod {int(CODE_TTL.total_seconds() // 60)} daqiqa amal qiladi. Kodni hech kimga bermang.")


def _set_code(a: RegApp) -> str:
    code, h = _new_code(a.token)
    a.code_hash, a.code_at, a.code_tries, a.code_sends = h, datetime.now(), 0, (a.code_sends or 0) + 1
    return code


def verify_start(db: Session, phone: str, ip: str) -> dict:
    ph = norm_phone(phone)
    if not ph:
        raise HTTPException(400, "Telefon raqamini to'liq kiriting: +998 XX XXX XX XX")
    bot = _bot_ok(db)
    _dup(db, phone=ph)
    db.execute(delete(RegApp).where(RegApp.status == "draft", RegApp.created_at < datetime.now() - DRAFT_KEEP))
    a = RegApp(token=secrets.token_urlsafe(18), status="draft", phone=ph, ip=(ip or "")[:64], created_at=datetime.now())
    db.add(a)
    db.flush()
    out = {"token": a.token, "bot": bot, "link": f"https://t.me/{bot}?start=reg_{a.token}", "direct": False}
    # Raqami botda avval «Raqamni yuborish» orqali tasdiqlangan bo'lsa — kod darhol shu chatga yuboriladi
    tu = db.execute(text("SELECT chat_id, name, username FROM tg_users WHERE phone=:p AND blocked=0 "
                         "ORDER BY last_seen DESC LIMIT 1"), {"p": ph}).mappings().first()
    if tu:
        code = _set_code(a)
        if not _send(tu["chat_id"], _code_msg(code), reply_markup=REMOVE_KB):
            a.chat_id, a.tg_name, a.tg_username = tu["chat_id"], (tu["name"] or "")[:200], tu["username"]
            a.phone_ok_at, a.tg_phone = datetime.now(), ph
            out["direct"] = True
        else:
            a.code_hash, a.code_at, a.code_sends = None, None, 0
        db.flush()
    return out


def _draft(db: Session, token: str) -> RegApp:
    a = db.scalar(select(RegApp).where(RegApp.token == (token or "")[:40]))
    if not a or a.status != "draft":
        raise HTTPException(404, "Tasdiqlash topilmadi — «Telegramda tasdiqlash» tugmasini qayta bosing")
    return a


def _code_live(a: RegApp) -> bool:
    return bool(a.code_hash and a.code_at and datetime.now() - a.code_at <= CODE_TTL and (a.code_tries or 0) < CODE_TRIES)


def verify_state(db: Session, token: str) -> dict:
    a = _draft(db, token)
    now = datetime.now()
    if a.verified_at:
        st = "ok"
    elif a.mismatch:
        st = "mismatch"
    elif now - a.created_at > TOKEN_TTL:
        st = "expired"
    elif a.phone_ok_at:
        st = "code" if _code_live(a) else "code_expired"
    else:
        st = "opened" if a.chat_id else "wait"
    out = {"state": st, "phone": a.phone, "tg_name": a.tg_name, "tg_username": a.tg_username or "",
           "tg_phone": mask_phone(a.tg_phone) if a.mismatch else ""}
    if st in ("code", "code_expired"):
        age = (now - a.code_at).total_seconds() if a.code_at else 10 ** 6
        out |= {"code_len": CODE_LEN, "resend_in": max(0, int(RESEND_SEC - age)),
                "code_left": max(0, int(CODE_TTL.total_seconds() - age)), "tries_left": max(0, CODE_TRIES - (a.code_tries or 0)),
                "can_resend": (a.code_sends or 0) < MAX_SENDS}
    return out


def check_code(db: Session, token: str, code: str) -> tuple[bool, str]:
    """(to'g'ri, xabar). Noto'g'ri urinish ham saqlanadi — chaqiruvchi commit qiladi."""
    a = _draft(db, token)
    if a.verified_at:
        return True, ""
    if not a.phone_ok_at or datetime.now() - a.created_at > TOKEN_TTL:
        raise HTTPException(400, "Avval botda «📱 Raqamni yuborish» tugmasini bosing")
    if not _code_live(a):
        raise HTTPException(400, "Kodning muddati tugagan yoki urinishlar tugadi — «Kodni qayta yuborish» tugmasini bosing")
    code = re.sub(r"\D", "", code or "")
    if len(code) != CODE_LEN or not hmac.compare_digest(_hash(a.token, code), a.code_hash or ""):
        a.code_tries = (a.code_tries or 0) + 1
        left = CODE_TRIES - a.code_tries
        return False, (f"Kod noto'g'ri. Yana {left} ta urinish qoldi" if left > 0
                       else "Kod noto'g'ri. Urinishlar tugadi — «Kodni qayta yuborish» tugmasini bosing")
    a.verified_at, a.code_hash = datetime.now(), None
    _send(a.chat_id, f"✅ <b>Raqamingiz tasdiqlandi:</b> {fmt_phone(a.phone)}\n\nFormaga qayting, ma'lumotlarni "
                     "tekshirib, arizani yuboring.", reply_markup=REMOVE_KB)
    return True, ""


def resend_code(db: Session, token: str) -> None:
    a = _draft(db, token)
    if a.verified_at:
        raise HTTPException(400, "Raqam allaqachon tasdiqlangan")
    if not a.phone_ok_at or not a.chat_id or datetime.now() - a.created_at > TOKEN_TTL:
        raise HTTPException(400, "Avval botda «📱 Raqamni yuborish» tugmasini bosing")
    if a.code_at and (datetime.now() - a.code_at).total_seconds() < RESEND_SEC:
        wait = int(RESEND_SEC - (datetime.now() - a.code_at).total_seconds()) + 1
        raise HTTPException(429, f"Kodni {wait} soniyadan keyin qayta yuborish mumkin")
    if (a.code_sends or 0) >= MAX_SENDS:
        raise HTTPException(400, "Kod juda ko'p marta yuborildi — raqamni o'zgartirib, qaytadan boshlang")
    code = _set_code(a)
    err = _send(a.chat_id, _code_msg(code), reply_markup=REMOVE_KB)
    if err:
        raise HTTPException(502, "Kodni Telegramga yuborib bo'lmadi — botni bloklamaganingizni tekshiring")


def submit(db: Session, body: dict, ip: str) -> RegApp:
    a = _draft(db, body.get("token", ""))
    if not a.verified_at:
        raise HTTPException(400, "Avval telefon raqamingizni Telegram bot orqali tasdiqlang")
    if norm_phone(body.get("phone")) != a.phone:
        raise HTTPException(400, "Telefon raqami o'zgargan — yangi raqamni qaytadan tasdiqlang")
    name = re.sub(r"\s+", " ", (body.get("full_name") or "").strip())
    if len(name) < 5 or len(name.split()) < 2:
        raise HTTPException(400, "F.I.Sh.ni to'liq kiriting (familiya, ism, otasining ismi)")
    tabel = clean_tabel(body.get("tabel"))
    role = body.get("role")
    if role not in TUMAN_ROLES:
        raise HTTPException(400, "Lavozimni tanlang")
    d = db.get(District, int(body.get("district_id") or 0))
    if not d or not d.active:
        raise HTTPException(400, "Tumanni tanlang")
    cur = T.latest(db)
    if not body.get("agree"):
        raise HTTPException(400, "Foydalanish shartlari bilan tanishib, «Tanishdim» belgisini qo'ying — aks holda ariza qabul qilinmaydi")
    if cur and int(body.get("terms_version") or 0) != cur.version:
        raise HTTPException(409, "Foydalanish shartlari yangilangan — sahifani yangilab, qayta tanishing")
    _dup(db, phone=a.phone, tabel=tabel, chat_id=a.chat_id or "", app_id=a.id)
    a.full_name, a.tabel, a.role, a.district_id = name[:150], tabel, role, d.id
    a.status, a.submitted_at, a.ip = "new", datetime.now(), (ip or a.ip)[:64]
    a.terms_ver = cur.version if cur else 0
    if cur:
        db.add(TermsLog(version=cur.version, app_id=a.id, full_name=a.full_name, place="ariza", ip=a.ip, accepted_at=datetime.now()))
    db.flush()
    _send(a.chat_id, f"📝 <b>Arizangiz qabul qilindi</b> (№{a.id})\n\n{html.escape(a.full_name)}\n{ROLES[role]['title']}, "
                     f"{html.escape(d.name)}\n\nKo'rib chiqilgach, natija shu yerga yuboriladi.")
    return a


# ----------------------------------------------------------------------------- bot
def _send(chat_id: str | None, msg: str, **kw) -> str:
    """Xabar yuboradi; xato bo'lsa matnini qaytaradi ('' — yuborildi)."""
    if not chat_id:
        return "Telegram chat ID yo'q"
    try:
        tg.send_text(chat_id, msg, html_mode=True, **kw)
        return ""
    except tg.TgError as e:
        return str(e)[:290] or "Telegram xatosi"
    except Exception as e:  # noqa: BLE001
        return f"Yuborilmadi: {e}"[:290]


REMOVE_KB = json.dumps({"remove_keyboard": True})


def bot_start(cid: str, frm: dict, token: str) -> None:
    """«/start reg_<token>»: arizani shu Telegram chatga bog'laydi va «Raqamni yuborish» tugmasini ko'rsatadi."""
    name = " ".join(x for x in (frm.get("first_name"), frm.get("last_name")) if x)
    with engine.begin() as c:
        a = c.execute(text("SELECT id, phone, created_at, status, verified_at FROM reg_apps WHERE token=:t"),
                      {"t": token[:40]}).mappings().first()
        if not a or a["status"] != "draft" or datetime.now() - a["created_at"] > TOKEN_TTL:
            _send(cid, "⚠️ Tasdiqlash havolasi eskirgan yoki noto'g'ri.\nRo'yxatdan o'tish formasiga qaytib, "
                       "«Telegramda tasdiqlash» tugmasini qayta bosing.", reply_markup=REMOVE_KB)
            return
        c.execute(text("UPDATE reg_apps SET chat_id=:c, tg_name=:n, tg_username=:u, mismatch=0, tg_phone=NULL, verified_at=NULL, "
                       "phone_ok_at=NULL, code_hash=NULL, code_at=NULL, code_tries=0 WHERE id=:i"),
                  {"c": cid, "n": name[:200], "u": frm.get("username"), "i": a["id"]})
    kb = json.dumps({"keyboard": [[{"text": "📱 Raqamni yuborish", "request_contact": True}]],
                     "resize_keyboard": True, "one_time_keyboard": True})
    _send(cid, "👋 <b>ASKUE ma'lumot — ro'yxatdan o'tish</b>\n\n"
               f"Formada ko'rsatilgan raqam: <b>{mask_phone(a['phone'])}</b>\n\n"
               "Raqamingizni tasdiqlash uchun pastdagi <b>«📱 Raqamni yuborish»</b> tugmasini bosing. "
               "Telegram akkauntingiz shu raqamga ochilgan bo'lishi kerak.", reply_markup=kb)


def bot_contact(cid: str, frm: dict, contact: dict) -> None:
    if contact.get("user_id") != frm.get("id"):
        _send(cid, "⚠️ Faqat o'zingizning raqamingizni «📱 Raqamni yuborish» tugmasi orqali yuboring.")
        return
    ph = norm_phone(contact.get("phone_number"))
    with engine.begin() as c:
        c.execute(text("UPDATE tg_users SET phone=:p WHERE chat_id=:c"), {"p": ph or contact.get("phone_number", "")[:20], "c": cid})
        a = c.execute(text("SELECT id, token, phone, created_at, verified_at FROM reg_apps WHERE chat_id=:c AND status='draft' "
                           "ORDER BY id DESC LIMIT 1"), {"c": cid}).mappings().first()
        code = ""
        if not a or datetime.now() - a["created_at"] > TOKEN_TTL:
            a = None
        elif a["verified_at"]:
            pass
        elif ph and ph == a["phone"]:                    # raqam mos — tasdiqlash kodi yuboriladi
            code, h = _new_code(a["token"])
            c.execute(text("UPDATE reg_apps SET phone_ok_at=:t, mismatch=0, tg_phone=:p, code_hash=:h, code_at=:t, code_tries=0, "
                           "code_sends=code_sends+1 WHERE id=:i"), {"t": datetime.now(), "p": ph, "h": h, "i": a["id"]})
        else:
            c.execute(text("UPDATE reg_apps SET mismatch=1, verified_at=NULL, tg_phone=:p WHERE id=:i"),
                      {"p": ph or contact.get("phone_number", "")[:20], "i": a["id"]})
    if not a:                                             # ariza yo'q — «Raqamni ulashish»: xodimga avtomatik bog'lash
        from .tgbot import on_phone
        on_phone(cid, ph or contact.get("phone_number", "")[:20])
    elif a["verified_at"]:
        _send(cid, "✅ Raqamingiz allaqachon tasdiqlangan. Formaga qayting.", reply_markup=REMOVE_KB)
    elif ph and ph == a["phone"]:
        _send(cid, f"✅ Raqam mos keldi: {fmt_phone(ph)}\n\n" + _code_msg(code), reply_markup=REMOVE_KB)
    else:
        _send(cid, f"❌ <b>Raqam mos kelmadi.</b>\n\nTelegram raqamingiz: {fmt_phone(ph) or '—'}\nFormadagi raqam: "
                   f"{mask_phone(a['phone'])}\n\nFormada o'zingizning (Telegram ochilgan) raqamingizni kiriting va qaytadan tasdiqlang.",
              reply_markup=REMOVE_KB)


# ----------------------------------------------------------------------------- ko'rib chiqish
def _dnames(db: Session) -> dict[int, str]:
    return {i: n for i, n in db.execute(select(District.id, District.name))}


def app_out(a: RegApp, dn: dict[int, str]) -> dict:
    return {"id": a.id, "status": a.status, "status_title": STATUS.get(a.status, a.status), "full_name": a.full_name,
            "tabel": a.tabel, "role": a.role, "role_title": ROLES.get(a.role, {}).get("title", a.role),
            "district_id": a.district_id, "district": dn.get(a.district_id, ""), "phone": a.phone,
            "chat_id": a.chat_id or "", "tg_name": a.tg_name, "tg_username": a.tg_username or "",
            "verified_at": a.verified_at.isoformat() if a.verified_at else None, "terms_ver": a.terms_ver, "ip": a.ip,
            "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
            "reviewed_by": a.reviewed_by, "reviewed_at": a.reviewed_at.isoformat() if a.reviewed_at else None,
            "reason": a.reason, "username": a.username, "user_id": a.user_id, "notify": a.notify, "edits": edits_of(a)}


def edits_of(a: RegApp) -> list[dict]:
    try:
        v = json.loads(a.edits or "[]")
        return v if isinstance(v, list) else []
    except ValueError:
        return []


def edit(db: Session, me: User, aid: int, body: dict) -> tuple[RegApp, list[str]]:
    """Ko'rib chiquvchi arizani tasdiqlashdan oldin to'g'rilaydi: F.I.Sh., tabel, lavozim, tuman.
    Telefon va Telegram o'zgarmaydi (bot tasdiqlagan). Har bir o'zgarish tarixga yoziladi."""
    a = _pending(db, aid)
    name = re.sub(r"\s+", " ", (body.get("full_name") or "").strip())
    if len(name) < 5 or len(name.split()) < 2:
        raise HTTPException(400, "F.I.Sh.ni to'liq kiriting (familiya, ism, otasining ismi)")
    tabel = clean_tabel(body.get("tabel"))
    role = body.get("role") or a.role
    if role not in TUMAN_ROLES:
        raise HTTPException(400, "Lavozim noto'g'ri")
    d = db.get(District, int(body.get("district_id") or a.district_id or 0))
    if not d:
        raise HTTPException(400, "Tuman noto'g'ri")
    dn = _dnames(db)
    ch = []
    if name != a.full_name:
        ch.append(("F.I.Sh.", a.full_name, name[:150]))
    if tabel != a.tabel:
        if tabel.lower() != (a.tabel or "").lower():
            _dup(db, tabel=tabel, app_id=a.id)
        ch.append(("Tabel raqami", a.tabel, tabel))
    if role != a.role:
        ch.append(("Lavozim", ROLES.get(a.role, {}).get("title", a.role), ROLES[role]["title"]))
    if d.id != a.district_id:
        ch.append(("Tuman", dn.get(a.district_id, "—"), d.name))
    if not ch:
        raise HTTPException(400, "O'zgarish yo'q")
    a.full_name, a.tabel, a.role, a.district_id = name[:150], tabel, role, d.id
    hist = edits_of(a)
    hist.append({"at": datetime.now().isoformat(timespec="seconds"), "by": me.username,
                 "changes": [{"field": f, "old": o or "", "new": n or ""} for f, o, n in ch]})
    a.edits = json.dumps(hist[-50:], ensure_ascii=False)
    if ch[0][0] == "F.I.Sh.":                     # tanishish jurnalida ham to'g'ri F.I.Sh. ko'rinsin
        db.execute(update(TermsLog).where(TermsLog.app_id == a.id).values(full_name=a.full_name))
    db.flush()
    return a, [f"{f}: {o or '—'} → {n}" for f, o, n in ch]


def listing(db: Session, status: str = "new", q: str = "", district_id: int | None = None) -> dict:
    cnt = {s: n for s, n in db.execute(select(RegApp.status, func.count()).where(RegApp.status != "draft").group_by(RegApp.status))}
    st = select(RegApp).where(RegApp.status != "draft")
    if status in STATUS:
        st = st.where(RegApp.status == status)
    if district_id:
        st = st.where(RegApp.district_id == district_id)
    if q.strip():
        like = f"%{q.strip()[:60]}%"
        st = st.where(or_(RegApp.full_name.like(like), RegApp.tabel.like(like), RegApp.phone.like(like), RegApp.username.like(like)))
    dn = _dnames(db)
    rows = db.scalars(st.order_by(RegApp.submitted_at.desc(), RegApp.id.desc()).limit(500))
    return {"counts": {s: cnt.get(s, 0) for s in STATUS}, "items": [app_out(a, dn) for a in rows]}


def _pending(db: Session, aid: int) -> RegApp:
    a = db.get(RegApp, aid)
    if not a or a.status == "draft":
        raise HTTPException(404, "Ariza topilmadi")
    if a.status != "new":
        raise HTTPException(400, f"Ariza allaqachon ko'rib chiqilgan ({STATUS.get(a.status)})")
    return a


def approve(db: Session, me: User, aid: int, role: str | None, district_id: int | None, site: str) -> tuple[RegApp, str]:
    """Xodim yaratadi va login/parolni botga yuboradi. Qaytadi: (ariza, parol — faqat bot xabari yetmagan bo'lsa)."""
    a = _pending(db, aid)
    role = role or a.role
    if role not in TUMAN_ROLES:
        raise HTTPException(400, "Lavozim noto'g'ri")
    d = db.get(District, int(district_id or a.district_id or 0))
    if not d:
        raise HTTPException(400, "Tuman noto'g'ri")
    _dup(db, phone=a.phone, tabel=a.tabel, chat_id=a.chat_id or "", app_id=a.id)
    changes = []
    if role != a.role:
        changes.append(f"lavozim: {ROLES[a.role]['title']} → {ROLES[role]['title']}")
    if d.id != a.district_id:
        changes.append(f"tuman: {_dnames(db).get(a.district_id, '—')} → {d.name}")
    pw = make_password(8)
    u = User(username=make_username(db, a.tabel, a.full_name), full_name=a.full_name, password_hash=hash_password(pw),
             role=role, perms=[], phone=a.phone, chat_id=a.chat_id, tabel=a.tabel, must_change_pw=True,
             terms_ver=a.terms_ver or 0, district_mode="selected", is_active=True)
    db.add(u)
    db.flush()
    db.add(UserDistrict(user_id=u.id, district_id=d.id))
    db.execute(update(TermsLog).where(TermsLog.app_id == a.id).values(user_id=u.id, username=u.username))
    a.role, a.district_id = role, d.id
    a.status, a.reviewed_by, a.reviewed_at, a.user_id, a.username = "approved", me.username, datetime.now(), u.id, u.username
    a.reason = "; ".join(changes)[:500]
    msg = ("✅ <b>Arizangiz tasdiqlandi!</b>\n\n"
           f"👤 {html.escape(a.full_name)}\n💼 {ROLES[role]['title']}, {html.escape(d.name)}\n\n"
           f"🔐 Login: <code>{u.username}</code>\n🔑 Parol: <code>{pw}</code>\n"
           + (f"🌐 Kirish: {html.escape(site)}\n" if site else "")
           + "\nBirinchi kirishda parolni o'zingiz biladigan yangisiga almashtirish so'raladi. "
             "Login va parolni hech kimga bermang.")
    err = _send(a.chat_id, msg)
    a.notify = "Login va parol botga yuborildi" if not err else f"Botga yuborilmadi: {err}"
    return a, (pw if err else "")


def reject(db: Session, me: User, aid: int, reason: str, site: str) -> RegApp:
    a = _pending(db, aid)
    reason = (reason or "").strip()
    if len(reason) < 3:
        raise HTTPException(400, "Rad etish sababini yozing")
    a.status, a.reviewed_by, a.reviewed_at, a.reason = "rejected", me.username, datetime.now(), reason[:500]
    err = _send(a.chat_id, "❌ <b>Arizangiz rad etildi.</b>\n\n"
                           f"Sabab: {html.escape(a.reason)}\n\n"
                           "Ma'lumotlarni to'g'rilab, qaytadan ariza berishingiz mumkin"
                           + (f": {html.escape(site)}" if site else "."))
    a.notify = "Natija botga yuborildi" if not err else f"Botga yuborilmadi: {err}"
    return a
