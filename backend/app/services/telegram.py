"""Telegram bot: yuborish va /start, /parol buyruqlari hamda kanal/guruhlarni avtomatik aniqlash (long polling)."""
import html
import json
import re
import threading
import time
import traceback
from datetime import datetime

import requests
from sqlalchemy import text

from ..config import settings
from ..db import engine, upsert_kv
from ..store import acquire_lock, OWNER
from .crypto import decrypt_text


class TgError(Exception):
    pass


_sess = requests.Session()


def _proxies() -> dict | None:
    p = settings.telegram_proxy.strip()
    return {"http": p, "https": p} if p else None


_tok = {"v": "", "at": 0.0}
TOKEN_CACHE_SEC = 20            # har bir yuborishda bazadan o'qib, shifrni ochmaslik uchun


def get_token(fresh: bool = False) -> str:
    if not fresh and time.time() - _tok["at"] < TOKEN_CACHE_SEC:
        return _tok["v"]
    with engine.connect() as c:
        v = decrypt_text(c.execute(text("SELECT v FROM kv WHERE k='tg_token'")).scalar() or "")
    _tok.update(v=v, at=time.time())
    return v


def forget_token() -> None:
    _tok["at"] = 0.0


def call(method: str, params: dict | None = None, files: dict | None = None,
         timeout: int | tuple = (10, 30), token: str | None = None, retries: int = 3) -> dict:
    token = token if token is not None else get_token()
    if not token:
        raise TgError("Telegram bot tokeni kiritilmagan")
    last = None
    for attempt in range(1, retries + 1):
        try:
            r = _sess.post(f"{settings.telegram_api}/bot{token}/{method}", data=params or {}, files=files,
                           timeout=timeout, proxies=_proxies())
            break
        except requests.RequestException as e:
            last = e
            if attempt < retries:
                time.sleep(1.5 * attempt)     # vaqtinchalik uzilish: qayta urinib ko'ramiz
    else:
        name = type(last).__name__
        hint = " (internet yoki proxy sozlamasini tekshiring: TELEGRAM_PROXY)" if "Connection" in name or "Proxy" in name else ""
        raise TgError(f"Telegram'ga ulanib bo'lmadi: {name}{hint}") from last
    try:
        j = r.json()
    except ValueError as e:
        raise TgError(f"Telegram javobi noto'g'ri ({r.status_code})") from e
    if not j.get("ok"):
        retry_after = (j.get("parameters") or {}).get("retry_after")
        if retry_after and retries > 1 and int(retry_after) <= 120:
            time.sleep(int(retry_after) + 1)
            return call(method, params, files, timeout, token, retries - 1)
        raise TgError(j.get("description") or f"Telegram xatosi ({r.status_code})")
    return j["result"]


_ALLOWED = re.compile(r'<(/?)(b|i|u|s|code|pre|a)(?: href="(https?://[^"\s<>]+)")?>')


def clean_html(text_: str) -> str:
    """Faqat xavfsiz teglarga (b, i, u, s, code, pre, a[https]) ruxsat beradi; juft bo'lmagan teglarni to'g'rilaydi."""
    out, pos, stack = [], 0, []
    for m in _ALLOWED.finditer(text_):
        closing, tag, href = m.group(1) == "/", m.group(2), m.group(3)
        out.append(html.escape(text_[pos:m.start()], quote=False))
        pos = m.end()
        if closing:
            if href is None and stack and stack[-1] == tag:
                stack.pop()
                out.append(f"</{tag}>")
            else:
                out.append(html.escape(m.group(0), quote=False))
        elif tag == "a" and not href or tag != "a" and href:
            out.append(html.escape(m.group(0), quote=False))
        else:
            stack.append(tag)
            out.append(m.group(0))
    out.append(html.escape(text_[pos:], quote=False))
    out += [f"</{t}>" for t in reversed(stack)]
    return "".join(out)


