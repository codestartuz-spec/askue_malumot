import { useEffect, useMemo, useRef, useState } from 'react'
import { Radio, WifiOff, Unplug, Scale, Gauge, AlertTriangle, Receipt, Activity, CalendarDays, CalendarRange, MapPin, TrendingUp,
  TrendingDown, Minus, Trophy, LayoutDashboard, RefreshCw, CalendarClock, ChevronDown, ChevronUp, X, Grid3x3, Sparkles, Play, MousePointerClick } from 'lucide-react'
import { api, qs } from '../api'
import { Empty, Spinner, useToast } from '../ui'
import { f0 } from '../kit'
import { Donut, HBars, LineChart, Spark } from '../charts'

// Dinamika / R-Dinamika → Dashboard. Bitta sahifa: ixcham buyruq paneli, umumiy holat (halqalar + asosiy ko'rsatkichlar),
// hududlar issiqlik xaritasi va 7 ta jadvalning HAR BIR ko'rsatkichi (kartochka + mini-grafik + o'zgarish), dinamika grafigi,
// donut va reyting. Ko'rsatkich manzili: { i: ustun } yoki { ratio: [a, b] } / { diff: [a, b] } / { i, pct: true }.
// dir: 1 — o'sishi yaxshi, -1 — kamayishi yaxshi, 0 — neytral.
const SECT = [
  { n: 1, title: 'Konsentratorlar holati', short: 'Konsentratorlar', icon: Radio, c: '#1d6fff', sub: 'Online / offline va obxod olish darajasi',
    dir: [0, 1, 1, -1, -1, -1, -1, -1, -1, 1, -1],
    line: { title: 'Online va 80–100% obxod ulushi', unit: '%', series: [
      { name: 'Online ulushi', s: { ratio: [2, 1] }, color: '#16a34a' }, { name: '80–100% obxod ulushi', s: { ratio: [9, 1] }, color: '#1d6fff' }] },
    donuts: [{ title: 'Obxod olish darajasi', sub: 'TP', items: [
      { name: '0%', i: 5, color: '#b91c1c' }, { name: '1–30%', i: 6, color: '#f97316' }, { name: '30–50%', i: 7, color: '#f59e0b' },
      { name: '50–80%', i: 8, color: '#0ea5e9' }, { name: '80–100%', i: 9, color: '#16a34a' }] }],
    rank: 3 },
  { n: 2, title: 'Aloqaga chiqmagan hisoblagichlar', short: 'Aloqaga chiqmagan', icon: WifiOff, c: '#dc2626', sub: "Aloqadan chiqib ketgan hisoblagichlar, muddati va iste'molchi turi",
    dir: [1, -1, -1, -1, -1, -1, -1, -1, -1, -1], pct: { 2: 'Chiqib ketganlar ulushi' },
    line: { title: 'Aloqadan chiqib ketgan va Billingda otkl.', series: [
      { name: 'Chiqib ketgan', s: { i: 1 }, color: '#dc2626' }, { name: '3 oydan ortiq', s: { i: 8 }, color: '#7f1d1d' }, { name: 'Billingda otkl.', s: { i: 9 }, color: '#334155' }] },
    donuts: [
      { title: "Muddati bo'yicha", sub: 'hisoblagich', items: [{ name: '7–30 kun', i: 6, color: '#f59e0b' }, { name: '1–3 oy', i: 7, color: '#f97316' }, { name: '3 oydan ortiq', i: 8, color: '#b91c1c' }] },
      { title: "Iste'molchi turi", sub: 'hisoblagich', items: [{ name: 'Aholi', i: 3, color: '#0ea5e9' }, { name: 'Ulgurji', i: 4, color: '#6366f1' }, { name: 'Balans', i: 5, color: '#14b8a6' }] }],
    rank: 1 },
  { n: 3, title: 'Tarmoqdan uzilgan hisoblagichlar', short: 'Tarmoqdan uzilgan', icon: Unplug, c: '#f59e0b', sub: "Tarmoqdan uzilganlar muddati va to'g'ridan-to'g'ri ulanish (peremichka)",
    dir: [1, -1, -1, -1, -1, -1, -1], pct: { 2: 'Uzilganlar ulushi' },
    line: { title: 'Tarmoqdan uzilgan va peremichka', series: [
      { name: 'Tarmoqdan uzilgan', s: { i: 1 }, color: '#f59e0b' }, { name: '30 kundan ortiq', s: { i: 5 }, color: '#b45309' }, { name: 'Peremichka', s: { i: 6 }, color: '#7c3aed' }] },
    donuts: [{ title: 'Uzilganlik muddati', sub: 'hisoblagich', items: [
      { name: '4–7 kun', i: 3, color: '#fbbf24' }, { name: '7–30 kun', i: 4, color: '#f97316' }, { name: '30 kundan ortiq', i: 5, color: '#b91c1c' }] }],
    rank: 1 },
  { n: 4, title: 'Balans hisoblagichlar va TP yuklamasi', short: 'Balans va yuklama', icon: Scale, c: '#7c3aed', sub: 'Balans hisoblagichlar obxodi, muammoli transformatorlar va yuklama',
    dir: [0, 1, 1, -1, -1, -1, -1, -1, -1, -1, -1, -1],
    line: { title: 'Muammoli TP va obxod olmaganlar', series: [
      { name: 'Muammoli TP', s: { i: 5 }, color: '#dc2626' }, { name: '3 kundan ortiq obxodsiz', s: { i: 4 }, color: '#f59e0b' }, { name: 'TP yuklamasi 0%', s: { i: 10 }, color: '#64748b' }] },
    donuts: [
      { title: 'Muammo turlari', sub: 'TP', items: [{ name: 'Quvvati kiritilmagan', i: 6, color: '#0ea5e9' }, { name: 'TT xato / nominal', i: 7, color: '#f59e0b' },
        { name: 'Sxema xato yoki cos=0', i: 8, color: '#dc2626' }, { name: 'Balans aloqaga chiqmagan', i: 9, color: '#7c3aed' }] },
      { title: 'TP yuklamasi', sub: 'TP', items: [{ name: '0%', i: 10, color: '#64748b' }, { name: '150%', i: 11, color: '#7c3aed' }] }],
    rank: 5 },
  { n: 6, title: '48 soat ichida obxod bergan hisoblagichlar', short: '48 soat obxod', icon: Gauge, c: '#16a34a', sub: "Jami va iste'molchi turlari bo'yicha 48 soatlik obxod",
    dir: [0, 1, 1, 0, 1, 1, 0, 1, 1, 0, 1, 1], pct: { 2: 'Jami: obxod ulushi', 5: 'Aholi: obxod ulushi', 8: 'Ulgurji: obxod ulushi', 11: 'Balans: obxod ulushi' },
    line: { title: '48 soatda obxod ulushi', unit: '%', series: [
      { name: 'Jami', s: { i: 2, pct: true }, color: '#1d6fff' }, { name: 'Aholi', s: { i: 5, pct: true }, color: '#16a34a' },
      { name: 'Ulgurji', s: { i: 8, pct: true }, color: '#f59e0b' }, { name: 'Balans', s: { i: 11, pct: true }, color: '#7c3aed' }] },
    donuts: [{ title: 'Obxod olmaganlar: turi', sub: 'hisoblagich', items: [
      { name: 'Aholi', diff: [3, 4], color: '#0ea5e9' }, { name: 'Ulgurji', diff: [6, 7], color: '#f59e0b' }, { name: 'Balans', diff: [9, 10], color: '#7c3aed' }] }],
    rank: 2 },
  { n: 7, title: "Balans va iste'molchi hisoblagichlari tafovuti", short: 'Balans tafovuti', icon: AlertTriangle, c: '#db2777', sub: "Balans hisoblagich o'rnatilgan TP'larda tafovut guruhlari",
    dir: [0, 0, 1, -1, -1, 1, -1, -1, -1],
    line: { title: "Me'yordan tashqari tafovut", series: [
      { name: 'Manfiy', s: { i: 3 }, color: '#7c3aed' }, { name: '20–50%', s: { i: 7 }, color: '#f59e0b' }, { name: '50–100%', s: { i: 8 }, color: '#dc2626' }] },
    donuts: [{ title: 'Tafovut taqsimoti', sub: 'TP', items: [
      { name: 'Manfiy', i: 3, color: '#7c3aed' }, { name: '0%', i: 4, color: '#64748b' }, { name: '1–10%', i: 5, color: '#16a34a' },
      { name: '10–20%', i: 6, color: '#0ea5e9' }, { name: '20–50%', i: 7, color: '#f59e0b' }, { name: '50–100%', i: 8, color: '#dc2626' }] }],
    rank: 3 },
  { n: 8, title: 'Billing va CAS dasturlaridagi tafovutlar', short: 'Billing va CAS', icon: Receipt, c: '#0891b2', sub: 'Billing va CAS dasturlari orasidagi mos kelmasliklar',
    dir: [-1, -1, -1, -1, -1, -1, -1, -1, -1, 1, 1],
    line: { title: 'Asosiy tafovutlar', series: [
      { name: 'Billing bilan almashmaydigan', s: { i: 0 }, color: '#dc2626' }, { name: 'CAS da mavjud emas', s: { i: 3 }, color: '#7c3aed' },
      { name: "CAS da bor, Billingda yo'q", s: { i: 8 }, color: '#0891b2' }] },
    donuts: [
      { title: "ASKUE ga mos bo'lmagan", sub: 'hisoblagich', items: [{ name: 'Aholi', i: 5, color: '#0ea5e9' }, { name: 'Ulgurji', i: 6, color: '#f59e0b' }] },
      { title: 'Mos kelmasliklar', sub: 'hisoblagich', items: [{ name: 'Hisob raqami', i: 1, color: '#f59e0b' }, { name: "Iste'molchi turi", i: 2, color: '#0ea5e9' }, { name: 'Dublikat', i: 7, color: '#334155' }] }],
    rank: 0 },
]

