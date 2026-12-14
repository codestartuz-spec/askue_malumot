"""Ruxsatlar katalogi. Sadmin barcha ruxsatlarga ega; qolganlariga sadmin belgilaydi.
Har bir ruxsat: (kod, guruh, nomi, izoh, bog'liq ruxsat). «Bog'liq» — shu ruxsat ishlashi uchun kerak bo'lgan boshqa ruxsat."""
from datetime import datetime

PERMS = [
    # (kod, guruh, nomi, izoh, needs). Guruhlar menyu tartibida: menyu bo'limi › sahifa (tab).
    # --- ASKUE ma'lumoti › R-Dinamika
    ('nation.view', "ASKUE ma'lumoti › R-Dinamika",
     'Respublika dinamikasi sahifasi',
     "Barcha viloyatlar bo'yicha Respublika dinamikasini ko'radi, viloyatlar reytingini ko'radi va solishtiradi", None),
    ('nation.original', "ASKUE ma'lumoti › R-Dinamika",
     'Respublika dinamikasi asl PDF faylini ochish va yuklab olish',
     "Respublika markazi yuborgan R-Dynamic PDF'ni brauzerda ochadi yoki yuklab oladi", 'nation.view'),
    ('nation.upload', "ASKUE ma'lumoti › R-Dinamika",
     "Respublika PDF'ini yuklash (barcha viloyatlar)",
     "Respublika dinamikasi (R-Dynamic) PDF'ini yuklaydi, yuklangan sanalar ro'yxatini ko'radi", None),
    # --- ASKUE ma'lumoti › Dinamika
    ('republic.view', "ASKUE ma'lumoti › Dinamika",
     'Qashqadaryo dinamikasi sahifasi',
     "Viloyat bo'yicha Qashqadaryo dinamikasini ko'radi va kunma-kun solishtiradi", None),
    ('republic.original', "ASKUE ma'lumoti › Dinamika",
     'Respublika asl PDF faylini ochish va yuklab olish',
     "Respublika markazi yuborgan PDF'ni brauzerda ochadi yoki yuklab oladi", 'republic.view'),
    ('republic.upload', "ASKUE ma'lumoti › Dinamika",
     "Respublika PDF'ini yuklash",
     "Qashqadaryo dinamikasi PDF'ini yuklaydi, yuklangan sanalar ro'yxatini ko'radi", None),
    # --- ASKUE ma'lumoti › R-AG
    ('ag.view', "ASKUE ma'lumoti › R-AG",
     'AG dinamikasi sahifasi',
     "Aloqadan chiqib ketgan hisoblagichlar va hodisalar (AG) dinamikasini ko'radi va solishtiradi", None),
    ('ag.original', "ASKUE ma'lumoti › R-AG",
     'AG asl PDF faylini ochish va yuklab olish',
     "AG markazi yuborgan PDF'ni brauzerda ochadi yoki yuklab oladi", 'ag.view'),
    ('ag.upload', "ASKUE ma'lumoti › R-AG",
     "AG PDF'ini yuklash",
     "AG dinamikasi PDF'ini yuklaydi, yuklangan sanalar ro'yxatini ko'radi", None),
    ('agq.view', "ASKUE ma'lumoti › R-AG",
     'AG dinamikasi — Qashqadaryo sahifasi',
     "R-AG sahifasidagi «AG» tabi: Qashqadaryo HETK tumanlari bo'yicha AG dinamikasini ko'radi va solishtiradi", None),
    ('agq.original', "ASKUE ma'lumoti › R-AG",
     'Qashqadaryo AG asl PDF faylini ochish va yuklab olish',
     "Qashqadaryo AG PDF'ni brauzerda ochadi yoki yuklab oladi", 'agq.view'),
    ('agq.upload', "ASKUE ma'lumoti › R-AG",
     "Qashqadaryo AG PDF'ini yuklash",
     "Qashqadaryo AG dinamikasi PDF'ini yuklaydi, yuklangan sanalar ro'yxatini ko'radi", None),
    # --- ASKUE ma'lumoti › CAS Dinamika › Dashboard va jadval
    ('view.konsentrator', "ASKUE ma'lumoti › CAS Dinamika › Dashboard va jadval",
     'Kunlik dinamika: Konsentratorlar jadvali',
     "Konsentratorlar holati va obxod darajasi jadvalini ko'radi", None),
    ('view.aloqa', "ASKUE ma'lumoti › CAS Dinamika › Dashboard va jadval",
     'Kunlik dinamika: Aloqadan chiqib ketgan hisoblagichlar jadvali',
     "Aloqaga chiqmay qolgan, umuman chiqmagan va peremichka jadvalini ko'radi", None),
    ('view.obxod', "ASKUE ma'lumoti › CAS Dinamika › Dashboard va jadval",
     'Kunlik dinamika: 48 soat obxod jadvali',
     "48 soat ichida obxod bergan hisoblagichlar jadvalini ko'radi", None),
    ('dynamics.compare', "ASKUE ma'lumoti › CAS Dinamika › Dashboard va jadval",
     "Dinamika sanalarini o'zgartirib solishtirish",
     "Istalgan ikki sanani tanlab solishtiradi (bo'lmasa — joriy oy boshi bilan)", None),
    ('drill.view', "ASKUE ma'lumoti › CAS Dinamika › Dashboard va jadval",
     "Raqam ustiga bosib nomma-nom ro'yxatni ko'rish",
     "Jadvaldagi raqamni bosganda hisoblagich/TP ro'yxati ochiladi", None),
    ('export', "ASKUE ma'lumoti › CAS Dinamika › Dashboard va jadval",
     "Ro'yxatni Excel'ga yuklab olish",
     "Nomma-nom ro'yxatni Excel qilib saqlaydi", 'drill.view'),
    ('report.download', "ASKUE ma'lumoti › CAS Dinamika › Dashboard va jadval",
     "Dinamikani Excel / PDF ko'rinishida yuklab olish",
     'Butun viloyat yoki tuman hisobotini fayl qilib yuklaydi', None),
    # --- ASKUE ma'lumoti › CAS Dinamika › Ma'lumot yuklash
    ('data.upload', "ASKUE ma'lumoti › CAS Dinamika › Ma'lumot yuklash",
     "Kunlik ma'lumot (Area / Details) yuklash",
     "Ma'lumot yuklash sahifasi: Area/Details fayllarini yuklaydi va yuklash tarixini ko'radi", None),
    ('data.delete', "ASKUE ma'lumoti › CAS Dinamika › Ma'lumot yuklash",
     "Yuklangan ma'lumotni o'chirish",
     "Yuklash tarixidagi yozuvni, fayllarni va shu sana dinamikasini (Kunlik / Respublika / AG) o'chiradi", None),
    ('gen.view', "ASKUE ma'lumoti › CAS Dinamika › Ma'lumot yuklash",
     "Generatsiya bo'limini ko'rish",
     "Ma'lumot yuklash → Generatsiya: ishlar tarixi, holati va jurnalini ko'radi", None),
    ('gen.upload', "ASKUE ma'lumoti › CAS Dinamika › Ma'lumot yuklash",
     '1-bosqich: xom fayllarni yuklash',
     "CAS'dan olingan xom Excel hisobotlarni bo'laklab yuklaydi, xatoda qayta yuklaydi, faylni almashtiradi/o'chiradi", 'gen.view'),
    ('gen.run', "ASKUE ma'lumoti › CAS Dinamika › Ma'lumot yuklash",
     '2-bosqich: generatsiyani ishga tushirish',
     'Yuklangan fayllardan Area va Details (CSV, Excel) tayyorlaydi; jarayonni bekor qiladi', 'gen.view'),
    ('gen.apply', "ASKUE ma'lumoti › CAS Dinamika › Ma'lumot yuklash",
     '3-bosqich: bazani yangilash',
     "Tayyor natijani bazaga qo'llaydi: TP, hisoblagich va kunlik dinamika yangilanadi", 'gen.view'),
    ('gen.download', "ASKUE ma'lumoti › CAS Dinamika › Ma'lumot yuklash",
     'Tayyor fayllarni yuklab olish',
     'Serverda saqlangan Excel va CSV natijalarni yuklab oladi', 'gen.view'),
    ('gen.delete', "ASKUE ma'lumoti › CAS Dinamika › Ma'lumot yuklash",
     "Ishni o'chirish",
     "Generatsiya ishini, xom fayllarini va serverdagi natijasini o'chiradi", 'gen.view'),
    # --- ASKUE ma'lumoti › CAS Dinamika › UB bo'limlari
    ('brigade.view', "ASKUE ma'lumoti › CAS Dinamika › UB bo'limlari",
     "UB bo'limlari sahifasi",
     "UB bo'limlari, ularning xodimlari va TP'larini ko'radi", None),
    ('brigade.edit', "ASKUE ma'lumoti › CAS Dinamika › UB bo'limlari",
     "UB bo'limi nomi va xodimlarini tahrirlash",
     "UB bo'limi yaratadi, nomini va xodimlar ro'yxatini o'zgartiradi", 'brigade.view'),
    ('brigade.assign', "ASKUE ma'lumoti › CAS Dinamika › UB bo'limlari",
     "TP'larni UB bo'limiga biriktirish / ko'chirish",
     "TP'larni bir UB bo'limidan boshqasiga o'tkazadi", 'brigade.view'),
    # --- ASKUE ma'lumoti › CAS Dinamika › Kunlik topshiriq
    ('daily.view', "ASKUE ma'lumoti › CAS Dinamika › Kunlik topshiriq",
     "Kunlik topshiriq bo'limini ko'rish",
     "Bo'lim, arxiv va tayyor jadvallarni ko'radi (fayl yuklab olish va yuborish alohida ruxsat)", None),
    ('daily.upload', "ASKUE ma'lumoti › CAS Dinamika › Kunlik topshiriq",
     '5 ta Excel faylni yuklash',
     "Har kungi 5 ta faylni yuklaydi (sanani tanlaydi); iste'molchi turini belgilashi mumkin", 'daily.view'),
    ('daily.recompute', "ASKUE ma'lumoti › CAS Dinamika › Kunlik topshiriq",
     'Qayta hisoblash',
     "Sozlamalar o'zgargach kunni asl fayllardan qayta hisoblaydi; iste'molchi turini belgilaydi", 'daily.view'),
    ('daily.download', "ASKUE ma'lumoti › CAS Dinamika › Kunlik topshiriq",
     'Tayyor fayl va rasmlarni yuklab olish',
     "2 ta jadval rasmi, 7 ta nomma-nom Excel va ZIP'ni yuklab oladi", 'daily.view'),
    ('daily.original', "ASKUE ma'lumoti › CAS Dinamika › Kunlik topshiriq",
     'Yuklangan asl fayllarni yuklab olish',
     'Serverda saqlangan 5 ta asl Excel faylni yuklab oladi', 'daily.view'),
    ('daily.send', "ASKUE ma'lumoti › CAS Dinamika › Kunlik topshiriq",
     'Kunlik topshiriq fayllarini Telegramga yuborish',
     'Tanlangan jadval rasmlari va Excel fayllarni kanal/guruhlarga yuboradi (Telegram yuborish ruxsati ham kerak)', 'daily.view'),
    ('daily.settings', "ASKUE ma'lumoti › CAS Dinamika › Kunlik topshiriq",
     'Kunlik topshiriq sozlamalari',
     'Jadval va fayl nomlari, offline kunlari, kun oraliqlari, rayonlar tartibi, standart kanallar', 'daily.view'),
    ('daily.delete', "ASKUE ma'lumoti › CAS Dinamika › Kunlik topshiriq",
     "Arxivdan o'chirish",
     "Kun yozuvi va uning fayllarini o'chiradi", 'daily.view'),
    # --- ASKUE ma'lumoti › CAS Dinamika › Aloqa operatorlari
    ('op.view', "ASKUE ma'lumoti › CAS Dinamika › Aloqa operatorlari",
     "Aloqa operatorlari bo'limini ko'rish",
     'Jami, Konsentrator va Hisoblagichlar jadvallari hamda yuklash arxivi tarixi', None),
    ('op.list', "ASKUE ma'lumoti › CAS Dinamika › Aloqa operatorlari",
     "Raqam ustiga bosib nomma-nom ro'yxatni ko'rish",
     "Jadvaldagi raqam bosilganda shu qurilmalar ro'yxati ochiladi (qidirish, tartiblash)", 'op.view'),
    ('op.compare', "ASKUE ma'lumoti › CAS Dinamika › Aloqa operatorlari",
     "Sanalar bo'yicha solishtirish",
     "Arxivdagi ikki sanani tanlab jadvallarni o'zgarishi bilan solishtiradi", 'op.view'),
    ('op.download', "ASKUE ma'lumoti › CAS Dinamika › Aloqa operatorlari",
     "Jadval va ro'yxatni Excel'ga yuklab olish",
     "Jadvalni hamda ochilgan nomma-nom ro'yxatni Excel qilib saqlaydi", 'op.view'),
    ('op.upload', "ASKUE ma'lumoti › CAS Dinamika › Aloqa operatorlari",
     'Online Device Monitoring faylini yuklash',
     "CAS'dan olingan Excel yuklanadi: yangi qurilmalar qo'shiladi, o'zgarganlari yangilanadi, faylda yo'qlari o'chiriladi", None),
    ('op.delete', "ASKUE ma'lumoti › CAS Dinamika › Aloqa operatorlari",
     "Arxivdan o'chirish",
     "Eski yuklash yozuvini (arxivdagi sana jadvalini) o'chiradi; oxirgisini o'chirib bo'lmaydi", 'op.view'),
    # --- ASKUE ma'lumoti › Xarita
    ('map.view', "ASKUE ma'lumoti › Xarita",
     'Xarita sahifasi',
     "Hisoblagich va konsentratorlarni xaritada ko'radi, qidiradi; ro'yxatlarda manzil belgisi chiqadi", None),
    # --- Yo'qotishlar
    ('loss.view', "Yo'qotishlar",
     "Yo'qotishlar sahifasi: oylik va yillik jadval",
     "«Yo'qotishlar» sahifasi: har oyning balans jadvali va yil boshidan jamlanma jadval", None),
    ('loss.analysis', "Yo'qotishlar",
     'Dashboard, solishtirish va tuman dinamikasi',
     "«Dashboard» (Yo'qotishlar) (oyma-oy, yil boshidan), «Solishtirish» tabi, tumanlar reytingi va tuman nomini bosganda ochiladigan dinamika", 'loss.view'),
    ('loss.add', "Yo'qotishlar",
     'Kiritish: yangi oy jadvalini kiritish',
     "«Kiritish va sozlamalar» sahifasi → Kiritish: yangi oy jadvalini qo'lda yoki Excel fayldan kiritadi (mavjud oyni o'zgartira olmaydi)", 'loss.view'),
    ('loss.edit', "Yo'qotishlar",
     'Kiritish: mavjud oyni yangilash',
     "Kiritilgan oyning qiymatlarini o'zgartiradi yoki yangi fayl bilan almashtiradi (eski qiymatlar Tarixda qoladi)", 'loss.add'),
    ('loss.download', "Yo'qotishlar",
     'Excel va PDF yuklab olish',
     "Oylik jadval va yil boshidan jamlanmani Excel yoki PDF qilib yuklaydi (jadval sahifasidagi «Yuklab olish» ro'yxati)", 'loss.view'),
    ('loss.history', "Yo'qotishlar",
     "Tarix: o'zgarishlar tarixini ko'rish",
     "«Kiritish va sozlamalar» → Tarix: kim qachon qaysi oy qiymatini nimadan nimaga o'zgartirganini ko'radi", 'loss.view'),
    ('loss.delete', "Yo'qotishlar",
     "Oy jadvalini o'chirish",
     "«Kiritish» oynasida mavjud oyni o'chiradi (o'chirilgan qiymatlar nusxasi Tarixda saqlanadi)", 'loss.edit'),
    ('loss.settings', "Yo'qotishlar",
     'Sozlamalar: tumanlar, chegaralar va reja',
     "«Kiritish va sozlamalar» → Sozlamalar: tumanlar ro'yxati (nomi, tartibi, qo'shish) va yo'qolish rejasi", 'loss.view'),
    # --- Elektron aktlar
    ('akt.view', 'Elektron aktlar',
     'Akt jadvali (svod)',
     "«Elektron akt» sahifasi: tuman × holat svodi (Hammasi / Aholi / Yuridik), sana bo'yicha va solishtirish", None),
    ('akt.analysis', 'Elektron aktlar',
     'Elektron aktlar dashboardi',
     "«Dashboard» (Elektron aktlar): ko'rsatkichlar, holatlar taqsimoti, oylar dinamikasi, tumanlar reytingi va moddalar", None),
    ('akt.list', 'Elektron aktlar',
     "Raqam ustiga bosib aktlar ro'yxatini ko'rish",
     "Svod yoki dashboarddagi raqamni bosganda nomma-nom aktlar ro'yxati ochiladi (qidirish, tartiblash)", None),
    ('akt.download', 'Elektron aktlar',
     "Aktlar ro'yxatini Excel'ga yuklab olish",
     "Ochilgan aktlar ro'yxatini Excel qilib saqlaydi", 'akt.list'),
    ('akt.upload', 'Elektron aktlar',
     'Akt Excel faylini yuklash',
     "«Yuklash va sozlamalar» → oxirgi holatdagi Excel'ni yuklaydi: yangi aktlar qo'shiladi, o'zgarganlari yangilanadi, yo'qlari o'chiriladi", None),
    ('akt.settings', 'Elektron aktlar',
     'Akt sozlamalari: tuman nomlari',
     "«Yuklash va sozlamalar» → tuman kodlari: nomini yozadi, tartibini o'zgartiradi, yangi kod qo'shadi", None),
    # --- Zayavkalar
    ('zv.view', 'Zayavkalar',
     "Zayavkalar bo'limini ko'rish",
     "SIM kartalar svodi, zayavkalar, SIM ro'yxati va qidiruv (tuman rahbari — faqat o'z tumani)", None),
    ('zv.download', 'Zayavkalar',
     "Excel'ga yuklab olish",
     "Svod, zayavkalar, SIM kartalar (kim va qachon bergan/o'rnatgan) va tarixni Excel qilib saqlaydi", 'zv.view'),
    ('zv.request', 'Zayavkalar',
     'Zayavka berish',
     'Tuman uchun zayavka ochadi (bir zayavkada 4 ta operatorgacha), hali berilmagan zayavkasini bekor qiladi, imzolangan fakturani (PDF) yuklaydi', 'zv.view'),
    ('zv.install', 'Zayavkalar',
     "SIMni qurilmaga o'rnatish",
     "Tumanga berilgan SIMni 12 xonali qurilma raqamiga bog'laydi, demontaj/ko'chirish qiladi, buzilgan/yo'qolgan deb xabar beradi", 'zv.view'),
    ('zv.stock', 'Zayavkalar',
     'Markaziy omborga kirim',
     "Operatordan olingan SIMlarni (operator + shtrix-kod raqami) omborga kiritadi, xato kiritilgan (hali berilmagan) SIMni o'chiradi", 'zv.view'),
    ('zv.issue', 'Zayavkalar',
     "Zayavka bo'yicha SIM berish",
     "Ombordagi SIMlarni zayavka bo'yicha tumanga to'liq beradi (hisob varaq faktura avtomatik shakllanadi; profilda imzo rasmi bo'lishi shart), zayavka sonini kamaytiradi yoki bekor qiladi, SIMni omborga qaytarib oladi", 'zv.view'),
    ('zv.confirm', 'Zayavkalar',
     "Buzilgan / yo'qolgan SIMni tasdiqlash",
     "Tuman xabar bergan buzilgan / yo'qolgan SIMni tasdiqlaydi yoki rad etadi, SIMni bloklaydi", 'zv.view'),
    ('zv.settings', 'Zayavkalar',
     "Bo'lim sozlamalari",
     "Hisob varaq faktura: ta'minotchi, bo'lim nomi, rahbar F.I.Sh. va imzo rasmi, matnlar va faktura raqami boshlanishi", 'zv.view'),
    ('zv.cas', 'Zayavkalar',
     'CAS fayllarini yuklash (CAS tekshiruvi)',
     "CAS «Online Device Monitoring» fayllarini (konsentratorlar va GPRS hisoblagichlar) yuklaydi: berilgan SIMlar ICCID bo'yicha avtomatik o'rnatiladi, qurilmalar holati (Online/Offline) va ogohlantirishlar yangilanadi", 'zv.view'),
    # --- Boshqaruv › Xabar yuborish, bot va guruhlar
    ('telegram.send', 'Boshqaruv › Xabar yuborish, bot va guruhlar',
     'Hisobotlarni Telegramga yuborish',
     'Kunlik, Respublika va AG dinamikasi hisobotlarini kanal/guruhlarga yuboradi', None),
    ('telegram.message', 'Boshqaruv › Xabar yuborish, bot va guruhlar',
     'Xabar yuborish (matn, rasm, video)',
     "«Xabar yuborish» bo'limi: erkin xabar tayyorlab kanal/guruhlarga yuboradi", None),
    ('telegram.journal', 'Boshqaruv › Xabar yuborish, bot va guruhlar',
     'Yuborilganlar jurnali va «Tanishdim» holati',
     'Yuborilgan xabar/hisobotlar tarixi, kim va qachon tanishgani', None),
    ('telegram.bot', 'Boshqaruv › Xabar yuborish, bot va guruhlar',
     'Bot foydalanuvchilari va bot guruhlari',
     "Botga /start bosganlar ro'yxati (o'chirish), bot guruhlarini yaratadi, a'zo qo'shadi va guruhlarga bot orqali shaxsiy xabar yuboradi («Tanishdim» va jurnal bilan)", None),
    ('settings.manage', 'Boshqaruv › Xabar yuborish, bot va guruhlar',
     'Bot va guruhlarni boshqarish',
     "Kanal/guruh qo'shadi va olib tashlaydi (bot tokenini faqat sadmin o'zgartiradi)", None),
    # --- Boshqaruv › Sozlamalar va tizim
    ('system.view', 'Boshqaruv › Sozlamalar va tizim',
     "Tizim va server holatini ko'rish",
     'Sozlamalar → Tizim holati: baza, worker, bot, server resurslari', None),
    ('backup.manage', 'Boshqaruv › Sozlamalar va tizim',
     'Zaxira nusxalarni boshqarish',
     "Sozlamalar → Zaxira nusxa: jadval, hozir olish, yuklab olish, o'chirish", None),
    ('districts.manage', 'Boshqaruv › Sozlamalar va tizim',
     "Tumanlar bo'limi",
     "Tuman qo'shadi, o'chiradi, nomi va bo'limlardagi kalitlarini (CAS, akt, yo'qotishlar) moslashtiradi", None),
    ('audit.view', 'Boshqaruv › Sozlamalar va tizim',
     "Harakatlar jurnalini ko'rish",
     "Kim qachon nima qilganini ko'rsatuvchi jurnal", None),
    ('terms.manage', 'Boshqaruv › Sozlamalar va tizim',
     'Foydalanish shartlari',
     "Sozlamalar → Foydalanish shartlari: matnni tahrirlaydi (yangi versiya yoki kichik tuzatish), versiyalar va tuman xodimlarining tanishish jurnalini ko'radi", None),
    # --- Boshqaruv › Xodimlar va arizalar
    ('users.manage', 'Boshqaruv › Xodimlar va arizalar',
     "Xodimlar va ruxsatlar bo'limi",
     "Rahbar, Tuman rahbari va Tuman muhandisi xodimlarini yaratadi, o'zgartiradi, bloklaydi (admin ruxsatlarini faqat sadmin beradi)", None),
    ('users.apply', 'Boshqaruv › Xodimlar va arizalar',
     "Ro'yxatdan o'tish arizalari",
     "«Arizalar» sahifasi: tuman xodimlarining barcha arizalarini ko'radi, lavozim/tumanni o'zgartirib tasdiqlaydi yoki sababini yozib rad etadi (login va parol xodimga Telegram bot orqali yuboriladi)", None),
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
    "bolim": {"title": "Bo'lim xodimi", "hint": "Bo'lim lavozimining umumiy ruxsatlari bilan butun viloyat ma'lumotini ko'radi"},
    "muhandis": {"title": "Tuman muhandisi", "hint": "Tuman rahbari bilan bir xil ruxsatlar: biriktirilgan tuman(lar), Dinamika va R-AG — barcha tumanlar, zayavka va SIM o'rnatish"},
    "mehmon": {"title": "Mehmon", "hint": "Faqat ko'rish: R-Dinamika, Dinamika, R-AG, CAS Dinamika va Xarita. Yuklab olish va Telegram yo'q; muddat tugasa avtomatik bloklanadi"},
}
TUMAN_ROLES = ("tuman", "muhandis")      # tuman xodimlari: ruxsatlari bir xil, tuman bilan cheklanadi
GUEST_ROLE = "mehmon"
# Mehmon: faqat ko'rish va solishtirish (butun viloyat). Yuklab olish, Telegram, asl PDF, fayl yuklash — hech qachon
GUEST_ALLOWED = {"nation.view", "republic.view", "ag.view", "agq.view", "view.konsentrator", "view.aloqa", "view.obxod",
                 "dynamics.compare", "drill.view", "map.view"}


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
ROLE_CODES[GUEST_ROLE] = set(GUEST_ALLOWED)
# Tuman rahbari kiritadigan ruxsatlar (masalan, Zayavkalar: zayavka berish va o'rnatish). ROLE_CODES ga qo'shilmaydi —
# shuning uchun admin Tuman rahbari yaratishi uchun bu ruxsatlarga ega bo'lishi shart emas.
TUMAN_INPUT = {c for m in MODULES if m.get("scoped") for c in m.get("tuman_input", [])}
# Dinamika, R-Dinamika va R-AG: tuman xodimlari Rahbar kabi barcha tumanlarni ko'radi va asl PDF'ni yuklab oladi
TUMAN_OPEN_KEYS = {m["key"] for m in MODULES if m.get("tuman_open")}
TUMAN_OPEN = {c for m in MODULES if m.get("tuman_open") for lv in ("view", "download", "full") for c in m[lv]}


