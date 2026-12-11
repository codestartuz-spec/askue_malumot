import { useEffect, useMemo, useState } from 'react'
import { Radio, Wifi, WifiOff, Database, Gauge, Link2Off, Unplug, Zap, Scale, AlertTriangle, Receipt, Copy, FileWarning, Activity,
  CalendarDays, CalendarRange, MapPin, TrendingUp, TrendingDown, Minus, Trophy, LayoutDashboard, RefreshCw, Plug, BatteryWarning, Users } from 'lucide-react'
import { api, qs } from '../api'
import { Empty, Spinner, useToast } from '../ui'
import { f0 } from '../kit'
import { Donut, GroupBars, HBars, LineChart, Spark } from '../charts'

// R-Dinamika → Dashboard: yuklangan R-Dynamic PDF'lar bo'yicha kunlik (7–30 kun) yoki oylik (oyning oxirgi kuni) grafiklar.
// Har bir jadval uchun alohida dashboard. Ko'rsatkich manzili: [sahifa, ustun] — sahifa ichki raqami (1,2,3,4,6,7,8).
const P = (n, i) => [n, i]
const DASH = [
  { k: 'konc', title: 'Konsentratorlar', icon: Radio, sub: 'Online / offline va obxod olish darajasi',
    kpis: [
      { l: 'CAS ga yuklangan', r: P(1, 1), icon: Database, tone: 'blue' },
      { l: 'Online', r: P(1, 2), icon: Wifi, tone: 'green', good: true, pct: [P(1, 2), P(1, 1)] },
      { l: 'Offline', r: P(1, 3), icon: WifiOff, tone: 'red' },
      { l: '3 kundan ortiq offline', r: P(1, 4), icon: BatteryWarning, tone: 'amber' },
      { l: 'Obxod 80–100%', r: P(1, 9), icon: Gauge, tone: 'teal', good: true, pct: [P(1, 9), P(1, 1)] },
      { l: 'Hisoblagichi biriktirilmagan', r: P(1, 10), icon: Unplug, tone: 'dark' }],
    charts: [
      { t: 'line', title: 'Online ulushi, %', unit: '%', series: [{ name: 'Online %', ratio: [P(1, 2), P(1, 1)], color: '#16a34a' }] },
      { t: 'line', title: 'Offline konsentratorlar', series: [{ name: 'Offline', r: P(1, 3), color: '#dc2626' }, { name: '3 kundan ortiq', r: P(1, 4), color: '#f59e0b' }] },
      { t: 'donut', title: 'Obxod olish darajasi (oxirgi sana)', sub: 'TP', items: [
        { name: '0%', r: P(1, 5), color: '#b91c1c' }, { name: '1–30%', r: P(1, 6), color: '#f97316' }, { name: '30–50%', r: P(1, 7), color: '#f59e0b' },
        { name: '50–80%', r: P(1, 8), color: '#0ea5e9' }, { name: '80–100%', r: P(1, 9), color: '#16a34a' }] },
      { t: 'bars', title: 'Past obxodli konsentratorlar (0–80%)', series: [
        { name: '0%', r: P(1, 5), color: '#b91c1c' }, { name: '1–30%', r: P(1, 6), color: '#f97316' }, { name: '30–50%', r: P(1, 7), color: '#f59e0b' }, { name: '50–80%', r: P(1, 8), color: '#0ea5e9' }] }],
    rank: { title: 'offline konsentratorlar', r: P(1, 3) } },
  { k: 'aloqa', title: 'Aloqa va obxod', icon: Link2Off, sub: "Aloqadan chiqib ketgan, Billing otkl, peremichka va 48 soatlik obxod",
    kpis: [
      { l: 'Aloqadan chiqib ketgan', r: P(2, 1), icon: Link2Off, tone: 'red' },
      { l: 'Chiqib ketganlar ulushi', p: P(2, 2), icon: Activity, tone: 'amber', unit: '%' },
      { l: 'Billingda otkl. status', r: P(2, 9), icon: Plug, tone: 'dark' },
      { l: "To'g'ridan-to'g'ri (peremichka)", r: P(3, 6), icon: Zap, tone: 'violet' },
      { l: 'Tarmoqdan uzilgan', r: P(3, 1), icon: Unplug, tone: 'red' },
      { l: '48 soatda obxod', ratio: [P(6, 1), P(6, 0)], icon: Gauge, tone: 'green', good: true, unit: '%' }],
    charts: [
      { t: 'line', title: 'Aloqadan chiqib ketgan, Billing otkl va peremichka', series: [
        { name: 'Aloqadan chiqib ketgan', r: P(2, 1), color: '#dc2626' }, { name: 'Billingda otkl.', r: P(2, 9), color: '#334155' },
        { name: 'Peremichka', r: P(3, 6), color: '#7c3aed' }, { name: 'Tarmoqdan uzilgan', r: P(3, 1), color: '#f59e0b' }] },
      { t: 'line', title: '48 soat ichida obxod, %', unit: '%', series: [
        { name: 'Jami', ratio: [P(6, 1), P(6, 0)], color: '#1d6fff' }, { name: 'Aholi', ratio: [P(6, 4), P(6, 3)], color: '#16a34a' },
        { name: 'Ulgurji', ratio: [P(6, 7), P(6, 6)], color: '#f59e0b' }, { name: 'Balans', ratio: [P(6, 10), P(6, 9)], color: '#7c3aed' }] },
      { t: 'donut', title: 'Chiqib ketganlar: muddati (oxirgi sana)', sub: 'hisoblagich', items: [
        { name: '7–30 kun', r: P(2, 6), color: '#f59e0b' }, { name: '1–3 oy', r: P(2, 7), color: '#f97316' }, { name: '3 oydan ortiq', r: P(2, 8), color: '#b91c1c' }] },
      { t: 'donut', title: 'Chiqib ketganlar: iste\'molchi turi', sub: 'hisoblagich', items: [
        { name: 'Aholi', r: P(2, 3), color: '#0ea5e9' }, { name: 'Ulgurji', r: P(2, 4), color: '#6366f1' }, { name: 'Balans', r: P(2, 5), color: '#14b8a6' }] }],
    rank: { title: 'aloqadan chiqib ketgan', r: P(2, 1) } },
  { k: 'balans', title: 'Balans va yuklama', icon: Scale, sub: 'Balans hisoblagichlar va transformatorlar yuklamasi',
    kpis: [
      { l: 'CAS ga yuklangan', r: P(4, 1), icon: Database, tone: 'blue' },
      { l: 'Umuman obxod olmagan', r: P(4, 3), icon: WifiOff, tone: 'red' },
      { l: '3 kundan ortiq obxod olmagan', r: P(4, 4), icon: BatteryWarning, tone: 'amber' },
      { l: 'Muammoli transformatorlar', r: P(4, 5), icon: AlertTriangle, tone: 'red' },
      { l: 'TP yuklamasi 0%', r: P(4, 10), icon: Minus, tone: 'dark' },
      { l: 'TP yuklamasi 150%', r: P(4, 11), icon: Zap, tone: 'violet' }],
    charts: [
      { t: 'line', title: 'Muammoli TP va 3 kundan ortiq obxod olmagan', series: [
        { name: 'Muammoli TP', r: P(4, 5), color: '#dc2626' }, { name: '3+ kun obxodsiz', r: P(4, 4), color: '#f59e0b' }, { name: 'Umuman obxodsiz', r: P(4, 3), color: '#334155' }] },
      { t: 'line', title: 'TP yuklamasi', series: [{ name: '0%', r: P(4, 10), color: '#64748b' }, { name: '150%', r: P(4, 11), color: '#7c3aed' }] },
      { t: 'donut', title: 'Muammo turlari (oxirgi sana)', sub: 'TP', items: [
        { name: 'Quvvati kiritilmagan', r: P(4, 6), color: '#0ea5e9' }, { name: 'TT xato / nominal', r: P(4, 7), color: '#f59e0b' },
        { name: 'Sxema xato yoki cos=0', r: P(4, 8), color: '#dc2626' }, { name: 'Balans aloqaga chiqmagan', r: P(4, 9), color: '#7c3aed' }] },
      { t: 'bars', title: 'Muammo turlari dinamikasi', series: [
        { name: 'Quvvati kiritilmagan', r: P(4, 6), color: '#0ea5e9' }, { name: 'TT xato', r: P(4, 7), color: '#f59e0b' },
        { name: 'Sxema xato', r: P(4, 8), color: '#dc2626' }, { name: 'Balans aloqasiz', r: P(4, 9), color: '#7c3aed' }] }],
    rank: { title: 'muammoli transformatorlar', r: P(4, 5) } },
  { k: 'tafovut', title: 'Balans tafovuti', icon: AlertTriangle, sub: "Balans va iste'molchi hisoblagichlari o'rtasidagi tafovut",
    kpis: [
      { l: "Balans hisoblagich o'rnatilgan TP", r: P(7, 2), icon: Scale, tone: 'blue' },
      { l: 'Manfiy tafovut', r: P(7, 3), icon: TrendingDown, tone: 'red' },
      { l: 'Tafovut 0%', r: P(7, 4), icon: Minus, tone: 'dark' },
      { l: 'Tafovut 1–10%', r: P(7, 5), icon: Gauge, tone: 'green', good: true },
      { l: 'Tafovut 20–50%', r: P(7, 7), icon: AlertTriangle, tone: 'amber' },
      { l: 'Tafovut 50–100%', r: P(7, 8), icon: FileWarning, tone: 'red' }],
    charts: [
      { t: 'donut', title: 'Tafovut taqsimoti (oxirgi sana)', sub: 'TP', items: [
        { name: 'Manfiy', r: P(7, 3), color: '#7c3aed' }, { name: '0%', r: P(7, 4), color: '#64748b' }, { name: '1–10%', r: P(7, 5), color: '#16a34a' },
        { name: '10–20%', r: P(7, 6), color: '#0ea5e9' }, { name: '20–50%', r: P(7, 7), color: '#f59e0b' }, { name: '50–100%', r: P(7, 8), color: '#dc2626' }] },
      { t: 'line', title: "Me'yordan tashqari tafovut", series: [
        { name: 'Manfiy', r: P(7, 3), color: '#7c3aed' }, { name: '50–100%', r: P(7, 8), color: '#dc2626' }, { name: '20–50%', r: P(7, 7), color: '#f59e0b' }] },
      { t: 'bars', title: 'Tafovut guruhlari dinamikasi', wide: true, series: [
        { name: '0%', r: P(7, 4), color: '#64748b' }, { name: '1–10%', r: P(7, 5), color: '#16a34a' }, { name: '10–20%', r: P(7, 6), color: '#0ea5e9' },
        { name: '20–50%', r: P(7, 7), color: '#f59e0b' }, { name: '50–100%', r: P(7, 8), color: '#dc2626' }] }],
    rank: { title: 'manfiy tafovut', r: P(7, 3) } },
  { k: 'billing', title: 'Billing va CAS', icon: Receipt, sub: 'Billing va CAS dasturlaridagi tafovutlar',
    kpis: [
      { l: 'Billing bilan almashmaydigan', r: P(8, 0), icon: Receipt, tone: 'red' },
      { l: 'Hisob raqami mos emas', r: P(8, 1), icon: FileWarning, tone: 'amber' },
      { l: 'CAS da mavjud emas', r: P(8, 3), icon: Database, tone: 'violet' },
      { l: "ASKUE ga mos bo'lmagan", r: P(8, 4), icon: AlertTriangle, tone: 'red' },
      { l: 'Dublikat hisoblagichlar', r: P(8, 7), icon: Copy, tone: 'dark' },
      { l: 'CAS da bor, Billingda yo\'q', r: P(8, 8), icon: Users, tone: 'blue' }],
    charts: [
      { t: 'line', title: 'Asosiy tafovutlar', series: [
        { name: 'Billing bilan almashmaydigan', r: P(8, 0), color: '#dc2626' }, { name: 'CAS da mavjud emas', r: P(8, 3), color: '#7c3aed' },
        { name: "CAS da bor, Billingda yo'q", r: P(8, 8), color: '#1d6fff' }] },
      { t: 'line', title: "ASKUE ga mos bo'lmagan", series: [{ name: 'Jami', r: P(8, 4), color: '#dc2626' }, { name: 'Aholi', r: P(8, 5), color: '#0ea5e9' }, { name: 'Ulgurji', r: P(8, 6), color: '#f59e0b' }] },
      { t: 'donut', title: "ASKUE ga mos bo'lmagan: turi (oxirgi sana)", sub: 'hisoblagich', items: [
        { name: 'Aholi', r: P(8, 5), color: '#0ea5e9' }, { name: 'Ulgurji', r: P(8, 6), color: '#f59e0b' }] },
      { t: 'bars', title: 'Mos kelmasliklar', series: [
        { name: 'Hisob raqami', r: P(8, 1), color: '#f59e0b' }, { name: 'Iste\'molchi turi', r: P(8, 2), color: '#0ea5e9' }, { name: 'Dublikat', r: P(8, 7), color: '#334155' }] }],
    rank: { title: 'Billing bilan almashmaydigan', r: P(8, 0) } },
]

