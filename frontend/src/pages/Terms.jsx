import { Fragment, useCallback, useEffect, useRef, useState } from 'react'
import { ArrowDown, BookOpenCheck, CheckCircle2, Eye, EyeOff, FileClock, FileText, History, KeyRound, LogOut, Save, ScrollText, Search, ShieldCheck, UserX } from 'lucide-react'
import { api, qs } from '../api'
import { useAuth } from '../auth'
import { Empty, Logo, Modal, Pager, Spinner, useDebounced, useToast } from '../ui'
import { dt } from '../fmt'
import EnergyBackground from '../bg'

// Shartlar matni: «## » — sarlavha, «- » — ro'yxat, **qalin**, bo'sh qator — xatboshi
function inline(s) {
  return s.split(/(\*\*[^*]+\*\*)/g).map((p, i) => (p.startsWith('**') && p.endsWith('**') ? <b key={i}>{p.slice(2, -2)}</b> : <Fragment key={i}>{p}</Fragment>))
}
export function TermsText({ title, body }) {
  const out = []
  let list = null
  ;(body || '').split('\n').forEach((raw, i) => {
    const l = raw.trim()
    if (l.startsWith('- ')) { (list ||= []).push(<li key={i}>{inline(l.slice(2))}</li>); return }
    if (list) { out.push(<ul key={`u${i}`}>{list}</ul>); list = null }
    if (!l) return
    if (l.startsWith('## ')) out.push(<h4 key={i}>{inline(l.slice(3))}</h4>)
    else if (l.startsWith('# ')) out.push(<h3 key={i}>{inline(l.slice(2))}</h3>)
    else out.push(<p key={i}>{inline(l)}</p>)
  })
  if (list) out.push(<ul key="ul-end">{list}</ul>)
  return <div className="terms-text">{title && <h3 className="terms-h">{title}</h3>}{out}</div>
}

// Shartlar oynasi: matn oxirigacha o'qilgach pastdagi «Tanishdim» tugmasi faollashadi; bosilsa — belgilanadi va yopiladi
export function TermsModal({ terms, onClose, onAgree }) {
  const box = useRef(null)
  const [read, setRead] = useState(false)
  const check = useCallback(() => { const el = box.current; if (el && el.scrollTop + el.clientHeight >= el.scrollHeight - 30) setRead(true) }, [])
  useEffect(() => { const t = setTimeout(check, 150); return () => clearTimeout(t) }, [check])
  const down = () => box.current?.scrollBy({ top: box.current.clientHeight * 0.8, behavior: 'smooth' })
  return (
    <Modal wide icon={BookOpenCheck} title={`Foydalanish shartlari · ${terms.version}-versiya`} onClose={onClose}
      footer={<div className="tm-foot">
        <span className={`tm-hint ${read ? 'ok' : ''}`}>{read ? <><CheckCircle2 size={15} />Shartlar o'qildi</> : <><ArrowDown size={15} />Tugma faollashishi uchun matnni oxirigacha o'qing</>}</span>
        {!read && <button type="button" className="btn ghost" onClick={down}><ArrowDown size={16} />Pastga</button>}
        <button type="button" className="btn primary tm-ok" disabled={!read} onClick={() => { onAgree(); onClose() }}><CheckCircle2 size={17} />Tanishdim</button></div>}>
      <div className="terms-box tm-box" ref={box} onScroll={check}><TermsText title={terms.title} body={terms.body} /></div>
    </Modal>)
}

// Formadagi qator: «Tanishish» tugmasi oynani ochadi; tanishilgach yashil belgi
export function TermsAgree({ terms, agree, setAgree, note, autoOpen }) {
  const [open, setOpen] = useState(!!autoOpen)
  return (<>
    <div className={`terms-row ${agree ? 'on' : ''}`}>
      <span className="terms-row-ic">{agree ? <CheckCircle2 size={22} /> : <FileText size={22} />}</span>
      <div className="terms-row-t"><b>{agree ? 'Foydalanish shartlari bilan tanishdim va roziman' : 'Foydalanish shartlari bilan tanishing'}</b>
        <small>{agree ? `${terms.version}-versiya. ${note || ''}` : "Tugmani bosing, shartlarni o'qing va oyna pastidagi «Tanishdim» tugmasini bosing."}</small></div>
      <button type="button" className={`btn ${agree ? 'ghost' : 'primary'}`} onClick={() => setOpen(true)}><BookOpenCheck size={16} />{agree ? "Qayta ko'rish" : 'Tanishish'}</button>
    </div>
    {open && <TermsModal terms={terms} onClose={() => setOpen(false)} onAgree={() => setAgree(true)} />}
  </>)
}

function GateShell({ children }) {
  return (<div className="login-wrap gate-wrap"><EnergyBackground />{children}
    <div className="login-foot">© {new Date().getFullYear()} • «CodeStart» MChJ tomonidan ishlab chiqilgan</div></div>)
}