def is_tuman(user) -> bool:
    return not getattr(user, "is_super", False) and (getattr(user, "role", None) or "admin") in TUMAN_ROLES


def is_guest(user) -> bool:
    return not getattr(user, "is_super", False) and getattr(user, "role", None) == GUEST_ROLE


def guest_expired(user, now=None) -> bool:
    """Mehmon hisobining amal qilish muddati tugaganmi (muddat qo'yilmagan mehmon ham — tugagan hisoblanadi)."""
    if not is_guest(user):
        return False
    exp = getattr(user, "expires_at", None)
    return exp is None or (now or datetime.now()) > exp


# Lavozimlar: tizim lavozimlari (kaliti = users.role) o'chirilmaydi; bo'lim lavozimlarini sadmin qo'shadi (role="bolim")
SYSTEM_POSITIONS = [("rahbar", "Rahbar", "viloyat"), ("tuman", "Tuman rahbari", "tuman"), ("muhandis", "Tuman muhandisi", "tuman"),
                    (GUEST_ROLE, "Mehmon", "mehmon")]
# Butun viloyat bo'yicha amallar (yuklash, sozlash, ombor, SIM berish) — tuman xodimiga berilmaydi (server ham yopadi)
TUMAN_DENY = {"data.upload", "data.delete", "brigade.edit", "brigade.assign", "op.upload", "op.delete",
              "zv.stock", "zv.issue", "zv.confirm", "zv.settings", "zv.cas", "akt.upload", "akt.settings",
              "loss.add", "loss.edit", "loss.delete", "loss.settings",
              "republic.upload", "nation.upload", "ag.upload", "agq.upload"}
