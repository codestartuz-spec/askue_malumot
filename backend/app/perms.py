"""Ruxsatlar katalogi. Sadmin barcha ruxsatlarga ega; qolganlariga sadmin belgilaydi.
Har bir ruxsat: (kod, guruh, nomi, izoh, bog'liq ruxsat). «Bog'liq» — shu ruxsat ishlashi uchun kerak bo'lgan boshqa ruxsat."""

PERMS = [
    # (kod, guruh, nomi, izoh, needs)
    ("view.konsentrator", "Jadvallar va sahifalar", "Kunlik dinamika: Konsentratorlar jadvali",
     "Konsentratorlar holati va obxod darajasi jadvalini ko'radi", None),
    ("view.aloqa", "Jadvallar va sahifalar", "Kunlik dinamika: Aloqadan chiqib ketgan hisoblagichlar jadvali",
     "Aloqaga chiqmay qolgan, umuman chiqmagan va peremichka jadvalini ko'radi", None),
    ("view.obxod", "Jadvallar va sahifalar", "Kunlik dinamika: 48 soat obxod jadvali",
     "48 soat ichida obxod bergan hisoblagichlar jadvalini ko'radi", None),
    ("map.view", "Jadvallar va sahifalar", "Xarita sahifasi",
     "Hisoblagich va konsentratorlarni xaritada ko'radi, qidiradi; ro'yxatlarda manzil belgisi chiqadi", None),
    ("brigade.view", "Jadvallar va sahifalar", "UB bo'limlari sahifasi",
     "UB bo'limlari, ularning xodimlari va TP'larini ko'radi", None),
    ("republic.view", "Jadvallar va sahifalar", "Qashqadaryo dinamikasi sahifasi",
     "Viloyat bo'yicha Qashqadaryo dinamikasini ko'radi va kunma-kun solishtiradi", None),
    ("nation.view", "Jadvallar va sahifalar", "Respublika dinamikasi sahifasi",
     "Barcha viloyatlar bo'yicha Respublika dinamikasini ko'radi, viloyatlar reytingini ko'radi va solishtiradi", None),
    ("ag.view", "Jadvallar va sahifalar", "AG dinamikasi sahifasi",
     "Aloqadan chiqib ketgan hisoblagichlar va hodisalar (AG) dinamikasini ko'radi va solishtiradi", None),
    ("agq.view", "Jadvallar va sahifalar", "AG dinamikasi — Qashqadaryo sahifasi",
     "R-AG sahifasidagi «AG» tabi: Qashqadaryo HETK tumanlari bo'yicha AG dinamikasini ko'radi va solishtiradi", None),
    ("data.upload", "Ma'lumot yuklash", "Kunlik ma'lumot (Area / Details) yuklash",
     "Ma'lumot yuklash sahifasi: Area/Details fayllarini yuklaydi va yuklash tarixini ko'radi", None),
    ("republic.upload", "Ma'lumot yuklash", "Respublika PDF'ini yuklash",
     "Qashqadaryo dinamikasi PDF'ini yuklaydi, yuklangan sanalar ro'yxatini ko'radi", None),
    ("nation.upload", "Ma'lumot yuklash", "Respublika PDF'ini yuklash (barcha viloyatlar)",
     "Respublika dinamikasi (R-Dynamic) PDF'ini yuklaydi, yuklangan sanalar ro'yxatini ko'radi", None),
    ("ag.upload", "Ma'lumot yuklash", "AG PDF'ini yuklash",
     "AG dinamikasi PDF'ini yuklaydi, yuklangan sanalar ro'yxatini ko'radi", None),
    ("agq.upload", "Ma'lumot yuklash", "Qashqadaryo AG PDF'ini yuklash",
     "Qashqadaryo AG dinamikasi PDF'ini yuklaydi, yuklangan sanalar ro'yxatini ko'radi", None),
    ("data.delete", "Ma'lumot yuklash", "Yuklangan ma'lumotni o'chirish",
     "Yuklash tarixidagi yozuvni, fayllarni va shu sana dinamikasini (Kunlik / Respublika / AG) o'chiradi", None),

    ("daily.view", "Kunlik topshiriq", "Kunlik topshiriq bo'limini ko'rish",
     "Bo'lim, arxiv va tayyor jadvallarni ko'radi (fayl yuklab olish va yuborish alohida ruxsat)", None),
    ("daily.upload", "Kunlik topshiriq", "5 ta Excel faylni yuklash",
     "Har kungi 5 ta faylni yuklaydi (sanani tanlaydi); iste'molchi turini belgilashi mumkin", "daily.view"),
    ("daily.recompute", "Kunlik topshiriq", "Qayta hisoblash",
     "Sozlamalar o'zgargach kunni asl fayllardan qayta hisoblaydi; iste'molchi turini belgilaydi", "daily.view"),
    ("daily.download", "Kunlik topshiriq", "Tayyor fayl va rasmlarni yuklab olish",
     "2 ta jadval rasmi, 7 ta nomma-nom Excel va ZIP'ni yuklab oladi", "daily.view"),
    ("daily.original", "Kunlik topshiriq", "Yuklangan asl fayllarni yuklab olish",
     "Serverda saqlangan 5 ta asl Excel faylni yuklab oladi", "daily.view"),
    ("daily.send", "Kunlik topshiriq", "Kunlik topshiriq fayllarini Telegramga yuborish",
     "Tanlangan jadval rasmlari va Excel fayllarni kanal/guruhlarga yuboradi (Telegram yuborish ruxsati ham kerak)", "daily.view"),
    ("daily.settings", "Kunlik topshiriq", "Kunlik topshiriq sozlamalari",
     "Jadval va fayl nomlari, offline kunlari, kun oraliqlari, rayonlar tartibi, standart kanallar", "daily.view"),
    ("daily.delete", "Kunlik topshiriq", "Arxivdan o'chirish", "Kun yozuvi va uning fayllarini o'chiradi", "daily.view"),

    ("drill.view", "Ro'yxat va hisobotlar", "Raqam ustiga bosib nomma-nom ro'yxatni ko'rish",
     "Jadvaldagi raqamni bosganda hisoblagich/TP ro'yxati ochiladi", None),
    ("export", "Ro'yxat va hisobotlar", "Ro'yxatni Excel'ga yuklab olish",
     "Nomma-nom ro'yxatni Excel qilib saqlaydi", "drill.view"),
    ("republic.original", "Ro'yxat va hisobotlar", "Respublika asl PDF faylini ochish va yuklab olish",
     "Respublika markazi yuborgan PDF'ni brauzerda ochadi yoki yuklab oladi", "republic.view"),
    ("nation.original", "Ro'yxat va hisobotlar", "Respublika dinamikasi asl PDF faylini ochish va yuklab olish",
     "Respublika markazi yuborgan R-Dynamic PDF'ni brauzerda ochadi yoki yuklab oladi", "nation.view"),
    ("ag.original", "Ro'yxat va hisobotlar", "AG asl PDF faylini ochish va yuklab olish",
     "AG markazi yuborgan PDF'ni brauzerda ochadi yoki yuklab oladi", "ag.view"),
    ("agq.original", "Ro'yxat va hisobotlar", "Qashqadaryo AG asl PDF faylini ochish va yuklab olish",
     "Qashqadaryo AG PDF'ni brauzerda ochadi yoki yuklab oladi", "agq.view"),
    ("dynamics.compare", "Ro'yxat va hisobotlar", "Dinamika sanalarini o'zgartirib solishtirish",
     "Istalgan ikki sanani tanlab solishtiradi (bo'lmasa — joriy oy boshi bilan)", None),
    ("report.download", "Ro'yxat va hisobotlar", "Dinamikani Excel / PDF ko'rinishida yuklab olish",
     "Butun viloyat yoki tuman hisobotini fayl qilib yuklaydi", None),

    ("brigade.edit", "Brigadalar", "UB bo'limi nomi va xodimlarini tahrirlash",
     "UB bo'limi yaratadi, nomini va xodimlar ro'yxatini o'zgartiradi", "brigade.view"),
    ("brigade.assign", "Brigadalar", "TP'larni UB bo'limiga biriktirish / ko'chirish",
     "TP'larni bir UB bo'limidan boshqasiga o'tkazadi", "brigade.view"),

    ("telegram.send", "Telegram va sozlamalar", "Hisobotlarni Telegramga yuborish",
     "Kunlik, Respublika va AG dinamikasi hisobotlarini kanal/guruhlarga yuboradi", None),
    ("telegram.message", "Telegram va sozlamalar", "Xabar yuborish (matn, rasm, video)",
     "«Xabar yuborish» bo'limi: erkin xabar tayyorlab kanal/guruhlarga yuboradi", None),
    ("telegram.journal", "Telegram va sozlamalar", "Yuborilganlar jurnali va «Tanishdim» holati",
     "Yuborilgan xabar/hisobotlar tarixi, kim va qachon tanishgani", None),
    ("settings.manage", "Telegram va sozlamalar", "Bot va guruhlarni boshqarish",
     "Kanal/guruh qo'shadi va olib tashlaydi (bot tokenini faqat sadmin o'zgartiradi)", None),
    ("telegram.bot", "Telegram va sozlamalar", "Bot foydalanuvchilari va bot guruhlari",
     "Botga /start bosganlar ro'yxati (o'chirish), bot guruhlarini yaratadi, a'zo qo'shadi va guruhlarga bot orqali "
     "shaxsiy xabar yuboradi («Tanishdim» va jurnal bilan)", None),

    ("loss.view", "Yo'qotishlar", "Yo'qotishlar sahifasi: oylik va yillik jadval",
     "«Yo'qotishlar» sahifasi: har oyning balans jadvali va yil boshidan jamlanma jadval", None),
    ("loss.analysis", "Yo'qotishlar", "Dashboard, solishtirish va tuman dinamikasi",
     "«Dashboard» (Yo'qotishlar) (oyma-oy, yil boshidan), «Solishtirish» tabi, tumanlar reytingi va tuman nomini bosganda ochiladigan dinamika", "loss.view"),
    ("loss.add", "Yo'qotishlar", "Kiritish: yangi oy jadvalini kiritish",
     "«Kiritish va sozlamalar» sahifasi → Kiritish: yangi oy jadvalini qo'lda yoki Excel fayldan kiritadi (mavjud oyni o'zgartira olmaydi)", "loss.view"),
    ("loss.edit", "Yo'qotishlar", "Kiritish: mavjud oyni yangilash",
     "Kiritilgan oyning qiymatlarini o'zgartiradi yoki yangi fayl bilan almashtiradi (eski qiymatlar Tarixda qoladi)", "loss.add"),
    ("loss.download", "Yo'qotishlar", "Excel va PDF yuklab olish",
     "Oylik jadval va yil boshidan jamlanmani Excel yoki PDF qilib yuklaydi (jadval sahifasidagi «Yuklab olish» ro'yxati)", "loss.view"),
    ("loss.history", "Yo'qotishlar", "Tarix: o'zgarishlar tarixini ko'rish",
     "«Kiritish va sozlamalar» → Tarix: kim qachon qaysi oy qiymatini nimadan nimaga o'zgartirganini ko'radi", "loss.view"),
    ("loss.delete", "Yo'qotishlar", "Oy jadvalini o'chirish",
     "«Kiritish» oynasida mavjud oyni o'chiradi (o'chirilgan qiymatlar nusxasi Tarixda saqlanadi)", "loss.edit"),
    ("loss.settings", "Yo'qotishlar", "Sozlamalar: tumanlar, chegaralar va reja",
     "«Kiritish va sozlamalar» → Sozlamalar: tumanlar ro'yxati (nomi, tartibi, qo'shish) va yo'qolish rejasi", "loss.view"),

    ("akt.view", "Elektron aktlar", "Akt jadvali (svod)",
     "«Elektron akt» sahifasi: tuman × holat svodi (Hammasi / Aholi / Yuridik), sana bo'yicha va solishtirish", None),
    ("akt.analysis", "Elektron aktlar", "Elektron aktlar dashboardi",
     "«Dashboard» (Elektron aktlar): ko'rsatkichlar, holatlar taqsimoti, oylar dinamikasi, tumanlar reytingi va moddalar", None),
    ("akt.list", "Elektron aktlar", "Raqam ustiga bosib aktlar ro'yxatini ko'rish",
     "Svod yoki dashboarddagi raqamni bosganda nomma-nom aktlar ro'yxati ochiladi (qidirish, tartiblash)", None),
    ("akt.download", "Elektron aktlar", "Aktlar ro'yxatini Excel'ga yuklab olish",
     "Ochilgan aktlar ro'yxatini Excel qilib saqlaydi", "akt.list"),
    ("akt.upload", "Elektron aktlar", "Akt Excel faylini yuklash",
     "«Yuklash va sozlamalar» → oxirgi holatdagi Excel'ni yuklaydi: yangi aktlar qo'shiladi, o'zgarganlari yangilanadi, yo'qlari o'chiriladi", None),
    ("akt.settings", "Elektron aktlar", "Akt sozlamalari: tuman nomlari",
     "«Yuklash va sozlamalar» → tuman kodlari: nomini yozadi, tartibini o'zgartiradi, yangi kod qo'shadi", None),

    ("op.view", "Aloqa operatorlari", "Aloqa operatorlari bo'limini ko'rish",
     "Jami, Konsentrator va Hisoblagichlar jadvallari hamda yuklash arxivi tarixi", None),
    ("op.list", "Aloqa operatorlari", "Raqam ustiga bosib nomma-nom ro'yxatni ko'rish",
     "Jadvaldagi raqam bosilganda shu qurilmalar ro'yxati ochiladi (qidirish, tartiblash)", "op.view"),
    ("op.compare", "Aloqa operatorlari", "Sanalar bo'yicha solishtirish",
     "Arxivdagi ikki sanani tanlab jadvallarni o'zgarishi bilan solishtiradi", "op.view"),
    ("op.download", "Aloqa operatorlari", "Jadval va ro'yxatni Excel'ga yuklab olish",
     "Jadvalni hamda ochilgan nomma-nom ro'yxatni Excel qilib saqlaydi", "op.view"),
    ("op.upload", "Aloqa operatorlari", "Online Device Monitoring faylini yuklash",
     "CAS'dan olingan Excel yuklanadi: yangi qurilmalar qo'shiladi, o'zgarganlari yangilanadi, faylda yo'qlari o'chiriladi", None),
    ("op.delete", "Aloqa operatorlari", "Arxivdan o'chirish",
     "Eski yuklash yozuvini (arxivdagi sana jadvalini) o'chiradi; oxirgisini o'chirib bo'lmaydi", "op.view"),

    ("zv.view", "Zayavkalar", "Zayavkalar bo'limini ko'rish",
     "SIM kartalar svodi, zayavkalar, SIM ro'yxati va qidiruv (tuman rahbari — faqat o'z tumani)", None),
    ("zv.download", "Zayavkalar", "Excel'ga yuklab olish",
     "Svod, zayavkalar, SIM kartalar (kim va qachon bergan/o'rnatgan) va tarixni Excel qilib saqlaydi", "zv.view"),
    ("zv.request", "Zayavkalar", "Zayavka berish",
     "Tuman uchun zayavka ochadi (bir zayavkada 4 ta operatorgacha), hali berilmagan zayavkasini bekor qiladi, imzolangan fakturani (PDF) yuklaydi", "zv.view"),
    ("zv.install", "Zayavkalar", "SIMni qurilmaga o'rnatish",
     "Tumanga berilgan SIMni 12 xonali qurilma raqamiga bog'laydi, demontaj/ko'chirish qiladi, buzilgan/yo'qolgan deb xabar beradi", "zv.view"),
    ("zv.stock", "Zayavkalar", "Markaziy omborga kirim",
     "Operatordan olingan SIMlarni (operator + shtrix-kod raqami) omborga kiritadi, xato kiritilgan (hali berilmagan) SIMni o'chiradi", "zv.view"),
    ("zv.issue", "Zayavkalar", "Zayavka bo'yicha SIM berish",
     "Ombordagi SIMlarni zayavka bo'yicha tumanga to'liq beradi (hisob varaq faktura avtomatik shakllanadi; profilda imzo rasmi bo'lishi shart), zayavka sonini kamaytiradi yoki bekor qiladi, SIMni omborga qaytarib oladi", "zv.view"),
    ("zv.confirm", "Zayavkalar", "Buzilgan / yo'qolgan SIMni tasdiqlash",
     "Tuman xabar bergan buzilgan / yo'qolgan SIMni tasdiqlaydi yoki rad etadi, SIMni bloklaydi", "zv.view"),
    ("zv.settings", "Zayavkalar", "Bo'lim sozlamalari",
     "Hisob varaq faktura: ta'minotchi, bo'lim nomi, rahbar F.I.Sh. va imzo rasmi, matnlar va faktura raqami boshlanishi", "zv.view"),
    ("zv.cas", "Zayavkalar", "CAS fayllarini yuklash (CAS tekshiruvi)",
     "CAS «Online Device Monitoring» fayllarini (konsentratorlar va GPRS hisoblagichlar) yuklaydi: berilgan SIMlar ICCID bo'yicha "
     "avtomatik o'rnatiladi, qurilmalar holati (Online/Offline) va ogohlantirishlar yangilanadi", "zv.view"),

    ("gen.view", "Generatsiya", "Generatsiya bo'limini ko'rish",
     "Ma'lumot yuklash → Generatsiya: ishlar tarixi, holati va jurnalini ko'radi", None),
    ("gen.upload", "Generatsiya", "1-bosqich: xom fayllarni yuklash",
     "CAS'dan olingan xom Excel hisobotlarni bo'laklab yuklaydi, xatoda qayta yuklaydi, faylni almashtiradi/o'chiradi", "gen.view"),
    ("gen.run", "Generatsiya", "2-bosqich: generatsiyani ishga tushirish",
     "Yuklangan fayllardan Area va Details (CSV, Excel) tayyorlaydi; jarayonni bekor qiladi", "gen.view"),
    ("gen.apply", "Generatsiya", "3-bosqich: bazani yangilash",
     "Tayyor natijani bazaga qo'llaydi: TP, hisoblagich va kunlik dinamika yangilanadi", "gen.view"),
    ("gen.download", "Generatsiya", "Tayyor fayllarni yuklab olish",
     "Serverda saqlangan Excel va CSV natijalarni yuklab oladi", "gen.view"),
    ("gen.delete", "Generatsiya", "Ishni o'chirish",
     "Generatsiya ishini, xom fayllarini va serverdagi natijasini o'chiradi", "gen.view"),

    ("audit.view", "Tizim", "Harakatlar jurnalini ko'rish",
     "Kim qachon nima qilganini ko'rsatuvchi jurnal", None),
    ("system.view", "Tizim", "Tizim va server holatini ko'rish",
     "Sozlamalar → Tizim holati: baza, worker, bot, server resurslari", None),
    ("backup.manage", "Tizim", "Zaxira nusxalarni boshqarish",
     "Sozlamalar → Zaxira nusxa: jadval, hozir olish, yuklab olish, o'chirish", None),
    ("users.manage", "Tizim", "Xodimlar va ruxsatlar bo'limi",
     "Rahbar, Tuman rahbari va Tuman muhandisi xodimlarini yaratadi, o'zgartiradi, bloklaydi (admin ruxsatlarini faqat sadmin beradi)", None),
    ("users.apply", "Tizim", "Ro'yxatdan o'tish arizalari",
     "«Arizalar» sahifasi: tuman xodimlarining barcha arizalarini ko'radi, lavozim/tumanni o'zgartirib tasdiqlaydi yoki "
     "sababini yozib rad etadi (login va parol xodimga Telegram bot orqali yuboriladi)", None),
    ("terms.manage", "Tizim", "Foydalanish shartlari",
     "Sozlamalar → Foydalanish shartlari: matnni tahrirlaydi (yangi versiya yoki kichik tuzatish), versiyalar va "
     "tuman xodimlarining tanishish jurnalini ko'radi", None),
    ("districts.manage", "Tizim", "Tumanlar bo'limi",
     "Tuman qo'shadi, o'chiradi, nomi va bo'limlardagi kalitlarini (CAS, akt, yo'qotishlar) moslashtiradi", None),
]
PERM_CODES = {p[0] for p in PERMS}