// Umumiy holat: 3 ta halqa va 6 ta asosiy ko'rsatkich (bosilsa — o'sha jadvalga o'tadi)
const RINGS = [
  { l: 'Online konsentratorlar', n: 1, s: { ratio: [2, 1] }, sub: 'CAS ga yuklanganlardan', c: '#22c55e' },
  { l: '48 soatda obxod', n: 6, s: { i: 2, pct: true }, sub: 'jami hisoblagichlardan', c: '#38bdf8' },
  { l: 'Obxod 80–100%', n: 1, s: { ratio: [9, 1] }, sub: 'konsentratorlar ulushi', c: '#a78bfa' },
]
const PULSE = [
  { l: 'Offline konsentratorlar', n: 1, s: { i: 3 }, tone: 'p-blue' },
  { l: 'Aloqadan chiqib ketgan', n: 2, s: { i: 1 }, tone: 'p-red' },
  { l: 'Tarmoqdan uzilgan', n: 3, s: { i: 1 }, tone: 'p-amber' },
  { l: 'Muammoli transformatorlar', n: 4, s: { i: 5 }, tone: 'p-violet' },
  { l: 'Manfiy tafovut', n: 7, s: { i: 3 }, tone: 'p-pink' },
  { l: 'Billing bilan almashmaydigan', n: 8, s: { i: 0 }, tone: 'p-teal' },
]
// Issiqlik xaritasi: hududlar × 7 jadvalning asosiy ko'rsatkichi (oxirgi sana)
const HEAT = [
  { l: 'Online', n: 1, s: { ratio: [2, 1] }, unit: '%', dir: 1 },
  { l: 'Chiqib ketgan', n: 2, s: { i: 2, pct: true }, unit: '%', dir: -1 },
  { l: 'Uzilgan', n: 3, s: { i: 2, pct: true }, unit: '%', dir: -1 },
  { l: 'Muammoli TP', n: 4, s: { i: 5 }, dir: -1 },
  { l: '48 soat obxod', n: 6, s: { i: 2, pct: true }, unit: '%', dir: 1 },
  { l: 'Manfiy tafovut', n: 7, s: { i: 3 }, dir: -1 },
  { l: 'Billing tafovut', n: 8, s: { i: 0 }, dir: -1 },
]