const get = (d, [n, i], k) => { const v = d.pages[n]?.v?.[k]?.[i]; return v === undefined ? null : v }
const getp = (d, [n, i], k) => { const v = d.pages[n]?.p?.[k]?.[i]; return v === undefined ? null : v }
const ratio = (d, [a, b], k) => { const x = get(d, a, k), y = get(d, b, k); return x === null || !y ? null : Math.round((x / y) * 1000) / 10 }
const valOf = (d, m, k) => (m.ratio ? ratio(d, m.ratio, k) : m.p ? getp(d, m.p, k) : get(d, m.r, k))
const fv = (v, unit) => (v === null || v === undefined ? '—' : unit === '%' ? `${String(v).replace('.', ',')}%` : f0(v))
const days = (a, b) => Math.round((new Date(b) - new Date(a)) / 86400000) + 1
const addD = (iso, k) => { const x = new Date(iso); x.setDate(x.getDate() + k); return x.toISOString().slice(0, 10) }
const MON = ['Yan', 'Fev', 'Mar', 'Apr', 'May', 'Iyun', 'Iyul', 'Avg', 'Sen', 'Okt', 'Noy', 'Dek']
const ml = (ym) => { const [y, m] = ym.split('-'); return `${MON[+m - 1]} ${y}` }

