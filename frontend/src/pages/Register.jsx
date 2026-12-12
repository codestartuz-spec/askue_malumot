import { useEffect, useRef, useState } from 'react'
import { BadgeCheck, BookOpenCheck, Briefcase, CheckCircle2, IdCard, Loader2, MapPinned, Phone, RefreshCw, Send, ShieldAlert, User, UserPlus } from 'lucide-react'
import { api } from '../api'
import { Logo } from '../ui'
import { TermsText } from './Terms'

// Ro'yxatdan o'tish arizasi (tuman xodimlari). Telefon raqami Telegram bot orqali tasdiqlanadi.
const digits = (s) => (s || '').replace(/\D/g, '')
function fmtPhone(v) {
  let d = digits(v)
  if (d.startsWith('998')) d = d.slice(3)
  d = d.slice(0, 9)
  const p = [d.slice(0, 2), d.slice(2, 5), d.slice(5, 7), d.slice(7, 9)].filter(Boolean)
  return '+998' + (p.length ? ' ' + p.join(' ') : '')
}
const fullPhone = (v) => { const d = digits(v); return d.length === 12 && d.startsWith('998') }

const STATE = {
  wait: { cls: 'wait', text: 'Telegram ochildi — botda «Start» tugmasini bosing' },
  opened: { cls: 'wait', text: 'Botda «📱 Raqamni yuborish» tugmasini bosing' },
  ok: { cls: 'ok', text: 'Telefon raqami tasdiqlandi' },
  mismatch: { cls: 'bad', text: "Telegram raqamingiz formadagi raqamga mos kelmadi" },
  expired: { cls: 'bad', text: 'Tasdiqlash muddati o\'tdi — qaytadan bosing' },
}

