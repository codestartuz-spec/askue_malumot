import { useEffect, useState } from 'react'
import { ScrollText, Search, Download, FileSpreadsheet, X, MousePointerClick, FileDown, PanelsTopLeft, Layers, Monitor, Smartphone } from 'lucide-react'
import { api, download, qs } from '../api'
import { useAuth } from '../auth'
import { Empty, Pager, Spinner, useDebounced, useToast } from '../ui'
import { dt } from '../fmt'

const NAMES = { upload: "Ma'lumot yuklash", brigada_tahrir: 'Brigada tahriri', tp_biriktirish: 'TP biriktirish', "brigada_qo'shildi": "Brigada qo'shildi", "brigada_o'chirildi": "UB bo'limi o'chirildi",
  "xodim_qo'shildi": "Xodim qo'shildi", "xodim_o'zgardi": "Xodim o'zgardi", parol: 'Parol', kirish: 'Tizimga kirdi', chiqish: 'Tizimdan chiqdi',
  kirish_xato: 'Kirish xatosi', qurilma_blok: 'Qurilma bloklandi', qurilma_ochildi: 'Qurilma ochildi', qurilma_chiqarish: 'Qurilmadan chiqarildi', qurilma_ochirildi: "Qurilma o'chirildi", mehmon_muddat: 'Mehmon muddati tugadi', telegram_bog: "Telegram bog'landi", parol_tiklash: 'Parol tiklandi (bot)',
  agq_yuklash: 'Qashqadaryo AG PDF yuklandi', agq_ochirish: "Qashqadaryo AG ma'lumoti o'chirildi", telegram_agq: 'Qashqadaryo AG Telegramga yuborildi',
  ag_yuklash: 'AG PDF yuklandi', ag_ochirish: "AG ma'lumoti o'chirildi", telegram_ag: 'AG Telegramga yuborildi',
  nation_yuklash: 'Respublika PDF yuklandi', nation_ochirish: "Respublika ma'lumoti o'chirildi", telegram_nation: 'Respublika Telegramga yuborildi',
  loss_saqlash: "Yo'qotishlar jadvali saqlandi", loss_ochirish: "Yo'qotishlar jadvali o'chirildi", loss_sozlama: "Yo'qotishlar sozlamasi",
  loss_yuklab_olish: "Yo'qotishlar yuklab olindi", audit_eksport: 'Jurnal eksporti', sozlama: "Sozlama o'zgardi", "xodim_ochirildi": "Xodim o'chirildi", "tuman_qo'shildi": "Tuman qo'shildi", "tuman_o'zgardi": "Tuman o'zgardi", "tuman_o'chirildi": "Tuman o'chirildi", tuman_kalitlari: "Tuman bog'lanishlari", royxat_yuklash: "Nomma-nom ro'yxatlar yuklandi", royxat_yuborish: "Nomma-nom ro'yxatlar Telegramga yuborildi" }
NAMES.sahifa = 'Sahifa ochildi'
NAMES.yuklab_olish = 'Yuklab oldi'
export const label = (a) => NAMES[a] || a
const EMPTY = { q: '', user: '', action: '', ip: '', date_from: '', date_to: '', kind: '' }

// Jurnal turlari: amal (har qanday o'zgarish), sahifa (ochilgan sahifa), yuklash (yuklab olingan / ochilgan fayl)
export const KINDS = [
  { k: '', t: 'Hammasi', icon: Layers },
  { k: 'amal', t: 'Amallar', icon: MousePointerClick },
  { k: 'sahifa', t: 'Sahifalar', icon: PanelsTopLeft },
  { k: 'yuklash', t: 'Yuklab olishlar', icon: FileDown },
]
export function KindChips({ value, onChange, counts }) {
  const all = counts ? Object.values(counts).reduce((a, b) => a + b, 0) : null
  return (
    <div className="aud-kinds" role="tablist" aria-label="Jurnal turi">{KINDS.map((x) => {
      const n = counts ? (x.k ? counts[x.k] || 0 : all) : null
      return <button key={x.k} role="tab" aria-selected={value === x.k} className={`aud-kind ${x.k || 'all'} ${value === x.k ? 'on' : ''}`} onClick={() => onChange(x.k)}>
        <x.icon size={15} /><span>{x.t}</span>{n != null && <b>{n.toLocaleString('uz')}</b>}</button>
    })}</div>)
}
export const KindTag = ({ r }) => <span className={`tag aud-k ${r.kind || 'amal'}`}>{label(r.action)}</span>
export const DevCell = ({ r }) => r.device
  ? <span className="aud-dev" title={r.device}>{/iPhone|iPad|Android/.test(r.device) ? <Smartphone size={13} /> : <Monitor size={13} />}{r.device}</span>
  : <span className="mut">—</span>