function Kpi({ d, m, i }) {
  const n = d.points.length
  const vals = d.points.map((_, k) => valOf(d, m, k))
  const last = vals[n - 1], prev = n > 1 ? vals[n - 2] : null, first = vals[0]
  const dl = last !== null && prev !== null ? Math.round((last - prev) * 10) / 10 : null
  const dp = last !== null && first !== null && n > 1 ? Math.round((last - first) * 10) / 10 : null
  const good = (x) => (x === 0 || x === null ? '' : (x > 0) === !!m.good ? 'g' : 'b')
  const pct = m.pct ? (() => { const x = get(d, m.pct[0], n - 1), y = get(d, m.pct[1], n - 1); return x !== null && y ? ((x / y) * 100).toFixed(1).replace('.', ',') : null })() : null
  const Ic = m.icon
  return (
    <div className={`rd-kpi ${m.tone}`} style={{ animationDelay: `${i * 70}ms` }}>
      <div className="rd-kt"><i className="rd-ic"><Ic size={18} /></i><small>{m.l}</small></div>
      <b className="rd-kv">{fv(last, m.unit)}{pct && <span className="rd-kpct">{pct}%</span>}</b>
      <div className="rd-kd">
        {dl !== null && <span className={`rd-dl ${good(dl)}`}>{dl > 0 ? <TrendingUp size={13} /> : dl < 0 ? <TrendingDown size={13} /> : <Minus size={13} />}
          {dl > 0 ? '+' : ''}{fv(dl, m.unit)}</span>}
        {dp !== null && n > 2 && <span className="rd-dp" title="Davr boshidan o'zgarish">davr: {dp > 0 ? '+' : ''}{fv(dp, m.unit)}</span>}
      </div>
      <div className="rd-spark"><Spark values={vals} color={`var(--rc)`} /></div>
    </div>)
}

