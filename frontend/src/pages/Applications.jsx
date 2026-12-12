import { useEffect, useState } from 'react'
import { BadgeCheck, Briefcase, CheckCircle2, ClipboardCheck, Copy, History, IdCard, KeyRound, MapPinned, Pencil, Phone, RefreshCw, Save, Search, Send, User, UserCheck, UserX, XCircle } from 'lucide-react'
import { api, qs } from '../api'
import { useAuth } from '../auth'
import { Empty, Modal, Spinner, useDebounced, useToast } from '../ui'
import { dt } from '../fmt'

// Ro'yxatdan o'tish arizalari: tuman xodimlari formadan yuborgan arizalar. Tasdiqlansa — xodim yaratiladi va login/parol
// bot orqali yuboriladi; rad etilsa — sababi botga yuboriladi.
const ST = { new: { label: "Ko'rib chiqilmoqda", cls: 'amber' }, approved: { label: 'Tasdiqlangan', cls: 'green' }, rejected: { label: 'Rad etilgan', cls: 'red' } }

const form = (a) => ({ full_name: a.full_name || '', tabel: a.tabel || '', role: a.role, district_id: a.district_id ? String(a.district_id) : '' })

function AppModal({ a: a0, districts, roles, onClose, onDone }) {
  const toast = useToast()
  const [a, setA] = useState(a0)                   // saqlangandan keyin yangilanadi
  const [f, setF] = useState(() => form(a0))
  const dirty = JSON.stringify(f) !== JSON.stringify(form(a))
  const bad = f.full_name.trim().split(/\s+/).length < 2 || f.tabel.trim().length < 2 || !f.district_id
  const [mode, setMode] = useState('')            // '' | reject
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [res, setRes] = useState(null)             // tasdiqlash natijasi (bot xabari yetmagan bo'lsa — parol)
  const pend = a.status === 'new'
  const save = async () => {                        // F.I.Sh., tabel, lavozim, tuman — tarix bilan saqlanadi
    const r = await api.put(`/reg/apps/${a.id}`, { ...f, full_name: f.full_name.trim(), tabel: f.tabel.trim(), district_id: Number(f.district_id) })
    setA(r.app); setF(form(r.app)); onDone()
    return r.app
  }
  const doSave = async () => {
    setBusy(true)
    try { await save(); toast("Ariza ma'lumotlari saqlandi") } catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  const approve = async () => {
    setBusy(true)
    try {
      if (dirty) await save()
      const r = await api.post(`/reg/apps/${a.id}/approve`, {}); setRes(r); onDone(); toast(`Tasdiqlandi: ${r.app.username}`)
    } catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  const reject = async () => {
    setBusy(true)
    try { await api.post(`/reg/apps/${a.id}/reject`, { reason }); toast('Ariza rad etildi'); onDone(); onClose() }
    catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  const x = res?.app || a
  return (
    <Modal wide icon={ClipboardCheck} title={`Ariza №${a.id}`} onClose={onClose}
      footer={pend && !res ? (mode === 'reject'
        ? <><button className="btn ghost" onClick={() => setMode('')}>Orqaga</button><span className="grow" /><button className="btn danger" disabled={busy || reason.trim().length < 3} onClick={reject}><XCircle size={16} />Rad etish</button></>
        : <><button className="btn ghost del" onClick={() => setMode('reject')}><UserX size={16} />Rad etish…</button><span className="grow" />
          {dirty && <button className="btn ghost" disabled={busy || bad} onClick={doSave}><Save size={16} />Saqlash</button>}
          <button className="btn primary" disabled={busy || bad} onClick={approve} title={dirty ? "O'zgarishlar avval saqlanadi" : ''}><UserCheck size={16} />{busy ? 'Bajarilmoqda…' : dirty ? 'Saqlash va tasdiqlash' : 'Tasdiqlash'}</button></>)
        : <button className="btn ghost" onClick={onClose}>Yopish</button>}>
      <div className="ap-d">
        <div className="ap-who"><div className="ap-av"><User size={26} /></div><div><b>{x.full_name}</b><span className={`tag ${ST[x.status]?.cls}`}>{ST[x.status]?.label}</span></div></div>
        <dl className="ud-dl">
          <dt><IdCard size={14} />Tabel raqami</dt><dd><b>{x.tabel}</b></dd>
          <dt><Briefcase size={14} />Lavozim</dt><dd>{x.role_title}</dd>
          <dt><MapPinned size={14} />Tuman</dt><dd>{x.district || '—'}</dd>
          <dt><Phone size={14} />Telefon</dt><dd>{a.phone} {a.verified_at && <span className="tag green"><BadgeCheck size={12} />Telegramda tasdiqlangan</span>}</dd>
          <dt><Send size={14} />Telegram</dt><dd>{a.tg_name || '—'}{a.tg_username && <span className="mut"> @{a.tg_username}</span>} <span className="mono mut">· {a.chat_id}</span></dd>
          <dt>Shartlar</dt><dd>{a.terms_ver ? <span className="tag blue">{a.terms_ver}-versiya bilan tanishgan</span> : '—'}</dd>
          <dt>Yuborilgan</dt><dd>{dt(a.submitted_at)} <span className="mono mut">· IP {a.ip || '—'}</span></dd>
          {x.reviewed_at && <><dt>Ko'rib chiqdi</dt><dd>{x.reviewed_by} · {dt(x.reviewed_at)}</dd></>}
          {x.username && <><dt>Login</dt><dd><b className="mono">{x.username}</b></dd></>}
          {x.reason && <><dt>{x.status === 'rejected' ? 'Rad etish sababi' : "O'zgartirildi"}</dt><dd>{x.reason}</dd></>}
          {x.notify && <><dt>Bot xabari</dt><dd className={/yuborilmadi/i.test(x.notify) ? 'bad' : ''}>{x.notify}</dd></>}
        </dl>
        {pend && !res && mode !== 'reject' && (
          <div className="ap-edit">
            <div className="perm-title"><Pencil size={16} />Ariza ma'lumotlarini to'g'rilash (kerak bo'lsa)</div>
            <div className="two">
              <label className="field"><span><User size={14} />F.I.Sh.</span><input value={f.full_name} maxLength={150} onChange={(e) => setF({ ...f, full_name: e.target.value })} /></label>
              <label className="field"><span><IdCard size={14} />Tabel raqami</span><input className="mono" value={f.tabel} maxLength={20} onChange={(e) => setF({ ...f, tabel: e.target.value.replace(/\s/g, '') })} /></label>
              <label className="field"><span><Briefcase size={14} />Lavozim</span><select value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })}>{['tuman', 'muhandis'].map((r) => <option key={r} value={r}>{roles[r]?.title || r}</option>)}</select></label>
              <label className="field"><span><MapPinned size={14} />Tuman</span><select value={f.district_id} onChange={(e) => setF({ ...f, district_id: e.target.value })}><option value="">—</option>{districts.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
            </div>
            {dirty && <small className="hint warn">Saqlanmagan o'zgarishlar bor. Telefon va Telegram o'zgartirilmaydi — ular bot orqali tasdiqlangan.</small>}
            <small className="hint">Tasdiqlansa: login (tabel raqami + F.I.Sh. bosh harflari) va 8 belgili parol yaratiladi va xodimga Telegram bot orqali yuboriladi.
              Birinchi kirishda parolni almashtirish so'raladi. Qo'shimcha tumanlarni keyin «Xodimlar va ruxsatlar» bo'limida berasiz.</small>
          </div>)}
        {x.edits?.length > 0 && (
          <div className="ap-hist">
            <div className="perm-title"><History size={16} />O'zgarishlar tarixi</div>
            {[...x.edits].reverse().map((e, i) => (
              <div key={i} className="ap-hrow"><small className="mut">{dt(e.at)} · <b>{e.by}</b></small>
                {e.changes.map((c, j) => <div key={j}><span className="mut">{c.field}:</span> <s>{c.old || '—'}</s> → <b>{c.new}</b></div>)}</div>))}
          </div>)}
        {mode === 'reject' && <label className="field"><span>Rad etish sababi (xodimga bot orqali yuboriladi)</span>
          <textarea rows={3} autoFocus value={reason} onChange={(e) => setReason(e.target.value)} maxLength={500} placeholder="Masalan: tabel raqami noto'g'ri ko'rsatilgan" /></label>}
        {res?.password && <div className="ap-pw"><KeyRound size={18} /><div><b>Bot xabari yetib bormadi — login va parolni xodimga o'zingiz yetkazing:</b>
          <span className="mono">Login: {res.app.username} · Parol: {res.password}</span></div>
          <button className="icon-btn" title="Nusxa olish" onClick={() => navigator.clipboard?.writeText(`Login: ${res.app.username}\nParol: ${res.password}`).then(() => toast('Nusxa olindi'))}><Copy size={16} /></button></div>}
        {res && !res.password && <div className="ap-ok"><CheckCircle2 size={18} />Xodim yaratildi: <b className="mono">{res.app.username}</b>. Login va parol Telegram bot orqali yuborildi.</div>}
      </div>
    </Modal>)
}

export default function Applications() {
  const toast = useToast()
  const { boot } = useAuth()
  const [status, setStatus] = useState('new')
  const [q, setQ] = useState('')
  const [dist, setDist] = useState('')
  const [d, setD] = useState(null)
  const [districts, setDistricts] = useState([])
  const [open, setOpen] = useState(null)
  const qq = useDebounced(q)
  const load = () => api.get(`/reg/apps${qs({ status, q: qq, district_id: dist })}`).then(setD).catch((e) => toast(e.message, 'err'))
  useEffect(() => { load() }, [status, qq, dist])
  useEffect(() => { api.get('/reg/meta').then((m) => setDistricts(m.districts)).catch(() => {}) }, [])
  useEffect(() => { const t = setInterval(load, 30000); return () => clearInterval(t) }, [status, qq, dist])
  const c = d?.counts || {}
  const total = (c.new || 0) + (c.approved || 0) + (c.rejected || 0)
  const link = `${window.location.origin}/royxat`
  return (
    <div className="usr apps">
      <div className="card head-card">
        <div className="titles"><h2 className="ttl">Ro'yxatdan o'tish arizalari</h2>
          <p className="sub">Tuman rahbari va tuman muhandislari kirish sahifasidagi «Ro'yxatdan o'tish» formasi orqali yuborgan arizalar. Telefon raqami Telegram bot orqali tasdiqlangan.
            Natija xodimga bot orqali avtomatik yuboriladi.</p></div>
        <div className="filters">
          <div className="usr-stats">
            {[['new', ClipboardCheck, ''], ['approved', UserCheck, 'green'], ['rejected', UserX, 'red'], ['all', User, '']].map(([k, I, cls]) => (
              <button key={k} className={`us ${cls} ${status === k ? 'on' : ''}`} onClick={() => setStatus(k)}><I size={16} /><b>{k === 'all' ? total : c[k] || 0}</b>{k === 'all' ? 'Hammasi' : ST[k].label}</button>))}
          </div>
          <select value={dist} onChange={(e) => setDist(e.target.value)}><option value="">Barcha tumanlar</option>{districts.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select>
          <div className="searchbar sm usr-search"><Search size={16} /><input placeholder="F.I.Sh., tabel, telefon yoki login…" value={q} onChange={(e) => setQ(e.target.value)} /></div>
          <div className="spacer" />
          <button className="btn ghost" title="Forma havolasini nusxalash" onClick={() => navigator.clipboard?.writeText(link).then(() => toast(`Nusxa olindi: ${link}`))}><Copy size={16} />Forma havolasi</button>
          <button className="icon-btn" title="Yangilash" onClick={load}><RefreshCw size={16} /></button>
        </div>
      </div>
      {!d ? <Spinner /> : d.items.length === 0 ? <div className="card pad"><Empty icon={ClipboardCheck}>{status === 'new' ? "Ko'rib chiqiladigan ariza yo'q." : 'Ariza topilmadi.'}</Empty></div> : (
        <div className="card tcard"><div className="tbl-scroll"><table className="list usr-tbl ap-tbl">
          <thead><tr><th>№</th><th>F.I.Sh.</th><th>Tabel</th><th>Lavozim</th><th>Tuman</th><th>Telefon</th><th>Yuborilgan</th><th>Holat</th></tr></thead>
          <tbody>{d.items.map((a) => (
            <tr key={a.id} className="usr-row" onClick={() => setOpen(a)} tabIndex={0} onKeyDown={(e) => e.key === 'Enter' && setOpen(a)}>
              <td className="mut">{a.id}</td>
              <td><b>{a.full_name}</b>{a.username && <small className="mut mono"> @{a.username}</small>}</td>
              <td className="mono">{a.tabel}</td><td>{a.role_title}</td><td>{a.district}</td>
              <td className="nowrap">{a.phone} {a.verified_at && <BadgeCheck size={14} className="ok-ic" />}</td>
              <td className="nowrap mut">{dt(a.submitted_at)}</td>
              <td><span className={`tag ${ST[a.status]?.cls}`}>{ST[a.status]?.label}</span>{a.reviewed_by && <small className="mut"> · {a.reviewed_by}</small>}</td>
            </tr>))}</tbody></table></div></div>)}
      {open && <AppModal a={open} districts={districts} roles={boot.roles || {}} onClose={() => setOpen(null)} onDone={load} />}
    </div>)
}