# ----------------------------------------------------------------------------- bo'limlar reyestri va rollar
# YANGI BO'LIM QO'SHILGANDA: ruxsatlarini PERMS ga yozing va shu yerga bitta qator qo'shing — Rahbar va Tuman rahbari
# rollari avtomatik shu bo'limni oladi (test har bir ruxsat bo'limga biriktirilganini tekshiradi).
#   scoped — ma'lumoti tuman kesimida va tuman bo'yicha cheklanadi (Tuman rahbari faqat shu bo'limlarni ko'radi)
#   view     — ko'rish va tahlil;   download — filtrlangan Excel/PDF;
#   full     — butun viloyat/asl fayllar (tuman bilan cheklab bo'lmaydi);   manage — yuklash, o'chirish, sozlash, yuborish
MODULES = [
    {"key": "cas", "title": "CAS dinamika, xarita, UB bo'limlari", "scoped": True,
     "view": ["view.konsentrator", "view.aloqa", "view.obxod", "map.view", "brigade.view", "drill.view", "dynamics.compare"],
     "download": ["export", "report.download"], "full": [],
     "manage": ["data.upload", "data.delete", "brigade.edit", "brigade.assign"]},
    {"key": "loss", "title": "Yo'qotishlar", "scoped": True,
     "view": ["loss.view", "loss.analysis"], "download": ["loss.download"], "full": [],
     "manage": ["loss.add", "loss.edit", "loss.history", "loss.delete", "loss.settings"]},
    {"key": "akt", "title": "Elektron aktlar", "scoped": True,
     "view": ["akt.view", "akt.analysis", "akt.list"], "download": ["akt.download"], "full": [],
     "manage": ["akt.upload", "akt.settings"]},
    {"key": "op", "title": "Aloqa operatorlari", "scoped": True,
     "view": ["op.view", "op.list", "op.compare"], "download": ["op.download"], "full": [],
     "manage": ["op.upload", "op.delete"]},
    # tuman_input — Tuman rahbari roliga qo'shimcha beriladigan kiritish ruxsatlari (faqat shu bo'limda)
    {"key": "zv", "title": "Zayavkalar (SIM kartalar)", "scoped": True,
     "view": ["zv.view"], "download": ["zv.download"], "full": [],
     "manage": ["zv.request", "zv.install", "zv.stock", "zv.issue", "zv.confirm", "zv.settings", "zv.cas"],
     "tuman_input": ["zv.request", "zv.install"]},
    {"key": "gen", "title": "Generatsiya (xom hisobotlardan Area/Details)", "scoped": False, "view": [], "download": [], "full": [],
     "manage": ["gen.view", "gen.upload", "gen.run", "gen.apply", "gen.download", "gen.delete"]},
    # tuman_open — tuman xodimlari (Tuman rahbari / muhandisi) bu bo'limni Rahbar kabi to'liq oladi: barcha tumanlar va asl PDF
    {"key": "agq", "title": "R-AG: Qashqadaryo AG", "scoped": True, "tuman_open": True,
     "view": ["agq.view"], "download": [], "full": ["agq.original"], "manage": ["agq.upload"]},
    {"key": "republic", "title": "Dinamika (Qashqadaryo PDF)", "scoped": False, "tuman_open": True,
     "view": ["republic.view"], "download": [], "full": ["republic.original"], "manage": ["republic.upload"]},
    {"key": "nation", "title": "R-Dinamika", "scoped": False, "tuman_open": True,
     "view": ["nation.view"], "download": [], "full": ["nation.original"], "manage": ["nation.upload"]},
    {"key": "ag", "title": "R-AG: Respublika AG", "scoped": False, "tuman_open": True,
     "view": ["ag.view"], "download": [], "full": ["ag.original"], "manage": ["ag.upload"]},
    {"key": "daily", "title": "Kunlik topshiriq", "scoped": False,
     "view": ["daily.view"], "download": ["daily.download"], "full": ["daily.original"],
     "manage": ["daily.upload", "daily.recompute", "daily.send", "daily.settings", "daily.delete"]},
    {"key": "telegram", "title": "Telegram", "scoped": False, "view": [], "download": [], "full": [],
     "manage": ["telegram.send", "telegram.message", "telegram.journal", "settings.manage", "telegram.bot"]},
    {"key": "system", "title": "Tizim", "scoped": False, "view": [], "download": [], "full": [],
     "manage": ["audit.view", "system.view", "backup.manage", "users.manage", "districts.manage", "users.apply", "terms.manage"]},
]
ROLES = {
    "admin": {"title": "Admin", "hint": "Ruxsatlarni sadmin belgilaydi"},
    "rahbar": {"title": "Rahbar", "hint": "Hamma ma'lumotni ko'radi, tahlil qiladi, solishtiradi va yuklab oladi"},
    "tuman": {"title": "Tuman rahbari", "hint": "Biriktirilgan tuman(lar) ma'lumotini ko'radi va yuklab oladi; Dinamika va R-AG — barcha tumanlar; Zayavkalarda zayavka beradi va SIM o'rnatishni kiritadi"},
    "muhandis": {"title": "Tuman muhandisi", "hint": "Tuman rahbari bilan bir xil ruxsatlar: biriktirilgan tuman(lar), Dinamika va R-AG — barcha tumanlar, zayavka va SIM o'rnatish"},
}
TUMAN_ROLES = ("tuman", "muhandis")      # tuman xodimlari: ruxsatlari bir xil, tuman bilan cheklanadi