def send_text(chat_id: str, msg: str, html_mode: bool = False, **kw) -> dict:
    if html_mode:
        return call("sendMessage", {"chat_id": chat_id, "text": clean_html(msg)[:4096], "parse_mode": "HTML", **kw})
    return call("sendMessage", {"chat_id": chat_id, "text": msg[:4096], **kw})


def send_file(chat_id: str, filename: str, data: bytes, markup: str | None = None, caption: str = "") -> dict:
    """Hisobot fayli — izohsiz (faqat fayl). caption faqat zaxira nusxasi kabi ichki xabarlar uchun."""
    params = {"chat_id": chat_id}
    if caption:
        params["caption"] = caption[:1000]
    if markup:
        params["reply_markup"] = markup
    return call("sendDocument", params, files={"document": (filename, data)}, timeout=(15, 180))


def send_photo(chat_id: str, filename: str, data: bytes, markup: str | None = None) -> dict:
    """Rasm (izohsiz). Telegram rasm o'lchamini qabul qilmasa — fayl (document) sifatida yuboriladi."""
    params = {"chat_id": chat_id}
    if markup:
        params["reply_markup"] = markup
    try:
        return call("sendPhoto", params, files={"photo": (filename, data, "image/png")}, timeout=(15, 180))
    except TgError:
        return send_file(chat_id, filename, data, markup)


def send_album(chat_id: str, items: list[tuple[str, bytes]]) -> dict:
    """2–10 ta rasm — bitta albom (karusel) ko'rinishida, izohsiz. Albom qabul qilinmasa — alohida rasmlar."""
    try:
        arr, fl = [], {}
        for j, (name, data) in enumerate(items):
            arr.append({"type": "photo", "media": f"attach://f{j}"})
            fl[f"f{j}"] = (name, data, "image/png")
        res = call("sendMediaGroup", {"chat_id": chat_id, "media": json.dumps(arr)}, files=fl, timeout=(15, 300))
        return {"message_id": res[0].get("message_id") if isinstance(res, list) and res else None}
    except TgError:
        last = {}
        for name, data in items:
            last = send_photo(chat_id, name, data)
        return last


def _kind(mime: str) -> str:
    return "photo" if mime.startswith("image/") and mime != "image/gif" else "video" if mime.startswith("video/") else "document"


def send_post(chat_id: str, msg: str, files: list[tuple[str, bytes, str]], markup: str | None = None) -> int | None:
    """Matn + rasm/video: bitta fayl bo'lsa sarlavha (caption) bilan, bir nechta bo'lsa albom qilib yuboradi.
    markup (inline tugma) berilsa — u xabarning oxirgi qismiga qo'yiladi. Qaytaradi: tugmali xabar ID'si."""
    msg = clean_html(msg.strip()) if msg.strip() else ""
    mk = {"reply_markup": markup} if markup else {}
    if not files:
        r = call("sendMessage", {"chat_id": chat_id, "text": msg[:4096], "parse_mode": "HTML", **mk}, timeout=(15, 60))
        return r.get("message_id")
    cap_ok = len(msg) <= 1024
    caption = msg if cap_ok else ""
    media = [f for f in files if _kind(f[2]) in ("photo", "video")]
    docs = [f for f in files if _kind(f[2]) == "document"]
    only_one = len(media) == 1 and not docs and cap_ok     # tugma shu yagona xabarga qo'yiladi
    first = True
    mid = None
    if len(media) == 1:
        name, data, mime = media[0]
        k = _kind(mime)
        params = {"chat_id": chat_id, "caption": caption, "parse_mode": "HTML"}
        if only_one:
            params.update(mk)
        if k == "video":
            params["supports_streaming"] = "true"
        r = call("sendPhoto" if k == "photo" else "sendVideo", params, files={k: (name, data, mime)}, timeout=(15, 300))
        mid = r.get("message_id")
        first = False
    elif len(media) > 1:
        for i in range(0, len(media), 10):
            chunk = media[i:i + 10]
            if len(chunk) == 1:
                name, data, mime = chunk[0]
                k = _kind(mime)
                call("sendPhoto" if k == "photo" else "sendVideo", {"chat_id": chat_id}, files={k: (name, data, mime)},
                     timeout=(15, 300))
                continue
            arr, fl = [], {}
            for j, (name, data, mime) in enumerate(chunk):
                item = {"type": _kind(mime), "media": f"attach://f{j}"}
                if first and j == 0 and caption:
                    item.update(caption=caption, parse_mode="HTML")
                arr.append(item)
                fl[f"f{j}"] = (name, data, mime)
            res = call("sendMediaGroup", {"chat_id": chat_id, "media": json.dumps(arr)}, files=fl, timeout=(15, 300))
            if mid is None and isinstance(res, list) and res:
                mid = res[0].get("message_id")
            first = False
    for k, (name, data, mime) in enumerate(docs):
        params = {"chat_id": chat_id}
        if first and k == 0 and caption:
            params.update(caption=caption, parse_mode="HTML")
            first = False
        r = call("sendDocument", params, files={"document": (name, data, mime)}, timeout=(15, 300))
        mid = mid or r.get("message_id")
    if msg and not cap_ok:
        r = call("sendMessage", {"chat_id": chat_id, "text": msg[:4096], "parse_mode": "HTML", **mk}, timeout=(15, 60))
        return r.get("message_id")
    if markup and not only_one:
        # albom yoki hujjatlar: tugma alohida qisqa xabarga qo'yiladi
        r = call("sendMessage", {"chat_id": chat_id, "text": "👆 Yuqoridagi xabar bilan tanishib chiqing.", **mk},
                 timeout=(15, 60))
        return r.get("message_id")
    return mid


