from datetime import date, datetime

from sqlalchemy import (JSON, BigInteger, Boolean, Column, Date, DateTime, Float, ForeignKey,
                        Index, Integer, Numeric, SmallInteger, String, Table, Text,
                        UniqueConstraint)
from sqlalchemy import func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from .metrics import ALL_METRICS


class Base(DeclarativeBase):
    pass


def now() -> datetime:
    return datetime.now()


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    full_name: Mapped[str] = mapped_column(String(150), default="")
    password_hash: Mapped[str] = mapped_column(String(120))
    is_super: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    perms: Mapped[list] = mapped_column(JSON, default=list)
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    chat_id: Mapped[str | None] = mapped_column(String(30), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    last_login: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Rol: admin (ruxsatlarni sadmin belgilaydi) | rahbar (hamma ko'rish va yuklab olish) | tuman (biriktirilgan tumanlar)
    role: Mapped[str] = mapped_column(String(10), default="admin", server_default="admin")
    district_mode: Mapped[str] = mapped_column(String(10), default="all", server_default="all")   # all | selected
    tabel: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True)               # tabel raqami
    must_change_pw: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")      # birinchi kirishda parolni almashtirish
    terms_ver: Mapped[int] = mapped_column(Integer, default=0, server_default="0")               # tasdiqlagan shartlar versiyasi
    # Bo'lim xodimi (role="bolim") — qaysi bo'lim lavozimida; Rahbar/Tuman lavozimlari role kaliti bo'yicha topiladi
    position_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    # Alohida istisno (faqat sadmin): lavozim ruxsatiga qo'shimcha / undan olib tashlangan ruxsatlar
    perm_add: Mapped[list | None] = mapped_column(JSON, nullable=True)
    perm_del: Mapped[list | None] = mapped_column(JSON, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)      # Mehmon: shu vaqtdan keyin bloklanadi


class Position(Base):
    """Lavozim va uning umumiy ruxsatlari. kind: system — Rahbar / Tuman rahbari / Tuman muhandisi (key = users.role);
    bolim — sadmin qo'shadigan bo'lim lavozimi (butun viloyat). seen — sadmin oxirgi saqlaganda katalogda bor kodlar
    (qolganlari «Yangi» deb ko'rsatiladi, hech kimga avtomatik berilmaydi)."""
    __tablename__ = "positions"
    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    kind: Mapped[str] = mapped_column(String(10), default="bolim")          # system | bolim
    scope: Mapped[str] = mapped_column(String(10), default="viloyat")       # viloyat | tuman
    perms: Mapped[list] = mapped_column(JSON, default=list)
    seen: Mapped[list] = mapped_column(JSON, default=list)
    note: Mapped[str] = mapped_column(String(300), default="")
    sort: Mapped[int] = mapped_column(Integer, default=100)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    updated_by: Mapped[str] = mapped_column(String(64), default="")


class PermLog(Base):
    """Ruxsatlar jurnali: lavozim va xodim ruxsatlaridagi har bir o'zgarish (kim, qachon, IP, oldin → keyin)."""
    __tablename__ = "perm_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)
    username: Mapped[str] = mapped_column(String(64), default="")
    ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    target: Mapped[str] = mapped_column(String(10))                          # position | user
    target_id: Mapped[int] = mapped_column(Integer, index=True)
    target_name: Mapped[str] = mapped_column(String(160), default="")
    action: Mapped[str] = mapped_column(String(20))                          # create | rename | delete | perms | exception | role | districts
    added: Mapped[list | None] = mapped_column(JSON, nullable=True)
    removed: Mapped[list | None] = mapped_column(JSON, nullable=True)
    before: Mapped[str] = mapped_column(Text, default="")
    after: Mapped[str] = mapped_column(Text, default="")


class District(Base):
    """Yagona tumanlar ro'yxati: barcha bo'limlar (CAS, aktlar, yo'qotishlar, PDF) shu tumanga bog'lanadi."""
    __tablename__ = "districts"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    pos: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class DistrictKey(Base):
    """Tumanning bo'limlardagi kaliti: source = nom (CAS/PDF birlik nomi) | coato (akt kodi) | loss (yo'qotishlar kaliti)."""
    __tablename__ = "district_keys"
    id: Mapped[int] = mapped_column(primary_key=True)
    district_id: Mapped[int] = mapped_column(ForeignKey("districts.id", ondelete="CASCADE"), index=True)
    source: Mapped[str] = mapped_column(String(10))
    key: Mapped[str] = mapped_column(String(160))
    __table_args__ = (UniqueConstraint("source", "key", name="uq_district_key"),)


class UserDistrict(Base):
    """Xodimga biriktirilgan tumanlar (district_mode='selected' bo'lganda amal qiladi)."""
    __tablename__ = "user_districts"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    district_id: Mapped[int] = mapped_column(ForeignKey("districts.id", ondelete="CASCADE"), primary_key=True)


class Esp(Base):
    __tablename__ = "esps"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    code: Mapped[str] = mapped_column(String(20), default="")
    label: Mapped[str] = mapped_column(String(80), default="")
    sort: Mapped[int] = mapped_column(Integer, default=999)


class Brigade(Base):
    __tablename__ = "brigades"
    id: Mapped[int] = mapped_column(primary_key=True)
    esp_id: Mapped[int] = mapped_column(ForeignKey("esps.id"), index=True)
    manager_key: Mapped[str] = mapped_column(String(300))
    number: Mapped[int] = mapped_column(Integer, default=1)
    name: Mapped[str] = mapped_column(String(120))
    source_name: Mapped[str] = mapped_column(String(500), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now,
                                                 server_default=func.now())
    __table_args__ = (UniqueConstraint("esp_id", "manager_key", name="uq_brigade_key"),)


class BrigadeMember(Base):
    __tablename__ = "brigade_members"
    id: Mapped[int] = mapped_column(primary_key=True)
    brigade_id: Mapped[int] = mapped_column(ForeignKey("brigades.id", ondelete="CASCADE"), index=True)
    full_name: Mapped[str] = mapped_column(String(150))
    position: Mapped[str | None] = mapped_column(String(100), nullable=True)
    sort: Mapped[int] = mapped_column(Integer, default=0)


class Tr(Base):
    """Area faylidagi bitta qator: TP (transformator) va unga biriktirilgan konsentrator."""
    __tablename__ = "trs"
    id: Mapped[int] = mapped_column(primary_key=True)
    esp_id: Mapped[int] = mapped_column(ForeignKey("esps.id"))
    tr_code: Mapped[str] = mapped_column(String(24))
    tp_no: Mapped[str] = mapped_column(String(80))
    substation: Mapped[str] = mapped_column(String(150), default="")
    feeder: Mapped[str] = mapped_column(String(150), default="")
    dcu: Mapped[str | None] = mapped_column(String(32), nullable=True)
    file_key: Mapped[str | None] = mapped_column(String(300), nullable=True)
    brigade_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    manual: Mapped[bool] = mapped_column(Boolean, default=False)
    has_dcu: Mapped[bool] = mapped_column(Boolean, default=False)
    attached: Mapped[bool] = mapped_column(Boolean, default=False)
    offline: Mapped[bool] = mapped_column(Boolean, default=False)
    offline3: Mapped[bool] = mapped_column(Boolean, default=False)
    lv: Mapped[int] = mapped_column(SmallInteger, default=0)
    obx_level: Mapped[float | None] = mapped_column(Float, nullable=True)
    state: Mapped[int] = mapped_column(SmallInteger, default=0)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    batch: Mapped[int] = mapped_column(Integer, default=0)
    __table_args__ = (
        UniqueConstraint("esp_id", "tr_code", name="uq_tr"),
        Index("ix_tr_tp", "esp_id", "tp_no"),
        Index("ix_tr_scope", "esp_id", "brigade_id"),
    )


class Meter(Base):
    __tablename__ = "meters"
    meter_no: Mapped[str] = mapped_column(String(24), primary_key=True)
    esp_id: Mapped[int] = mapped_column(Integer)
    tp_no: Mapped[str] = mapped_column(String(80), default="")
    tr_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    brigade_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    account: Mapped[str] = mapped_column(String(24), default="")
    mtype: Mapped[str] = mapped_column(String(24), default="")
    link: Mapped[str] = mapped_column(String(8), default="")
    ctype: Mapped[int] = mapped_column(SmallInteger, default=0)
    status: Mapped[int] = mapped_column(SmallInteger, default=0)
    name: Mapped[str] = mapped_column(String(200), default="")
    address: Mapped[str] = mapped_column(String(250), default="")
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_poll: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bucket: Mapped[int] = mapped_column(SmallInteger, default=0)
    direct: Mapped[bool] = mapped_column(Boolean, default=False)
    batch: Mapped[int] = mapped_column(Integer, default=0)
    __table_args__ = (
        Index("ix_m_scope", "esp_id", "brigade_id", "ctype", "bucket"),
        Index("ix_m_tr", "tr_id"),
        Index("ix_m_geo2", "lat", "lon", "ctype", "bucket", "esp_id", "brigade_id"),
        Index("ix_m_direct", "direct", "lat"),
    )


class Job(Base):
    __tablename__ = "jobs"
    id: Mapped[int] = mapped_column(primary_key=True)
    status: Mapped[str] = mapped_column(String(12), default="queued", index=True)
    progress: Mapped[float] = mapped_column(Float, default=0)
    stage: Mapped[str] = mapped_column(String(200), default="Navbatda")
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    snap_date: Mapped[datetime] = mapped_column(Date)
    area_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    details_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    area_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    details_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    stats: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Audit(Base):
    __tablename__ = "audit"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), default="")
    action: Mapped[str] = mapped_column(String(60))
    detail: Mapped[str] = mapped_column(Text, default="")
    ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)
    # amal — har qanday amal; sahifa — sahifa ochildi; yuklash — fayl yuklab olindi / ochildi
    kind: Mapped[str] = mapped_column(String(10), default="amal", server_default="amal")
    device_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    device: Mapped[str] = mapped_column(String(120), default="", server_default="")