def _codes(roles_levels: tuple[str, ...], scoped_only: bool) -> set[str]:
    out: set[str] = set()
    for m in MODULES:
        if scoped_only and not m["scoped"]:
            continue
        for lv in roles_levels:
            out |= set(m[lv])
    return out


ROLE_CODES = {"rahbar": _codes(("view", "download", "full"), False), "tuman": _codes(("view", "download"), True)}
ROLE_CODES["muhandis"] = ROLE_CODES["tuman"]
# Tuman rahbari kiritadigan ruxsatlar (masalan, Zayavkalar: zayavka berish va o'rnatish). ROLE_CODES ga qo'shilmaydi —
# shuning uchun admin Tuman rahbari yaratishi uchun bu ruxsatlarga ega bo'lishi shart emas.
TUMAN_INPUT = {c for m in MODULES if m.get("scoped") for c in m.get("tuman_input", [])}
# Dinamika, R-Dinamika va R-AG: tuman xodimlari Rahbar kabi barcha tumanlarni ko'radi va asl PDF'ni yuklab oladi
TUMAN_OPEN_KEYS = {m["key"] for m in MODULES if m.get("tuman_open")}
TUMAN_OPEN = {c for m in MODULES if m.get("tuman_open") for lv in ("view", "download", "full") for c in m[lv]}


