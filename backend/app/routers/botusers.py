"""Bot foydalanuvchilari (botga /start bosganlar) va bot guruhlari: ro'yxat, o'chirish, guruhlar va a'zolar, guruhlarga
bot orqali shaxsiy xabar yuborish («Tanishdim» va jurnal bilan). Ruxsat: telegram.bot."""
import mimetypes
import re
from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import bindparam, text
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..deps import log, need
from ..models import TgGroup, User
from ..services import posts as P
from ..services import sendjobs
from ..tasks import submit
from .telegram import MAX_FILE, MAX_FILES

router = APIRouter(prefix="/tgbot", tags=["tgbot"])
NEED = need("telegram.bot")


def _iso(v):
    return v.isoformat() if v else None


@router.get("/users")
def users(_: User = Depends(NEED), db: Session = Depends(get_db)):
    links = {r["chat_id"]: r for r in db.execute(text(
        "SELECT chat_id, id, username, full_name, role, is_active FROM users WHERE chat_id IS NOT NULL")).mappings()}
    gm: dict[str, list[int]] = {}
    for gid, cid in db.execute(text("SELECT group_id, chat_id FROM tg_group_members")):
        gm.setdefault(cid, []).append(gid)
    out = []
    for r in db.execute(text("SELECT chat_id, name, username, phone, blocked, first_seen, last_seen FROM tg_users "
                             "ORDER BY last_seen DESC")).mappings():
        u = links.get(r["chat_id"])
        out.append({"chat_id": r["chat_id"], "name": r["name"], "username": r["username"] or "", "phone": r["phone"] or "",
                    "blocked": bool(r["blocked"]), "first_seen": _iso(r["first_seen"]), "last_seen": _iso(r["last_seen"]),
                    "groups": gm.get(r["chat_id"], []),
                    "user": {"id": u["id"], "username": u["username"], "full_name": u["full_name"], "role": u["role"],
                             "is_active": bool(u["is_active"])} if u else None})
    return out


class ChatsIn(BaseModel):
    chat_ids: list[str]


@router.post("/users/delete")
def delete_users(body: ChatsIn, me: User = Depends(NEED), db: Session = Depends(get_db)):
    """Ro'yxatdan o'chiradi (guruhlardan ham). Botga qayta /start bossa — ro'yxatga yana qo'shiladi.
    Xodim profilidagi chat ID'ga tegilmaydi."""
    ids = [c for c in body.chat_ids if re.fullmatch(r"-?\d{1,20}", c or "")]
    if not ids:
        raise HTTPException(400, "Hech kim tanlanmagan")
    p = {"ids": ids}
    db.execute(text("DELETE FROM tg_group_members WHERE chat_id IN :ids").bindparams(bindparam("ids", expanding=True)), p)
    n = db.execute(text("DELETE FROM tg_users WHERE chat_id IN :ids").bindparams(bindparam("ids", expanding=True)), p).rowcount
    log(db, me.username, "bot_foydalanuvchi", f"{n} ta foydalanuvchi ro'yxatdan o'chirildi")
    db.commit()
    return {"deleted": n}


# ----------------------------------------------------------------------------- guruhlar
def _groups(db: Session) -> list[dict]:
    rows = db.execute(text(
        "SELECT g.id, g.name, g.note, g.created_by, g.created_at, COUNT(m.chat_id) AS members, "
        "SUM(CASE WHEN t.blocked=1 THEN 1 ELSE 0 END) AS blocked FROM tg_groups g "
        "LEFT JOIN tg_group_members m ON m.group_id=g.id LEFT JOIN tg_users t ON t.chat_id=m.chat_id "
        "GROUP BY g.id, g.name, g.note, g.created_by, g.created_at ORDER BY g.name")).mappings()
    return [dict(r) | {"created_at": _iso(r["created_at"]), "members": int(r["members"] or 0), "blocked": int(r["blocked"] or 0)}
            for r in rows]


@router.get("/groups")
def groups(_: User = Depends(NEED), db: Session = Depends(get_db)):
    return _groups(db)


class GroupIn(BaseModel):
    name: str
    note: str = ""
    chat_ids: list[str] | None = None


def _clean_name(db: Session, name: str, gid: int | None = None) -> str:
    name = re.sub(r"\s+", " ", (name or "").strip())[:120]
    if len(name) < 2:
        raise HTTPException(400, "Guruh nomini kiriting")
    if db.execute(text("SELECT 1 FROM tg_groups WHERE name=:n AND id<>:i"), {"n": name, "i": gid or 0}).first():
        raise HTTPException(400, "Bunday nomli guruh mavjud")
    return name


def _set_members(db: Session, gid: int, chat_ids: list[str]) -> None:
    known = {c for (c,) in db.execute(text("SELECT chat_id FROM tg_users"))}
    db.execute(text("DELETE FROM tg_group_members WHERE group_id=:g"), {"g": gid})
    now = datetime.now()
    for c in dict.fromkeys(chat_ids):
        if c in known:
            db.execute(text("INSERT INTO tg_group_members (group_id, chat_id, added_at) VALUES (:g,:c,:t)"), {"g": gid, "c": c, "t": now})


@router.post("/groups")
def create_group(body: GroupIn, me: User = Depends(NEED), db: Session = Depends(get_db)):
    g = TgGroup(name=_clean_name(db, body.name), note=body.note.strip()[:300], created_by=me.username, created_at=datetime.now())
    db.add(g)
    db.flush()
    if body.chat_ids:
        _set_members(db, g.id, body.chat_ids)
    log(db, me.username, "bot_guruh", f"Yaratildi: {g.name}")
    db.commit()
    return _groups(db)