// Tizimga kirgan tuman xodimi shartlarning yangi versiyasini tasdiqlamaguncha shu oyna turadi
export function TermsGate() {
  const { user, reload, logout } = useAuth()
  const [t, setT] = useState(null)
  const [ok, setOk] = useState(false)
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => { api.get('/auth/terms').then((r) => setT(r.terms)).catch((e) => setErr(e.message)) }, [])
  const accept = async () => {
    setBusy(true); setErr('')
    try { await api.post('/auth/terms/accept', { version: t.version, agree: true }); await reload() }
    catch (e) { setErr(e.message); if (/yangilangan/.test(e.message)) api.get('/auth/terms').then((r) => { setT(r.terms); setOk(false) }) }
    finally { setBusy(false) }
  }
  return (
    <GateShell>
      <div className="login-card gate-card">
        <div className="login-logo"><Logo theme="light" height={64} /></div>
        <div className="login-title"><BookOpenCheck size={18} /><span>Foydalanish shartlari</span></div>
        <p className="login-sub">{user.full_name || user.username}, foydalanish shartlari {user.terms_ver ? 'yangilandi' : "bilan tanishing"}. Tizimdan foydalanishni davom ettirish uchun ular bilan tanishib, tasdiqlang.</p>
        {!t ? (err ? <div className="login-err">{err}</div> : <Spinner />) : (<>
          <div className="terms-ver mut"><FileClock size={14} />{t.version}-versiya · {dt(t.created_at)}</div>
          <TermsAgree autoOpen terms={t} agree={ok} setAgree={setOk} note="Tanishgan vaqtingiz, versiya va IP manzil jurnalga yoziladi." />
          {err && <div className="login-err">{err}</div>}
          <button className="btn primary big" disabled={!ok || busy} onClick={accept}><CheckCircle2 size={18} />{busy ? 'Saqlanmoqda…' : 'Tasdiqlash va davom etish'}</button></>)}
        <button type="button" className="btn back-btn" onClick={logout}><LogOut size={16} />Tizimdan chiqish</button>
      </div>
    </GateShell>)
}

// Bot orqali berilgan vaqtinchalik parol bilan birinchi kirish: yangi parol o'rnatilmaguncha shu oyna turadi
export function PasswordGate() {
  const { user, reload, logout } = useAuth()
  const [f, setF] = useState({ old: '', a: '', b: '' })
  const [show, setShow] = useState(false)
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const weak = f.a.length > 0 && (f.a.length < 8 || !/\d/.test(f.a) || !/[A-Za-z]/.test(f.a))
  const save = async (e) => {
    e.preventDefault(); setErr('')
    if (f.a !== f.b) { setErr('Yangi parollar bir xil emas'); return }
    setBusy(true)
    try { await api.post('/auth/change-password', { old_password: f.old, new_password: f.a }); await reload() }
    catch (x) { setErr(x.message) } finally { setBusy(false) }
  }
  const T = show ? 'text' : 'password'
  return (
    <GateShell>
      <form className="login-card" onSubmit={save}>
        <div className="login-logo"><Logo theme="light" height={64} /></div>
        <div className="login-title"><KeyRound size={18} /><span>Parolni almashtiring</span></div>
        <p className="login-sub">{user.full_name || user.username}, xush kelibsiz! Telegram bot orqali berilgan vaqtinchalik parolni o'zingiz biladigan yangi parolga almashtiring.</p>
        <label className="input-ic"><KeyRound size={18} /><input type={T} placeholder="Vaqtinchalik parol (botdagi)" value={f.old} onChange={(e) => setF({ ...f, old: e.target.value })} autoComplete="current-password" autoFocus />
          <button type="button" className="eye" onClick={() => setShow(!show)} tabIndex={-1}>{show ? <EyeOff size={18} /> : <Eye size={18} />}</button></label>
        <label className="input-ic"><ShieldCheck size={18} /><input type={T} placeholder="Yangi parol" value={f.a} onChange={(e) => setF({ ...f, a: e.target.value })} autoComplete="new-password" /></label>
        <label className="input-ic"><ShieldCheck size={18} /><input type={T} placeholder="Yangi parolni takrorlang" value={f.b} onChange={(e) => setF({ ...f, b: e.target.value })} autoComplete="new-password" /></label>
        <small className={`pw-rule ${weak ? 'bad' : ''}`}>Kamida 8 belgi, harf va raqam bo'lsin. Parolni hech kimga bermang.</small>
        {err && <div className="login-err">{err}</div>}
        <button className="btn primary big" disabled={busy || !f.old || weak || f.a.length < 8 || !f.b}><Save size={18} />{busy ? 'Saqlanmoqda…' : 'Saqlash va kirish'}</button>
        <button type="button" className="btn back-btn" onClick={logout}><LogOut size={16} />Tizimdan chiqish</button>
      </form>
    </GateShell>)
}