function Chart({ d, c, labels }) {
  const n = d.points.length
  if (c.t === 'donut') {
    const items = c.items.map((x) => ({ name: x.name, color: x.color, value: Math.max(0, get(d, x.r, n - 1) || 0) }))
    return <Donut items={items} sub={c.sub} size={180} />
  }
  const series = c.series.map((s) => ({ name: s.name, color: s.color, values: d.points.map((_, k) => (s.ratio ? ratio(d, s.ratio, k) : get(d, s.r, k))) }))
    .filter((s) => s.values.some((v) => v !== null))
  if (!series.length) return <div className="chart-empty">Ma'lumot yo'q</div>
  if (c.t === 'bars') return <GroupBars labels={labels} series={series.map((s) => ({ ...s, values: s.values.map((v) => v || 0) }))} height={c.wide ? 280 : 230} width={c.wide ? 1250 : 640} />
  return <LineChart labels={labels} series={series} zero={c.unit !== '%'} unit={c.unit || ''} height={230} fmt={c.unit === '%' ? (v) => (v === null || v === undefined ? '—' : (Math.round(v * 10) / 10).toString().replace('.', ',')) : undefined} />
}

function Rank({ d, rk }) {
  const hl = d.region !== 'Jami' ? d.region : null
  const rows = d.rank[rk.r[0]] || []
  const items = rows.map((r) => ({ name: r.name, value: r.v[rk.r[1]] || 0 })).sort((a, b) => b.value - a.value)
    .map((x, i) => ({ ...x, name: `${i + 1}. ${x.name}`, color: x.name === hl ? '#dc2626' : '#1d6fff' }))
  return <HBars items={items} limit={14} />
}