def chat_kind(t: str) -> str:
    return {"channel": "kanal", "group": "guruh", "supergroup": "guruh"}.get(t, t)


def upsert_chat(chat: dict, source: str = "auto", active: bool = True) -> None:
    if chat.get("type") not in ("channel", "group", "supergroup"):
        return
    with engine.begin() as c:
        c.execute(text(
            "INSERT INTO tg_chats (chat_id,title,kind,username,source,is_active,created_at) "
            "VALUES (:i,:t,:k,:u,:s,:a,:n) ON DUPLICATE KEY UPDATE title=VALUES(title), kind=VALUES(kind), "
            "username=VALUES(username), is_active=VALUES(is_active)"),
            {"i": str(chat["id"]), "t": (chat.get("title") or "")[:200], "k": chat_kind(chat["type"]),
             "u": chat.get("username"), "s": source, "a": active, "n": datetime.now()})


# ---------------------------------------------------------------- bot buyruqlari
def _handle_message(m: dict) -> None:
    chat = m.get("chat", {})
    cid = str(chat.get("id"))
    txt = (m.get("text") or "").strip()
    if chat.get("type") != "private":
        if chat.get("type") in ("group", "supergroup"):
            upsert_chat(chat)
        return
    frm = m.get("from", {})
    name = " ".join(x for x in (frm.get("first_name"), frm.get("last_name")) if x)
    with engine.begin() as c:
        c.execute(text("INSERT INTO tg_users (chat_id,name,username,last_seen,first_seen,blocked) VALUES (:i,:n,:u,:t,:t,0) "
                       "ON DUPLICATE KEY UPDATE name=VALUES(name), username=VALUES(username), "
                       "last_seen=VALUES(last_seen), blocked=0, first_seen=COALESCE(first_seen, VALUES(first_seen))"),
                  {"i": cid, "n": name[:200], "u": frm.get("username"), "t": datetime.now()})
    cmd = txt.split()[0].split("@")[0].lower() if txt.startswith("/") else ""
    arg = txt.split()[1] if cmd == "/start" and len(txt.split()) > 1 else ""
    if m.get("contact"):                                  # ro'yxatdan o'tish: «Raqamni yuborish» tugmasi
        from .reg import bot_contact
        bot_contact(cid, frm, m["contact"])
        return
    if arg.startswith("reg_"):                            # ro'yxatdan o'tish formasidagi havola
        from .reg import bot_start
        bot_start(cid, frm, arg[4:])
        return
    from .tgbot import handle_text
    if txt:
        handle_text(cid, name, txt)