# Tuman lavozimlariga beriladigan ruxsatlar doirasi: tuman bilan cheklanadigan bo'limlar + Dinamika / R-Dinamika / R-AG
TUMAN_ALLOWED = {c for m in MODULES if m.get("scoped") or m.get("tuman_open")
                 for lv in ("view", "download", "full", "manage") for c in m[lv]} - TUMAN_DENY


def default_codes(key: str) -> set[str]:
    """Tizim lavozimining boshlang'ich ruxsatlari (migratsiya va lavozim yozuvi bo'lmaganda)."""
    base = set(ROLE_CODES.get(key, set()))
    return base | (TUMAN_INPUT | TUMAN_OPEN) if key in TUMAN_ROLES else base


def _position_codes(user) -> set[str] | None:
    """Xodim lavozimining ruxsatlari (so'rov davomida db.info da keshlanadi). Lavozim topilmasa — None."""
    from sqlalchemy.orm import object_session
    db = object_session(user)
    if db is None:
        return None
    cache = db.info.get("pos_cache")
    if cache is None:
        from sqlalchemy import select
        from .models import Position
        cache = {}
        for p in db.scalars(select(Position)):
            cache[("id", p.id)] = cache[("key", p.key)] = set(p.perms or [])
        db.info["pos_cache"] = cache
    role = getattr(user, "role", None) or "admin"
    if role == "bolim":
        return cache.get(("id", getattr(user, "position_id", None)), set())
    return cache.get(("key", role))