// PDF dinamikalari (Dinamika / R-Dinamika) uchun standart to'plam
export const PDF_SPEC = { sect: SECT, rings: RINGS, pulse: PULSE, heat: HEAT, empty: "Hali dinamika PDF'i yuklanmagan" }

const pnum = (p) => { if (p === null || p === undefined) return null; if (typeof p === 'number') return p; const m = String(p).match(/-?\d+(?:[.,]\d+)?/); return m ? +m[0].replace(',', '.') : null }
const r1 = (x) => Math.round(x * 10) / 10
const nn = (x) => (x === undefined ? null : x)
const pick3 = (v, s) => {
  if (s.ratio) { const a = v(s.ratio[0]), b = v(s.ratio[1]); return a === null || !b ? null : r1((a / b) * 100) }
  if (s.diff) { const a = v(s.diff[0]), b = v(s.diff[1]); return a === null || b === null ? null : Math.max(0, a - b) }
  return undefined
}
// Hudud darajasidagi qiymat (k — sana indeksi)
const val = (d, n, s, k) => {
  const pg = d.pages[n]
  if (!pg) return null
  const v = (i) => nn(pg.v?.[k]?.[i])
  const x = pick3(v, s)
  if (x !== undefined) return x
  return s.pct ? nn(pg.p?.[k]?.[s.i]) : v(s.i)
}
// Reyting qatoridagi qiymat (oxirgi sana)
const rval = (row, s) => {
  const v = (i) => nn(row.v?.[i])
  const x = pick3(v, s)
  if (x !== undefined) return x
  return s.pct ? pnum(row.p?.[s.i]) : v(s.i)
}
const fv = (v, unit) => (v === null || v === undefined ? '—' : unit === '%' ? `${String(r1(v)).replace('.', ',')}%` : f0(v))
const fd = (v, unit) => (v === null ? '' : `${v > 0 ? '+' : v < 0 ? '−' : ''}${unit === '%' ? `${String(r1(Math.abs(v))).replace('.', ',')} p.p.` : f0(Math.abs(v))}`)
const days = (a, b) => Math.round((new Date(b) - new Date(a)) / 86400000) + 1
const addD = (iso, k) => { const x = new Date(iso); x.setDate(x.getDate() + k); return x.toISOString().slice(0, 10) }
const MON = ['Yan', 'Fev', 'Mar', 'Apr', 'May', 'Iyun', 'Iyul', 'Avg', 'Sen', 'Okt', 'Noy', 'Dek']
const ml = (ym) => { const [y, m] = ym.split('-'); return `${MON[+m - 1]} ${y}` }
const dmy = (iso) => (iso ? iso.split('-').reverse().join('.') : '—')
const calm = () => typeof window !== 'undefined' && !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
const tone = (x, dir) => (x === null || x === 0 || !dir ? '' : (x > 0) === (dir > 0) ? 'g' : 'b')
const sOf = (m) => (m.unit === '%' ? { i: m.i, pct: true } : { i: m.i })

