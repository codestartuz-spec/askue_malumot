"""Telegram bot suhbati (shaxsiy chat): /start, menyu tugmalari, raqam bo'yicha xodimga avtomatik bog'lash,
xavfsiz parol tiklash (tasdiq tugmasi + vaqtinchalik parol), profil, yordam; bot buyruqlari va tavsifi.

Ro'yxatdan o'tish (reg_<token>, «Raqamni yuborish») services/reg.py da; bu modul qolgan hammasi uchun."""
import html
import json
from datetime import datetime

from sqlalchemy import text

from ..db import engine, upsert_kv
from ..security import hash_password
from . import telegram as tg

DEFAULT_SITE = "https://askue.elshod.date"

# Pastki menyu (reply keyboard) tugmalari
B_PW, B_PROFILE, B_SITE, B_HELP = "🔑 Parolni tiklash", "👤 Profilim", "🌐 Tizimga kirish", "❓ Yordam"
B_REG, B_PHONE = "📝 Ro'yxatdan o'tish", "📱 Raqamni ulashish"

COMMANDS = [("start", "🏠 Bosh menyu"), ("profil", "👤 Mening profilim"), ("parol", "🔑 Parolni tiklash"),
            ("yordam", "❓ Yordam")]
DESCRIPTION = ("⚡ HET AJ Qashqadaryo — «ASKUE ma'lumot» tizimining rasmiy boti.\n\n"
               "📝 Tuman xodimlari uchun ro'yxatdan o'tish (telefonni tasdiqlash kodi)\n"
               "🔑 Parolni tiklash\n👤 Profil ma'lumotlari\n📣 Tizim xabarlari va ariza natijalari\n\n"
               "Boshlash uchun «Start» tugmasini bosing.")
SHORT = "HET AJ Qashqadaryo • ASKUE ma'lumot: ro'yxatdan o'tish, parolni tiklash va tizim xabarlari."


def site_url() -> str:
    with engine.connect() as c:
        v = c.execute(text("SELECT v FROM kv WHERE k='tg_site_url'")).scalar()
    return (v or DEFAULT_SITE).rstrip("/")


def _https(url: str) -> bool:
    return url.startswith("https://") and "localhost" not in url and "127.0.0.1" not in url


def _kb(rows: list[list]) -> str:
    return json.dumps({"keyboard": [[{"text": t, **({"request_contact": True} if t == B_PHONE else {})} for t in r] for r in rows],
                       "resize_keyboard": True, "is_persistent": True})


MENU_USER = [[B_PROFILE, B_PW], [B_SITE, B_HELP]]
MENU_GUEST = [[B_PHONE], [B_REG, B_SITE], [B_HELP]]


def _links(reg: bool = True) -> str | None:
    url = site_url()
    if not _https(url):
        return None
    row = ([{"text": "📝 Ro'yxatdan o'tish", "url": f"{url}/royxat"}] if reg else []) + [{"text": "🌐 Tizimga kirish", "url": url}]
    return json.dumps({"inline_keyboard": [row]})


def _send(cid: str, msg: str, markup: str | None = None) -> None:
    kw = {"reply_markup": markup} if markup else {}
    try:
        tg.send_text(cid, msg, html_mode=True, **kw)
    except tg.TgError as e:
        if "blocked" in str(e).lower():
            with engine.begin() as c:
                c.execute(text("UPDATE tg_users SET blocked=1 WHERE chat_id=:c"), {"c": cid})
        else:
            raise


def _user(cid: str) -> dict | None:
    with engine.connect() as c:
        return c.execute(text("SELECT id, username, full_name, role, position_id, is_super, phone, last_login, district_mode "
                              "FROM users WHERE chat_id=:i AND is_active=1"), {"i": cid}).mappings().first()


def _role_name(u: dict) -> str:
    from ..db import SessionLocal
    from ..models import User
    from .positions import pos_name
    with SessionLocal() as db:
        x = db.get(User, u["id"])
        return pos_name(db, x) if x else ""


def _districts(uid: int, mode: str | None) -> str:
    if mode != "selected":
        return "Barcha tumanlar"
    with engine.connect() as c:
        names = [r[0] for r in c.execute(text("SELECT d.name FROM user_districts ud JOIN districts d ON d.id=ud.district_id "
                                              "WHERE ud.user_id=:u ORDER BY d.name"), {"u": uid})]
    return ", ".join(names) or "—"


