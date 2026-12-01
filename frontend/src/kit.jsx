import { useState } from 'react'
import { ArrowUp, ArrowDown, ArrowUpDown, Download } from 'lucide-react'

// Umumiy jadval/dashboard bo'laklari (Yo'qotishlar va Elektron aktlar bo'limlari uchun)
export const f0 = (v) => (v === null || v === undefined ? '—' : Math.round(v).toLocaleString('ru-RU'))
export const p1 = (v) => (v === null || v === undefined ? '—' : `${v.toFixed(1).replace('.', ',')}%`)

// ---------------------------------------------------------------- tartiblash (barcha jadvallar uchun)
// Sarlavhani bosish: o'sish → kamayish → dastlabki tartib.
export function useSort() {
  const [s, setS] = useState(null)
  const toggle = (k) => setS((c) => (!c || c.k !== k ? { k, dir: 1 } : c.dir === 1 ? { k, dir: -1 } : null))
  const apply = (rows, get = (r, k) => r[k]) => {
    if (!s) return rows
    const val = (r) => get(r, s.k)
    const isNil = (v) => v === null || v === undefined || v === ''
    return [...rows].sort((a, b) => {
      const x = val(a), y = val(b)
      if (isNil(x) || isNil(y)) return isNil(x) && isNil(y) ? 0 : isNil(x) ? 1 : -1 // bo'sh qiymatlar doim oxirida
      const c = typeof x === 'string' || typeof y === 'string' ? String(x).localeCompare(String(y), 'ru', { numeric: true }) : x - y
      return c * s.dir
    })
  }
  return { s, toggle, apply }
}

export function SortTh({ sort, k, children, className = '', ...rest }) {
  const on = sort.s?.k === k
  const Ic = !on ? ArrowUpDown : sort.s.dir === 1 ? ArrowUp : ArrowDown
  return (
    <th {...rest} className={`srt ${on ? 'on' : ''} ${className}`} onClick={() => sort.toggle(k)} aria-sort={!on ? 'none' : sort.s.dir === 1 ? 'ascending' : 'descending'} title="Tartiblash">
      <span className="srt-i">{children}<Ic size={12} className="srt-ic" /></span>
    </th>
  )
}

// Yuklab olish: bitta tanlanadigan ro'yxat
export function DownloadSelect({ options, onPick }) {
  const [busy, setBusy] = useState(false)
  return (
    <label className="dl-sel"><Download size={15} />
      <select value="" disabled={busy} onChange={async (e) => { const o = options[+e.target.value]; if (!o) return; setBusy(true); try { await o.run() } finally { setBusy(false) } if (onPick) onPick() }}>
        <option value="">{busy ? 'Tayyorlanmoqda…' : 'Yuklab olish'}</option>
        {options.map((o, i) => <option key={o.label} value={i}>{o.label}</option>)}
      </select>
    </label>
  )
}

export function Trend({ d, bad = true, unit = '' }) {
  if (d === null || d === undefined) return <span className="kpi-d none">—</span>
  if (Math.abs(d) < 1e-9) return <span className="kpi-d none">o'zgarmagan</span>
  const up = d > 0
  return <span className={`kpi-d ${up === bad ? 'red' : 'green'}`}>{up ? <ArrowUp size={13} strokeWidth={3} /> : <ArrowDown size={13} strokeWidth={3} />}{unit === '%' ? `${Math.abs(d).toFixed(1).replace('.', ',')} p.p.` : f0(Math.abs(d))}</span>
}

export function Kpi({ icon: Icon, label, value, d, bad, tone = 'blue', sub, unit }) {
  return (
    <div className={`kpi tone-${tone}`}>
      <i className="kpi-ic"><Icon size={22} /></i>
      <div className="kpi-b">
        <small>{label}</small>
        <b>{unit === '%' ? p1(value) : f0(value)}</b>
        <div className="kpi-f"><Trend d={d} bad={bad} unit={unit} />{sub && <em>{sub}</em>}</div>
      </div>
    </div>
  )
}

export const Card = ({ icon: Icon, title, sub, children }) => (
  <section className="card chart-card"><h3><Icon size={18} />{title}{sub && <small>{sub}</small>}</h3>{children}</section>
)