class Device(Base):
    """Ilovadan foydalangan har bir qurilma (brauzer)."""
    __tablename__ = "devices"
    id: Mapped[int] = mapped_column(primary_key=True)
    uid: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(120), default="")
    kind: Mapped[str] = mapped_column(String(20), default="desktop")
    ua: Mapped[str] = mapped_column(String(400), default="")
    ip: Mapped[str] = mapped_column(String(64), default="")
    ua_hash: Mapped[str] = mapped_column(String(32), default="", server_default="", index=True)
    first_seen: Mapped[datetime] = mapped_column(DateTime, default=now)
    last_seen: Mapped[datetime] = mapped_column(DateTime, default=now)
    last_user: Mapped[str] = mapped_column(String(64), default="")
    is_blocked: Mapped[bool] = mapped_column(Boolean, default=False)
    blocked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    blocked_by: Mapped[str] = mapped_column(String(64), default="")


class UserSession(Base):
    """Kirish sessiyasi: bitta loginda faqat bitta faol sessiya bo'ladi."""
    __tablename__ = "user_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    sid: Mapped[str] = mapped_column(String(40), unique=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    username: Mapped[str] = mapped_column(String(64), default="")
    device_id: Mapped[int] = mapped_column(Integer, index=True)
    ip: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    last_seen: Mapped[datetime] = mapped_column(DateTime, default=now)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    reason: Mapped[str] = mapped_column(String(200), default="")