# ----------------------------------------------------------------------------- ekranlar
def start(cid: str, name: str) -> None:
    u = _user(cid)
    if u:
        _send(cid, f"👋 <b>Assalomu alaykum, {html.escape(u['full_name'] or u['username'])}!</b>\n\n"
                   f"🆔 Login: <code>{html.escape(u['username'])}</code>\n💼 Lavozim: {html.escape(_role_name(u))}\n\n"
                   "Quyidagi menyudan foydalaning 👇", _kb(MENU_USER))
        return
    _send(cid, f"👋 <b>Assalomu alaykum{', ' + html.escape(name) if name else ''}!</b>\n\n"
               "⚡ Bu — <b>HET AJ Qashqadaryo «ASKUE ma'lumot»</b> tizimining boti.\n\n"
               "📝 <b>Tuman xodimi bo'lsangiz</b> — saytda ro'yxatdan o'ting, telefoningiz shu bot orqali kod bilan tasdiqlanadi.\n"
               "📱 <b>Tizimda hisobingiz bo'lsa</b> — «Raqamni ulashish» tugmasini bosing: raqamingiz profilingizdagi "
               "raqamga mos kelsa, bot hisobingizga avtomatik bog'lanadi.", _links())
    _send(cid, f"Pastdagi menyudan tanlang 👇\n\n<i>Chat ID: <code>{cid}</code></i>", _kb(MENU_GUEST))


def help_(cid: str) -> None:
    u = _user(cid)
    _send(cid, "❓ <b>Yordam</b>\n\n"
               "🏠 /start — bosh menyu\n👤 /profil — profilingiz\n🔑 /parol — parolni tiklash (vaqtinchalik parol)\n"
               "📱 «Raqamni ulashish» — hisobingizni botga bog'lash\n📝 «Ro'yxatdan o'tish» — tuman xodimlari uchun ariza\n\n"
               "🔒 Login, parol va kodlarni hech kimga bermang. Botni bloklamang — aks holda parolni tiklash va "
               "xabarlar sizga yetib bormaydi.", _kb(MENU_USER if u else MENU_GUEST))


def site(cid: str) -> None:
    url = site_url()
    if _https(url):
        _send(cid, "🌐 Tizimga kirish uchun tugmani bosing:", json.dumps({"inline_keyboard": [[{"text": "🌐 ASKUE ma'lumot", "url": url}]]}))
    else:
        _send(cid, f"🌐 Tizim manzili: {html.escape(url)}")


def register(cid: str) -> None:
    url = site_url()
    if _https(url):
        _send(cid, "📝 Ro'yxatdan o'tish formasini oching. Telefoningizni tasdiqlash kodi shu botga keladi.",
              json.dumps({"inline_keyboard": [[{"text": "📝 Ro'yxatdan o'tish formasi", "url": f"{url}/royxat"}]]}))
    else:
        _send(cid, f"📝 Ro'yxatdan o'tish: {html.escape(url)} — kirish sahifasidagi «Ro'yxatdan o'tish» tugmasi.")


def profile(cid: str) -> None:
    u = _user(cid)
    if not u:
        _send(cid, "👤 Bu Telegram hisob hali tizimdagi xodimga bog'lanmagan.\n\n📱 «Raqamni ulashish» tugmasini bosing — "
                   "raqamingiz profilingizdagi raqamga mos kelsa, avtomatik bog'lanadi.", _kb(MENU_GUEST))
        return
    last = u["last_login"].strftime("%d.%m.%Y %H:%M") if u["last_login"] else "—"
    _send(cid, f"👤 <b>{html.escape(u['full_name'] or u['username'])}</b>\n\n"
               f"🆔 Login: <code>{html.escape(u['username'])}</code>\n💼 Lavozim: {html.escape(_role_name(u))}\n"
               f"📍 Tuman: {html.escape(_districts(u['id'], u['district_mode']))}\n📞 Telefon: {html.escape(u['phone'] or '—')}\n"
               f"🕒 Oxirgi kirish: {last}", _kb(MENU_USER))