// ----------------------------------------------------------------------------- Sozlamalar → Foydalanish shartlari
function Editor({ d, onSaved }) {
  const toast = useToast()
  const cur = d.current
  const [f, setF] = useState({ title: cur?.title || d.default_title, body: cur?.body || '', minor: false, note: '' })
  const [busy, setBusy] = useState(false)
  const [ask, setAsk] = useState(false)
  const changed = !cur || f.body.trim() !== cur.body || f.title.trim() !== cur.title
  const save = async () => {
    setBusy(true)
    try { await onSaved(await api.post('/terms', f)); setAsk(false); setF((x) => ({ ...x, minor: false, note: '' })); toast(f.minor ? 'Kichik tuzatish saqlandi' : 'Yangi versiya e\'lon qilindi') }
    catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  return (
    <div className="terms-ed">
      <section className="card pad set-card">
        <h3><ScrollText size={20} />Matnni tahrirlash {cur && <span className="tag blue">joriy: {cur.version}-versiya</span>}</h3>
        <label className="field"><span>Sarlavha</span><input value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} maxLength={200} /></label>
        <label className="field"><span>Matn</span><textarea className="terms-ta" rows={22} value={f.body} onChange={(e) => setF({ ...f, body: e.target.value })} /></label>
        <small className="hint">Belgilash: satr boshida <code>## </code> — bo'lim sarlavhasi, <code>- </code> — ro'yxat bandi, <code>**matn**</code> — qalin.</small>
        <label className={`ack-opt ${f.minor ? 'on' : ''}`}><input type="checkbox" checked={f.minor} disabled={!cur} onChange={(e) => setF({ ...f, minor: e.target.checked })} />
          <i><FileClock size={18} /></i><span><b>Kichik tuzatish</b><small>Imlo yoki texnik tuzatish: matn yangilanadi, lekin tuman xodimlaridan qayta tasdiqlash so'ralmaydi.
            Belgilanmasa — yangi versiya e'lon qilinadi va har bir tuman xodimi keyingi so'rovda uni tasdiqlamaguncha tizimdan foydalana olmaydi.</small></span></label>
        <label className="field"><span>Izoh (nima o'zgardi, ixtiyoriy)</span><input value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} maxLength={300} /></label>
        <div className="row-btns"><button className="btn primary" disabled={busy || !changed || f.body.trim().length < 50} onClick={() => (f.minor ? save() : setAsk(true))}><Save size={16} />{f.minor ? 'Tuzatishni saqlash' : "Yangi versiyani e'lon qilish"}</button>
          {!changed && <span className="hint">Matn o'zgarmagan</span>}</div>
      </section>
      <section className="card pad set-card prev-card">
        <h3><Eye size={20} />Ko'rinishi <small className="mut">ariza formasida va tasdiqlash oynasida</small></h3>
        <div className="terms-box"><TermsText title={f.title} body={f.body} /></div>
      </section>
      {ask && <Modal title="Yangi versiya e'lon qilinsinmi?" icon={ScrollText} onClose={() => setAsk(false)}
        footer={<><button className="btn ghost" onClick={() => setAsk(false)}>Bekor qilish</button><button className="btn primary" disabled={busy} onClick={save}>E'lon qilish</button></>}>
        <p>Barcha tuman xodimlari (Tuman rahbari va Tuman muhandisi) yangi versiyani tasdiqlamaguncha tizimdan foydalana olmaydi.</p></Modal>}
    </div>)
}

function Versions({ d }) {
  const [open, setOpen] = useState(null)
  return (
    <div className="card tcard"><div className="tbl-scroll"><table className="list">
      <thead><tr><th>Versiya</th><th>Turi</th><th>Izoh</th><th>Kim</th><th>Sana</th><th className="num">Tanishganlar</th><th /></tr></thead>
      <tbody>{d.versions.map((v) => (
        <tr key={v.version} className="clickable" onClick={() => setOpen(v)}>
          <td><b>{v.version}</b>{v.version === d.current?.version && <span className="tag green ml">joriy</span>}</td>
          <td>{v.minor ? <span className="tag">kichik tuzatish</span> : <span className="tag blue">yangi versiya</span>}</td>
          <td>{v.note || <span className="mut">—</span>}</td><td>{v.created_by}</td><td className="nowrap">{dt(v.created_at)}</td>
          <td className="num">{v.accepted}</td><td><Eye size={16} /></td></tr>))}</tbody></table></div>
      {open && <Modal wide title={`${open.version}-versiya`} icon={History} onClose={() => setOpen(null)}><div className="terms-box tall"><TermsText title={open.title} body={open.body} /></div></Modal>}
    </div>)
}

function Journal({ d }) {
  const toast = useToast()
  const [f, setF] = useState({ version: '', q: '', date_from: '', date_to: '' })
  const [page, setPage] = useState(1)
  const [r, setR] = useState(null)
  const q = useDebounced(f.q)
  useEffect(() => { setPage(1) }, [f.version, q, f.date_from, f.date_to])
  useEffect(() => { api.get(`/terms/log${qs({ ...f, q, page, size: 50 })}`).then(setR).catch((e) => toast(e.message, 'err')) }, [f.version, q, f.date_from, f.date_to, page])
  if (!r) return <Spinner />
  return (<>
    {r.required > 0 && <div className={`card pad terms-pend ${r.pending.length ? 'warn' : 'ok'}`}>
      <h4>{r.pending.length ? <UserX size={17} /> : <CheckCircle2 size={17} />}
        {r.pending.length ? `${r.pending.length} ta tuman xodimi ${r.required}-versiyani hali tasdiqlamagan` : `Barcha tuman xodimlari (${r.staff_total}) ${r.required}-versiyani tasdiqlagan`}</h4>
      {r.pending.length > 0 && <div className="tags">{r.pending.map((p) => <span key={p.id} className={`tag ${p.is_active ? 'amber' : ''}`} title={`${p.role}, ${p.districts}`}>{p.full_name || p.username} <small>· {p.districts}</small></span>)}</div>}
      {r.pending.length > 0 && <small className="hint">Ular keyingi kirishda tasdiqlash oynasini ko'radi; tasdiqlamaguncha tizimdan foydalana olmaydi.</small>}
    </div>}
    <div className="card tcard">
      <div className="filters pad-f">
        <select value={f.version} onChange={(e) => setF({ ...f, version: e.target.value })}><option value="">Barcha versiyalar</option>{d.versions.filter((v) => !v.minor).map((v) => <option key={v.version} value={v.version}>{v.version}-versiya</option>)}</select>
        <div className="searchbar sm"><Search size={16} /><input placeholder="F.I.Sh., login yoki IP…" value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} /></div>
        <input type="date" value={f.date_from} onChange={(e) => setF({ ...f, date_from: e.target.value })} /><input type="date" value={f.date_to} onChange={(e) => setF({ ...f, date_to: e.target.value })} />
        <span className="mut">{r.total} ta yozuv</span>
      </div>
      {r.items.length === 0 ? <Empty icon={ScrollText}>Yozuv yo'q.</Empty> : (
        <div className="tbl-scroll"><table className="list">
          <thead><tr><th>№</th><th>Xodim</th><th>Login</th><th>Lavozim</th><th>Versiya</th><th>Qayerda</th><th>Vaqti</th><th>IP manzil</th></tr></thead>
          <tbody>{r.items.map((x, i) => (
            <tr key={x.id}><td className="mut">{(page - 1) * 50 + i + 1}</td><td><b>{x.full_name || '—'}</b></td>
              <td>{x.username ? `@${x.username}` : <span className="mut">ariza №{x.app_id}</span>}</td><td>{x.role || <span className="mut">—</span>}</td>
              <td><span className="tag blue">{x.version}</span></td><td>{x.place === 'ariza' ? 'Ro\'yxatdan o\'tishda' : 'Tizimga kirishda'}</td>
              <td className="nowrap">{dt(x.accepted_at)}</td><td className="mono">{x.ip || '—'}</td></tr>))}</tbody></table></div>)}
      {r.total > 50 && <div className="jr-pg"><Pager page={page} size={50} total={r.total} onPage={setPage} /></div>}
    </div></>)
}

export default function TermsAdmin() {
  const toast = useToast()
  const [d, setD] = useState(null)
  const [t, setT] = useState('matn')
  useEffect(() => { api.get('/terms').then(setD).catch((e) => toast(e.message, 'err')) }, [])
  if (!d) return <Spinner />
  const TABS = [{ k: 'matn', label: 'Matn', icon: ScrollText }, { k: 'versiyalar', label: `Versiyalar (${d.versions.length})`, icon: History }, { k: 'jurnal', label: 'Tanishish jurnali', icon: BookOpenCheck }]
  return (
    <div className="terms-admin">
      <div className="chips">{TABS.map((x) => <button key={x.k} className={`chip ${t === x.k ? 'on' : ''}`} onClick={() => setT(x.k)}><x.icon size={14} />{x.label}</button>)}
        {d.required > 0 && <span className="hint">Tuman xodimlaridan talab qilinadigan versiya: <b>{d.required}</b></span>}</div>
      {t === 'matn' && <Editor d={d} onSaved={setD} />}
      {t === 'versiyalar' && <Versions d={d} />}
      {t === 'jurnal' && <Journal d={d} />}
    </div>)
}