class Kv(Base):
    __tablename__ = "kv"
    k: Mapped[str] = mapped_column(String(60), primary_key=True)
    v: Mapped[str] = mapped_column(String(300), default="")


class TgChat(Base):
    """Bot admin sifatida qo'shilgan kanal / guruhlar."""
    __tablename__ = "tg_chats"
    id: Mapped[int] = mapped_column(primary_key=True)
    chat_id: Mapped[str] = mapped_column(String(30), unique=True)
    title: Mapped[str] = mapped_column(String(200), default="")
    kind: Mapped[str] = mapped_column(String(20), default="")        # channel / group / supergroup
    username: Mapped[str | None] = mapped_column(String(100), nullable=True)
    source: Mapped[str] = mapped_column(String(10), default="auto")  # auto / manual
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    members: Mapped[int | None] = mapped_column(Integer, nullable=True)
    members_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class TgUser(Base):
    """Botga /start bosgan shaxsiy chatlar (chat ID'ni topish uchun)."""
    __tablename__ = "tg_users"
    chat_id: Mapped[str] = mapped_column(String(30), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), default="")
    username: Mapped[str | None] = mapped_column(String(100), nullable=True)
    last_seen: Mapped[datetime] = mapped_column(DateTime, default=now)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)          # «Raqamni ulashish» orqali tasdiqlangan
    blocked: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")   # botni bloklagan (yuborishda aniqlanadi)
    first_seen: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class TgGroup(Base):
    """Bot guruhi: botga /start bosganlardan tuzilgan ro'yxat — xabar har bir a'zoga bot orqali shaxsan yuboriladi."""
    __tablename__ = "tg_groups"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    note: Mapped[str] = mapped_column(String(300), default="")
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class TgGroupMember(Base):
    __tablename__ = "tg_group_members"
    group_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    chat_id: Mapped[str] = mapped_column(String(30), primary_key=True)
    added_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    __table_args__ = (Index("ix_tg_gm_chat", "chat_id"),)


class RegApp(Base):
    """Ro'yxatdan o'tish arizasi (tuman xodimi). draft — telefon Telegram'da tasdiqlanmoqda; new — ko'rib chiqilmoqda;
    approved — xodim yaratildi; rejected — rad etildi."""
    __tablename__ = "reg_apps"
    id: Mapped[int] = mapped_column(primary_key=True)
    token: Mapped[str] = mapped_column(String(40), unique=True)
    status: Mapped[str] = mapped_column(String(10), default="draft", index=True)
    phone: Mapped[str] = mapped_column(String(20), default="")
    chat_id: Mapped[str | None] = mapped_column(String(30), nullable=True)
    tg_phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    tg_name: Mapped[str] = mapped_column(String(200), default="")
    tg_username: Mapped[str | None] = mapped_column(String(100), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)       # kod kiritildi — tasdiqlandi
    mismatch: Mapped[bool] = mapped_column(Boolean, default=False)
    phone_ok_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)       # botda raqam mos keldi, kod yuborildi
    code_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    code_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    code_tries: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    code_sends: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    full_name: Mapped[str] = mapped_column(String(150), default="")
    tabel: Mapped[str] = mapped_column(String(20), default="", index=True)
    role: Mapped[str] = mapped_column(String(10), default="tuman")
    district_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    terms_ver: Mapped[int] = mapped_column(Integer, default=0)
    ip: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reviewed_by: Mapped[str] = mapped_column(String(64), default="")
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reason: Mapped[str] = mapped_column(String(500), default="")
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    username: Mapped[str] = mapped_column(String(64), default="")
    notify: Mapped[str] = mapped_column(String(300), default="")        # natija xabari: yuborildi / xato matni
    edits: Mapped[str | None] = mapped_column(Text, nullable=True)      # ko'rib chiquvchi tahrirlari (JSON ro'yxat)


class TermsVersion(Base):
    """Foydalanish shartlari versiyalari. minor=True — kichik tuzatish (qayta tasdiqlash so'ralmaydi)."""
    __tablename__ = "terms_versions"
    id: Mapped[int] = mapped_column(primary_key=True)
    version: Mapped[int] = mapped_column(Integer, unique=True)
    title: Mapped[str] = mapped_column(String(200), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    minor: Mapped[bool] = mapped_column(Boolean, default=False)
    note: Mapped[str] = mapped_column(String(300), default="")
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class TermsLog(Base):
    """Foydalanish shartlari bilan tanishish jurnali (faqat tuman xodimlari): arizada yoki tizimga kirganda."""
    __tablename__ = "terms_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    version: Mapped[int] = mapped_column(Integer, index=True)
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    app_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    username: Mapped[str] = mapped_column(String(64), default="")
    full_name: Mapped[str] = mapped_column(String(150), default="")
    place: Mapped[str] = mapped_column(String(10), default="kirish")         # ariza | kirish
    ip: Mapped[str] = mapped_column(String(64), default="")
    accepted_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)


class PwReset(Base):
    __tablename__ = "pw_resets"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    code_hash: Mapped[str] = mapped_column(String(64))
    expires: Mapped[datetime] = mapped_column(DateTime)
    tries: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class SendJob(Base):
    """Telegram kanallarga hisobot yuborish jarayoni."""
    __tablename__ = "send_jobs"
    id: Mapped[int] = mapped_column(primary_key=True)
    status: Mapped[str] = mapped_column(String(12), default="running")
    progress: Mapped[float] = mapped_column(Float, default=0)
    log: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class TgPost(Base):
    """Telegramga yuborilgan har bir xabar / hisobot jurnali."""
    __tablename__ = "tg_posts"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(12), default="xabar")        # xabar | hisobot | respublika
    title: Mapped[str] = mapped_column(String(250), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    files: Mapped[list] = mapped_column(JSON, default=list)
    ack: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)