// Sanab chiquvchi raqam: ko'rinishga kirganda 0 dan qiymatgacha (DOM'ga to'g'ridan-to'g'ri yozadi — qayta render yo'q)
function Count({ v, unit, ms = 1100 }) {
  const ref = useRef(null)
  useEffect(() => {
    const el = ref.current
    if (!el) return undefined
    if (v === null || v === undefined || calm() || typeof IntersectionObserver === 'undefined') { el.textContent = fv(v, unit); return undefined }
    let raf = 0, t0 = 0
    const step = (t) => {
      if (!t0) t0 = t
      const e = Math.min(1, (t - t0) / ms), q = 1 - Math.pow(1 - e, 3)
      el.textContent = fv(unit === '%' ? v * q : Math.round(v * q), unit)
      if (e < 1) raf = requestAnimationFrame(step)
    }
    // ko'rinmaguncha haqiqiy qiymat turadi (chop etish / skrinshotda 0 chiqmasin), ko'rinishga kirganda 0 dan sanaydi
    const io = new IntersectionObserver(([en]) => { if (en.isIntersecting) { io.disconnect(); el.textContent = fv(0, unit); raf = requestAnimationFrame(step) } })
    io.observe(el)
    return () => { io.disconnect(); cancelAnimationFrame(raf); el.textContent = fv(v, unit) }
  }, [v, unit, ms])
  return <span ref={ref}>{fv(v, unit)}</span>
}

function Delta({ d, unit, dir, title }) {
  if (d === null) return null
  return <span className={`rd-dl ${tone(d, dir)}`} title={title}>{d > 0 ? <TrendingUp size={12} /> : d < 0 ? <TrendingDown size={12} /> : <Minus size={12} />}{d === 0 ? '0' : fd(d, unit)}</span>
}

const series = (d, n, s) => d.points.map((_, k) => val(d, n, s, k))
function deltas(vals) {
  const n = vals.length, last = vals[n - 1], prev = n > 1 ? vals[n - 2] : null, first = vals[0]
  return { last, dl: last !== null && prev !== null ? r1(last - prev) : null, dp: n > 2 && last !== null && first !== null ? r1(last - first) : null }
}

function Ring({ d, r, i }) {
  const vals = series(d, r.n, r.s)
  const { last, dl } = deltas(vals)
  const R = 44, C = 2 * Math.PI * R, off = C * (1 - Math.max(0, Math.min(100, last || 0)) / 100)
  return (
    <div className="rd-ring" style={{ '--c': r.c, animationDelay: `${i * 120}ms` }}>
      <svg viewBox="0 0 110 110" aria-hidden="true">
        <circle cx="55" cy="55" r={R} className="rg-bg" />
        <circle cx="55" cy="55" r={R} className="rg-fg" strokeDasharray={C} strokeDashoffset={off} style={{ '--full': C }} transform="rotate(-90 55 55)" />
        <g className="rg-orb" style={{ animationDelay: `${i * 0.8}s` }}><circle cx="55" cy="11" r="3.4" className="rg-dot" /></g>
      </svg>
      <div className="rg-t"><b><Count v={last} unit="%" /></b><Delta d={dl} unit="%" dir={1} title="Oldingi sanaga nisbatan" /></div>
      <div className="rg-l"><span>{r.l}</span><small>{r.sub}</small></div>
    </div>)
}

function Pulse({ d, p, i, go }) {
  const vals = series(d, p.n, p.s)
  const { last, dl } = deltas(vals)
  return (
    <button type="button" className={`rd-pulse ${p.tone}`} style={{ animationDelay: `${200 + i * 70}ms` }} onClick={() => go(p.n)} title="Jadvalga o'tish">
      <small>{p.l}</small>
      <b><Count v={last} /></b>
      <span className="rp-f"><Delta d={dl} dir={-1} title="Oldingi sanaga nisbatan" /><span className="rp-sp"><Spark values={vals} color="#fff" height={26} /></span></span>
    </button>)
}