def password_ask(cid: str) -> None:
    u = _user(cid)
    if not u:
        _send(cid, "🔑 Parolni tiklash uchun Telegram hisobingiz tizimdagi xodimga bog'langan bo'lishi kerak.\n\n"
                   "📱 «Raqamni ulashish» tugmasini bosing yoki administratorga murojaat qiling.", _kb(MENU_GUEST))
        return
    if u["role"] == "mehmon":
        _send(cid, "🔑 Mehmon hisobining parolini faqat sadmin o'zgartiradi. Administratorga murojaat qiling.", _kb(MENU_USER))
        return
    _send(cid, f"🔑 <b>Parolni tiklash</b>\n\nLogin: <code>{html.escape(u['username'])}</code>\n\n"
               "Yangi vaqtinchalik parol berilsinmi? Eski parol ishlamay qoladi, barcha qurilmalardagi kirishlar "
               "yopiladi. Kirgach, parolni almashtirishingiz so'raladi.",
          json.dumps({"inline_keyboard": [[{"text": "✅ Ha, yangi parol", "callback_data": "pw:yes"},
                                           {"text": "✖️ Bekor qilish", "callback_data": "pw:no"}]]}))


def password_cb(cq: dict) -> None:
    """«Ha, yangi parol» / «Bekor qilish» — faqat shaxsiy chatdagi xabar egasi."""
    from .reg import make_password
    qid, data = cq.get("id"), cq.get("data") or ""
    msg = cq.get("message") or {}
    chat = msg.get("chat") or {}
    cid = str(chat.get("id"))
    ok_chat = chat.get("type") == "private" and str((cq.get("from") or {}).get("id")) == cid
    u = _user(cid) if ok_chat else None
    done = "Bekor qilindi"
    if u and u["role"] == "mehmon":
        u, done = None, "Mehmon parolini faqat sadmin o'zgartiradi"
    if data == "pw:yes" and u:
        pw = make_password()
        with engine.begin() as c:
            c.execute(text("UPDATE users SET password_hash=:h, must_change_pw=1 WHERE id=:i"), {"h": hash_password(pw), "i": u["id"]})
            c.execute(text("UPDATE user_sessions SET revoked=1, reason='Parol Telegram bot orqali tiklandi' "
                           "WHERE user_id=:i AND revoked=0"), {"i": u["id"]})
            c.execute(text("INSERT INTO audit (username,action,detail,kind,device,created_at) VALUES "
                           "(:u,'parol_tiklash','Telegram bot orqali vaqtinchalik parol berildi','amal','Telegram bot',:t)"),
                      {"u": u["username"], "t": datetime.now()})
        done = "Yangi parol yuborildi"
        _send(cid, f"✅ <b>Vaqtinchalik parol</b>\n\n🆔 Login: <code>{html.escape(u['username'])}</code>\n"
                   f"🔑 Parol: <code>{pw}</code>\n\nTizimga kiring — birinchi kirishda o'zingizning yangi parolingizni "
                   "o'rnatasiz. Parolni hech kimga bermang.", _kb(MENU_USER))
    elif data == "pw:yes" and done == "Bekor qilindi":
        done = "Hisob topilmadi"
    try:
        tg.call("answerCallbackQuery", {"callback_query_id": qid, "text": done}, retries=1)
        if msg.get("message_id"):
            tg.call("editMessageText", {"chat_id": cid, "message_id": msg["message_id"], "parse_mode": "HTML",
                                        "text": f"🔑 Parolni tiklash — <b>{done.lower()}</b>"}, retries=1)
    except tg.TgError:
        pass