class TgPostItem(Base):
    """Xabarning bitta kanal/guruhdagi nusxasi."""
    __tablename__ = "tg_post_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    post_id: Mapped[int] = mapped_column(Integer, index=True)
    chat_id: Mapped[str] = mapped_column(String(30))
    chat_title: Mapped[str] = mapped_column(String(200), default="")
    message_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    status: Mapped[str] = mapped_column(String(8), default="wait")        # wait | ok | err
    error: Mapped[str] = mapped_column(Text, default="")
    sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class TgAck(Base):
    """«Tanishdim» tugmasini bosganlar. Bir foydalanuvchi bir xabarga faqat bir marta."""
    __tablename__ = "tg_acks"
    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(Integer, index=True)
    tg_user_id: Mapped[int] = mapped_column(BigInteger)
    name: Mapped[str] = mapped_column(String(200), default="")
    username: Mapped[str | None] = mapped_column(String(64), nullable=True)
    acked_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    __table_args__ = (UniqueConstraint("item_id", "tg_user_id", name="uq_ack"),)


# Kunlik snapshot: har kuni (sana, tuman, brigada) kesimidagi jami sonlar.
# brigade_id = 0  ->  biriktirilmagan TP'lar.
snapshots = Table(
    "snapshots", Base.metadata,
    Column("snap_date", Date, primary_key=True),
    Column("esp_id", Integer, primary_key=True),
    Column("brigade_id", Integer, primary_key=True, default=0),
    *[Column(m, Integer, nullable=False, default=0, server_default="0") for m in ALL_METRICS],
)