export default function Register({ onBack }) {
  const [m, setM] = useState(null)
  const [err, setErr] = useState('')
  const [f, setF] = useState({ full_name: '', tabel: '', role: 'tuman', district_id: '', phone: '+998' })
  const [v, setV] = useState(null)                // { token, link, state, tg_name, tg_phone }
  const [agree, setAgree] = useState(false)
  const [read, setRead] = useState(false)
  const [busy, setBusy] = useState('')
  const [done, setDone] = useState(null)
  const timer = useRef(null)
  useEffect(() => { api.get('/reg/meta').then(setM).catch((e) => setErr(e.message)); return () => clearInterval(timer.current) }, [])

  const poll = (token) => {
    clearInterval(timer.current)
    const t0 = Date.now()
    timer.current = setInterval(async () => {
      try {
        const s = await api.get(`/reg/verify/${token}`)
        setV((x) => (x && x.token === token ? { ...x, ...s } : x))
        if (['ok', 'mismatch', 'expired'].includes(s.state) || Date.now() - t0 > 30 * 60000) clearInterval(timer.current)
      } catch { clearInterval(timer.current) }
    }, 2000)
  }
  const verify = async () => {
    setErr(''); setBusy('v')
    const w = window.open('', '_blank')              // popup bloklanmasligi uchun oyna bosish paytida ochiladi
    try {
      const r = await api.post('/reg/verify', { phone: f.phone })
      setV({ ...r, phone: f.phone, state: 'wait' })
      if (w) w.location.href = r.link; else window.location.href = r.link
      poll(r.token)
    } catch (e) { w?.close(); setErr(e.message) } finally { setBusy('') }
  }
  const setPhone = (val) => { const p = fmtPhone(val); setF({ ...f, phone: p }); if (v && digits(p) !== digits(v.phone)) { clearInterval(timer.current); setV(null) } }
  const ok = v?.state === 'ok'
  const needAgree = !!m?.terms
  const ready = ok && (agree || !needAgree) && f.full_name.trim().split(/\s+/).length >= 2 && f.tabel.trim().length >= 2 && f.district_id && f.role
  const submit = async (e) => {
    e.preventDefault(); setErr(''); setBusy('s')
    try {
      const r = await api.post('/reg/apply', { token: v.token, ...f, district_id: Number(f.district_id), terms_version: m.terms?.version || 0, agree: agree || !needAgree })
      setDone(r); clearInterval(timer.current)
    } catch (x) { setErr(x.message) } finally { setBusy('') }
  }
  const onScroll = (e) => { const el = e.currentTarget; if (el.scrollTop + el.clientHeight >= el.scrollHeight - 30) setRead(true) }

  if (done) {
    return (
      <div className="login-card reg-card reg-done">
        <div className="login-logo"><Logo theme="light" height={72} /></div>
        <div className="reg-done-ic"><CheckCircle2 size={56} /></div>
        <div className="login-title"><span>Ariza yuborildi</span></div>
        <p className="login-sub">Arizangiz №{done.id} qabul qilindi va ko'rib chiqilmoqda. Tasdiqlansa — login va parolingiz, rad etilsa — sababi
          <b> Telegram bot</b> orqali yuboriladi. Botni bloklamang.</p>
        <button type="button" className="btn back-btn" onClick={onBack}>← Kirish sahifasiga qaytish</button>
      </div>)
  }
  const st = v && STATE[v.state]
  return (
    <form className="login-card reg-card" onSubmit={submit}>
      <div className="reg-head"><Logo theme="light" height={56} />
        <div><div className="login-title"><UserPlus size={18} /><span>Ro'yxatdan o'tish</span></div>
          <p className="login-sub">Tuman rahbari va tuman muhandislari uchun ariza. Barcha maydonlar majburiy.</p></div></div>
      {!m ? (err ? <div className="login-err">{err}</div> : <div className="reg-load"><Loader2 className="spin" size={22} /></div>) : (<>
        <div className="reg-sec">1. Shaxsiy ma'lumotlar</div>
        <div className="reg-grid">
          <label className="field reg-wide"><span><User size={14} />F.I.Sh. (to'liq)</span><input value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} placeholder="Familiya Ism Otasining ismi" autoComplete="name" maxLength={150} /></label>
          <label className="field"><span><IdCard size={14} />Tabel raqami</span><input value={f.tabel} onChange={(e) => setF({ ...f, tabel: e.target.value.replace(/\s/g, '') })} placeholder="masalan: 10229" maxLength={20} autoComplete="off" /></label>
          <label className="field"><span><MapPinned size={14} />Tuman</span><select value={f.district_id} onChange={(e) => setF({ ...f, district_id: e.target.value })}><option value="">Tumanni tanlang…</option>{m.districts.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
        </div>
        <div className="field"><span><Briefcase size={14} />Lavozim</span>
          <div className="reg-roles">{m.roles.map((r) => (
            <button type="button" key={r.key} className={`reg-role ${f.role === r.key ? 'on' : ''}`} onClick={() => setF({ ...f, role: r.key })}><Briefcase size={16} />{r.title}</button>))}</div></div>

        <div className="reg-sec">2. Telefon raqamini Telegram orqali tasdiqlash</div>
        <div className="reg-phone">
          <label className="field"><span><Phone size={14} />Telefon raqami (Telegram ochilgan)</span>
            <input value={f.phone} onChange={(e) => setPhone(e.target.value)} inputMode="tel" placeholder="+998 90 123 45 67" disabled={ok} /></label>
          {ok ? <button type="button" className="btn ghost" onClick={() => { setV(null); setAgree(false) }}><RefreshCw size={16} />Raqamni o'zgartirish</button>
            : <button type="button" className="btn tg-link" disabled={!fullPhone(f.phone) || busy === 'v' || !m.bot_username} onClick={verify}>
              <Send size={16} />{v ? 'Qaytadan tasdiqlash' : 'Telegramda tasdiqlash'}</button>}
        </div>
        {!m.bot_username && <div className="login-err"><ShieldAlert size={15} /> Telegram bot hali ulanmagan — ro'yxatdan o'tish vaqtincha ishlamaydi.</div>}
        {v && st && <div className={`reg-vstate ${st.cls}`}>
          {v.state === 'ok' ? <BadgeCheck size={18} /> : st.cls === 'bad' ? <ShieldAlert size={18} /> : <Loader2 className="spin" size={18} />}
          <div><b>{st.text}</b>
            {v.state === 'ok' && v.tg_name && <small>Telegram: {v.tg_name}{v.tg_username ? ` (@${v.tg_username})` : ''}</small>}
            {v.state === 'mismatch' && <small>Telegramdagi raqam: {v.tg_phone}. Formaga o'zingizning Telegram ochilgan raqamingizni kiriting.</small>}
            {['wait', 'opened'].includes(v.state) && <small>Telegram ochilmadimi? <a href={v.link} target="_blank" rel="noreferrer">Bot havolasini oching</a></small>}</div></div>}
        {!v && <small className="hint reg-hint">Tugma Telegram botni ochadi. Botda <b>«Start»</b>, so'ng <b>«📱 Raqamni yuborish»</b> tugmasini bosing — bot raqamingizni formadagi raqam bilan solishtiradi.</small>}

        <div className="reg-sec">3. Foydalanish shartlari</div>
        {m.terms ? (<>
          <div className="terms-box" onScroll={onScroll}><TermsText title={m.terms.title} body={m.terms.body} /></div>
          <label className={`terms-ok ${agree ? 'on' : ''} ${!read ? 'dim' : ''}`} title={!read ? "Avval shartlarni oxirigacha o'qing" : ''}>
            <input type="checkbox" checked={agree} disabled={!read} onChange={(e) => setAgree(e.target.checked)} />
            <span><b>Foydalanish shartlari bilan tanishdim va roziman</b><small>{read ? `${m.terms.version}-versiya. Belgilanmasa, ariza qabul qilinmaydi.` : "Belgilash uchun shartlarni oxirigacha o'qing."}</small></span></label>
        </>) : <p className="hint">Foydalanish shartlari hali e'lon qilinmagan.</p>}

        {err && <div className="login-err">{err}</div>}
        <button className="btn primary big" disabled={!ready || busy === 's'}><BookOpenCheck size={18} />{busy === 's' ? 'Yuborilmoqda…' : 'Arizani yuborish'}</button>
        {!ready && <small className="hint reg-miss">{!ok ? 'Telefon raqamini tasdiqlang'   : !agree && needAgree ? "Foydalanish shartlari bilan tanishganingizni belgilang" : "Barcha maydonlarni to'ldiring"}</small>}
      </>)}
      <button type="button" className="btn back-btn" onClick={onBack}>← Kirish sahifasiga qaytish</button>
    </form>)
}