@router.put("/groups/{gid}")
def update_group(gid: int, body: GroupIn, me: User = Depends(NEED), db: Session = Depends(get_db)):
    g = db.get(TgGroup, gid)
    if not g:
        raise HTTPException(404, "Guruh topilmadi")
    g.name, g.note = _clean_name(db, body.name, gid), body.note.strip()[:300]
    if body.chat_ids is not None:
        _set_members(db, gid, body.chat_ids)
    log(db, me.username, "bot_guruh", f"O'zgartirildi: {g.name}" + (f" ({len(body.chat_ids)} a'zo)" if body.chat_ids is not None else ""))
    db.commit()
    return _groups(db)


class MembersIn(BaseModel):
    chat_ids: list[str]
    add: bool = True


@router.post("/groups/{gid}/members")
def members(gid: int, body: MembersIn, me: User = Depends(NEED), db: Session = Depends(get_db)):
    g = db.get(TgGroup, gid)
    if not g:
        raise HTTPException(404, "Guruh topilmadi")
    cur = [c for (c,) in db.execute(text("SELECT chat_id FROM tg_group_members WHERE group_id=:g"), {"g": gid})]
    new = cur + body.chat_ids if body.add else [c for c in cur if c not in set(body.chat_ids)]
    _set_members(db, gid, new)
    log(db, me.username, "bot_guruh", f"{g.name}: {'+' if body.add else '-'}{len(body.chat_ids)} a'zo")
    db.commit()
    return _groups(db)


@router.delete("/groups/{gid}")
def delete_group(gid: int, me: User = Depends(NEED), db: Session = Depends(get_db)):
    g = db.get(TgGroup, gid)
    if not g:
        raise HTTPException(404, "Guruh topilmadi")
    db.execute(text("DELETE FROM tg_group_members WHERE group_id=:g"), {"g": gid})
    db.delete(g)
    log(db, me.username, "bot_guruh", f"O'chirildi: {g.name}")
    db.commit()
    return _groups(db)


# ----------------------------------------------------------------------------- yuborish
@router.post("/send")
async def send(chat_ids: str = Form(...), message: str = Form(""), ack: bool = Form(True), files: list[UploadFile] = File(default=[]),
               me: User = Depends(NEED), db: Session = Depends(get_db)):
    """chat_ids — bot guruhlari id'lari (vergul bilan). Har bir a'zoga bot orqali shaxsan yuboriladi."""
    gids = [int(x) for x in chat_ids.split(",") if x.strip().isdigit()]
    files = [f for f in files if f.filename]
    if not message.strip() and not files:
        raise HTTPException(400, "Xabar matnini kiriting yoki fayl tanlang")
    if not gids:
        raise HTTPException(400, "Kamida bitta bot guruhini tanlang")
    if len(files) > MAX_FILES:
        raise HTTPException(400, f"Bir vaqtda {MAX_FILES} tagacha fayl yuborish mumkin")
    blobs = []
    for f in files:
        data = await f.read()
        if len(data) > MAX_FILE:
            raise HTTPException(400, f"«{f.filename}» hajmi 50 MB dan katta (Telegram cheklovi)")
        blobs.append((f.filename, data, f.content_type or mimetypes.guess_type(f.filename)[0] or "application/octet-stream"))
    sendjobs.require_bot(db)
    rows = db.execute(text(
        "SELECT DISTINCT t.chat_id, t.name, t.username FROM tg_group_members m JOIN tg_users t ON t.chat_id=m.chat_id "
        "WHERE m.group_id IN :g ORDER BY t.name").bindparams(bindparam("g", expanding=True)), {"g": gids}).mappings().all()
    gnames = [n for (n,) in db.execute(text("SELECT name FROM tg_groups WHERE id IN :g").bindparams(bindparam("g", expanding=True)), {"g": gids})]
    if not rows:
        raise HTTPException(400, "Tanlangan guruhlarda a'zo yo'q")
    chats = [[r["chat_id"], (r["name"] or "") + (f" (@{r['username']})" if r["username"] else "") or r["chat_id"]] for r in rows]
    job_id = sendjobs.create_job(db, me.username)
    log(db, me.username, "bot_xabar", f"→ {', '.join(gnames)} ({len(chats)} kishi)" + (f", {len(blobs)} ta fayl" if blobs else ""))
    db.commit()
    plain = re.sub(r"<[^>]+>", "", message).strip()
    title = (plain.split("\n")[0][:110] if plain else f"{len(blobs)} ta fayl") + f" → {', '.join(gnames)}"[:120]
    _pid, items = P.create_post("bot", title, message, [b[0] for b in blobs], ack, me.username, chats)
    out = settings.data_dir / "outbox" / str(job_id)
    meta = []
    if blobs:
        out.mkdir(parents=True, exist_ok=True)
        for i, (n, data, mime) in enumerate(blobs):
            (out / str(i)).write_bytes(data)
            meta.append([n, str(out / str(i)), mime])
    submit("tg.message", job_id, chats, message, meta, items, ack)
    return {"id": job_id}


@router.get("/send/{job_id}")
def send_status(job_id: int, _: User = Depends(NEED), db: Session = Depends(get_db)):
    r = db.execute(text("SELECT id, status, progress, log FROM send_jobs WHERE id=:i"), {"i": job_id}).mappings().first()
    if not r:
        raise HTTPException(404, "Topilmadi")
    return dict(r)