class RepublicReport(Base):
    """Respublika dinamikasi: har bir yuklangan PDF (oy boshidan shu sanagacha) — viloyat jami qatorlari."""
    __tablename__ = "republic_reports"
    id: Mapped[int] = mapped_column(primary_key=True)
    end_date: Mapped[date] = mapped_column(Date, unique=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    filename: Mapped[str] = mapped_column(String(200), default="")
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    uploaded_by: Mapped[str] = mapped_column(String(64), default="")
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class PdfJob(Base):
    """PDF hisobot yuklash vazifasi (Qashqadaryo / Respublika / AG): fayl serverga olinadi, o'qish orqa fonda bajariladi."""
    __tablename__ = "pdf_jobs"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(16), index=True)
    status: Mapped[str] = mapped_column(String(12), default="queued")     # queued | running | done | error
    progress: Mapped[float] = mapped_column(Float, default=0)
    stage: Mapped[str] = mapped_column(String(200), default="Navbatda")
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    filename: Mapped[str] = mapped_column(String(200), default="")
    path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    pages: Mapped[int] = mapped_column(Integer, default=0)
    replaced: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class NationReport(Base):
    """Respublika dinamikasi (barcha viloyatlar): har bir yuklangan R-Dynamic PDF — «Жами» va 14 viloyat qatori."""
    __tablename__ = "nation_reports"
    id: Mapped[int] = mapped_column(primary_key=True)
    end_date: Mapped[date] = mapped_column(Date, unique=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    filename: Mapped[str] = mapped_column(String(200), default="")
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    uploaded_by: Mapped[str] = mapped_column(String(64), default="")
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class AgReport(Base):
    """AG dinamikasi: har bir yuklangan PDF (boshlang'ich sanadan shu sanagacha) — hududlar kesimidagi jadval."""
    __tablename__ = "ag_reports"
    id: Mapped[int] = mapped_column(primary_key=True)
    end_date: Mapped[date] = mapped_column(Date, unique=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    filename: Mapped[str] = mapped_column(String(200), default="")
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    uploaded_by: Mapped[str] = mapped_column(String(64), default="")
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class AgqReport(Base):
    """AG dinamikasi — Qashqadaryo HETK (tumanlar kesimida): har bir yuklangan PDF. Tuzilishi AgReport bilan bir xil."""
    __tablename__ = "agq_reports"
    id: Mapped[int] = mapped_column(primary_key=True)
    end_date: Mapped[date] = mapped_column(Date, unique=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    filename: Mapped[str] = mapped_column(String(200), default="")
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    uploaded_by: Mapped[str] = mapped_column(String(64), default="")
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class DailyBatch(Base):
    """Kunlik topshiriq: bir kunda yuklangan 5 ta Excel fayl va ulardan tayyorlangan jadvallar (alohida bo'lim)."""
    __tablename__ = "daily_batches"
    id: Mapped[int] = mapped_column(primary_key=True)
    task_date: Mapped[date] = mapped_column(Date, unique=True)
    status: Mapped[str] = mapped_column(String(10), default="queued")    # queued | running | ask | done | error
    progress: Mapped[float] = mapped_column(Float, default=0)
    message: Mapped[str] = mapped_column(String(500), default="")
    files: Mapped[dict] = mapped_column(JSON, default=dict)             # {tur: {name, size}}
    ask: Mapped[list] = mapped_column(JSON, default=list)               # tushunarsiz iste'molchi turlari
    data: Mapped[dict] = mapped_column(JSON, default=dict)              # hisoblangan jadvallar
    counts: Mapped[dict] = mapped_column(JSON, default=dict)            # topshiriq faylidagi qatorlar soni
    uploaded_by: Mapped[str] = mapped_column(String(64), default="")
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class DailySetting(Base):
    """Kunlik topshiriq bo'limining sozlamalari (JSON) — kv (300 belgi) ga sig'maydi, shuning uchun alohida jadval."""
    __tablename__ = "daily_settings"
    k: Mapped[str] = mapped_column(String(60), primary_key=True)
    v: Mapped[str] = mapped_column(Text, default="")


class Backup(Base):
    """Zaxira nusxalar tarixi."""
    __tablename__ = "backups"
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    kind: Mapped[str] = mapped_column(String(10), default="auto")        # auto | manual
    filename: Mapped[str] = mapped_column(String(160), default="")
    size: Mapped[int] = mapped_column(BigInteger, default=0)
    status: Mapped[str] = mapped_column(String(10), default="ok")        # ok | error
    sent: Mapped[bool] = mapped_column(Boolean, default=False)
    note: Mapped[str] = mapped_column(String(400), default="")


class LossMonth(Base):
    """Yo'qotishlar bo'limi (ASKUE ma'lumotlaridan alohida): bir oy — bitta jadval."""
    __tablename__ = "loss_months"
    id: Mapped[int] = mapped_column(primary_key=True)
    period: Mapped[str] = mapped_column(String(7), unique=True)          # 2026-10
    note: Mapped[str] = mapped_column(String(300), default="")
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    updated_by: Mapped[str] = mapped_column(String(64), default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class LossRow(Base):
    """Oyning bitta tuman qatori. Faqat kiritiladigan 5 ta qiymat saqlanadi (1, 2, 4, 7, 8-ustunlar); qolganlari hisoblanadi."""
    __tablename__ = "loss_rows"
    id: Mapped[int] = mapped_column(primary_key=True)
    month_id: Mapped[int] = mapped_column(ForeignKey("loss_months.id", ondelete="CASCADE"), index=True)
    dkey: Mapped[str] = mapped_column(String(20))                        # tuman kaliti (sozlamalardagi)
    name: Mapped[str] = mapped_column(String(120), default="")           # saqlangan paytdagi nomi
    pos: Mapped[int] = mapped_column(Integer, default=0)
    b: Mapped[object] = mapped_column(Numeric(20, 3), default=0)         # 1 — jami iste'mol
    c: Mapped[object] = mapped_column(Numeric(20, 3), default=0)         # 2 — quyosh paneli
    e: Mapped[object] = mapped_column(Numeric(20, 3), default=0)         # 4 — normativ yo'qolish
    h: Mapped[object] = mapped_column(Numeric(20, 3), default=0)         # 7 — aholi
    i: Mapped[object] = mapped_column(Numeric(20, 3), default=0)         # 8 — ulgurji
    __table_args__ = (UniqueConstraint("month_id", "dkey", name="uq_loss_month_dkey"),)


class LossHistory(Base):
    """O'zgarishlar tarixi: oy yaratildi / yangilandi / o'chirildi (eski qiymatlar bilan)."""
    __tablename__ = "loss_history"
    id: Mapped[int] = mapped_column(primary_key=True)
    period: Mapped[str] = mapped_column(String(7), index=True)
    action: Mapped[str] = mapped_column(String(12))                      # create | update | delete
    username: Mapped[str] = mapped_column(String(64), default="")
    at: Mapped[datetime] = mapped_column(DateTime, default=now)
    changes: Mapped[dict] = mapped_column(JSON, default=dict)


class LossSetting(Base):
    """Yo'qotishlar bo'limi sozlamalari (JSON)."""
    __tablename__ = "loss_settings"
    k: Mapped[str] = mapped_column(String(60), primary_key=True)
    v: Mapped[str] = mapped_column(Text, default="")


# ----------------------------------------------------------------------------- Elektron aktlar (ASKUE va Yo'qotishlardan ALOHIDA)
class AktDistrict(Base):
    """Aktlardagi tuman (COATO kodi → nomi). Nomni sozlamalardan o'zgartiriladi."""
    __tablename__ = "akt_districts"
    code: Mapped[str] = mapped_column(String(12), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), default="")
    pos: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class AktUpload(Base):
    """Excel yuklash tarixi: har yuklash — butun ro'yxatning oxirgi holati."""
    __tablename__ = "akt_uploads"
    id: Mapped[int] = mapped_column(primary_key=True)
    filename: Mapped[str] = mapped_column(String(200), default="")
    username: Mapped[str] = mapped_column(String(64), default="")
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    stamp: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)       # fayl ichidagi «Yuklash sanasi»
    n_rows: Mapped[int] = mapped_column(Integer, default=0)
    n_new: Mapped[int] = mapped_column(Integer, default=0)
    n_changed: Mapped[int] = mapped_column(Integer, default=0)
    n_removed: Mapped[int] = mapped_column(Integer, default=0)
    changes: Mapped[dict] = mapped_column(JSON, default=dict)


class AktAct(Base):
    """Bitta elektron akt (seriya raqami bo'yicha yagona). Har yuklashda yangilanadi."""
    __tablename__ = "akt_acts"
    id: Mapped[int] = mapped_column(primary_key=True)
    serial: Mapped[str] = mapped_column(String(60), unique=True)
    coato: Mapped[str] = mapped_column(String(12), index=True)
    abonent: Mapped[str] = mapped_column(String(60), default="")
    firm: Mapped[str] = mapped_column(String(300), default="")
    passport: Mapped[str] = mapped_column(String(60), default="")
    fio: Mapped[str] = mapped_column(String(250), default="")
    turi: Mapped[str] = mapped_column(String(16), default="")
    manba: Mapped[str] = mapped_column(String(40), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    deadline: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    kwt: Mapped[object] = mapped_column(Numeric(20, 3), default=0)
    summa: Mapped[object] = mapped_column(Numeric(20, 2), default=0)
    article: Mapped[str] = mapped_column(String(30), default="", index=True)
    status: Mapped[str] = mapped_column(String(80), default="", index=True)
    billing_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    billing_status: Mapped[str] = mapped_column(String(60), default="")
    note: Mapped[str] = mapped_column(Text, default="")
    address: Mapped[str] = mapped_column(String(400), default="")
    inspector: Mapped[str] = mapped_column(String(250), default="")
    detail: Mapped[str] = mapped_column(Text, default="")
    first_seen: Mapped[datetime] = mapped_column(DateTime, default=now)
    changed_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    __table_args__ = (Index("ix_akt_cts", "coato", "turi", "status"),)


class AktSnapshot(Base):
    """Har yuklashdan keyingi yig'indi (tuman × turi × holat): «o'sha kundagi holat» va solishtirish uchun."""
    __tablename__ = "akt_snapshots"
    id: Mapped[int] = mapped_column(primary_key=True)
    upload_id: Mapped[int] = mapped_column(ForeignKey("akt_uploads.id", ondelete="CASCADE"), index=True)
    snap_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    coato: Mapped[str] = mapped_column(String(12))
    turi: Mapped[str] = mapped_column(String(16), default="")
    status: Mapped[str] = mapped_column(String(80), default="")
    n: Mapped[int] = mapped_column(Integer, default=0)
    summa: Mapped[object] = mapped_column(Numeric(24, 2), default=0)
    kwt: Mapped[object] = mapped_column(Numeric(24, 3), default=0)


class AktUserScope(Base):
    """Xodimning akt tumanlari: yozuv yo'q yoki mode='all' — hamma tuman; 'selected' — faqat codes."""
    __tablename__ = "akt_user_scope"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    mode: Mapped[str] = mapped_column(String(10), default="all")
    codes: Mapped[list] = mapped_column(JSON, default=list)


# ----------------------------------------------------------------------------- Aloqa operatorlari (Online Device Monitoring)
class OpUpload(Base):
    """Yuklangan fayl (bitta fayldagi har bir qurilma turi — alohida yozuv): hisobot vaqti, o'zgarishlar hisoboti."""
    __tablename__ = "op_uploads"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(8), index=True)                 # dcu | meter
    filename: Mapped[str] = mapped_column(String(200), default="")
    username: Mapped[str] = mapped_column(String(64), default="")
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    stamp: Mapped[datetime] = mapped_column(DateTime)                       # hisobot vaqti (fayl nomidan)
    snap_day: Mapped[date] = mapped_column(Date, index=True)
    n_rows: Mapped[int] = mapped_column(Integer, default=0)
    n_new: Mapped[int] = mapped_column(Integer, default=0)
    n_changed: Mapped[int] = mapped_column(Integer, default=0)
    n_removed: Mapped[int] = mapped_column(Integer, default=0)
    changes: Mapped[dict] = mapped_column(JSON, default=dict)


class OpDevice(Base):
    """Joriy holatdagi qurilma (konsentrator yoki hisoblagich), raqami bo'yicha yagona. Har yuklashda yangilanadi."""
    __tablename__ = "op_devices"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(8))
    devno: Mapped[str] = mapped_column(String(40))
    esp: Mapped[str] = mapped_column(String(80), default="")
    esp_key: Mapped[str] = mapped_column(String(80), default="")
    sub: Mapped[str] = mapped_column(String(150), default="")
    feeder: Mapped[str] = mapped_column(String(150), default="")
    tr: Mapped[str] = mapped_column(String(60), default="")
    online: Mapped[bool] = mapped_column(Boolean, default=False)
    seen_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)   # oxirgi online/offline vaqti
    oper: Mapped[str] = mapped_column(String(12), default="Nomolum")
    ip: Mapped[str] = mapped_column(String(60), default="")
    port: Mapped[str] = mapped_column(String(12), default="")
    sim: Mapped[str] = mapped_column(String(60), default="")
    mgr: Mapped[str] = mapped_column(String(300), default="")
    first_seen: Mapped[datetime] = mapped_column(DateTime, default=now)
    changed_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    __table_args__ = (UniqueConstraint("kind", "devno", name="uq_op_dev"), Index("ix_op_dev_esp", "kind", "esp_key"))


