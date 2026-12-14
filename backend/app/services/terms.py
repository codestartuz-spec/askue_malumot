"""Foydalanish shartlari: versiyalar, tuman xodimlaridan tasdiq talab qilish va tanishish jurnali.

Matn oddiy belgilash bilan yoziladi: «## » — sarlavha, «- » — ro'yxat, **qalin**. Har saqlash yangi versiya;
«kichik tuzatish» (minor) — matn yangilanadi, lekin qayta tasdiqlash so'ralmaydi."""
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import TermsLog, TermsVersion, User
from ..perms import is_guest, is_tuman

DEFAULT_TITLE = "«ASKUE ma'lumot» axborot tizimidan foydalanish shartlari"
DEFAULT_BODY = """## 1. Umumiy qoidalar
- Ushbu shartlar «ASKUE ma'lumot» axborot tizimidan (keyingi o'rinlarda — Tizim) foydalanish tartibini belgilaydi.
- Tizim hududiy filial va tuman elektr tarmoqlari xodimlarining xizmat vazifalarini bajarishi uchun mo'ljallangan.
- Ro'yxatdan o'tish arizasini yuborish va tizimga kirish orqali xodim ushbu shartlarga to'liq rozi bo'ladi.
- Tizimdan faqat xizmat maqsadida, ish vazifalari doirasida foydalaniladi.

## 2. Ro'yxatdan o'tish
- Ariza faqat o'zingiz nomingizdan, haqiqiy F.I.Sh., tabel raqami, lavozim va tuman ko'rsatilgan holda beriladi.
- Telefon raqami o'zingizga tegishli bo'lishi va Telegram bot orqali tasdiqlanishi shart.
- Ariza ma'sul xodim tomonidan ko'rib chiqiladi; tasdiqlansa yoki rad etilsa, natija Telegram bot orqali yuboriladi.
- Noto'g'ri yoki boshqa shaxs ma'lumotlari bilan berilgan ariza rad etiladi, aniqlangan hisob esa bloklanadi.

## 3. Login va parol xavfsizligi
- Login va parol shaxsiy hisoblanadi: ularni boshqa shaxsga berish, birgalikda foydalanish **qat'iyan man etiladi**.
- Birinchi kirishda bot orqali berilgan parolni darhol o'zingiz biladigan yangi parolga almashtiring.
- Parol kamida 8 belgidan iborat bo'lsin, uni yozib qo'ymang va boshqa tizimlarda takrorlamang.
- Hisobingizdan boshqa shaxs foydalanganini sezsangiz, zudlik bilan parolni almashtiring va ma'sul xodimga xabar bering.
- Bir hisobga bir vaqtda faqat bitta qurilmadan kirish mumkin; boshqa qurilmadan kirilsa, oldingi seans tugatiladi.
- Hisobingiz orqali bajarilgan barcha harakatlar uchun o'zingiz javobgarsiz.

## 4. Ma'lumotlar maxfiyligi
- Tizimdagi ma'lumotlar (hisoblagichlar, iste'molchilar, aktlar, yo'qotishlar, SIM kartalar, hisobotlar va boshqalar) xizmat ma'lumoti hisoblanadi.
- Ma'lumotlarni, ulardan olingan Excel/PDF fayllar va ekran rasmlarini uchinchi shaxslarga, ijtimoiy tarmoqlar va ochiq chatlarga tarqatish **man etiladi**.
- Yuklab olingan fayllar faqat xizmat maqsadida ishlatiladi va ish tugagach ishonchli joyda saqlanadi yoki o'chiriladi.
- Iste'molchilarning shaxsiy ma'lumotlaridan faqat qonunchilik va ichki tartib doirasida foydalaniladi.

## 5. Ruxsat etilgan foydalanish
- Xodim faqat o'ziga berilgan bo'lim va tuman(lar) ma'lumotlarini ko'radi va ishlatadi.
- Tizimga kiritiladigan ma'lumotlar (zayavka, SIM karta o'rnatish, qurilma raqami va h.k.) to'g'ri, o'z vaqtida va to'liq kiritilishi shart.
- Xatolik aniqlansa, uni darhol tuzatish yoki ma'sul xodimga xabar berish lozim.

## 6. Taqiqlanadi
- Boshqa xodim hisobidan foydalanish yoki o'z hisobini boshqaga berish.
- Tizim himoyasini chetlab o'tishga, ruxsat berilmagan ma'lumotlarga kirishga urinish.
- Ataylab noto'g'ri, soxta yoki chalg'ituvchi ma'lumot kiritish.
- Tizim ishlashiga xalaqit beradigan harakatlar (avtomatlashtirilgan so'rovlar, zararli fayllar yuklash va h.k.).
- Ma'lumotlarni shaxsiy yoki tijorat maqsadida ishlatish.

## 7. Telegram bot
- Bot parolni tiklash, ro'yxatdan o'tish natijasi va xizmat xabarlarini yuborish uchun ishlatiladi.
- Botni bloklamang: aks holda parolni tiklash va muhim xabarlar sizga yetib bormaydi.
- Bot orqali kelgan login, parol va kodlarni hech kimga bermang.

## 8. Shaxsiy ma'lumotlar va jurnal
- Ro'yxatdan o'tishda F.I.Sh., tabel raqami, lavozim, tuman, telefon raqami va Telegram ma'lumotlari saqlanadi.
- Tizimga kirishlar, bajarilgan amallar, qurilma va IP manzil harakatlar jurnaliga yoziladi.
- Shartlar bilan tanishgan vaqtingiz, versiyasi va IP manzilingiz jurnalda saqlanadi.
- Bu ma'lumotlar faqat tizim xavfsizligi va xizmat nazorati uchun ishlatiladi.

## 9. Javobgarlik
- Shartlar buzilganda hisob vaqtincha yoki butunlay bloklanadi.
- Xizmat ma'lumotlarini tarqatish va boshqa qoidabuzarliklar uchun xodim ichki tartib va amaldagi qonunchilikka muvofiq javobgar bo'ladi.

## 10. Shartlarning o'zgarishi
- Shartlar yangilanishi mumkin. Yangi versiya e'lon qilinganda tizimga kirishda u bilan qayta tanishib, tasdiqlash talab qilinadi.
- Yangi versiya tasdiqlanmaguncha tizimdan foydalanish to'xtatib turiladi."""