def _handle_callback(cq: dict) -> None:
    """«Tanishdim» tugmasi: har bir foydalanuvchi bir xabarga bir marta; kim va qachon — jurnalga yoziladi."""
    from .posts import markup
    qid, data = cq.get("id"), cq.get("data") or ""
    if data.startswith("pw:"):                                # parolni tiklash tasdig'i (shaxsiy chat)
        from .tgbot import password_cb
        password_cb(cq)
        return
    if not data.startswith("ack:") or not data[4:].isdigit():
        call("answerCallbackQuery", {"callback_query_id": qid}, retries=1)
        return
    item_id = int(data[4:])
    frm = cq.get("from", {})
    name = " ".join(x for x in (frm.get("first_name"), frm.get("last_name")) if x)
    with engine.begin() as c:
        ok = c.execute(text("SELECT 1 FROM tg_post_items WHERE id=:i"), {"i": item_id}).first()
        if not ok:
            call("answerCallbackQuery", {"callback_query_id": qid, "text": "Xabar jurnalda topilmadi"}, retries=1)
            return
        res = c.execute(text("INSERT IGNORE INTO tg_acks (item_id,tg_user_id,name,username,acked_at) "
                             "VALUES (:i,:u,:n,:un,:t)"),
                        {"i": item_id, "u": frm.get("id"), "n": name[:200], "un": frm.get("username"),
                         "t": datetime.now()})
        new = res.rowcount == 1
        cnt = c.execute(text("SELECT COUNT(*) FROM tg_acks WHERE item_id=:i"), {"i": item_id}).scalar() or 0
    call("answerCallbackQuery", {"callback_query_id": qid,
                                 "text": "✅ Tanishganingiz qayd etildi. Rahmat!" if new
                                 else "Siz allaqachon tanishgansiz ✅"}, retries=1)
    msg = cq.get("message") or {}
    if new and msg.get("message_id") and (msg.get("chat") or {}).get("id") is not None:
        try:
            call("editMessageReplyMarkup", {"chat_id": msg["chat"]["id"], "message_id": msg["message_id"],
                                            "reply_markup": markup(item_id, cnt)}, retries=1)
        except TgError:
            pass


def _handle_update(u: dict) -> None:
    if "callback_query" in u:
        _handle_callback(u["callback_query"])
    elif "message" in u:
        _handle_message(u["message"])
    elif "channel_post" in u:
        upsert_chat(u["channel_post"]["chat"])
    elif "my_chat_member" in u:
        e = u["my_chat_member"]
        status = e.get("new_chat_member", {}).get("status")
        if e["chat"].get("type") in ("channel", "group", "supergroup"):
            upsert_chat(e["chat"], active=status in ("administrator", "member"))


POLL_LOCK_TTL = 40              # qulf: jarayon to'xtasa, boshqasi ko'pi bilan shuncha soniyada davom ettiradi
_pool = None


def _dispatch(u: dict) -> None:
    try:
        _handle_update(u)
    except Exception:  # noqa: BLE001
        traceback.print_exc()