class OpSnapshot(Base):
    """Har yuklashdan keyingi yig'indi (hudud bo'yicha): arxiv va sanalar bo'yicha solishtirish uchun."""
    __tablename__ = "op_snapshots"
    id: Mapped[int] = mapped_column(primary_key=True)
    upload_id: Mapped[int] = mapped_column(ForeignKey("op_uploads.id", ondelete="CASCADE"), index=True)
    esp_key: Mapped[str] = mapped_column(String(80))
    esp: Mapped[str] = mapped_column(String(80), default="")
    j: Mapped[int] = mapped_column(Integer, default=0)       # jami
    on: Mapped[int] = mapped_column(Integer, default=0)      # online
    off: Mapped[int] = mapped_column(Integer, default=0)     # offline jami (bugun offline bo'lganlar ham)
    b1: Mapped[int] = mapped_column(Integer, default=0)      # 1-30 kun
    b2: Mapped[int] = mapped_column(Integer, default=0)      # 31-90 kun
    b3: Mapped[int] = mapped_column(Integer, default=0)      # 90 kundan ortiq
    uc: Mapped[int] = mapped_column(Integer, default=0)      # Ucell
    bl: Mapped[int] = mapped_column(Integer, default=0)      # Beeline
    mo: Mapped[int] = mapped_column(Integer, default=0)      # Mobi UZ (UMS)
    uz: Mapped[int] = mapped_column(Integer, default=0)      # Uzmobile
    nm: Mapped[int] = mapped_column(Integer, default=0)      # nomalum


