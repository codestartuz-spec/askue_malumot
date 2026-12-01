import { useCallback, useState } from 'react'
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


// ---------------------------------------------------------------- ustun sarlavhasi bo'yicha saralash (ko'p qatorli sarlavhali jadvallar)
// Birinchi bosish: raqamli ustunda «eng ko'pdan», nomda «A→Z»; ikkinchisi — teskari; uchinchisi — dastlabki tartib.
export function useColSort() {
  const [s, setS] = useState(null)
  const toggle = (k, desc = true) => setS((c) => { const f = desc ? -1 : 1; return !c || c.k !== k ? { k, dir: f } : c.dir === f ? { k, dir: -f } : null })
  const clear = useCallback(() => setS(null), [])
  return { s, toggle, clear }
}
export function sortRows(rows, s, get) {
  if (!s) return rows
  return [...rows].sort((a, b) => {
    const x = get(a), y = get(b)
    const c = typeof x === 'string' || typeof y === 'string' ? String(x).localeCompare(String(y), 'ru', { numeric: true }) : x - y
    return c * s.dir
  })
}
/** Sarlavha katagining ustun raqami (0 — nom ustuni, 1… — ma'lumot ustunlari). Faqat eng pastki qatordagi (bargli) kataklar saralanadi, qolganlari null. */
export function headCols(head) {
  const R = head.length, occ = head.map(() => []), out = head.map(() => [])
  head.forEach((row, i) => {
    let c = 0
    row.forEach((h, j) => {
      while (occ[i][c]) c++
      const rs = h.rs || 1, cs = h.cs || 1
      for (let a = 0; a < rs; a++) for (let b = 0; b < cs; b++) if (occ[i + a]) occ[i + a][c + b] = true
      out[i][j] = i + rs >= R ? c : null
      c += cs
    })
  })
  return out
}
/** Ma'lumot ustuni qiymati (n — son, t — foiz matni, p — nisbat, d — oldingi sanaga nisbatan o'zgarish). */
export function colValue(c, r) {
  const cur = r.cur || {}
  if (c.t === 'n') return cur[c.m] || 0
  if (c.t === 't') return parseFloat(String(cur[c.m] || '0').replace(',', '.')) || 0
  if (c.t === 'p') return cur[c.den] > 0 ? (cur[c.num] || 0) / cur[c.den] : 0
  return r.base ? (cur[c.m] || 0) - (r.base[c.m] || 0) : 0
}
export const sortAttrs = (sort, k) => k === null || k === undefined ? {}
  : { 'data-srt': sort.s?.k === k ? 'on' : '1', onClick: () => sort.toggle(k, k !== 0 && k !== 'name'), 'aria-sort': sort.s?.k !== k ? 'none' : sort.s.dir === 1 ? 'ascending' : 'descending', title: 'Saralash uchun bosing' }
export function SortMark({ sort, k }) {
  if (k === null || k === undefined) return null
  const on = sort.s?.k === k
  const Ic = !on ? ArrowUpDown : sort.s.dir === 1 ? ArrowUp : ArrowDown
  return <Ic size={12} className="sm" aria-hidden="true" />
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