function Heat({ d, setRegion, heat }) {
  const rows = d.rank?.[1] || Object.values(d.rank || {})[0] || []
  const cols = heat.filter((h) => d.pages[h.n]).map((h) => {
    const byName = {}
    for (const r of d.rank?.[h.n] || []) byName[r.name] = rval(r, h.s)
    const vs = Object.values(byName).filter((x) => x !== null)
    return { ...h, byName, lo: Math.min(...vs), hi: Math.max(...vs) }
  })
  const cell = (c, v) => {
    if (v === null || v === undefined || !Number.isFinite(c.lo)) return { background: '#eef2f7', color: '#94a3b8' }
    let t = c.hi === c.lo ? 0.5 : (v - c.lo) / (c.hi - c.lo)
    if (c.dir > 0) t = 1 - t                                   // t: 0 — yaxshi (yashil), 1 — yomon (qizil)
    const hue = Math.round(142 - t * 142)
    return { background: `hsl(${hue} 72% ${93 - t * 9}%)`, color: `hsl(${hue} 80% ${24 + t * 6}%)` }
  }
  return (
    <div className="rd-heat">
      <div className="rh-g" style={{ '--cols': cols.length }}>
        <div className="rh-h rh-n0">Hudud</div>
        {cols.map((c) => <div key={c.l} className="rh-h" title={`${c.l} (${c.dir > 0 ? "ko'p — yaxshi" : "kam — yaxshi"})`}>{c.l}</div>)}
        {rows.map((r, ri) => (
          <div key={r.name} className={`rh-row ${r.name === (d.region !== 'Jami' ? d.region : d.mine) ? 'on' : ''}`}>
            <button type="button" className="rh-name" disabled={!d.regions.includes(r.name)} onClick={() => setRegion(r.name)} title="Shu hudud bo'yicha ko'rish">{r.name}</button>
            {cols.map((c, ci) => {
              const v = c.byName[r.name]
              return <span key={c.l} className="rh-c" style={{ ...cell(c, v), animationDelay: `${ri * 26 + ci * 38}ms` }} title={`${r.name} · ${c.l}: ${fv(v, c.unit)}`}>{fv(v, c.unit)}</span>
            })}
          </div>))}
      </div>
      <div className="rh-leg"><span>Yaxshi</span><i /><span>Yomon</span><small>Rang har bir ustun ichida hududlarni solishtiradi. Hudud nomini bossangiz, dashboard o'sha hudud bo'yicha ochiladi.</small></div>
    </div>)
}

function Kpi({ d, n, m, on, onPick, c, idx }) {
  const vals = series(d, n, sOf(m))
  const { last, dl, dp } = deltas(vals)
  return (
    <button type="button" className={`rd-kc ${on ? 'on' : ''} ${last === null ? 'nil' : ''}`} style={{ '--rc': c, animationDelay: `${idx * 45}ms` }} onClick={onPick}
      title="Bosing: grafik va reyting shu ko'rsatkich bo'yicha">
      <small>{m.label}</small>
      <b><Count v={last} unit={m.unit} /></b>
      <span className="rk-d"><Delta d={dl} unit={m.unit} dir={m.dir} title="Oldingi sanaga nisbatan" />
        {dp !== null && <em title="Davr boshidan o'zgarish">davr: {dp === 0 ? '0' : fd(dp, m.unit)}</em>}</span>
      <span className="rk-sp"><Spark values={vals} color={c} height={30} /></span>
    </button>)
}

