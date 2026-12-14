import { useEffect, useMemo, useRef, useState } from 'react'
import qrcode from 'qrcode-generator'
import { BadgeCheck, BookOpenCheck, Briefcase, CheckCircle2, IdCard, KeyRound, Loader2, MapPinned, MessageCircle, Phone, QrCode, RefreshCw, Send, ShieldAlert, Smartphone, User, UserPlus } from 'lucide-react'
import { api } from '../api'
import { Logo } from '../ui'
import { TermsAgree } from './Terms'

// Ro'yxatdan o'tish arizasi (tuman xodimlari). Telefon raqami Telegram bot yuboradigan 5 xonali kod bilan tasdiqlanadi:
// 1) raqam + «Kod olish» → 2) botda «Start» va «Raqamni yuborish» → 3) bot yuborgan kodni kiritish.
const digits = (s) => (s || '').replace(/\D/g, '')
function fmtPhone(v) {
  let d = digits(v)
  if (d.startsWith('998')) d = d.slice(3)
  d = d.slice(0, 9)
  const p = [d.slice(0, 2), d.slice(2, 5), d.slice(5, 7), d.slice(7, 9)].filter(Boolean)
  return '+998' + (p.length ? ' ' + p.join(' ') : '')
}
const fullPhone = (v) => { const d = digits(v); return d.length === 12 && d.startsWith('998') }
const mmss = (n) => `${Math.floor(n / 60)}:${String(n % 60).padStart(2, '0')}`

// Kompyuterda: telefon kamerasi bilan skanerlab, botni telefonda ochish uchun
function QR({ text }) {
  const svg = useMemo(() => { const q = qrcode(0, 'M'); q.addData(text); q.make(); return q.createSvgTag({ cellSize: 4, margin: 2, scalable: true }) }, [text])
  return <div className="reg-qr" aria-label="Bot havolasi QR kodi" dangerouslySetInnerHTML={{ __html: svg }} />
}

// 5 ta katakli kod kiritish: raqam yozilsa keyingisiga o'tadi, nusxa qo'yish (paste) ham ishlaydi
function CodeInput({ len, value, onChange, disabled, bad }) {
  const refs = useRef([])
  const set = (i, ch) => {
    const arr = value.padEnd(len, ' ').split('')
    arr[i] = ch || ' '
    onChange(arr.join('').replace(/\s+$/, '').replace(/ /g, ''))
  }
  const onKey = (i) => (e) => {
    if (e.key === 'Backspace' && !value[i] && i > 0) { refs.current[i - 1]?.focus(); set(i - 1, '') }
    if (e.key === 'ArrowLeft' && i > 0) refs.current[i - 1]?.focus()
    if (e.key === 'ArrowRight' && i < len - 1) refs.current[i + 1]?.focus()
  }
  const onInput = (i) => (e) => {
    const d = digits(e.target.value)
    if (d.length > 1) { onChange(d.slice(0, len)); refs.current[Math.min(d.length, len) - 1]?.focus(); return }
    set(i, d)
    if (d && i < len - 1) refs.current[i + 1]?.focus()
  }
  return (
    <div className={`reg-code ${bad ? 'bad' : ''}`}>{Array.from({ length: len }, (_, i) => (
      <input key={i} ref={(el) => { refs.current[i] = el }} value={value[i] || ''} onChange={onInput(i)} onKeyDown={onKey(i)}
        onFocus={(e) => e.target.select()} inputMode="numeric" autoComplete={i === 0 ? 'one-time-code' : 'off'} maxLength={len}
        disabled={disabled} aria-label={`Kodning ${i + 1}-raqami`} autoFocus={i === 0} />))}
    </div>)
}

const STEP2 = {
  wait: { cls: 'wait', text: "Botda «Start» tugmasini bosing" },
  opened: { cls: 'wait', text: "Botda «📱 Raqamni yuborish» tugmasini bosing" },
  mismatch: { cls: 'bad', text: 'Telegram raqamingiz formadagi raqamga mos kelmadi' },
  expired: { cls: 'bad', text: "Tasdiqlash muddati o'tdi — «Kod olish»ni qayta bosing" },
}