// url — /rdash (R-Dinamika, viloyatlar) yoki /rdash/tuman (Dinamika, Qashqadaryo tumanlari)
export default function RDash({ url = '/rdash', region0 = 'Qashqadaryo HETK', jami = 'Respublika', unit = 'Viloyatlar' }) {
  const toast = useToast()
  const [q, setQ] = useState({ mode: 'kun', region: region0, date_from: '', date_to: '', months: '' })
  const [d, setD] = useState(null)
  const [busy, setBusy] = useState(false)
  const [tab, setTab] = useState('konc')
  const [rng, setRng] = useState({ a: '', b: '' })
  const [msel, setMsel] = useState(null)
  const load = (qq) => {
    setBusy(true)
    api.get(`${url}${qs(qq)}`).then((x) => {
      setD(x)
      if (x.mode === 'kun' && x.from) setRng({ a: x.from, b: x.to })
      if (x.mode === 'oy') setMsel(x.months || [])
    }).catch((e) => toast(e.message, 'err')).finally(() => setBusy(false))
  }
  useEffect(() => { load(q) }, [q])
  const labels = useMemo(() => (d ? d.points.map((p) => p.label) : []), [d])
  const D = DASH.find((x) => x.k === tab) || DASH[0]
  if (!d) return busy ? <Spinner /> : null
  if (d.empty) return <div className="card pad"><Empty icon={LayoutDashboard}>Hali dinamika PDF'i yuklanmagan</Empty></div>
  const span = rng.a && rng.b ? days(rng.a, rng.b) : 0
  const spanOk = span >= 7 && span <= 30
  const applyRange = () => setQ({ ...q, mode: 'kun', date_from: rng.a, date_to: rng.b })
  const quick = (k) => { const b = d.last_date; setQ({ ...q, mode: 'kun', date_from: addD(b, -(k - 1)), date_to: b }) }
  const toggleM = (m) => setMsel((s) => (s.includes(m) ? s.filter((x) => x !== m) : [...s, m].sort()))
  const last = d.points[d.points.length - 1]
  return (
    <div className="rd">
      <div className="card rd-ctl">
        <div className="rd-row">
          <div className="seg rd-seg">
            <button className={q.mode === 'kun' ? 'on' : ''} onClick={() => setQ({ ...q, mode: 'kun', months: '' })}><CalendarDays size={15} />Kunlik</button>
            <button className={q.mode === 'oy' ? 'on' : ''} onClick={() => setQ({ ...q, mode: 'oy', date_from: '', date_to: '' })}><CalendarRange size={15} />Oylik</button>
          </div>
          <label className="rd-reg"><MapPin size={15} />Hudud:
            <select value={d.region} onChange={(e) => setQ({ ...q, region: e.target.value })}>
              {d.regions.map((r) => <option key={r} value={r}>{r === 'Jami' ? `${jami} (jami)` : r}</option>)}</select></label>
          <span className="grow" />
          <span className="rd-info">{d.points.length} ta {d.mode === 'oy' ? 'oy' : 'kun'} · oxirgi: <b>{last ? (d.mode === 'oy' ? `${last.label} (${last.date.split('-').reverse().join('.')})` : last.date.split('-').reverse().join('.')) : '—'}</b></span>
          <button className="btn ghost sm" onClick={() => load(q)} title="Yangilash"><RefreshCw size={14} className={busy ? 'spin' : ''} /></button>
        </div>
        {d.mode === 'kun' ? (
          <div className="rd-row rd-sub">
            <span className="mut">Oraliq (kamida 7, ko'pi bilan 30 kun):</span>
            <input type="date" value={rng.a} min={d.first_date} max={d.last_date} onChange={(e) => setRng({ ...rng, a: e.target.value })} />
            <span>—</span>
            <input type="date" value={rng.b} min={d.first_date} max={d.last_date} onChange={(e) => setRng({ ...rng, b: e.target.value })} />
            <button className="btn primary sm" disabled={!spanOk} onClick={applyRange}>Ko'rsatish</button>
            {span > 0 && !spanOk && <small className="zv-red">{span} kun — 7 dan 30 gacha bo'lishi kerak</small>}
            <span className="grow" />
            <button className="btn ghost sm" onClick={() => setQ({ ...q, date_from: '', date_to: '' })}>Oxirgi 7 yuklangan kun</button>
            <button className="btn ghost sm" onClick={() => quick(14)}>14 kun</button>
            <button className="btn ghost sm" onClick={() => quick(30)}>30 kun</button>
          </div>) : (
          <div className="rd-row rd-sub rd-months">
            <span className="mut">Oylar (har oyning oxirgi yuklangan kuni):</span>
            {(d.available_months || []).map((m) => (
              <button key={m} type="button" className={`rd-mchip ${msel?.includes(m) ? 'on' : ''}`} onClick={() => toggleM(m)}>{ml(m)}</button>))}
            <span className="grow" />
            <button className="btn primary sm" disabled={!msel?.length} onClick={() => setQ({ ...q, months: msel.join(',') })}>Ko'rsatish</button>
            <button className="btn ghost sm" onClick={() => setQ({ ...q, months: '' })}>Oxirgi 12 oy</button>
          </div>)}
      </div>

      <div className="rd-tabs">{DASH.map((x) => (
        <button key={x.k} className={`rd-tab ${tab === x.k ? 'on' : ''}`} onClick={() => setTab(x.k)}><x.icon size={17} /><span>{x.title}</span></button>))}</div>

      <div className="rd-hero" key={`${tab}-${d.region}-${d.points.length}`}>
        <i className="rd-hero-ic"><D.icon size={26} /></i>
        <div><h3>{D.title} <span>· {d.region === 'Jami' ? jami : d.region}</span></h3><p>{D.sub}. {d.mode === 'oy' ? 'Oylik' : 'Kunlik'} ko'rinish: {labels[0]} — {labels[labels.length - 1]}.</p></div>
      </div>

      {d.points.length < 2 && <div className="alert info"><AlertTriangle size={16} />Tanlangan davrda bitta sana bor — o'zgarishlarni ko'rish uchun kengroq davr tanlang.</div>}
      <div className="rd-kpis" key={`k-${tab}-${d.region}`}>{D.kpis.map((m, i) => <Kpi key={m.l} d={d} m={m} i={i} />)}</div>
      <div className="rd-grid" key={`g-${tab}-${d.region}`}>
        {D.charts.map((c, i) => (
          <section key={c.title} className={`card rd-card ${c.wide ? 'wide' : ''}`} style={{ animationDelay: `${150 + i * 80}ms` }}>
            <h4>{c.t === 'donut' ? <Gauge size={15} /> : c.t === 'bars' ? <Activity size={15} /> : <TrendingUp size={15} />}{c.title}</h4>
            <Chart d={d} c={c} labels={labels} />
          </section>))}
        <section className="card rd-card wide" style={{ animationDelay: '500ms' }}>
          <h4><Trophy size={15} />{unit}: {D.rank.title.charAt(0).toLowerCase() + D.rank.title.slice(1)} <small className="mut">({last?.date.split('-').reverse().join('.')} holatiga{d.region !== 'Jami' ? '; tanlangan hudud qizil' : ''})</small></h4>
          <Rank d={d} rk={D.rank} />
        </section>
      </div>
    </div>)
}