function Rank({ d, n, m, unitName, c }) {
  const [all, setAll] = useState(false)
  const hl = d.region !== 'Jami' ? d.region : d.mine || null
  const rows = (d.rank?.[n] || []).map((r) => ({ name: r.name, value: rval(r, sOf(m)) })).filter((x) => x.value !== null)
  rows.sort((a, b) => (m.dir > 0 ? a.value - b.value : b.value - a.value))
  const items = rows.map((x, k) => ({ name: `${k + 1}. ${x.name}`, value: x.value, color: x.name === hl ? '#dc2626' : c }))
  if (!items.length) return <div className="chart-empty">Ma'lumot yo'q</div>
  return (
    <>
      <HBars items={items} limit={all ? items.length : 5} unit={m.unit === '%' ? '%' : ''} />
      {items.length > 5 && <button type="button" className="rd-more" onClick={() => setAll(!all)}>
        {all ? <><ChevronUp size={14} />Yig'ish</> : <><ChevronDown size={14} />Barcha {items.length} ta {unitName.toLowerCase()}</>}</button>}
    </>)
}

function Section({ d, S, no, unitName }) {
  const ref = useRef(null)
  const [seen, setSeen] = useState(typeof IntersectionObserver === 'undefined')
  const [pick, setPick] = useState(null)
  useEffect(() => {
    const el = ref.current
    if (!el || seen) return undefined
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { setSeen(true); io.disconnect() } }, { rootMargin: '250px 0px' })
    io.observe(el)
    return () => io.disconnect()
  }, [seen])
  const pg = d.pages[S.n]
  const ind = (pg?.labels || []).map((l, i) => {
    const pc = String(l).trim() === '%'
    return { i, unit: pc ? '%' : '', label: pc ? (S.pct?.[i] || 'Ulush, %') : l, dir: S.dir[i] ?? 0 }
  })
  const cur = pick !== null ? ind[pick] : null
  const rk = cur || ind[S.rank] || ind[0]
  const ls = cur ? { title: `${cur.label}: dinamika`, unit: cur.unit, series: [{ name: cur.label, s: sOf(cur), color: S.c }] } : S.line
  const lineSeries = ls.series.map((x) => ({ name: x.name, color: x.color, values: series(d, S.n, x.s) })).filter((x) => x.values.some((v) => v !== null))
  const k = d.points.length - 1
  const pctFmt = (v) => (v === null || v === undefined ? '—' : String(r1(v)).replace('.', ','))
  return (
    <section id={`rd-s${S.n}`} ref={ref} className={`rd-sec ${seen ? 'in' : ''}`} style={{ '--sc': S.c }} data-n={S.n}>
      <header className="rd-sh">
        <i className="rd-sno">{no}</i>
        <span className="rd-sic"><S.icon size={20} /></span>
        <div className="rd-st"><h3>{S.title}</h3><p>{S.sub} · {ind.length} ta ko'rsatkich</p></div>
        {cur && <button type="button" className="rd-reset" onClick={() => setPick(null)} title="Standart ko'rinishga qaytish"><X size={14} /><span>{cur.label}</span></button>}
      </header>
      {!pg ? <div className="card pad mut">Bu jadval tanlangan davrdagi PDF'larda yo'q.</div> : !seen ? <div className="rd-ph" /> : (<>
        <div className="rd-kg" style={{ '--kc': ind.length <= 8 ? ind.length : Math.ceil(ind.length / 2) }}>{ind.map((m, idx) => (
          <Kpi key={m.i} d={d} n={S.n} m={m} c={S.c} idx={idx} on={pick === m.i} onPick={() => setPick(pick === m.i ? null : m.i)} />))}</div>
        <div className={`rd-cg d${S.donuts.length}`}>
          <div className="card rd-cc rd-line" key={`l${pick}`}>
            <h4><TrendingUp size={15} />{ls.title}</h4>
            {lineSeries.length ? <LineChart labels={d.points.map((p) => p.label)} series={lineSeries} zero={ls.unit !== '%'} unit={ls.unit || ''} height={220}
              fmt={ls.unit === '%' ? pctFmt : undefined} /> : <div className="chart-empty">Ma'lumot yo'q</div>}
          </div>
          {S.donuts.map((dn) => (
            <div key={dn.title} className="card rd-cc rd-dn">
              <h4><Gauge size={15} />{dn.title} <small className="mut">· {dmy(d.points[k]?.date)}</small></h4>
              <Donut size={150} sub={dn.sub} items={dn.items.map((x) => ({ name: x.name, color: x.color, value: Math.max(0, val(d, S.n, x.diff ? { diff: x.diff } : { i: x.i }, k) || 0) }))} />
            </div>))}
          <div className="card rd-cc rd-rank" key={`r${pick}`}>
            <h4><Trophy size={15} /><span>{unitName}: {rk.label.charAt(0).toLowerCase() + rk.label.slice(1)}</span>
              <small className="mut">· {rk.dir > 0 ? 'eng pastlari' : 'eng yuqorilari'}</small></h4>
            <Rank d={d} n={S.n} m={rk} unitName={unitName} c={S.c} />
          </div>
        </div>
      </>)}
    </section>)
}