def on_phone(cid: str, phone: str) -> None:
    """Ro'yxatdan o'tish arizasi yo'q holda «Raqamni ulashish»: raqam xodim profilidagi telefonga to'liq mos kelsa va
    u boshqa Telegram hisobga bog'lanmagan bo'lsa — chat ID avtomatik yoziladi."""
    from .reg import fmt_phone, norm_phone
    if _user(cid):
        _send(cid, f"✅ Raqamingiz saqlandi: {fmt_phone(phone) or html.escape(phone)}. Hisobingiz botga allaqachon bog'langan.",
              _kb(MENU_USER))
        return
    with engine.connect() as c:
        rows = c.execute(text("SELECT id, username, full_name, phone, chat_id FROM users WHERE is_active=1 AND phone IS NOT NULL "
                              "AND phone<>''")).mappings().all()
    hits = [r for r in rows if phone and norm_phone(r["phone"]) == phone]
    if len(hits) == 1 and not hits[0]["chat_id"]:
        u = hits[0]
        with engine.begin() as c:
            if c.execute(text("SELECT 1 FROM users WHERE chat_id=:c"), {"c": cid}).first():
                hits = []
            else:
                c.execute(text("UPDATE users SET chat_id=:c WHERE id=:i AND (chat_id IS NULL OR chat_id='')"), {"c": cid, "i": u["id"]})
                c.execute(text("INSERT INTO audit (username,action,detail,kind,device,created_at) VALUES "
                               "(:u,'telegram_bog','Telegram bot raqam orqali avtomatik bog''landi','amal','Telegram bot',:t)"),
                          {"u": u["username"], "t": datetime.now()})
        if hits:
            _send(cid, f"✅ <b>Hisobingiz botga bog'landi!</b>\n\n👤 {html.escape(u['full_name'] or u['username'])}\n"
                       f"🆔 Login: <code>{html.escape(u['username'])}</code>\n\nEndi parolni shu bot orqali tiklashingiz mumkin.",
                  _kb(MENU_USER))
            return
    if len(hits) == 1:
        _send(cid, "⚠️ Bu raqamli xodim boshqa Telegram hisobga bog'langan. Administratorga murojaat qiling.", _kb(MENU_GUEST))
    elif len(hits) > 1:
        _send(cid, "⚠️ Bu raqam bir nechta xodimda ko'rsatilgan — avtomatik bog'lab bo'lmadi. Administratorga murojaat qiling.",
              _kb(MENU_GUEST))
    else:
        _send(cid, f"📱 Raqamingiz saqlandi: {fmt_phone(phone) or html.escape(phone)}\n\nTizimda bu raqamli xodim topilmadi. "
                   "Tuman xodimi bo'lsangiz — «📝 Ro'yxatdan o'tish» tugmasini bosing: telefonni tasdiqlash kodi endi darhol keladi.",
              _kb(MENU_GUEST))


def handle_text(cid: str, name: str, txt: str) -> bool:
    """Menyu tugmalari va buyruqlar. True — javob berildi."""
    cmd = txt.split()[0].split("@")[0].lower() if txt.startswith("/") else ""
    if cmd in ("/start", "/menu") or txt in ("🏠 Bosh menyu",):
        start(cid, name)
    elif cmd in ("/parol", "/password") or txt == B_PW:
        password_ask(cid)
    elif cmd == "/profil" or txt == B_PROFILE:
        profile(cid)
    elif cmd in ("/yordam", "/help") or txt == B_HELP:
        help_(cid)
    elif cmd == "/id":
        _send(cid, f"🆔 Telegram chat ID: <code>{cid}</code>")
    elif txt == B_SITE:
        site(cid)
    elif txt == B_REG:
        register(cid)
    else:
        help_(cid)
    return True


# ----------------------------------------------------------------------------- bot ko'rinishi
def setup_bot(token: str) -> bool:
    """Menyu tugmasidagi buyruqlar, bot tavsifi va qisqa tavsif (o'zbekcha) — token o'zgarganda bir marta."""
    with engine.connect() as c:
        done = c.execute(text("SELECT v FROM kv WHERE k='tg_setup_ver'")).scalar()
    ver = f"2|{token[-8:]}"
    if done == ver:
        return True
    try:
        tg.call("setMyCommands", {"commands": json.dumps([{"command": k, "description": d} for k, d in COMMANDS])},
                token=token, timeout=15, retries=1)
        tg.call("setMyDescription", {"description": DESCRIPTION}, token=token, timeout=15, retries=1)
        tg.call("setMyShortDescription", {"short_description": SHORT}, token=token, timeout=15, retries=1)
        with engine.begin() as c:
            upsert_kv(c, "tg_setup_ver", ver)
        return True
    except tg.TgError as e:
        print(f"Telegram bot sozlamalari o'rnatilmadi: {e}", flush=True)
        return False