def poll_forever() -> None:
    """Yangilanishlarni oladi (long polling). Bir vaqtda faqat bitta nusxa (yetakchi qulf) — aks holda Telegram 409 beradi.
    Har bir yangilanish kichik oqimlar hovuzida qayta ishlanadi: sekin javob (parol xeshi, Telegram kechikishi)
    keyingi foydalanuvchilarni kuttirmaydi."""
    global _pool
    from concurrent.futures import ThreadPoolExecutor
    _pool = _pool or ThreadPoolExecutor(max_workers=6, thread_name_prefix="tg-upd")
    offset = 0
    last_token = None
    setup_at = 0.0
    while True:
        try:
            if not acquire_lock("tg-poll", POLL_LOCK_TTL, OWNER):
                time.sleep(3)
                continue
            token = get_token(fresh=True)
            if not token:
                time.sleep(5)
                continue
            if token != last_token:
                last_token = token
                try:
                    call("deleteWebhook", token=token, timeout=15)
                except TgError:
                    pass
                setup_at = 0.0
            if setup_at >= 0 and time.time() - setup_at > 600:     # buyruqlar/tavsif; xato bo'lsa 10 daqiqadan keyin qayta
                from .tgbot import setup_bot
                setup_at = -1.0 if setup_bot(token) else time.time()
            updates = call("getUpdates", {"offset": offset, "timeout": 25,
                                          "allowed_updates": '["message","my_chat_member","channel_post","callback_query"]'},
                           timeout=(10, 40), token=token, retries=1)
            with engine.begin() as c:
                upsert_kv(c, "tg_poll_hb", str(int(time.time())))
            for u in updates:
                offset = u["update_id"] + 1
                _pool.submit(_dispatch, u)
        except TgError as e:
            print(f"Telegram: {e}", flush=True)
            time.sleep(3 if "Conflict" in str(e) else 5)
        except Exception:  # noqa: BLE001
            traceback.print_exc()
            time.sleep(5)


def _poll_main() -> None:
    """Alohida jarayon kirish nuqtasi: og'ir ishlar (Excel tahlili, PDF, generatsiya) worker jarayonining GIL'ini
    band qilsa ham bot darhol javob beradi."""
    import signal
    from ..store import get_store, OWNER as me

    def _bye(*_a):
        try:
            s = get_store()
            if s.get("askue:lock:tg-poll") == me:
                s.delete("askue:lock:tg-poll")       # qulf darhol bo'shaydi — yangi jarayon kutmaydi
        finally:
            raise SystemExit(0)
    signal.signal(signal.SIGTERM, _bye)
    poll_forever()


def start_polling() -> None:
    """Botni alohida jarayonda ishga tushiradi va kuzatadi: jarayon to'xtab qolsa, qayta ishga tushiriladi."""
    import multiprocessing as mp
    ctx = mp.get_context("spawn")

    def watch():
        while True:
            p = ctx.Process(target=_poll_main, name="tg-poll", daemon=True)
            p.start()
            p.join()
            print(f"Telegram bot jarayoni to'xtadi (kod {p.exitcode}) — qayta ishga tushirilmoqda", flush=True)
            time.sleep(3)
    threading.Thread(target=watch, daemon=True, name="tg-poll-watch").start()


def refresh_members(max_age_min: int = 0) -> int:
    """Faol kanal/guruhlardagi a'zolar sonini Telegram'dan yangilaydi (max_age_min — shu daqiqadan yangisini o'tkazib yuboradi)."""
    n = 0
    with engine.connect() as c:
        rows = c.execute(text("SELECT id, chat_id, members_at FROM tg_chats WHERE is_active=1")).all()
    for rid, chat_id, at in rows:
        if max_age_min and at and (datetime.now() - at).total_seconds() < max_age_min * 60:
            continue
        try:
            cnt = call("getChatMemberCount", {"chat_id": chat_id}, timeout=15, retries=1)
        except TgError:
            continue
        with engine.begin() as c:
            c.execute(text("UPDATE tg_chats SET members=:m, members_at=:t WHERE id=:i"),
                      {"m": int(cnt), "t": datetime.now(), "i": rid})
        n += 1
    return n


_ref_lock = threading.Lock()


def refresh_members_bg(max_age_min: int = 30) -> None:
    """A'zolar sonini fonda yangilaydi (bir vaqtda bitta; Redis bo'lsa — barcha jarayonlar bo'yicha bitta)."""
    from ..tasks import submit
    if acquire_lock("refresh-members", 60, OWNER + str(time.time())):
        submit("tg.refresh_members", max_age_min)


from ..tasks import task  # noqa: E402


@task("tg.refresh_members")
def _refresh_task(max_age_min: int = 30) -> None:
    if _ref_lock.acquire(blocking=False):
        try:
            refresh_members(max_age_min)
        finally:
            _ref_lock.release()