def is_tuman(user) -> bool:
    return not getattr(user, "is_super", False) and (getattr(user, "role", None) or "admin") in TUMAN_ROLES


def effective_codes(user) -> set[str]:
    """Foydalanuvchining haqiqiy ruxsatlari: sadmin — hammasi; Rahbar / Tuman rahbari — rol to'plami (yangi bo'limlar
    avtomatik); admin — sadmin qo'lda belgilaganlari."""
    if getattr(user, "is_super", False):
        return set(PERM_CODES)
    role = getattr(user, "role", None) or "admin"
    if role in ROLE_CODES:
        return set(ROLE_CODES[role]) | (TUMAN_INPUT | TUMAN_OPEN if role in TUMAN_ROLES else set())
    return set(user.perms or [])
NEEDS = {p[0]: p[4] for p in PERMS if p[4]}


def needs_closure(codes) -> set[str]:
    """Berilgan ruxsatlarga ularning bog'liq ruxsatlarini zanjir oxirigacha qo'shadi (yangilash → kiritish → ko'rish)."""
    ok = set(codes)
    while True:
        add = {NEEDS[c] for c in ok if c in NEEDS} - ok
        if not add:
            return ok
        ok |= add

_TBL = ["view.konsentrator", "view.aloqa", "view.obxod"]
# Tayyor ruxsat to'plamlari — YAGONA manba (frontend /meta/bootstrap orqali oladi)
PRESETS = [
    {"name": "Kuzatuvchi", "hint": "Faqat jadvallarni ko'radi", "codes": _TBL + ["republic.view", "nation.view", "ag.view", "agq.view"]},
    {"name": "Operator", "hint": "Jadval, xarita, ro'yxat va Excel/PDF",
     "codes": _TBL + ["republic.view", "map.view", "drill.view", "export", "dynamics.compare", "report.download",
                      "republic.original", "nation.view", "nation.original", "ag.view", "ag.original", "agq.view", "agq.original"]},
    {"name": "Brigadir", "hint": "UB bo'limlari va xarita",
     "codes": _TBL + ["map.view", "brigade.view", "brigade.edit", "brigade.assign", "drill.view", "export"]},
    {"name": "Ma'lumot kiritish", "hint": "Fayl yuklaydi va o'chiradi",
     "codes": _TBL + ["republic.view", "data.upload", "republic.upload", "data.delete", "republic.original",
                      "nation.view", "nation.upload", "nation.original", "ag.view", "ag.upload", "ag.original", "agq.view", "agq.upload", "agq.original"]},
    {"name": "Kunlik topshiriq", "hint": "Fayl yuklaydi, jadval tayyorlaydi va Telegramga yuboradi",
     "codes": ["daily.view", "daily.upload", "daily.recompute", "daily.download", "daily.original", "daily.send",
               "telegram.send"]},
    {"name": "Kunlik topshiriq (ko'ruvchi)", "hint": "Tayyor jadval va fayllarni ko'radi, yuklab oladi",
     "codes": ["daily.view", "daily.download"]},
    # "group" — bo'lim ichidagi to'plam: faqat shu bo'lim ruxsatlarini almashtiradi (boshqa bo'limlarga tegmaydi)
    {"name": "Ko'ruvchi", "group": "Yo'qotishlar", "hint": "Jadvallar, dashboard va solishtirish; Excel/PDF yuklab oladi",
     "codes": ["loss.view", "loss.analysis", "loss.download"]},
    {"name": "Kiritish", "group": "Yo'qotishlar", "hint": "Ko'ruvchi + oy jadvalini kiritadi/yangilaydi va tarixni ko'radi",
     "codes": ["loss.view", "loss.analysis", "loss.download", "loss.add", "loss.edit", "loss.history"]},
    {"name": "To'liq", "group": "Yo'qotishlar", "hint": "Kiritish + o'chirish va sozlamalar",
     "codes": ["loss.view", "loss.analysis", "loss.download", "loss.add", "loss.edit", "loss.history", "loss.delete",
               "loss.settings"]},
    {"name": "Ko'ruvchi", "group": "Elektron aktlar", "hint": "Akt jadvali, dashboard va aktlar ro'yxati",
     "codes": ["akt.view", "akt.analysis", "akt.list"]},
    {"name": "Yuklovchi", "group": "Elektron aktlar", "hint": "Ko'ruvchi + Excel yuklab oladi va akt faylini yuklaydi",
     "codes": ["akt.view", "akt.analysis", "akt.list", "akt.download", "akt.upload"]},
    {"name": "To'liq", "group": "Elektron aktlar", "hint": "Yuklovchi + tuman nomlari sozlamasi",
     "codes": ["akt.view", "akt.analysis", "akt.list", "akt.download", "akt.upload", "akt.settings"]},
    {"name": "Ko'ruvchi", "group": "Aloqa operatorlari", "hint": "Jadvallar, nomma-nom ro'yxat va sanalarni solishtirish",
     "codes": ["op.view", "op.list", "op.compare"]},
    {"name": "Yuklovchi", "group": "Aloqa operatorlari", "hint": "Ko'ruvchi + Excel yuklab oladi va faylni yuklaydi",
     "codes": ["op.view", "op.list", "op.compare", "op.download", "op.upload"]},
    {"name": "To'liq", "group": "Aloqa operatorlari", "hint": "Yuklovchi + arxivdan o'chirish",
     "codes": ["op.view", "op.list", "op.compare", "op.download", "op.upload", "op.delete"]},
    {"name": "Ko'ruvchi", "group": "Zayavkalar", "hint": "Svod, zayavkalar, SIM kartalar va qidiruv; Excel yuklab oladi",
     "codes": ["zv.view", "zv.download"]},
    {"name": "Ombor", "group": "Zayavkalar", "hint": "Ko'ruvchi + omborga kirim va zayavka bo'yicha SIM berish",
     "codes": ["zv.view", "zv.download", "zv.stock", "zv.issue"]},
    {"name": "To'liq", "group": "Zayavkalar", "hint": "Ombor + buzilgan/yo'qolgan SIMni tasdiqlash, zayavka berish, o'rnatish va sozlamalar",
     "codes": ["zv.view", "zv.download", "zv.stock", "zv.issue", "zv.confirm", "zv.request", "zv.install", "zv.settings", "zv.cas"]},
    {"name": "Ko'ruvchi", "group": "Generatsiya", "hint": "Ishlar tarixi va jurnalini ko'radi",
     "codes": ["gen.view"]},
    {"name": "Operator", "group": "Generatsiya", "hint": "Fayllarni yuklaydi va generatsiya qiladi (bazani yangilamaydi)",
     "codes": ["gen.view", "gen.upload", "gen.run", "gen.download"]},
    {"name": "To'liq", "group": "Generatsiya", "hint": "Operator + bazani yangilash va o'chirish",
     "codes": ["gen.view", "gen.upload", "gen.run", "gen.apply", "gen.download", "gen.delete"]},
    {"name": "Telegram operatori", "hint": "Hisobot va xabar yuboradi",
     "codes": _TBL + ["republic.view", "nation.view", "ag.view", "agq.view", "report.download", "telegram.send", "telegram.message",
                      "telegram.journal"]},
]