# ----------------------------------------------------------------------------- Generatsiya (xom CAS hisobotlaridan Area/Details tayyorlash)
class GenRun(Base):
    """Bitta sana uchun generatsiya «ishi»: 1) fayllar yuklanadi, 2) generatsiya, 3) bazaga qo'llash (Job orqali)."""
    __tablename__ = "gen_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    snap_date: Mapped[date] = mapped_column(Date, index=True)
    opts: Mapped[dict] = mapped_column(JSON, default=dict)                  # {only: None|details|area, excel: bool}
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    gen_state: Mapped[str] = mapped_column(String(10), default="none", index=True)   # none|queued|running|done|error
    progress: Mapped[float] = mapped_column(Float, default=0)
    stage: Mapped[str] = mapped_column(String(200), default="")
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancel: Mapped[bool] = mapped_column(Boolean, default=False)
    gen_started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    gen_finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)     # natija shu vaqtdan keyin o'chiriladi
    out_ready: Mapped[bool] = mapped_column(Boolean, default=False)         # natija fayllari serverda bor
    raw_deleted: Mapped[bool] = mapped_column(Boolean, default=False)       # xom fayllar o'chirilgan
    stats: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    apply_job_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class GenFile(Base):
    """Ishga yuklangan xom hisobot fayli (bo'laklab yuklanadi, yig'ilgach tekshiriladi)."""
    __tablename__ = "gen_files"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("gen_runs.id", ondelete="CASCADE"), index=True)
    slot: Mapped[str] = mapped_column(String(12))                           # archive|metering|direct|nometer|area|comm|online
    name: Mapped[str] = mapped_column(String(200))
    size: Mapped[int] = mapped_column(BigInteger, default=0)
    chunk_size: Mapped[int] = mapped_column(Integer, default=0)
    chunks: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(10), default="uploading")    # uploading|checking|ok|error|deleted
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    warn: Mapped[str | None] = mapped_column(Text, nullable=True)
    info: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    stored: Mapped[str | None] = mapped_column(String(300), nullable=True)  # data_dir ga nisbatan yo'l
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


# ----------------------------------------------------------------------------- Zayavkalar (SIM kartalar) bo'limi
# Mustaqil bo'lim: boshqa bo'limlar (Aloqa operatorlari — op_*) jadvallariga tegmaydi. Tuman — districts.id (FK emas:
# tuman o'chirilsa ham tarix saqlanadi, nomi district_name da qoladi).
class ZvRequest(Base):
    """Tuman zayavkasi (sarlavha): bir zayavkada 4 tagacha operator — qatorlari zv_req_lines da. Markaz zayavkani faqat
    to'liq beradi (qisman berish yo'q) va hisob varaq faktura avtomatik shakllanadi; tuman imzolangan fakturani yuklaydi.
    qty/issued — jami; oper — eski (v1) yozuvlar uchun, yangilarida bo'sh."""
    __tablename__ = "zv_requests"
    id: Mapped[int] = mapped_column(primary_key=True)
    district_id: Mapped[int] = mapped_column(Integer, index=True)
    district_name: Mapped[str] = mapped_column(String(80), default="")
    oper: Mapped[str] = mapped_column(String(10), default="")
    qty: Mapped[int] = mapped_column(Integer)                           # jami so'ralgan (qatorlar yig'indisi)
    issued: Mapped[int] = mapped_column(Integer, default=0)             # jami berilgan SIMlar soni
    status: Mapped[str] = mapped_column(String(10), default="new")      # new|sign|done|cancel
    note: Mapped[str] = mapped_column(String(500), default="")
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    closed_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    close_reason: Mapped[str | None] = mapped_column(String(300), nullable=True)
    # berish va hisob varaq faktura
    issued_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    issued_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    giver_name: Mapped[str | None] = mapped_column(String(150), nullable=True)      # berib yuborgan (F.I.Sh.)
    taker_name: Mapped[str | None] = mapped_column(String(150), nullable=True)      # olib ketgan — zayavka bergan (F.I.Sh.)
    faktura_no: Mapped[int | None] = mapped_column(Integer, nullable=True, unique=True)
    faktura_path: Mapped[str | None] = mapped_column(String(300), nullable=True)    # data_dir ga nisbatan
    # tuman imzolab yuklagan faktura (PDF)
    signed_path: Mapped[str | None] = mapped_column(String(300), nullable=True)
    signed_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    signed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    __table_args__ = (Index("ix_zv_req_st", "status", "district_id", "oper"),)


class ZvReqLine(Base):
    """Zayavka qatori: operator va soni. orig_qty — tuman so'ragan son (markaz kamaytirsa qty kichrayadi)."""
    __tablename__ = "zv_req_lines"
    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(Integer, index=True)
    oper: Mapped[str] = mapped_column(String(10))
    qty: Mapped[int] = mapped_column(Integer, default=0)
    orig_qty: Mapped[int] = mapped_column(Integer, default=0)
    issued: Mapped[int] = mapped_column(Integer, default=0)
    __table_args__ = (UniqueConstraint("request_id", "oper", name="uq_zv_line"),)


class ZvSetting(Base):
    """Zayavkalar bo'limi sozlamalari (faktura matnlari, rahbar, raqamlash boshlanishi)."""
    __tablename__ = "zv_settings"
    k: Mapped[str] = mapped_column(String(40), primary_key=True)
    v: Mapped[str] = mapped_column(Text)


