// «HET AJ Qashqadaryo» ilovasini o'rnatish: bosh sahifadagi taklif (bir marta) va yo'riqnoma oynasi.
import { useState } from 'react'
import { Download, Monitor, MoreVertical, PlusSquare, Share, Smartphone, X, Zap } from 'lucide-react'
import { Modal, useToast } from '../ui'
import { dismissOffer, isMacSafari, promptInstall, usePwa } from '../pwa'

export function InstallHelp({ onClose }) {
  const { ios } = usePwa()
  return (
    <Modal icon={Download} title="Ilovani o'rnatish" onClose={onClose} footer={<button className="btn primary" onClick={onClose}>Tushunarli</button>}>
      <div className="pwa-help">
        <div className="pwa-help-head"><img src="/icons/icon-192.png" alt="" /><div><b>HET AJ Qashqadaryo</b><small>ASKUE ma'lumot — ilova ko'rinishida</small></div></div>
        {ios ? (
          <ol className="pwa-steps">
            <li><span className="n">1</span><span>Saytni <b>Safari</b> brauzerida oching.</span></li>
            <li><span className="n">2</span><span>Pastdagi <b>Ulashish</b> tugmasini bosing <Share size={16} className="ic" /></span></li>
            <li><span className="n">3</span><span>Ro'yxatdan <b>«Bosh ekranga qo'shish»</b> <PlusSquare size={16} className="ic" /> ni tanlang.</span></li>
            <li><span className="n">4</span><span>Yuqori o'ngdagi <b>«Qo'shish»</b> ni bosing — bosh ekranda ikonka paydo bo'ladi.</span></li>
          </ol>
        ) : isMacSafari ? (
          <ol className="pwa-steps">
            <li><span className="n">1</span><span>Safari menyusida <b>Fayl → «Dockka qo'shish»</b> ni tanlang (macOS Sonoma va yangisi).</span></li>
            <li><span className="n">2</span><span><b>«Qo'shish»</b> ni bosing — ilova Dock va Launchpad'da paydo bo'ladi.</span></li>
          </ol>
        ) : (
          <ol className="pwa-steps">
            <li><span className="n">1</span><span><b>Kompyuterda</b> (Chrome, Edge): manzil qatorining o'ng tomonidagi <Monitor size={16} className="ic" /> «O'rnatish» belgisini bosing.</span></li>
            <li><span className="n">2</span><span><b>Telefonda</b> (Chrome): yuqoridagi <MoreVertical size={16} className="ic" /> menyudan <b>«Ilovani o'rnatish»</b> yoki «Bosh ekranga qo'shish» ni tanlang.</span></li>
            <li><span className="n">3</span><span>Ilova allaqachon o'rnatilgan bo'lsa, menyuda <b>«Ilovada ochish»</b> chiqadi.</span></li>
          </ol>
        )}
        <small className="hint">Ilova brauzer manzil qatorisiz, alohida oynada ochiladi. Ma'lumotlar doim serverdan jonli olinadi; yangilanishlar avtomatik.
          {!ios && ' Firefox ilova o\'rnatishni qo\'llamaydi — Chrome yoki Edge\'dan foydalaning.'}</small>
      </div>
    </Modal>)
}

// Bosh sahifa tepasidagi taklif: o'rnatilmagan bo'lsa va ✕ bosilmagan bo'lsa — faqat bir marta (shu qurilmada)
export function InstallBanner() {
  const toast = useToast()
  const { offer, canPrompt, ios } = usePwa()
  const [help, setHelp] = useState(false)
  if (!offer && !help) return null
  const install = async () => {
    if (!canPrompt) { setHelp(true); return }
    const r = await promptInstall()
    if (r === 'accepted') toast("Ilova o'rnatilmoqda — tayyor bo'lgach ikonkadan ochishingiz mumkin")
  }
  const close = () => { dismissOffer(); toast("Keyinroq profil menyusidagi «Ilovani o'rnatish» orqali o'rnatishingiz mumkin") }
  return (
    <>
      {offer && (
        <div className="pwa-banner" role="region" aria-label="Ilovani o'rnatish taklifi">
          <img className="pwa-ic" src="/icons/icon-192.png" alt="" />
          <div className="pwa-tx">
            <b><Zap size={15} />HET AJ Qashqadaryo ilovasini o'rnating</b>
            <span>{ios ? "Bosh ekranga qo'shing — ilova ikonkadan bir bosishda, to'liq ekranda ochiladi."
              : "Telefon yoki kompyuteringizga ilova sifatida o'rnating: ikonkadan bir bosishda, alohida oynada, manzil qatorisiz ochiladi."}</span>
          </div>
          <button className="btn pwa-go" onClick={install}>{ios ? <Smartphone size={17} /> : <Download size={17} />}{ios ? "Qanday qo'shiladi" : "O'rnatish"}</button>
          <button className="pwa-x" onClick={close} aria-label="Yopish" title="Yopish — boshqa so'ralmaydi"><X size={18} /></button>
        </div>)}
      {help && <InstallHelp onClose={() => setHelp(false)} />}
    </>)
}