export default function Register({ onBack }) {
  const [m, setM] = useState(null)
  const [err, setErr] = useState('')
  const [f, setF] = useState({ full_name: '', tabel: '', role: 'tuman', district_id: '', phone: '+998' })
  const [v, setV] = useState(null)                // { token, link, state, tg_name, tg_phone }
  const [agree, setAgree] = useState(false)
  const [busy, setBusy] = useState('')
  const [done, setDone] = useState(null)
  const [code, setCode] = useState('')
  const [codeErr, setCodeErr] = useState('')
  const [tick, setTick] = useState(0)             // soniya hisoblagich (kod muddati, qayta yuborish)
  const timer = useRef(null)
  useEffect(() => { api.get('/reg/meta').then(setM).catch((e) => setErr(e.message)); return () => clearInterval(timer.current) }, [])
  useEffect(() => { const t = setInterval(() => setTick((x) => x + 1), 1000); return () => clearInterval(t) }, [])

  const apply = (token, s) => setV((x) => (x && x.token === token ? { ...x, ...s, at: Date.now() } : x))
  const poll = (token) => {
    clearInterval(timer.current)
    const t0 = Date.now()
    timer.current = setInterval(async () => {
      try {
        const s = await api.get(`/reg/verify/${token}`)
        apply(token, s)
        if (!['wait', 'opened'].includes(s.state) || Date.now() - t0 > 30 * 60000) clearInterval(timer.current)
      } catch { clearInterval(timer.current) }
    }, 2000)
  }
  const start = async () => {
    setErr(''); setCode(''); setCodeErr(''); setBusy('v')
    try {
      const r = await api.post('/reg/verify', { phone: f.phone })
      const s = await api.get(`/reg/verify/${r.token}`)
      setV({ ...r, ...s, phone: f.phone, at: Date.now() })
      if (!r.direct) poll(r.token)
    } catch (e) { setErr(e.message) } finally { setBusy('') }
  }
  const sendCode = async (c) => {
    if (busy) return
    setBusy('c'); setCodeErr('')
    try { const s = await api.post(`/reg/verify/${v.token}/code`, { code: c }); apply(v.token, s) }
    catch (e) { setCodeErr(e.message); setCode(''); api.get(`/reg/verify/${v.token}`).then((s) => apply(v.token, s)).catch(() => {}) }
    finally { setBusy('') }
  }
  const resend = async () => {
    setBusy('r'); setCodeErr(''); setCode('')
    try { const s = await api.post(`/reg/verify/${v.token}/resend`); apply(v.token, s) } catch (e) { setCodeErr(e.message) } finally { setBusy('') }
  }
  const onCode = (c) => { setCode(c); setCodeErr(''); if (c.length === (v?.code_len || 5)) sendCode(c) }
  const reset = () => { clearInterval(timer.current); setV(null); setCode(''); setCodeErr('') }
  const setPhone = (val) => { const p = fmtPhone(val); setF({ ...f, phone: p }); if (v && digits(p) !== digits(v.phone)) reset() }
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
  const el = v ? Math.floor((Date.now() - (v.at || Date.now())) / 1000) : 0
  void tick
  const codeLeft = v ? Math.max(0, (v.code_left || 0) - el) : 0
  const resendIn = v ? Math.max(0, (v.resend_in || 0) - el) : 0
  const inCode = v && ['code', 'code_expired'].includes(v.state)
  const codeDead = inCode && (v.state === 'code_expired' || codeLeft === 0)
  const step = !v ? 1 : ok ? 4 : inCode ? 3 : 2
  const s2 = v && STEP2[v.state]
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

        <div className="reg-sec">2. Telefon raqamini tasdiqlash (Telegram kodi)</div>
        {!m.bot_username && <div className="login-err"><ShieldAlert size={15} /> Telegram bot hali ulanmagan — ro'yxatdan o'tish vaqtincha ishlamaydi.</div>}
        <ol className="reg-steps">
          <li className={`reg-step ${step === 1 ? 'cur' : 'done'}`}>
            <span className="rs-n">{step > 1 ? <CheckCircle2 size={18} /> : 1}</span>
            <div className="rs-b"><b>Telegram ochilgan telefon raqamingizni yozing va «Kod olish»ni bosing</b>
              <div className="reg-phone">
                <label className="field"><span><Phone size={14} />Telefon raqami</span>
                  <input value={f.phone} onChange={(e) => setPhone(e.target.value)} inputMode="tel" placeholder="+998 90 123 45 67" disabled={!!v} /></label>
                {v ? <button type="button" className="btn ghost" onClick={reset}><RefreshCw size={16} />Raqamni o'zgartirish</button>
                  : <button type="button" className="btn tg-link" disabled={!fullPhone(f.phone) || busy === 'v' || !m.bot_username} onClick={start}>
                    {busy === 'v' ? <Loader2 className="spin" size={16} /> : <KeyRound size={16} />}Kod olish</button>}
              </div></div>
          </li>
          <li className={`reg-step ${step === 2 ? 'cur' : step > 2 ? 'done' : 'off'}`}>
            <span className="rs-n">{step > 2 ? <CheckCircle2 size={18} /> : 2}</span>
            <div className="rs-b"><b>{v?.direct ? 'Kod Telegram botingizga yuborildi' : 'Telegram botda raqamingizni yuboring'}</b>
              {step > 2 && <small>{v.direct ? 'Raqamingiz botda avval tasdiqlangan — botni ochish shart emas.' : 'Raqam mos keldi, bot kod yubordi.'}{v.tg_name ? ` Telegram: ${v.tg_name}${v.tg_username ? ` (@${v.tg_username})` : ''}` : ''}</small>}
              {step === 1 && <small>Bot sizning raqamingizni tekshiradi va 5 xonali kod yuboradi.</small>}
              {step === 2 && <div className="reg-bot">
                <div className="reg-bot-l">
                  <a className="btn tg-link big" href={v.link} target="_blank" rel="noreferrer"><Send size={17} />Telegram botni ochish</a>
                  <ul className="reg-how">
                    <li><MessageCircle size={15} /><span>Botda <b>«Start»</b> (yoki «Boshlash») tugmasini bosing</span></li>
                    <li><Smartphone size={15} /><span>Pastda chiqqan <b>«📱 Raqamni yuborish»</b> tugmasini bosing</span></li>
                    <li><KeyRound size={15} /><span>Bot sizga <b>5 xonali kod</b> yuboradi — uni 3-qadamga kiriting</span></li>
                  </ul>
                  {s2 && <div className={`reg-vstate ${s2.cls}`}>{s2.cls === 'bad' ? <ShieldAlert size={18} /> : <Loader2 className="spin" size={18} />}
                    <div><b>{s2.text}</b>
                      {v.state === 'mismatch' && <small>Telegramdagi raqam: {v.tg_phone}. Raqamni o'zgartirib, Telegram ochilgan raqamingizni kiriting.</small>}
                      {['wait', 'opened'].includes(v.state) && <small>Sahifa o'zi yangilanadi, uni yopmang.</small>}</div></div>}
                  {['mismatch', 'expired'].includes(v.state) && <button type="button" className="btn ghost" onClick={() => { reset(); start() }}><RefreshCw size={16} />Qaytadan boshlash</button>}
                </div>
                <div className="reg-bot-qr"><QR text={v.link} /><small><QrCode size={13} />Kompyuterda bo'lsangiz, telefon kamerasi bilan skanerlang</small></div>
              </div>}</div>
          </li>
          <li className={`reg-step ${step === 3 ? 'cur' : step > 3 ? 'done' : 'off'}`}>
            <span className="rs-n">{step > 3 ? <CheckCircle2 size={18} /> : 3}</span>
            <div className="rs-b"><b>Botdan kelgan 5 xonali kodni kiriting</b>
              {step === 3 && <div className="reg-codebox">
                <CodeInput len={v.code_len || 5} value={code} onChange={onCode} disabled={busy === 'c' || codeDead} bad={!!codeErr} />
                <div className="reg-code-meta">
                  {codeDead ? <span className="bad">Kodning muddati tugadi yoki urinishlar tugadi — yangi kod oling</span>
                    : <span>Kod <b>{mmss(codeLeft)}</b> amal qiladi · {v.tries_left} ta urinish</span>}
                  {v.can_resend && <button type="button" className="btn ghost sm" disabled={resendIn > 0 || busy === 'r'} onClick={resend}>
                    <RefreshCw size={14} />{resendIn > 0 ? `Qayta yuborish (${mmss(resendIn)})` : 'Kodni qayta yuborish'}</button>}
                </div>
                {busy === 'c' && <small className="hint"><Loader2 className="spin" size={13} /> Tekshirilmoqda…</small>}
                {codeErr && <div className="login-err">{codeErr}</div>}
              </div>}
              {step === 4 && <div className="reg-vstate ok"><BadgeCheck size={18} /><div><b>Telefon raqami tasdiqlandi</b><small>{f.phone}</small></div></div>}
            </div>
          </li>
        </ol>

        <div className="reg-sec">3. Foydalanish shartlari</div>
        {m.terms ? (<>
          <TermsAgree terms={m.terms} agree={agree} setAgree={setAgree} note="Belgilanmasa, ariza qabul qilinmaydi." />
        </>) : <p className="hint">Foydalanish shartlari hali e'lon qilinmagan.</p>}

        {err && <div className="login-err">{err}</div>}
        <button className="btn primary big" disabled={!ready || busy === 's'}><BookOpenCheck size={18} />{busy === 's' ? 'Yuborilmoqda…' : 'Arizani yuborish'}</button>
        {!ready && <small className="hint reg-miss">{!ok ? 'Telefon raqamini Telegram kodi bilan tasdiqlang' : !agree && needAgree ? "Foydalanish shartlari bilan tanishganingizni belgilang" : "Barcha maydonlarni to'ldiring"}</small>}
      </>)}
      <button type="button" className="btn back-btn" onClick={onBack}>← Kirish sahifasiga qaytish</button>
    </form>)
}