class ZvReceipt(Base):
    """Markaziy omborga kirim: operatordan olingan SIMlar partiyasi."""
    __tablename__ = "zv_receipts"
    id: Mapped[int] = mapped_column(primary_key=True)
    oper: Mapped[str] = mapped_column(String(10))
    doc_no: Mapped[str] = mapped_column(String(60), default="")
    doc_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    qty: Mapped[int] = mapped_column(Integer, default=0)
    note: Mapped[str] = mapped_column(String(300), default="")
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class ZvSim(Base):
    """Bitta SIM karta (ICCID — kartadagi shtrix-kod ostidagi raqam). device_no faqat o'rnatilgan holatda to'ldiriladi
    (yagona: bitta qurilmada bitta faol SIM); oxirgi qurilma last_device da qoladi."""
    __tablename__ = "zv_sims"
    id: Mapped[int] = mapped_column(primary_key=True)
    iccid: Mapped[str] = mapped_column(String(22), unique=True)
    oper: Mapped[str] = mapped_column(String(10))
    receipt_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(10), default="stock")    # stock|issued|installed|broken|lost|blocked
    district_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    request_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    issued_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    issued_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    device_no: Mapped[str | None] = mapped_column(String(12), nullable=True, unique=True)
    last_device: Mapped[str | None] = mapped_column(String(12), nullable=True, index=True)
    installed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    installed_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # Tuman xabari (buzilgan / yo'qolgan) — markaz tasdiqlaguncha holat o'zgarmaydi
    report_kind: Mapped[str | None] = mapped_column(String(8), nullable=True)      # broken|lost
    report_note: Mapped[str | None] = mapped_column(String(300), nullable=True)
    report_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    report_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    # CAS tekshiruvi (oxirgi yuklangan CAS fayllari bo'yicha): on|off|none (CAS'da yo'q) | NULL (tekshirilmagan / tegishli emas)
    cas_state: Mapped[str | None] = mapped_column(String(4), nullable=True)
    cas_warn: Mapped[str | None] = mapped_column(String(40), nullable=True)       # ogohlantirish kodlari, vergul bilan: dist,dev,busy
    cas_note: Mapped[str | None] = mapped_column(String(300), nullable=True)
    __table_args__ = (Index("ix_zv_sim_scope", "status", "district_id", "oper"), Index("ix_zv_sim_cas", "cas_state"))


class ZvEvent(Base):
    """SIM tarixi: har bir amal kim va qachon bajargani bilan."""
    __tablename__ = "zv_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    sim_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    iccid: Mapped[str] = mapped_column(String(22), index=True)
    action: Mapped[str] = mapped_column(String(12))
    from_status: Mapped[str | None] = mapped_column(String(10), nullable=True)
    to_status: Mapped[str | None] = mapped_column(String(10), nullable=True)
    district_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    request_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    device_no: Mapped[str | None] = mapped_column(String(12), nullable=True)
    username: Mapped[str] = mapped_column(String(64), default="")
    at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)
    note: Mapped[str] = mapped_column(String(300), default="")



class ZvCasUpload(Base):
    """Zayavkalar → CAS tekshiruvi: yuklangan CAS «Online Device Monitoring» fayli (konsentrator yoki hisoblagich).
    Aloqa operatorlari bo'limidan mustaqil. Har tur bo'yicha eng oxirgi (fayl nomidagi vaqt) fayl amalda."""
    __tablename__ = "zv_cas_uploads"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(6))                        # dcu|meter
    filename: Mapped[str] = mapped_column(String(200), default="")
    stamp: Mapped[datetime] = mapped_column(DateTime)                   # fayl holati vaqti (nomidan)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    username: Mapped[str] = mapped_column(String(64), default="")
    n_rows: Mapped[int] = mapped_column(Integer, default=0)
    n_sim: Mapped[int] = mapped_column(Integer, default=0)              # ICCID ko'rsatilgan qurilmalar
    n_auto: Mapped[int] = mapped_column(Integer, default=0)             # avtomatik o'rnatilgan SIMlar
    n_warn: Mapped[int] = mapped_column(Integer, default=0)             # ogohlantirishli SIMlar (tekshiruvdan keyin)


class ZvCasDevice(Base):
    """Oxirgi CAS faylidagi qurilma: konsentrator (tuman, podstansiya, fider, TP, ICCID) yoki GPRS hisoblagich (tuman,
    hisob raqami). Har yangi yuklashda shu turdagi yozuvlar to'liq almashtiriladi."""
    __tablename__ = "zv_cas_devices"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(6))
    devno: Mapped[str] = mapped_column(String(12))
    esp: Mapped[str] = mapped_column(String(80), default="")
    district_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sub: Mapped[str] = mapped_column(String(150), default="")
    feeder: Mapped[str] = mapped_column(String(150), default="")
    tr: Mapped[str] = mapped_column(String(60), default="")
    online: Mapped[bool] = mapped_column(Boolean, default=False)
    seen_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    iccid: Mapped[str | None] = mapped_column(String(22), nullable=True, index=True)
    account: Mapped[str] = mapped_column(String(40), default="")
    __table_args__ = (UniqueConstraint("kind", "devno", name="uq_zv_cas_dev"), Index("ix_zv_cas_devno", "devno"))


class DynListFile(Base):
    """Dinamika nomma-nom ro'yxati (tur bo'yicha oxirgi yuklangan fayl): sana, nom, qatorlar soni va tumanlar bo'yicha hisob."""
    __tablename__ = "dyn_list_files"
    kind: Mapped[str] = mapped_column(String(16), primary_key=True)
    list_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    filename: Mapped[str] = mapped_column(String(200), default="")
    rows_total: Mapped[int] = mapped_column(Integer, default=0)       # fayldagi barcha qatorlar (respublika)
    rows: Mapped[int] = mapped_column(Integer, default=0)             # saqlangan (Qashqadaryo) qatorlar
    counts: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # {tuman: {"_": jami, bayroq: soni}}
    uploaded_by: Mapped[str] = mapped_column(String(64), default="")
    uploaded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class DynListRow(Base):
    """Nomma-nom ro'yxat qatori (faqat Qashqadaryo). data — tur ustunlari tartibidagi qiymatlar; flags — jadval ustunlari bayrog'i."""
    __tablename__ = "dyn_list_rows"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(16))
    tuman: Mapped[str] = mapped_column(String(40), default="")
    flags: Mapped[int] = mapped_column(Integer, default=0)
    data: Mapped[list] = mapped_column(JSON, default=list)
    q: Mapped[str] = mapped_column(String(255), default="")
    __table_args__ = (Index("ix_dyn_list_kt", "kind", "tuman"),)