def latest(db: Session) -> TermsVersion | None:
    return db.scalar(select(TermsVersion).order_by(TermsVersion.version.desc()).limit(1))


def required_ver(db: Session) -> int:
    """Tuman xodimlari tasdiqlashi shart bo'lgan versiya (oxirgi «kichik tuzatish» bo'lmagan versiya); 0 — shartlar yo'q."""
    return db.scalar(select(func.max(TermsVersion.version)).where(TermsVersion.minor.is_(False))) or 0


def pending(db: Session, user: User) -> bool:
    return (is_tuman(user) or is_guest(user)) and (user.terms_ver or 0) < required_ver(db)


def out(t: TermsVersion | None) -> dict | None:
    if not t:
        return None
    return {"version": t.version, "title": t.title, "body": t.body, "minor": t.minor, "note": t.note,
            "created_by": t.created_by, "created_at": t.created_at.isoformat()}


def public(db: Session) -> dict | None:
    t = latest(db)
    return out(t) if t else None


def save(db: Session, user: User, title: str, body: str, minor: bool, note: str) -> TermsVersion:
    title, body = (title or "").strip()[:200], (body or "").strip()
    if len(body) < 50:
        raise HTTPException(400, "Shartlar matni juda qisqa")
    if len(body) > 60000:
        raise HTTPException(400, "Shartlar matni juda uzun (60 000 belgigacha)")
    cur = latest(db)
    if minor and not cur:
        raise HTTPException(400, "Birinchi versiya «kichik tuzatish» bo'la olmaydi")
    if cur and cur.body == body and cur.title == title:
        raise HTTPException(400, "Matn o'zgarmagan")
    t = TermsVersion(version=(cur.version if cur else 0) + 1, title=title or DEFAULT_TITLE, body=body, minor=bool(minor),
                     note=(note or "").strip()[:300], created_by=user.username, created_at=datetime.now())
    db.add(t)
    db.flush()
    return t


def accept(db: Session, user: User, version: int, ip: str, place: str = "kirish") -> None:
    req = required_ver(db)
    cur = latest(db)
    if not cur or version != cur.version:
        raise HTTPException(409, "Shartlar yangilangan — sahifani yangilab, oxirgi versiya bilan tanishing")
    if (user.terms_ver or 0) < version:
        user.terms_ver = version
    if req and (is_tuman(user) or is_guest(user)):
        db.add(TermsLog(version=version, user_id=user.id, username=user.username, full_name=user.full_name or "",
                        place=place, ip=(ip or "")[:64], accepted_at=datetime.now()))
