"""Yagona tumanlar ro'yxati: nomlar normallashtirilishi, boshlang'ich to'ldirish (17 tuman) va eski akt huquqlarini ko'chirish."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import AktUserScope, District, DistrictKey, User, UserDistrict

# Bo'limlardagi kalit turlari: kod → nomi. Yangi bo'lim o'z kalit turini shu yerga qo'shadi.
SOURCES = {"nom": "CAS / PDF birlik nomi", "coato": "Akt tuman kodi (COATO)", "loss": "Yo'qotishlar tuman kaliti"}

# (tuman nomi, CAS/PDF birlik nomi, akt COATO kodi, yo'qotishlar kaliti) — viloyatning 17 ta tuman/shahri
SEED = [
    ("Baxoriston", "Baxoriston ETK", "10233", "d01"), ("G'uzor", "G'uzor TETK", "10207", "d02"),
    ("Dehqonobod", "Dehqonobod TETK", "10212", "d03"), ("Qamashi", "Qamashi TETK", "10220", "d04"),
    ("Qarshi tumani", "Qarshi TETK", "10224", "d05"), ("Qarshi shahri", "Qarshi ShETK", "10401", "d06"),
    ("Kasbi", "Kasbi TETK", "10237", "d07"), ("Kitob", "Kitob TETK", "10232", "d08"),
    ("Koson", "Koson TETK", "10229", "d09"), ("Mirishkor", "Mirishkor TETK", "10231", "d10"),
    ("Muborak", "Muborak TETK", "10234", "d11"), ("Nishon", "Nishon TETK", "10235", "d12"),
    ("Chiroqchi", "Chiroqchi TETK", "10242", "d13"), ("Ko'kdala", "Ko'kdala TETK", "10240", "d14"),
    ("Shahrisabz tumani", "Shahrisabz TETK", "10245", "d15"), ("Shahrisabz shahri", "Shahrisabz ShETK", "10246", "d16"),
    ("Yakkabog'", "Yakkabog' TETK", "10250", "d17"),
]


def nk(s) -> str:
    """Kalit normallashtirish: kichik harf, har xil apostrof va bo'shliqlar bir xil ko'rinishga keltiriladi."""
    t = str(s or "").strip().lower()
    for ch in "‘’ʻʼ`´′":
        t = t.replace(ch, "'")
    return " ".join(t.split())


def seed(db: Session) -> bool:
    """Tumanlar bo'sh bo'lsa — 17 tumanni kalitlari bilan qo'shadi. Qaytaradi: qo'shildimi."""
    if db.scalar(select(District.id).limit(1)):
        return False
    for i, (name, nom, coato, loss) in enumerate(SEED, 1):
        d = District(name=name, pos=i, active=True)
        db.add(d)
        db.flush()
        for src, key in (("nom", nk(nom)), ("coato", coato), ("loss", loss)):
            db.add(DistrictKey(district_id=d.id, source=src, key=key))
    db.flush()
    return True


def migrate_akt_scope(db: Session) -> int:
    """Eski «Tuman huquqlari» (akt_user_scope, COATO kodlari) → xodimning tumanlari. Qaytaradi: ko'chirilganlar soni."""
    by_coato = {k: did for k, did in db.execute(select(DistrictKey.key, DistrictKey.district_id).where(DistrictKey.source == "coato"))}
    n = 0
    for sc in db.scalars(select(AktUserScope)):
        u = db.get(User, sc.user_id)
        if not u or u.is_super or sc.mode != "selected":
            continue
        ids = {by_coato[c] for c in (sc.codes or []) if c in by_coato}
        u.district_mode = "selected"
        for did in ids:
            if not db.get(UserDistrict, (u.id, did)):
                db.add(UserDistrict(user_id=u.id, district_id=did))
        n += 1
    db.flush()
    return n