export default function Audit() {
  const { can } = useAuth()
  const toast = useToast()
  const [page, setPage] = useState(1)
  const [f, setF] = useState(EMPTY)
  const [facets, setFacets] = useState({ actions: [], users: [] })
  const [d, setD] = useState(null)
  const q = useDebounced(f.q)
  const filters = { ...f, q }
  const key = JSON.stringify(filters)
  useEffect(() => { api.get('/audit/facets').then(setFacets).catch(() => {}) }, [])
  useEffect(() => { setPage(1) }, [key])
  useEffect(() => {
    let alive = true
    api.get(`/audit${qs({ page, size: 50, ...filters })}`).then((r) => alive && setD(r)).catch((e) => toast(e.message, 'err'))
    return () => { alive = false }
  }, [page, key])  
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const dirty = Object.values(f).some(Boolean)
  const exp = (fmt) => download(`/audit/export${qs({ fmt, ...filters })}`, `audit.${fmt}`).catch((e) => toast(e.message, 'err'))
  return (
    <div className="aud">
      <div className="card head-card"><div className="titles"><h2 className="ttl">Harakatlar jurnali</h2><p className="sub">Har bir xodimning amallari, ochgan sahifalari va yuklab olgan fayllari — vaqt, IP va qurilma bilan.</p></div></div>
      <KindChips value={f.kind} onChange={(k) => setF({ ...f, kind: k })} />
      <div className="card aud-filters">
        <label className="aud-search"><Search size={16} /><input value={f.q} onChange={set('q')} placeholder="Qidirish: tafsilot, login, IP, amal…" /></label>
        <select value={f.user} onChange={set('user')} aria-label="Foydalanuvchi"><option value="">Barcha foydalanuvchilar</option>{facets.users.map((u) => <option key={u}>{u}</option>)}</select>
        <select value={f.action} onChange={set('action')} aria-label="Amal"><option value="">Barcha amallar</option>{facets.actions.map((a) => <option key={a} value={a}>{label(a)}</option>)}</select>
        <input value={f.ip} onChange={set('ip')} placeholder="IP manzil" className="aud-ip" aria-label="IP manzil" />
        <input type="date" value={f.date_from} onChange={set('date_from')} aria-label="Sanadan" />
        <input type="date" value={f.date_to} onChange={set('date_to')} aria-label="Sanagacha" />
        {dirty && <button className="btn ghost" onClick={() => setF(EMPTY)}><X size={15} />Tozalash</button>}
        {can('report.download') && <span className="aud-exp"><button className="btn" onClick={() => exp('csv')}><Download size={15} />CSV</button>
          <button className="btn" onClick={() => exp('xlsx')}><FileSpreadsheet size={15} />Excel</button></span>}
      </div>
      <div className="card tcard">
        {!d ? <Spinner /> : d.items.length === 0 ? <Empty icon={ScrollText}>{dirty ? 'Filtrga mos yozuv topilmadi' : "Jurnal bo'sh"}</Empty> : (
          <div className="tbl-scroll"><table className="list">
            <thead><tr><th>Vaqt</th><th>Foydalanuvchi</th><th>Amal</th><th>Tafsilot</th><th>IP manzil</th><th>Qurilma</th></tr></thead>
            <tbody>{d.items.map((r) => <tr key={r.id}><td className="mut nowrap">{dt(r.created_at)}</td><td className="b">{r.username}</td><td><KindTag r={r} /></td><td className="wrap">{r.detail}</td><td className="mono nowrap">{r.ip || '—'}</td><td><DevCell r={r} /></td></tr>)}</tbody>
          </table></div>)}
        {d && <div className="pager-wrap"><span className="mut">Jami: {d.total.toLocaleString('uz')}</span><Pager page={page} size={50} total={d.total} onPage={setPage} /></div>}
      </div>
    </div>
  )
}