def clear_position_cache(db) -> None:
    db.info.pop("pos_cache", None)


def effective_codes(user) -> set[str]:
    """Haqiqiy ruxsatlar — YAGONA hisob: sadmin — hammasi; admin — sadmin qo'lda belgilaganlari;
    Rahbar / bo'lim / tuman xodimlari — lavozim ruxsatlari + alohida istisno (qo'shilgan − olib tashlangan).
    Tuman xodimlari uchun natija tuman doirasi (TUMAN_ALLOWED) bilan cheklanadi."""
    if getattr(user, "is_super", False):
        return set(PERM_CODES)
    role = getattr(user, "role", None) or "admin"
    if role not in ROLE_CODES and role != "bolim":
        return set(user.perms or []) & PERM_CODES
    base = _position_codes(user)
    if base is None:
        base = default_codes(role)
    out = (set(base) | set(getattr(user, "perm_add", None) or [])) - set(getattr(user, "perm_del", None) or [])
    if role in TUMAN_ROLES:
        out &= TUMAN_ALLOWED
    elif role == GUEST_ROLE:
        out &= GUEST_ALLOWED
    return out & PERM_CODES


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
    {"name": "Ko'ruvchi", "group": "ASKUE ma'lumoti › CAS Dinamika › Aloqa operatorlari", "hint": "Jadvallar, nomma-nom ro'yxat va sanalarni solishtirish",
     "codes": ["op.view", "op.list", "op.compare"]},
    {"name": "Yuklovchi", "group": "ASKUE ma'lumoti › CAS Dinamika › Aloqa operatorlari", "hint": "Ko'ruvchi + Excel yuklab oladi va faylni yuklaydi",
     "codes": ["op.view", "op.list", "op.compare", "op.download", "op.upload"]},
    {"name": "To'liq", "group": "ASKUE ma'lumoti › CAS Dinamika › Aloqa operatorlari", "hint": "Yuklovchi + arxivdan o'chirish",
     "codes": ["op.view", "op.list", "op.compare", "op.download", "op.upload", "op.delete"]},
    {"name": "Ko'ruvchi", "group": "Zayavkalar", "hint": "Svod, zayavkalar, SIM kartalar va qidiruv; Excel yuklab oladi",
     "codes": ["zv.view", "zv.download"]},
    {"name": "Ombor", "group": "Zayavkalar", "hint": "Ko'ruvchi + omborga kirim va zayavka bo'yicha SIM berish",
     "codes": ["zv.view", "zv.download", "zv.stock", "zv.issue"]},
    {"name": "To'liq", "group": "Zayavkalar", "hint": "Ombor + buzilgan/yo'qolgan SIMni tasdiqlash, zayavka berish, o'rnatish va sozlamalar",
     "codes": ["zv.view", "zv.download", "zv.stock", "zv.issue", "zv.confirm", "zv.request", "zv.install", "zv.settings", "zv.cas"]},
    {"name": "Ko'ruvchi", "group": "ASKUE ma'lumoti › CAS Dinamika › Ma'lumot yuklash", "only": "gen.", "hint": "Ishlar tarixi va jurnalini ko'radi",
     "codes": ["gen.view"]},
    {"name": "Operator", "group": "ASKUE ma'lumoti › CAS Dinamika › Ma'lumot yuklash", "only": "gen.", "hint": "Fayllarni yuklaydi va generatsiya qiladi (bazani yangilamaydi)",
     "codes": ["gen.view", "gen.upload", "gen.run", "gen.download"]},
    {"name": "To'liq", "group": "ASKUE ma'lumoti › CAS Dinamika › Ma'lumot yuklash", "only": "gen.", "hint": "Operator + bazani yangilash va o'chirish",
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