def validate_catalog() -> list[str]:
    """Katalog izchilligini tekshiradi (testlar chaqiradi): xatolar ro'yxati, bo'sh bo'lsa hammasi joyida."""
    errs = []
    codes = [p[0] for p in PERMS]
    errs += [f"takroriy kod: {c}" for c in set(codes) if codes.count(c) > 1]
    errs += [f"{p[0]}: bog'liq ruxsat yo'q ({p[4]})" for p in PERMS if p[4] and p[4] not in PERM_CODES]
    classified = [c for m in MODULES for lv in ("view", "download", "full", "manage") for c in m[lv]]
    errs += [f"{c}: hech qaysi bo'limga (MODULES) biriktirilmagan" for c in codes if c not in classified]
    errs += [f"{c}: MODULES da noma'lum yoki takroriy kod" for c in set(classified) if c not in PERM_CODES or classified.count(c) > 1]
    for m in MODULES:
        errs += [f"{c}: tuman_input kodi shu bo'limning manage darajasida emas" for c in m.get("tuman_input", []) if c not in m["manage"]]
    for pr in PRESETS:
        errs += [f"preset {pr['name']}: noma'lum kod {c}" for c in pr["codes"] if c not in PERM_CODES]
    for old, new in list(INHERIT.items()) + [i for g in INHERIT_GROUPS.values() for i in g.items()]:
        errs += [f"INHERIT: noma'lum kod {c}" for c in [old, *new] if c != "*" and c not in PERM_CODES]
    return errs

# Eski ruxsatlar bo'yicha yangi ruxsatlarni avtomatik berish (bir marta): (eski, [yangilari])
INHERIT = {"data.upload": ["republic.upload", "data.delete"],
           "telegram.send": ["telegram.message", "telegram.journal"],
           "republic.view": ["republic.original"],
           "daily.view": ["daily.download"], "daily.upload": ["daily.recompute"]}

# Guruh bo'yicha (bir marta): yangi bo'lim ruxsatlarini mavjud bo'lim ruxsati bor xodimlarga berish
INHERIT_GROUPS = {"grp:agq": {"ag.view": ["agq.view"], "ag.upload": ["agq.upload"], "ag.original": ["agq.original"]},
                  "grp:ag": {"republic.view": ["ag.view"], "republic.upload": ["ag.upload"],
                             "republic.original": ["ag.original"]},
                  "grp:nation": {"republic.view": ["nation.view"], "republic.upload": ["nation.upload"],
                                 "republic.original": ["nation.original"]},
                  # "*" — barcha (sadmin bo'lmagan) xodimlar: yo'qotishlar bo'limini ko'rish bir marta beriladi
                  "grp:loss": {"*": ["loss.view", "loss.analysis"]}}