// url — /rdash (R-Dinamika, viloyatlar) yoki /rdash/tuman (Dinamika, Qashqadaryo tumanlari)
// mine — «Jami» tanlanganda reyting va xaritada ajratib ko'rsatiladigan hudud (R-Dinamikada Qashqadaryo HETK)
// spec — jadvallar, halqalar, asosiy ko'rsatkichlar va issiqlik xaritasi to'plami (standart: PDF dinamikasi; CAS Dinamika o'zinikini beradi).
// Javobda «unit» bo'lsa (masalan tuman tanlanganda «Brigadalar») — o'sha ishlatiladi.
export default function RDash({ url = '/rdash', region0 = 'Jami', jami = 'Respublika', unit: unit0 = 'Viloyatlar', title = 'Dinamika', mine = '', spec = PDF_SPEC }) {
  const toast = useToast()
  const { rings: RINGS_, pulse: PULSE_, heat: HEAT_ } = spec
  const [q, setQ] = useState({ mode: 'kun', region: region0, date_from: '', date_to: '', months: '' })
  const [d, setD] = useState(null)
  const [busy, setBusy] = useState(false)
  const [rng, setRng] = useState({ a: '', b: '' })
  const [msel, setMsel] = useState(null)
  const [per, setPer] = useState(false)
  const [act, setAct] = useState(0)
  const [play, setPlay] = useState(0)
  const [stuck, setStuck] = useState(false)
  const load = (qq) => {
    setBusy(true)
    api.get(`${url}${qs(qq)}`).then((x) => {
      setD({ ...x, mine })
      if (x.mode === 'kun' && x.from) setRng({ a: x.from, b: x.to })
      if (x.mode === 'oy') setMsel(x.months || [])
    }).catch((e) => toast(e.message, 'err')).finally(() => setBusy(false))
  }
  useEffect(() => { load(q) }, [q])
  // qaysi jadval ko'rinib turibdi — tezkor o'tish tugmasi yonib turadi
  useEffect(() => {
    if (!d || d.empty || typeof IntersectionObserver === 'undefined') return undefined
    const els = [document.getElementById('rd-top'), ...spec.sect.map((s) => document.getElementById(`rd-s${s.n}`))].filter(Boolean)
    const io = new IntersectionObserver((es) => {
      const v = es.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)[0]
      if (v) setAct(+(v.target.dataset.n || 0))
    }, { rootMargin: '-30% 0px -60% 0px' })
    els.forEach((e) => io.observe(e))
    return () => io.disconnect()
  }, [d, play, spec])
  // pastga tushganda (telefonda) buyruq paneli yashirinadi, faqat jadvallar tugmalari qoladi
  useEffect(() => {
    let raf = 0
    const on = () => { cancelAnimationFrame(raf); raf = requestAnimationFrame(() => setStuck(window.scrollY > 320)) }
    window.addEventListener('scroll', on, { passive: true })
    return () => { window.removeEventListener('scroll', on); cancelAnimationFrame(raf) }
  }, [])
  // faqat javobda bor jadvallar (CAS: ruxsat berilganlari); PDF'da yo'q jadval bo'limi ham ko'rsatiladi
  const SECT_ = useMemo(() => (spec.only && d?.pages ? spec.sect.filter((s) => d.pages[s.n]) : spec.sect), [spec, d])
  const unit = d?.unit || unit0
  const total = useMemo(() => (d && !d.empty ? SECT_.reduce((a, s) => a + (d.pages[s.n]?.labels?.length || 0), 0) : 0), [d, SECT_])
  if (!d) return busy ? <Spinner /> : null
  if (d.empty) return <div className="card pad"><Empty icon={LayoutDashboard}>{spec.empty}</Empty></div>
  const span = rng.a && rng.b ? days(rng.a, rng.b) : 0
  const spanOk = span >= 7 && span <= 30
  const setQ2 = (x) => { setPer(false); setQ({ ...q, ...x }) }
  const quick = (k) => setQ2({ mode: 'kun', date_from: addD(d.last_date, -(k - 1)), date_to: d.last_date })
  const toggleM = (m) => setMsel((s) => (s.includes(m) ? s.filter((x) => x !== m) : [...s, m].sort()))
  const smooth = () => (calm() ? 'auto' : 'smooth')
  const go = (n) => document.getElementById(n ? `rd-s${n}` : 'rd-top')?.scrollIntoView({ behavior: smooth(), block: 'start' })
  const setRegion = (r) => { setQ2({ region: r }); go(0) }
  const labels = d.points.map((p) => p.label)
  const last = d.points[d.points.length - 1]
  const regName = d.region === 'Jami' ? jami : d.region
  const perLabel = labels.length ? `${labels[0]} — ${labels[labels.length - 1]}` : '—'
  return (
    <div className={`rd2 ${stuck && !per ? 'stuck' : ''}`} key={`${d.region}-${d.mode}-${labels.join(',')}-${play}`}>
      <div className="rd-bar">
        <div className="rd-cmd">
          <span className="rd-ttl"><i><LayoutDashboard size={17} /></i><b>{title} — Dashboard</b></span>
          <span className="rd-live" title="Oxirgi yuklangan sana"><i />{dmy(last?.date)}</span>
          <div className="seg rd-seg">
            <button className={q.mode === 'kun' ? 'on' : ''} onClick={() => setQ2({ mode: 'kun', months: '' })}><CalendarDays size={15} />Kunlik</button>
            <button className={q.mode === 'oy' ? 'on' : ''} onClick={() => setQ2({ mode: 'oy', date_from: '', date_to: '' })}><CalendarRange size={15} />Oylik</button>
          </div>
          <label className="rd-reg"><MapPin size={15} />
            <select value={d.region} onChange={(e) => setQ2({ region: e.target.value })} aria-label="Hudud">
              {d.regions.map((r) => <option key={r} value={r}>{r === 'Jami' ? `${jami} (jami)` : r}</option>)}</select></label>
          <button type="button" className={`rd-per ${per ? 'on' : ''}`} onClick={() => setPer(!per)} title="Davrni tanlash">
            <CalendarClock size={15} /><span>{perLabel}</span><small>{d.points.length} {d.mode === 'oy' ? 'oy' : 'kun'}</small><ChevronDown size={14} /></button>
          <span className="grow" />
          <button className="btn ghost sm" onClick={() => setPlay(play + 1)} title="Animatsiyani qayta ko'rsatish"><Play size={14} /></button>
          <button className="btn ghost sm" onClick={() => load(q)} title="Yangilash"><RefreshCw size={14} className={busy ? 'spin' : ''} /></button>
        </div>
        {per && (d.mode === 'kun' ? (
          <div className="rd-perp">
            <span className="mut">Oraliq (7–30 kun):</span>
            <input type="date" value={rng.a} min={d.first_date} max={d.last_date} onChange={(e) => setRng({ ...rng, a: e.target.value })} />
            <span>—</span>
            <input type="date" value={rng.b} min={d.first_date} max={d.last_date} onChange={(e) => setRng({ ...rng, b: e.target.value })} />
            <button className="btn primary sm" disabled={!spanOk} onClick={() => setQ2({ mode: 'kun', date_from: rng.a, date_to: rng.b })}>Ko'rsatish</button>
            {span > 0 && !spanOk && <small className="zv-red">{span} kun — 7 dan 30 gacha bo'lishi kerak</small>}
            <span className="grow" />
            <button className="btn ghost sm" onClick={() => setQ2({ date_from: '', date_to: '' })}>Oxirgi 7 kun</button>
            <button className="btn ghost sm" onClick={() => quick(14)}>14 kun</button>
            <button className="btn ghost sm" onClick={() => quick(30)}>30 kun</button>
          </div>) : (
          <div className="rd-perp rd-months">
            <span className="mut">Oylar (oyning oxirgi yuklangan kuni):</span>
            {(d.available_months || []).map((m) => (
              <button key={m} type="button" className={`rd-mchip ${msel?.includes(m) ? 'on' : ''}`} onClick={() => toggleM(m)}>{ml(m)}</button>))}
            <span className="grow" />
            <button className="btn primary sm" disabled={!msel?.length} onClick={() => setQ2({ months: msel.join(',') })}>Ko'rsatish</button>
            <button className="btn ghost sm" onClick={() => setQ2({ months: '' })}>Oxirgi 12 oy</button>
          </div>))}
        <nav className="rd-jump">
          <button type="button" className={act === 0 ? 'on' : ''} onClick={() => go(0)}><Activity size={14} />Umumiy holat</button>
          {SECT_.map((s, i) => (
            <button key={s.n} type="button" style={{ '--sc': s.c }} className={act === s.n ? 'on' : ''} onClick={() => go(s.n)}><i>{i + 1}</i>{s.short}</button>))}
        </nav>
      </div>

      {d.points.length < 2 && <div className="alert info"><AlertTriangle size={16} />Tanlangan davrda bitta sana bor — o'zgarishlarni ko'rish uchun kengroq davr tanlang.</div>}

      <div className="rd-top" id="rd-top" data-n="0">
        <div className="rd-hero2">
          <div className="rh-head"><b>Umumiy holat</b><span>{regName} · {d.mode === 'oy' ? 'oylik' : 'kunlik'} · {perLabel}</span>
            <em className="rd-cnt"><Sparkles size={13} />{SECT_.length} jadval · {total} ko'rsatkich</em></div>
          <div className="rd-rings">{RINGS_.map((r, i) => <Ring key={r.l} d={d} r={r} i={i} />)}</div>
        </div>
        <div className="rd-pulses">{PULSE_.map((p, i) => <Pulse key={p.l} d={d} p={p} i={i} go={go} />)}</div>
      </div>

      {(d.rank?.[1] || Object.values(d.rank || {})[0] || []).length > 1 && (
        <div className="card rd-heatc">
          <h4><Grid3x3 size={16} />{unit} kesimida asosiy ko'rsatkichlar <small className="mut">· {dmy(last?.date)} holatiga</small></h4>
          <Heat d={d} setRegion={setRegion} heat={HEAT_} />
        </div>)}

      <div className="rd-hint"><MousePointerClick size={15} />Istalgan ko'rsatkich kartochkasini bossangiz, o'sha bo'limdagi grafik va reyting shu ko'rsatkich bo'yicha qayta chiziladi.</div>
      {SECT_.map((S, i) => <Section key={S.n} d={d} S={S} no={i + 1} unitName={unit} />)}
    </div>)
}
