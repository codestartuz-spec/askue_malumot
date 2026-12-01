import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { TrendingDown, Table2, LayoutDashboard, CalendarRange, GitCompareArrows, PencilLine, History, Settings2, AlertTriangle,
  ArrowUp, ArrowDown, ArrowUpDown, Download, Trophy, Medal, Target, TrendingUp, XCircle, MinusCircle, ListChecks, Filter, Award, Flag, Zap, Gauge, Scale, Sun, Users, Trash2, Plus, ChevronUp, ChevronDown, Upload, Save, Info, CheckCircle2, Database } from 'lucide-react'
import { api, download, qs, uploadForm } from '../api'
import { useAuth } from '../auth'
import { Confirm, Empty, Modal, Pager, Spinner, useToast } from '../ui'
import { dt } from '../fmt'
import { Donut, LineChart } from '../charts'

// ---------------------------------------------------------------- yordamchilar
const f3 = (v) => (v === null || v === undefined ? '' : v.toLocaleString('ru-RU', { minimumFractionDigits: 3, maximumFractionDigits: 3 }))
const f0 = (v) => (v === null || v === undefined ? '—' : Math.round(v).toLocaleString('ru-RU'))
const p1 = (v) => (v === null || v === undefined ? '—' : `${v.toFixed(1).replace('.', ',')}%`)
const MON = ['', 'Yanvar', 'Fevral', 'Mart', 'Aprel', 'May', 'Iyun', 'Iyul', 'Avgust', 'Sentabr', 'Oktabr', 'Noyabr', 'Dekabr']
const lab = (p) => (p ? `${MON[+p.slice(5)]} ${p.slice(0, 4)}` : '')
const pn = (s) => {
  const t = String(s ?? '').trim().replace(/[\s ]/g, '').replace(',', '.')
  if (t === '' || !/^[+-]?(\d+\.?\d*|\.\d+)$/.test(t)) return null
  return Number(t)
}
const COLS = ['b', 'c', 'e', 'h', 'i']
const calcRow = (r) => {
  const v = COLS.map((c) => pn(r[c]))
  if (v.some((x) => x === null)) return null
  const [b, c, e, h, i] = v
  return { b, c, e, h, i, d: b + c, f: b + c - e, g: h + i, j: b + c - e - h - i }
}
// ---------------------------------------------------------------- tartiblash (barcha jadvallar uchun)
// Sarlavhani bosish: o'sish → kamayish → dastlabki tartib.
function useSort() {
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

function SortTh({ sort, k, children, className = '', ...rest }) {
  const on = sort.s?.k === k
  const Ic = !on ? ArrowUpDown : sort.s.dir === 1 ? ArrowUp : ArrowDown
  return (
    <th {...rest} className={`srt ${on ? 'on' : ''} ${className}`} onClick={() => sort.toggle(k)} aria-sort={!on ? 'none' : sort.s.dir === 1 ? 'ascending' : 'descending'} title="Tartiblash">
      <span className="srt-i">{children}<Ic size={12} className="srt-ic" /></span>
    </th>
  )
}

// Yuklab olish: bitta tanlanadigan ro'yxat
function DownloadSelect({ options, onPick }) {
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

const ACT = { create: 'Kiritildi', update: 'Yangilandi', delete: "O'chirildi" }

const SECTIONS = {
  jadval: {
    icon: Table2, title: "Yo'qotishlar jadvali", sub: "Oylik balans jadvallari, yil boshidan jamlanma va oylarni solishtirish (ming kVt·soat).",
    tabs: [
      { k: 'oylik', label: 'Oylik jadval', icon: Table2, perm: 'loss.view' },
      { k: 'yillik', label: 'Yillik jadval', icon: CalendarRange, perm: 'loss.view' },
      { k: 'solishtirish', label: 'Solishtirish', icon: GitCompareArrows, perm: 'loss.analysis' },
    ],
  },
  dashboard: {
    icon: LayoutDashboard, title: "Yo'qotishlar dashboardi", sub: "Yo'qotishlar bo'yicha ko'rsatkichlar: oyma-oy va yil boshidan jamlanma.",
    tabs: [
      { k: 'oyma', label: 'Oyma-oy', icon: LayoutDashboard, perm: 'loss.analysis' },
      { k: 'yil', label: 'Yil boshidan', icon: CalendarRange, perm: 'loss.analysis' },
    ],
  },
  sozlamalar: {
    icon: Settings2, title: "Kiritish va sozlamalar", sub: "Oylik ma'lumotni kiritish, o'zgarishlar tarixi, tumanlar ro'yxati va ogohlantirish chegaralari.",
    tabs: [
      { k: 'kiritish', label: 'Kiritish', icon: PencilLine, perm: 'loss.add' },
      { k: 'tarix', label: 'Tarix', icon: History, perm: 'loss.history' },
      { k: 'sozlamalar', label: 'Sozlamalar', icon: Settings2, perm: 'loss.settings' },
    ],
  },
}
const BASE = '/yoqotishlar'

const Neg = ({ v, d = 3 }) => <span className={v < 0 ? 'neg' : ''}>{d === 3 ? f3(v) : f0(v)}</span>

// Tuman nomini bosganda dinamika oynasi ochiladi (loss.analysis ruxsati bilan)
const DistCtx = createContext(null)
function DistName({ k, name, children }) {
  const open = useContext(DistCtx)
  if (!open || !k) return <>{children ?? name}</>
  return <button type="button" className="dn-link" title="Tuman dinamikasini ko'rish" onClick={() => open(k, name)}>{children ?? name}</button>
}

const pc1 = (v) => (v === null || v === undefined ? '—' : v.toFixed(1).replace('.', ','))

function Medal3({ n }) {
  if (n === 1) return <i className="rk r1"><Trophy size={15} /></i>
  if (n === 2) return <i className="rk r2"><Medal size={15} /></i>
  if (n === 3) return <i className="rk r3"><Medal size={15} /></i>
  return <i className="rk">{n ?? '–'}</i>
}

function RankDelta({ d }) {
  if (d === null || d === undefined) return <span className="rd none">yangi</span>
  if (d === 0) return <span className="rd none"><MinusCircle size={13} />o'zgarmadi</span>
  return d > 0
    ? <span className="rd up"><ArrowUp size={13} strokeWidth={3} />{d} o'rin yaxshilandi</span>
    : <span className="rd dn"><ArrowDown size={13} strokeWidth={3} />{-d} o'rin pasaydi</span>
}

function TargetChip({ gap, target }) {
  if (target === null || target === undefined) return <span className="tg none">reja yo'q</span>
  if (gap === null || gap === undefined) return <span className="tg none">—</span>
  const ok = gap <= 0
  return <span className={`tg ${ok ? 'ok' : 'bad'}`} title={`Reja: ${pc1(target)}%`}><Target size={12} />{ok ? '' : '+'}{pc1(gap).replace('-', '−')} p.p.</span>
}

/** Tumanlar reytingi: 1-o'rin — eng kam normativ yo'qolish */
function RankBoard({ rows, target, ytd, prevLabel }) {
  const list = [...rows].filter((r) => r.rank).sort((a, b) => a.rank - b.rank)
  const max = Math.max(1, ...list.map((r) => r.loss_pct ?? 0), target ?? 0)
  const below = list.filter((r) => r.target_gap !== null && r.target_gap <= 0).length
  const withT = list.filter((r) => r.target !== null && r.target_gap !== null).length
  return (
    <section className="card chart-card rank-card">
      <h3><Award size={18} />Tumanlar reytingi<small>{ytd ? 'yil boshidan' : 'oy'} bo'yicha: 1-o'rin — eng kam yo'qolish{prevLabel ? ` • o'zgarish ${prevLabel}ga nisbatan` : ''}</small></h3>
      {withT > 0 && <div className="rank-sum"><span className="ok"><Target size={14} />Rejadan past (yaxshi): <b>{below}</b></span><span className="bad"><Flag size={14} />Rejadan yuqori: <b>{withT - below}</b></span>
        {target !== null && target !== undefined && <span className="mut">Umumiy reja: {pc1(target)}%</span>}</div>}
      <div className="rank-list">{list.map((r) => (
        <div key={r.key} className={`rank-row ${r.rank <= 3 ? `top${r.rank}` : ''}`}>
          <Medal3 n={r.rank} />
          <div className="rn"><DistName k={r.key} name={r.name} />{r.flags?.length > 0 && <Flags list={r.flags} />}</div>
          <div className="rbar"><i style={{ width: `${Math.max(2, ((r.loss_pct ?? 0) / max) * 100)}%` }} className={r.target_gap > 0 ? 'over' : ''} />
            {r.target !== null && r.target !== undefined && <u style={{ left: `${(r.target / max) * 100}%` }} title={`Reja ${pc1(r.target)}%`} />}</div>
          <b className="rv">{p1(r.loss_pct)}</b>
          <TargetChip gap={r.target_gap} target={r.target} />
          <RankDelta d={r.rank_delta} />
        </div>))}</div>
    </section>
  )
}

/** Bitta tuman dinamikasi (modal) */
function DistrictModal({ dkey, name, year0, onClose }) {
  const [year, setYear] = useState(year0)
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')
  useEffect(() => {
    setD(null); setErr('')
    api.get(`/loss/district/${dkey}${qs({ year })}`).then(setD).catch((e) => setErr(e.message))
  }, [dkey, year])
  const m = d?.months ?? []
  const labels = m.map((x) => x.label)
  const col = (k) => m.map((x) => (x.have ? x[k] : null))
  return (
    <Modal wide icon={TrendingUp} title={`${name} — dinamika`} onClose={onClose}>
      <div className="dm">
        <div className="home-bar"><CalendarRange size={16} />Yil:
          <select value={year} onChange={(e) => setYear(e.target.value)}>{(d?.years ?? [year]).map((y) => <option key={y} value={y}>{y}</option>)}</select>
          {d && <span className="mut">{d.count} oy kiritilgan</span>}</div>
        {err ? <Empty icon={Database}>{err}</Empty> : !d ? <Spinner /> : (
          <>
            <div className="dm-kpis">
              <div className="dmk tone-red"><i><TrendingDown size={18} /></i><div><small>Yil boshidan yo'qolish</small><b>{p1(d.ytd.loss_pct)}</b></div></div>
              <div className="dmk tone-blue"><i><Award size={18} /></i><div><small>Reyting</small><b>{d.ytd_rank ?? '—'}<em> / {d.n}</em></b></div></div>
              <div className="dmk tone-amber"><i><Target size={18} /></i><div><small>Reja</small><b>{d.target === null ? '—' : `${pc1(d.target)}%`}</b>{d.target_gap !== null && <TargetChip gap={d.target_gap} target={d.target} />}</div></div>
              <div className="dmk tone-green"><i><Zap size={18} /></i><div><small>Jami resurs</small><b>{f0(d.ytd.d)}</b></div></div>
              <div className="dmk tone-purple"><i><Scale size={18} /></i><div><small>Farq (9)</small><b className={d.ytd.j < 0 ? 'neg' : ''}>{f0(d.ytd.j)}</b></div></div>
            </div>
            <div className="dm-best">
              {d.best && <span className="ok"><ArrowDown size={14} />Eng past: <b>{d.best.label}</b> — {p1(d.best.loss_pct)}</span>}
              {d.worst && <span className="bad"><ArrowUp size={14} />Eng yuqori: <b>{d.worst.label}</b> — {p1(d.worst.loss_pct)}</span>}
            </div>
            <div className="grid2">
              <Card icon={TrendingDown} title="Yo'qolish %" sub="tuman, HET AJ va o'sib boruvchi">
                <LineChart labels={labels} unit="%" fmt={pc1} series={[
                  { name: 'Tuman', color: '#e31e24', values: col('loss_pct') },
                  { name: "Tuman (o'sib boruvchi)", color: '#8b5cf6', values: col('cum_loss_pct') },
                  { name: 'HET AJ', color: '#94a3b8', values: col('t_loss_pct') },
                  ...(d.target !== null ? [{ name: 'Reja', color: '#16a34a', values: m.map(() => d.target) }] : [])]} />
              </Card>
              <Card icon={Zap} title="Resurs va hisob-kitob" sub="ming kVt·soat">
                <LineChart labels={labels} fmt={f0} series={[
                  { name: 'Jami resurs', color: '#1d6fff', values: col('d') },
                  { name: 'Hisob-kitob', color: '#16a34a', values: col('g') }]} />
              </Card>
            </div>
            <div className="tbl-scroll"><table className="loss-tbl dm-tbl">
              <thead><tr><th className="l">Oy</th><th>Jami resurs</th><th>Normativ yo'qolish</th><th>Yo'qolish %</th><th>Hisob-kitob</th><th>Farq</th><th>Farq %</th><th>O'rin</th></tr></thead>
              <tbody>{m.map((x) => x.have
                ? <tr key={x.period}><td className="l">{MON[+x.period.slice(5)]}</td><td><Neg v={x.d} d={0} /></td><td><Neg v={x.e} d={0} /></td><td>{p1(x.loss_pct)}</td><td><Neg v={x.g} d={0} /></td><td><Neg v={x.j} d={0} /></td><td>{p1(x.diff_pct)}</td><td><Medal3 n={x.rank} /></td></tr>
                : <tr key={x.period} className="mut"><td className="l">{MON[+x.period.slice(5)]}</td><td colSpan={7}>kiritilmagan</td></tr>)}</tbody></table></div>
          </>)}
      </div>
    </Modal>
  )
}

/** Excel fayl tekshiruv hisoboti */
function ParseReport({ info, period }) {
  const [open, setOpen] = useState(false)
  const s = info.summary
  const tc = info.total_check
  const ST = { ok: [CheckCircle2, "to'g'ri"], warn: [AlertTriangle, "e'tibor"], err: [XCircle, 'xato'], miss: [MinusCircle, 'topilmadi'] }
  const bad = s.err + s.missing + s.unknown > 0
  return (
    <section className={`card pad parse-rep ${bad ? 'bad' : s.warn ? 'warn' : 'ok'}`}>
      <div className="pr-h"><ListChecks size={19} />Fayl tekshiruvi
        {info.period && period && info.period !== period ? <span className="pr-per"><Info size={14} />Fayldagi oy: {lab(info.period)}</span> : info.period && <span className="pr-per">{lab(info.period)}</span>}</div>
      <div className="pr-tiles">
        <div className="pt blue"><b>{s.found}<em>/{s.expected}</em></b><small>tuman o'qildi</small></div>
        <div className="pt green"><b>{s.ok}</b><small>muammosiz</small></div>
        <div className="pt amber"><b>{s.warn}</b><small>e'tibor talab</small></div>
        <div className="pt red"><b>{s.err + s.missing}</b><small>xato / topilmadi</small></div>
        {s.unknown > 0 && <div className="pt gray"><b>{s.unknown}</b><small>noma'lum nom</small></div>}
      </div>
      {tc && <div className={`pr-tot ${tc.ok ? 'ok' : 'warn'}`}>{tc.ok ? <CheckCircle2 size={16} /> : <AlertTriangle size={16} />}
        {tc.ok ? "Faylning «жами» qatori tumanlar yig'indisiga mos keladi." : <>Faylning «жами» qatori yig'indiga mos emas: {tc.diffs.map((x) => `${x.col} (faylda ${x.file}, yig'indi ${x.ours})`).join('; ')}</>}</div>}
      {info.unknown.length > 0 && <div className="pr-tot warn"><AlertTriangle size={16} />Ro'yxatda yo'q nomlar (o'tkazib yuborildi): {info.unknown.join(', ')}. Nomni «Sozlamalar»da tuzating.</div>}
      <button className="link" onClick={() => setOpen(!open)}>{open ? 'Tumanlar bo\'yicha batafsilni yopish' : 'Tumanlar bo\'yicha batafsil'}</button>
      {open && <ul className="pr-list">{info.report.map((r) => { const [Ic, t] = ST[r.status]; return (
        <li key={r.key} className={r.status}><Ic size={15} /><b>{r.name}</b><em>{t}</em>{r.notes.length > 0 && <span>{r.notes.join(' • ')}</span>}</li>) })}</ul>}
    </section>
  )
}

function Trend({ d, bad = true, unit = '' }) {
  if (d === null || d === undefined) return <span className="kpi-d none">—</span>
  if (Math.abs(d) < 1e-9) return <span className="kpi-d none">o'zgarmagan</span>
  const up = d > 0
  return <span className={`kpi-d ${up === bad ? 'red' : 'green'}`}>{up ? <ArrowUp size={13} strokeWidth={3} /> : <ArrowDown size={13} strokeWidth={3} />}{unit === '%' ? `${Math.abs(d).toFixed(1).replace('.', ',')} p.p.` : f0(Math.abs(d))}</span>
}

function Kpi({ icon: Icon, label, value, d, bad, tone = 'blue', sub, unit }) {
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

const Card = ({ icon: Icon, title, sub, children }) => (
  <section className="card chart-card"><h3><Icon size={18} />{title}{sub && <small>{sub}</small>}</h3>{children}</section>
)

/** Foizli ustunlar (o'nlik xona bilan). items: [{name, value, sub}], tone: 'loss' | 'signed' */
function PctBars({ items, kind = 'pct', max }) {
  const m = max || Math.max(1e-9, ...items.map((i) => Math.abs(i.value ?? 0)))
  return (
    <div className="hbars">{items.map((it, i) => {
      const v = it.value
      const col = kind === 'signed' ? (v >= 0 ? '#f59e0b' : '#1d6fff') : (v > (it.warn ?? 1e9) ? '#e31e24' : '#1d6fff')
      return (
        <div key={it.name} className="hb">
          <span className="hb-n" title={it.name}>{it.name}</span>
          <span className="hb-t"><i style={{ width: `${Math.max(2, (Math.abs(v ?? 0) / m) * 100)}%`, background: col, animationDelay: `${i * 30}ms` }} /></span>
          <b className="hb-v">{kind === 'signed' ? f0(v) : p1(v)}{it.sub && <small>{it.sub}</small>}</b>
        </div>)
    })}</div>
  )
}

function Flags({ list }) {
  if (!list?.length) return null
  return <span className="lflag" title={list.map((f) => f.text).join('\n')}><AlertTriangle size={14} /></span>
}

// ---------------------------------------------------------------- jadval (hozirgi Excel ko'rinishida)
function BalanceTable({ rows, total }) {
  const C = ['b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j']
  const sort = useSort()
  const real = sort.apply(rows.filter((r) => !r.empty))
  const list = [...real, ...rows.filter((r) => r.empty)]
  const T = (k, props, txt) => <SortTh sort={sort} k={k} {...props}>{txt}</SortTh>
  return (
    <div className="tbl-scroll"><table className="loss-tbl">
      <thead>
        <tr>{T('name', { rowSpan: 3, className: 'l' }, 'Электр таъминоти корхоналарининг номи')}{T('b', { rowSpan: 2 }, 'Жами истеъмол')}{T('c', { rowSpan: 2 }, 'Қуёш панелидан олинган электр энергияси миқдори')}{T('d', { rowSpan: 2 }, 'Жами ресурс')}
          {T('e', { rowSpan: 2 }, 'норматив йўқолиш')}{T('f', { rowSpan: 2 }, 'Жами фойдали узатиш')}{T('g', { rowSpan: 2 }, 'Амалга оширилган ҳисоб-китоб')}<th colSpan={2}>шундан</th><th>Фарқи</th>{T('loss_pct', { rowSpan: 3 }, 'Йўқолиш %')}</tr>
        <tr className="sub">{T('h', {}, 'аҳоли')}{T('i', {}, 'улгуржи')}{T('j', {}, 'минг.кВт.соат')}</tr>
        <tr className="num"><th>1</th><th>2</th><th>3</th><th>4</th><th>5</th><th>6</th><th>7</th><th>8</th><th>9</th></tr>
      </thead>
      <tbody>
        {total && <tr className="tot"><td className="l">ҲЭТ АЖ бўйича жами</td>{C.map((k) => <td key={k}><Neg v={total[k]} /></td>)}<td>{p1(total.loss_pct)}</td></tr>}
        {list.map((r) => r.empty
          ? <tr key={r.key} className="mut"><td className="l">{r.name}</td><td colSpan={10}>kiritilmagan</td></tr>
          : <tr key={r.key} className={r.flags?.length ? 'flag' : ''}><td className="l">{r.flags?.length > 0 && <Flags list={r.flags} />}<DistName k={r.key} name={r.name} /></td>
            {C.map((k) => <td key={k}><Neg v={r[k]} /></td>)}<td>{p1(r.loss_pct)}</td></tr>)}
      </tbody>
      <tfoot><tr><td /><td>1=2+3</td><td /><td /><td /><td>5=1-4</td><td>6=7+8</td><td /><td /><td>9=5-6</td><td /></tr></tfoot>
    </table></div>
  )
}

function MonthChips({ months, sel, onPick }) {
  const have = new Map(months.map((m) => [m.period, m]))
  const years = [...new Set(months.map((m) => m.period.slice(0, 4)))]
  const y = sel ? sel.slice(0, 4) : years[0]
  return (
    <div className="card pad mchips">
      <div className="mc-y">{years.map((yy) => <button key={yy} className={`mc ${yy === y ? 'on' : ''}`} onClick={() => onPick(months.find((m) => m.period.startsWith(yy)).period)}>{yy}</button>)}</div>
      <div className="mc-m">{MON.slice(1).map((n, i) => {
        const p = `${y}-${String(i + 1).padStart(2, '0')}`
        const ok = have.has(p)
        return <button key={p} disabled={!ok} className={`mc ${p === sel ? 'on' : ''}`} title={ok ? '' : 'Kiritilmagan'} onClick={() => onPick(p)}>{n.slice(0, 3)}</button>
      })}</div>
    </div>
  )
}

function MonthTab({ period, goEdit, set, reloadMeta, can }) {
  const toast = useToast()
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')
  const [ask, setAsk] = useState(false)
  const [open, setOpen] = useState(false)
  const [filt, setFilt] = useState('all')
  useEffect(() => {
    setD(null); setErr('')
    api.get(`/loss/months/${period}`).then(setD).catch((e) => setErr(e.message))
  }, [period])
  const dl = async (fmt, mode) => {
    try { await download(`/loss/months/${period}/download${qs({ fmt, mode })}`, `Yoqotishlar_${period}.${fmt}`) } catch (e) { toast(e.message, 'err') }
  }
  const del = async () => {
    setAsk(false)
    try { await api.del(`/loss/months/${period}`); toast(`${lab(period)} jadvali o'chirildi`); await reloadMeta(); set({ m: '' }) } catch (e) { toast(e.message, 'err') }
  }
  if (err) return <div className="card pad"><Empty icon={Database}>{err}</Empty></div>
  if (!d) return <Spinner />
  const fl = d.rows.filter((r) => r.flags?.length)
  const has = (r, code) => r.flags?.some((f) => f.code === code)
  const FILTERS = [
    { k: 'all', label: 'Hammasi', icon: Table2, fn: () => true },
    { k: 'flag', label: "E'tibor talab", icon: AlertTriangle, fn: (r) => r.flags?.length > 0 },
    { k: 'loss', label: "Yo'qolish chegaradan yuqori", icon: TrendingDown, fn: (r) => has(r, 'loss') || has(r, 'e_gt_d') },
    { k: 'diff', label: 'Farq katta', icon: Scale, fn: (r) => has(r, 'diff') },
    { k: 'neg', label: 'Manfiy qiymat', icon: ArrowDown, fn: (r) => has(r, 'neg') },
    { k: 'jump', label: 'Keskin o\'zgarish', icon: TrendingUp, fn: (r) => has(r, 'jump') },
  ].map((f) => ({ ...f, n: d.rows.filter((r) => !r.empty && f.fn(r)).length }))
  const cur = FILTERS.find((f) => f.k === filt) ?? FILTERS[0]
  const shown = d.rows.filter((r) => r.empty || cur.fn(r))
  return (
    <>
      <div className="home-bar"><Scale size={16} /><b>{d.label}</b><span className="mut">kiritgan: {d.updated_by} • {dt(d.updated_at)}{d.note ? ` • ${d.note}` : ''}</span><span className="grow" />
        {can('loss.download') && <DownloadSelect options={[
          { label: `Excel · ${d.label}`, run: () => dl('xlsx', 'month') },
          { label: `PDF · ${d.label}`, run: () => dl('pdf', 'month') },
          { label: 'Excel · yil boshidan jamlanma', run: () => dl('xlsx', 'ytd') },
          { label: 'PDF · yil boshidan jamlanma', run: () => dl('pdf', 'ytd') }]} />}
        {can('loss.edit') && <button className="btn amber sm" onClick={goEdit}><PencilLine size={15} />Tahrirlash</button>}
        {can('loss.delete') && <button className="btn danger sm" onClick={() => setAsk(true)}><Trash2 size={15} />O'chirish</button>}
      </div>
      <div className="ffilter"><Filter size={15} />{FILTERS.filter((f) => f.k === 'all' || f.n > 0).map((f) => (
        <button key={f.k} className={`ff ${filt === f.k ? 'on' : ''}`} onClick={() => setFilt(f.k)}><f.icon size={13} />{f.label}<em>{f.n}</em></button>))}</div>
      <div className="card tcard"><BalanceTable rows={shown} total={d.total} />{shown.length === 0 && <div className="pad mut">Bu filtr bo'yicha tuman yo'q.</div>}</div>
      {filt !== 'all' && <small className="hint">«Jami» qatori filtrdan qat'i nazar barcha tumanlar bo'yicha hisoblangan.</small>}
      {fl.length > 0 && (
        <div className="card pad loss-flags">
          <button className="lf-h" onClick={() => setOpen(!open)}><AlertTriangle size={17} />E'tibor talab etadigan joylar: <b>{fl.length} ta tuman</b>{open ? <ChevronUp size={16} /> : <ChevronDown size={16} />}</button>
          {open && <ul>{fl.map((r) => <li key={r.key}><b>{r.name}</b>{r.flags.map((f, i) => <span key={i}>{f.text}</span>)}</li>)}</ul>}
          <small className="hint">Bular xato emas, faqat e'tibor uchun belgi (chegaralar «Sozlamalar»da).</small>
        </div>)}
      {ask && <Confirm icon={Trash2} danger title="Oy jadvalini o'chirish" ok="Ha, o'chirish" onOk={del} onCancel={() => setAsk(false)}>
        <b>{d.label}</b> jadvali o'chiriladi (qiymatlar «Tarix»da saqlanadi). Dashboard va yil boshidan jamlanma qayta hisoblanadi.</Confirm>}
    </>
  )
}

// ---------------------------------------------------------------- yillik jadval
function YearTab({ meta, can }) {
  const toast = useToast()
  const years = [...new Set(meta.months.map((m) => m.period.slice(0, 4)))]
  const [year, setYear] = useState(years[0])
  const [to, setTo] = useState('')
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')
  useEffect(() => {
    setD(null); setErr('')
    api.get(`/loss/year/${year}${qs({ to })}`).then(setD).catch((e) => setErr(e.message))
  }, [year, to])
  const ms = meta.months.filter((m) => m.period.startsWith(year)).slice().reverse()
  const dl = async (fmt) => {
    try { await download(`/loss/months/${d.to}/download${qs({ fmt, mode: 'ytd' })}`, `Yoqotishlar_${year}_yil_boshidan.${fmt}`) } catch (e) { toast(e.message, 'err') }
  }
  return (
    <>
      <div className="home-bar"><CalendarRange size={16} />Yil:
        <select value={year} onChange={(e) => { setYear(e.target.value); setTo('') }}>{years.map((y) => <option key={y} value={y}>{y}</option>)}</select>
        <span>Oygacha:</span>
        <select value={to || (ms[ms.length - 1]?.period ?? '')} onChange={(e) => setTo(e.target.value)}>{ms.map((m) => <option key={m.period} value={m.period}>{MON[+m.period.slice(5)]}</option>)}</select>
        <span className="grow" />
        {d && can('loss.download') && <DownloadSelect options={[
          { label: `Excel · ${d.label}`, run: () => dl('xlsx') },
          { label: `PDF · ${d.label}`, run: () => dl('pdf') }]} />}
      </div>
      {err ? <div className="card pad"><Empty icon={Database}>{err}</Empty></div> : !d ? <Spinner /> : (
        <>
          <div className="home-bar"><Scale size={16} /><b>{d.label}</b><span className="mut">{d.periods.length} oy jamlangan</span></div>
          {d.missing.length > 0 && <div className="alert warn"><AlertTriangle size={17} />Kiritilmagan oylar jamlanmaga kirmagan: {d.missing.join(', ')}</div>}
          <div className="card tcard"><BalanceTable rows={d.rows} total={d.total} /></div>
        </>)}
    </>
  )
}

// ---------------------------------------------------------------- dashboard
const heat = (v, hi) => {
  if (v === null || v === undefined) return { background: '#f1f5f9', color: '#94a3b8' }
  const t = Math.max(0, Math.min(1, v / hi))
  const h = 140 - 140 * t
  return { background: `hsl(${h} 70% ${88 - 16 * t}%)`, color: '#0b1f44' }
}

function DistTable({ rows, total, target }) {
  const sort = useSort()
  const list = sort.apply(rows)
  const T = (k, txt, c = '') => <SortTh sort={sort} k={k} className={c}>{txt}</SortTh>
  return (
    <div className="tbl-scroll"><table className="loss-tbl">
      <thead><tr>{T('rank', "O'rin")}{T('name', 'Tuman', 'l')}{T('d', 'Jami resurs')}{T('e', "Normativ yo'qolish")}{T('loss_pct', "Yo'qolish %")}{T('target_gap', 'Rejaga nisbatan')}{T('g', 'Hisob-kitob')}{T('j', 'Farq')}{T('diff_pct', 'Farq %')}</tr></thead>
      <tbody>
        <tr className="tot"><td /><td className="l">ҲЭТ АЖ бўйича жами</td><td><Neg v={total.d} d={0} /></td><td><Neg v={total.e} d={0} /></td><td>{p1(total.loss_pct)}</td>
          <td><TargetChip target={target} gap={target !== null && target !== undefined && total.loss_pct !== null ? Math.round((total.loss_pct - target) * 10) / 10 : null} /></td>
          <td><Neg v={total.g} d={0} /></td><td><Neg v={total.j} d={0} /></td><td>{p1(total.diff_pct)}</td></tr>
        {list.map((r) => <tr key={r.key} className={r.flags?.length ? 'flag' : ''}><td><Medal3 n={r.rank} /></td><td className="l">{r.flags?.length > 0 && <Flags list={r.flags} />}<DistName k={r.key} name={r.name} /></td>
          <td><Neg v={r.d} d={0} /></td><td><Neg v={r.e} d={0} /></td><td>{p1(r.loss_pct)}</td><td><TargetChip target={r.target} gap={r.target_gap} /></td><td><Neg v={r.g} d={0} /></td><td><Neg v={r.j} d={0} /></td><td>{p1(r.diff_pct)}</td></tr>)}
      </tbody></table></div>
  )
}

function HeatTable({ hm }) {
  const sort = useSort()
  const list = sort.apply(hm.rows, (r, k) => (k === 'name' ? r.name : r.vals[+k]))
  return (
    <div className="tbl-scroll"><table className="loss-heat"><thead><tr><SortTh sort={sort} k="name" className="l">Tuman</SortTh>{hm.months.map((m, i) => <SortTh key={m} sort={sort} k={String(i)}>{m}</SortTh>)}</tr></thead>
      <tbody>{list.map((r) => <tr key={r.name}><td className="l">{r.name}</td>{r.vals.map((v, i) => <td key={i} style={heat(v, 25)}>{v === null ? '—' : v.toFixed(1).replace('.', ',')}</td>)}</tr>)}</tbody></table></div>
  )
}

function Dash({ mode, period }) {
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')
  useEffect(() => {
    setD(null); setErr('')
    api.get(`/loss/dashboard${qs({ mode: mode === 'yil' ? 'ytd' : 'month', period })}`).then(setD).catch((e) => setErr(e.message))
  }, [mode, period])
  const x = useMemo(() => {
    if (!d || d.empty) return null
    const dist = d.districts
    const byDiff = [...dist].sort((a, b) => Math.abs(b.j) - Math.abs(a.j))
    return { dist, byDiff }
  }, [d])
  if (err) return <div className="card pad"><Empty icon={Database}>{err}</Empty></div>
  if (!d) return <Spinner />
  if (d.empty) return <div className="card pad"><Empty icon={Database}>Bu davr uchun ma'lumot kiritilmagan.</Empty></div>
  const { cur, prev } = d
  const ytd = d.mode === 'ytd'
  const dl = (k) => (prev ? cur[k] - prev[k] : null)
  const dp = (k) => (prev && cur[k] !== null && prev[k] !== null ? cur[k] - prev[k] : null)
  const dAbsJ = prev ? Math.abs(cur.j) - Math.abs(prev.j) : null
  const cmp = prev ? ` ${d.prev_label}ga nisbatan` : ''
  return (
    <>
      <div className="home-bar"><CalendarRange size={16} />{ytd ? 'Yil boshidan' : 'Oy'}: <b>{d.label}</b>{prev && <> • solishtirish: <b>{d.prev_label}</b></>}<span className="grow" />
        {ytd && <span className="mut">{d.included.length} oy kiritilgan</span>}</div>
      {ytd && d.missing.length > 0 && <div className="alert warn"><Info size={17} />Kiritilmagan oylar jamlanmaga kirmagan: {d.missing.join(', ')}</div>}
      <div className="kpis">
        <Kpi icon={Zap} label="Jami resurs (3)" value={cur.d} d={dl('d')} bad={false} tone="blue" sub={cmp ? undefined : undefined} />
        <Kpi icon={TrendingDown} label="Normativ yo'qolish (4)" value={cur.e} d={dl('e')} bad tone="red" sub={p1(cur.loss_pct)} />
        <Kpi icon={Gauge} label="Foydali uzatish (5)" value={cur.f} d={dl('f')} bad={false} tone="cyan" />
        <Kpi icon={Scale} label="Hisob-kitob (6)" value={cur.g} d={dl('g')} bad={false} tone="green" />
        <Kpi icon={AlertTriangle} label="Farq (9) — resurs va hisob-kitob orasidagi" value={cur.j} d={dAbsJ} bad tone="amber" sub={p1(cur.diff_pct)} />
        <Kpi icon={TrendingDown} label="Yo'qolish ulushi" unit="%" value={cur.loss_pct} d={dp('loss_pct')} bad tone="red" />
        <Kpi icon={Sun} label="Quyosh paneli (2)" value={cur.c} d={dl('c')} bad={false} tone="amber" sub={p1(cur.solar_pct)} />
        <Kpi icon={Users} label="Aholi ulushi (hisob-kitobda)" unit="%" value={cur.pop_pct} d={dp('pop_pct')} bad={false} tone="purple" />
      </div>

      <RankBoard rows={d.districts} target={d.target} ytd={ytd} prevLabel={ytd ? (d.included?.length > 1 ? 'oldingi oygacha jamlanmaga' : '') : d.prev_label} />
      {!ytd ? (
        <>
          <div className="grid2">
            <Card icon={Zap} title="Resurs va hisob-kitob" sub="so'nggi 12 oygacha, ming kVt·soat">
              <LineChart labels={d.series.map((s) => s.label)} fmt={f0} series={[
                { name: 'Jami resurs', color: '#1d6fff', values: d.series.map((s) => s.d ?? null) },
                { name: 'Hisob-kitob', color: '#16a34a', values: d.series.map((s) => s.g ?? null) }]} />
            </Card>
            <Card icon={TrendingDown} title="Yo'qolish va farq ulushi" sub="resursga / foydali uzatishga nisbatan, %">
              <LineChart labels={d.series.map((s) => s.label)} unit="%" fmt={(v) => v.toFixed(1).replace('.', ',')} series={[
                { name: "Yo'qolish %", color: '#e31e24', values: d.series.map((s) => s.loss_pct ?? null) },
                { name: 'Farq %', color: '#f59e0b', values: d.series.map((s) => s.diff_pct ?? null) }]} />
            </Card>
          </div>
          <Card icon={Scale} title="Tumanlar: farq (9)" sub="ming kVt·soat; sariq — resurs ko'p, ko'k — hisob-kitob ko'p">
              <PctBars kind="signed" items={x.byDiff.map((r) => ({ name: r.name, value: r.j }))} />
            </Card>
          <div className="grid2">
            <Card icon={Users} title="Hisob-kitob tarkibi"><Donut items={[{ name: 'Aholi', value: Math.max(cur.h, 0), color: '#1d6fff' }, { name: 'Ulgurji', value: Math.max(cur.i, 0), color: '#f59e0b' }]} center={f0(cur.g)} sub="hisob-kitob" /></Card>
            <Card icon={Zap} title="Resurs tarkibi"><Donut items={[{ name: 'Tarmoq iste\'moli', value: Math.max(cur.b, 0), color: '#16a34a' }, { name: 'Quyosh paneli', value: Math.max(cur.c, 0), color: '#f59e0b' }]} center={f0(cur.d)} sub="jami resurs" /></Card>
          </div>
        </>
      ) : (
        <>
          <div className="grid2">
            <Card icon={Zap} title="Oylar bo'yicha resurs va hisob-kitob" sub="ming kVt·soat">
              <LineChart labels={d.months.map((m) => m.label)} fmt={f0} series={[
                { name: 'Jami resurs', color: '#1d6fff', values: d.months.map((m) => m.m_d) },
                { name: 'Hisob-kitob', color: '#16a34a', values: d.months.map((m) => m.m_g) }]} />
            </Card>
            <Card icon={TrendingDown} title="Yo'qolish %: oylik va o'sib boruvchi" sub="yil boshidan jamlanma">
              <LineChart labels={d.months.map((m) => m.label)} unit="%" fmt={(v) => v.toFixed(1).replace('.', ',')} series={[
                { name: 'Oylik', color: '#e31e24', values: d.months.map((m) => m.m_loss_pct) },
                { name: "O'sib boruvchi", color: '#8b5cf6', values: d.months.map((m) => m.c_loss_pct) }]} />
            </Card>
          </div>
          <Card icon={Scale} title="Tumanlar: yil boshidan farq (9)" sub="ming kVt·soat">
              <PctBars kind="signed" items={x.byDiff.map((r) => ({ name: r.name, value: r.j }))} />
            </Card>
          <Card icon={CalendarRange} title="Tumanlar × oylar: normativ yo'qolish %" sub="yashil — past, qizil — yuqori">
            <HeatTable hm={d.heat} />
          </Card>
        </>
      )}

      <section className="card tcard" style={{ marginTop: 14 }}>
        <DistTable rows={x.dist} total={cur} target={d.target} />
      </section>
      {!ytd && d.flagged?.length > 0 && (
        <div className="card pad loss-flags" style={{ marginTop: 14 }}>
          <div className="lf-h"><AlertTriangle size={17} />E'tibor talab etadigan joylar: <b>{d.flagged.length} ta tuman</b></div>
          <ul>{d.flagged.map((r) => <li key={r.key}><b>{r.name}</b>{r.flags.map((f, i) => <span key={i}>{f.text}</span>)}</li>)}</ul>
        </div>)}
    </>
  )
}

// ---------------------------------------------------------------- solishtirish
const M = [['d', 'Jami resurs', f0], ['e', "Normativ yo'qolish", f0], ['loss_pct', "Yo'qolish %", p1], ['g', 'Hisob-kitob', f0], ['j', 'Farq', f0]]
const delta = (fn, k, ra, rb) => {
  if (!ra || !rb || ra[k] === null || rb[k] === null) return <td key={`${k}d`} className="dl">—</td>
  const v = rb[k] - ra[k]
  const s = k === 'loss_pct' ? `${v >= 0 ? '+' : '−'}${Math.abs(v).toFixed(1).replace('.', ',')}` : `${v >= 0 ? '+' : '−'}${f0(Math.abs(v))}`
  return <td key={`${k}d`} className={`dl ${v > 0 ? 'up' : v < 0 ? 'dn' : ''}`}>{s}</td>
}

function CmpTable({ d }) {
  const sort = useSort()
  // kalit: "name" | "<ustun>:a" | "<ustun>:b" | "<ustun>:d" (d = ikkinchi − birinchi)
  const get = (r, key) => {
    if (key === 'name') return r.name
    const [k, w] = key.split(':')
    if (w === 'a') return r.a?.[k]
    if (w === 'b') return r.b?.[k]
    return r.a && r.b && r.a[k] !== null && r.b[k] !== null ? r.b[k] - r.a[k] : null
  }
  const list = sort.apply(d.rows, get)
  return (
    <div className="tbl-scroll"><table className="loss-tbl cmp">
      <thead><tr><SortTh sort={sort} k="name" rowSpan={2} className="l">Tuman</SortTh>{M.map(([k, l]) => <th key={k} colSpan={3}>{l}</th>)}</tr>
        <tr>{M.map(([k]) => [<SortTh sort={sort} key={`${k}a`} k={`${k}:a`}>{lab(d.a).slice(0, 3)}</SortTh>, <SortTh sort={sort} key={`${k}b`} k={`${k}:b`}>{lab(d.b).slice(0, 3)}</SortTh>, <SortTh sort={sort} key={`${k}d`} k={`${k}:d`}>±</SortTh>])}</tr></thead>
      <tbody>
        <tr className="tot"><td className="l">ҲЭТ АЖ бўйича жами</td>{M.map(([k, , fn]) => [<td key={`${k}a`}>{d.ta ? fn(d.ta[k]) : '—'}</td>, <td key={`${k}b`}>{d.tb ? fn(d.tb[k]) : '—'}</td>, delta(fn, k, d.ta, d.tb)])}</tr>
        {list.map((r) => <tr key={r.key}><td className="l">{r.name}</td>{M.map(([k, , fn]) => [<td key={`${k}a`}>{r.a ? fn(r.a[k]) : '—'}</td>, <td key={`${k}b`}>{r.b ? fn(r.b[k]) : '—'}</td>, delta(fn, k, r.a, r.b)])}</tr>)}
      </tbody></table></div>
  )
}

function CompareTab({ months }) {
  const [a, setA] = useState(months[1]?.period || months[0]?.period || '')
  const [b, setB] = useState(months[0]?.period || '')
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')
  useEffect(() => {
    if (!a || !b) return
    setD(null); setErr('')
    api.get(`/loss/compare${qs({ a, b })}`).then(setD).catch((e) => setErr(e.message))
  }, [a, b])
  return (
    <>
      <div className="home-bar"><GitCompareArrows size={16} />Solishtirish:
        <select value={a} onChange={(e) => setA(e.target.value)}>{months.map((m) => <option key={m.period} value={m.period}>{m.label}</option>)}</select>
        <span>→</span>
        <select value={b} onChange={(e) => setB(e.target.value)}>{months.map((m) => <option key={m.period} value={m.period}>{m.label}</option>)}</select>
        <button className="btn ghost sm" onClick={() => { const i = months.findIndex((m) => m.period === b); if (months[i + 1]) setA(months[i + 1].period) }}>Oldingi oy bilan</button>
        <button className="btn ghost sm" onClick={() => { const y = `${+b.slice(0, 4) - 1}${b.slice(4)}`; if (months.some((m) => m.period === y)) setA(y) }}>O'tgan yil shu oyi bilan</button>
        <span className="grow" /><span className="mut">O'zgarish = ikkinchi oy − birinchi oy</span></div>
      {err ? <div className="card pad"><Empty icon={Database}>{err}</Empty></div> : !d ? <Spinner /> : (
        <div className="card tcard"><CmpTable d={d} /></div>)}
    </>
  )
}

// ---------------------------------------------------------------- kiritish
const nextMonth = (months) => {
  if (!months.length) return new Date().toISOString().slice(0, 7)
  const p = months[0].period
  const y = +p.slice(0, 4), m = +p.slice(5)
  return m === 12 ? `${y + 1}-01` : `${y}-${String(m + 1).padStart(2, '0')}`
}

function Entry({ meta, initial, onSaved, can }) {
  const toast = useToast()
  const [period, setPeriod] = useState(initial || nextMonth(meta.months))
  const [rows, setRows] = useState([])
  const [note, setNote] = useState('')
  const [exists, setExists] = useState(false)
  const [loading, setLoading] = useState(true)
  const [denied, setDenied] = useState('')
  const [info, setInfo] = useState(null)
  const [prev, setPrev] = useState(null)
  const [busy, setBusy] = useState(false)
  const [up, setUp] = useState(null)
  const pending = useRef(null)
  const fileRef = useRef(null)
  const valid = /^\d{4}-(0[1-9]|1[0-2])$/.test(period)

  const apply = useCallback((base, parsed) => {
    const m = new Map(parsed.rows.map((r) => [r.key, r]))
    return base.map((r) => (m.has(r.key) ? { ...r, ...Object.fromEntries(COLS.map((c) => [c, String(m.get(r.key)[c]).replace('.', ',')])) } : r))
  }, [])

  useEffect(() => {
    if (!valid) return
    let on = true
    setLoading(true); setDenied('')
    api.get(`/loss/months/${period}/form`).then((f) => {
      if (!on) return
      let base = f.rows.map((r) => ({ key: r.key, name: r.name, ...Object.fromEntries(COLS.map((c) => [c, r[c] !== undefined ? String(r[c]).replace(/\.?0+$/, '').replace('.', ',') || '0' : ''])) }))
      setExists(f.exists); setNote(f.note || '')
      if (pending.current) { base = apply(base, pending.current); pending.current = null }
      setRows(base)
    }).catch((e) => { if (on) { setDenied(e.message); setRows([]) } }).finally(() => on && setLoading(false))
    return () => { on = false }
  }, [period, valid, apply])

  const set = (key, c, v) => setRows((rs) => rs.map((r) => (r.key === key ? { ...r, [c]: v } : r)))
  const totals = useMemo(() => {
    const cs = rows.map(calcRow)
    if (!rows.length || cs.some((c) => !c)) return null
    const s = (k) => cs.reduce((a, c) => a + c[k], 0)
    return Object.fromEntries(['b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j'].map((k) => [k, s(k)]))
  }, [rows])
  const filled = rows.filter((r) => COLS.every((c) => pn(r[c]) !== null)).length

  const pick = async (file) => {
    if (!file) return
    const f = new FormData()
    f.append('file', file)
    setUp(0)
    try {
      const r = await uploadForm('/loss/parse', f, setUp)
      setInfo(r)
      if (r.period && r.period !== period) { pending.current = r; setPeriod(r.period) } else setRows((rs) => apply(rs, r))
      toast(`Fayldan ${r.rows.length} ta tuman o'qildi${r.period ? ` (${lab(r.period)})` : ''}. Tekshirib, «Saqlash» ni bosing`)
    } catch (e) { toast(e.message, 'err') } finally { setUp(null); if (fileRef.current) fileRef.current.value = '' }
  }

  const payload = () => ({ rows: rows.map((r) => ({ key: r.key, ...Object.fromEntries(COLS.map((c) => [c, r[c]])) })), note })
  const check = async () => {
    setBusy(true)
    try { setPrev(await api.post(`/loss/months/${period}/preview`, payload())) } catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  const save = async () => {
    setBusy(true)
    try {
      await api.put(`/loss/months/${period}`, payload())
      toast(`${lab(period)} jadvali ${prev?.exists ? 'yangilandi' : 'saqlandi'}`)
      setPrev(null); onSaved(period)
    } catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  const T = totals
  return (
    <>
      <div className="home-bar"><PencilLine size={16} />Oy:
        <input type="month" value={period} onChange={(e) => { if (e.target.value) { setInfo(null); setPeriod(e.target.value) } }} />
        {valid && !denied && !loading && <span className={`lbadge ${exists ? 'upd' : 'new'}`}>{exists ? 'Mavjud oy — yangilanadi' : 'Yangi oy'}</span>}
        <span className="grow" />
        <input ref={fileRef} type="file" accept=".xlsx" hidden onChange={(e) => pick(e.target.files[0])} />
        <button className="btn ghost sm" disabled={up !== null || !!denied} onClick={() => fileRef.current.click()}><Upload size={15} />{up !== null ? `${Math.round(up * 100)}%` : 'Excel fayldan to\'ldirish'}</button>
      </div>
      {denied && <div className="alert warn"><Info size={17} />{denied}</div>}
      {info && <ParseReport info={info} period={period} />}
      {loading ? <Spinner /> : !denied && valid && (
        <>
          <div className="card tcard"><div className="tbl-scroll"><table className="loss-tbl entry">
            <thead><tr><th className="l">Tuman</th><th>1<small>Jami iste'mol</small></th><th>2<small>Quyosh</small></th><th>4<small>Norm. yo'qolish</small></th><th>7<small>Aholi</small></th><th>8<small>Ulgurji</small></th>
              <th>3<small>Jami resurs</small></th><th>5<small>Foydali uzatish</small></th><th>6<small>Hisob-kitob</small></th><th>9<small>Farq</small></th></tr></thead>
            <tbody>
              {T && <tr className="tot"><td className="l">ҲЭТ АЖ бўйича жами</td>{['b', 'c', 'e', 'h', 'i', 'd', 'f', 'g', 'j'].map((k) => <td key={k}><Neg v={T[k]} /></td>)}</tr>}
              {rows.map((r) => {
                const c = calcRow(r)
                return (
                  <tr key={r.key}><td className="l">{r.name}</td>
                    {COLS.map((k) => <td key={k}><input inputMode="decimal" className={r[k] !== '' && pn(r[k]) === null ? 'bad' : ''} value={r[k]} onChange={(e) => set(r.key, k, e.target.value)} placeholder="0,000" /></td>)}
                    {['d', 'f', 'g', 'j'].map((k) => <td key={k} className="calc">{c ? <Neg v={c[k]} /> : ''}</td>)}</tr>)
              })}
            </tbody></table></div></div>
          <div className="card pad entry-foot">
            <label className="field inline"><span>Izoh (ixtiyoriy)</span><input maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Masalan: tuzatilgan ma'lumot" /></label>
            <small className="hint">Birlik: ming kVt·soat. Manfiy qiymat kiritish mumkin. Bo'sh joy qoldirmang — kerak bo'lsa 0 yozing. {filled}/{rows.length} qator to'ldirilgan.</small>
            <div className="spacer" />
            <button className="btn primary big" disabled={busy || filled !== rows.length || !can(exists ? 'loss.edit' : 'loss.add')} onClick={check}><Save size={18} />Tekshirish va saqlash</button>
          </div>
        </>)}
      {prev && (
        <Modal wide icon={CheckCircle2} title={`${lab(period)}: ${prev.exists ? 'yangilash' : 'saqlash'}`} onClose={() => setPrev(null)}
          footer={<><button className="btn ghost" onClick={() => setPrev(null)}>Bekor qilish</button>
            <button className="btn primary" disabled={busy || (prev.exists && prev.n_changes === 0)} autoFocus onClick={save}><Save size={16} />{prev.exists ? 'Yangilash' : 'Saqlash'}</button></>}>
          <div className="loss-prev">
            <p>Jami resurs: <b>{f3(prev.total.d)}</b> • Yo'qolish: <b>{p1(prev.total.loss_pct)}</b> • Farq: <b className={prev.total.j < 0 ? 'neg' : ''}>{f3(prev.total.j)}</b>
              {prev.old_total && <> <em>(eski farq: {f3(prev.old_total.j)})</em></>}</p>
            {prev.exists && (prev.n_changes === 0 ? <div className="alert warn"><Info size={17} />Qiymatlar o'zgarmagan.</div>
              : <><h4>O'zgaradigan qiymatlar ({prev.n_changes} ta)</h4>
                <div className="tbl-scroll" style={{ maxHeight: 260 }}><table className="list"><thead><tr><th>Tuman</th><th>Ustun</th><th>Eski</th><th>Yangi</th></tr></thead>
                  <tbody>{prev.changes.map((c, i) => <tr key={i}><td>{c.name}</td><td>{c.col_label}</td><td>{c.old === null ? '—' : f3(c.old)}</td><td><b>{f3(c.new)}</b></td></tr>)}</tbody></table></div></>)}
            {prev.flags.length > 0 && <><h4><AlertTriangle size={15} /> E'tibor talab etadigan joylar ({prev.flags.length})</h4>
              <ul className="pf">{prev.flags.slice(0, 40).map((f, i) => <li key={i}><b>{f.name}</b> — {f.text}</li>)}</ul>
              <small className="hint">Bu xato emas — shunchaki e'tibor uchun. To'g'ri bo'lsa, saqlayvering.</small></>}
          </div>
        </Modal>)}
    </>
  )
}

// ---------------------------------------------------------------- tarix
function HistoryTab({ months }) {
  const [p, setP] = useState('')
  const [page, setPage] = useState(1)
  const [d, setD] = useState(null)
  const [open, setOpen] = useState(null)
  const sort = useSort()
  const sk = sort.s ? `&sort=${sort.s.k}&dir=${sort.s.dir === 1 ? 'asc' : 'desc'}` : ''
  useEffect(() => { api.get(`/loss/history${qs({ period: p, page })}${sk}`).then(setD).catch(() => setD({ items: [], total: 0, size: 30 })) }, [p, page, sk])
  if (!d) return <Spinner />
  const items = d.items
  return (
    <>
      <div className="home-bar"><History size={16} />Oy:
        <select value={p} onChange={(e) => { setP(e.target.value); setPage(1) }}><option value="">Hammasi</option>{months.map((m) => <option key={m.period} value={m.period}>{m.label}</option>)}</select>
        <span className="grow" /><span className="mut">{d.total} ta yozuv</span></div>
      <div className="card tcard"><div className="tbl-scroll"><table className="list">
        <thead><tr><SortTh sort={sort} k="at">Sana</SortTh><SortTh sort={sort} k="period">Oy</SortTh><SortTh sort={sort} k="action">Amal</SortTh><SortTh sort={sort} k="by">Kim</SortTh><th>Tafsilot</th></tr></thead>
        <tbody>
          {items.length === 0 && <tr><td colSpan={5} className="mut">Tarix bo'sh</td></tr>}
          {items.map((h) => (
            <tr key={h.id}><td>{dt(h.at)}</td><td>{h.label}</td><td><span className={`lbadge ${h.action}`}>{ACT[h.action]}</span></td><td>{h.by}</td>
              <td>{h.action === 'update' ? <>
                <button className="link" onClick={() => setOpen(open === h.id ? null : h.id)}>{h.n} ta qiymat o'zgargan</button>
                {open === h.id && <ul className="hist-ch">{h.items.map((c, i) => <li key={i}><b>{c.name}</b> — {c.col_label}: {c.old === null ? '—' : f3(c.old)} → <b>{f3(c.new)}</b></li>)}{h.n > h.items.length && <li className="mut">… va yana {h.n - h.items.length} ta</li>}</ul>}</>
                : h.action === 'delete' ? `${h.n} qator o'chirildi` : `${h.n} qator`}</td></tr>))}
        </tbody></table></div></div>
      <Pager page={page} size={d.size} total={d.total} onPage={setPage} />
    </>
  )
}

// ---------------------------------------------------------------- sozlamalar
function SettingsTab({ reloadMeta }) {
  const toast = useToast()
  const [s, setS] = useState(null)
  const [busy, setBusy] = useState(false)
  useEffect(() => { api.get('/loss/settings').then(setS) }, [])
  if (!s) return <Spinner />
  const mv = (i, d) => setS((o) => { const a = [...o.districts]; [a[i], a[i + d]] = [a[i + d], a[i]]; return { ...o, districts: a } })
  const save = async () => {
    setBusy(true)
    try {
      const r = await api.put('/loss/settings', { districts: s.districts.map(({ key, name, target }) => ({ key, name, target: target === '' || target === undefined ? null : target })), diff_pct: +s.diff_pct, jump_pct: +s.jump_pct, loss_pct: +s.loss_pct, target_pct: s.target_pct === '' || s.target_pct === null || s.target_pct === undefined ? null : s.target_pct })
      setS(r); await reloadMeta(); toast('Sozlamalar saqlandi')
    } catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  return (
    <div className="grid2">
      <section className="card chart-card">
        <h3><Table2 size={18} />Tumanlar ro'yxati<small>jadval tartibi shu bo'yicha; o'ngda — tuman rejasi</small></h3>
        <div className="loss-dl">
          {s.districts.map((d, i) => (
            <div key={d.key || `n${i}`} className="row">
              <span className="n">{i + 1}</span>
              <input value={d.name} maxLength={120} onChange={(e) => setS((o) => ({ ...o, districts: o.districts.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)) }))} />
              <input className="tgt" type="number" min="0" max="100" step="0.1" placeholder={s.target_pct ?? 'reja'} title="Shu tuman uchun reja, % (bo'sh — umumiy reja)" value={d.target ?? ''}
                onChange={(e) => setS((o) => ({ ...o, districts: o.districts.map((x, j) => (j === i ? { ...x, target: e.target.value } : x)) }))} />
              <button className="icon-btn" disabled={i === 0} onClick={() => mv(i, -1)} title="Yuqoriga"><ChevronUp size={16} /></button>
              <button className="icon-btn" disabled={i === s.districts.length - 1} onClick={() => mv(i, 1)} title="Pastga"><ChevronDown size={16} /></button>
              <button className="icon-btn" disabled={d.used} title={d.used ? "Ma'lumoti kiritilgan tumanni o'chirib bo'lmaydi" : "O'chirish"}
                onClick={() => setS((o) => ({ ...o, districts: o.districts.filter((_, j) => j !== i) }))}><Trash2 size={16} /></button>
            </div>))}
        </div>
        <button className="btn ghost sm" onClick={() => setS((o) => ({ ...o, districts: [...o.districts, { key: '', name: '' }] }))}><Plus size={15} />Tuman qo'shish</button>
        <small className="hint">Nomi o'zgartirilsa, eski oylarda ham yangi nom ko'rinadi. Yangi tuman qo'shilgach, har bir oy kiritilganda u ham to'ldirilishi kerak.</small>
      </section>
      <section className="card chart-card">
        <h3><AlertTriangle size={18} />Ogohlantirish chegaralari</h3>
        <label className="field"><span>Farq chegarasi, % (foydali uzatishga nisbatan, ±)</span><input type="number" min="0" value={s.diff_pct} onChange={(e) => setS({ ...s, diff_pct: e.target.value })} /></label>
        <label className="field"><span>Oldingi oyga nisbatan o'zgarish chegarasi, % (iste'mol va hisob-kitob)</span><input type="number" min="0" value={s.jump_pct} onChange={(e) => setS({ ...s, jump_pct: e.target.value })} /></label>
        <label className="field"><span>Normativ yo'qolish chegarasi, % (resursga nisbatan)</span><input type="number" min="0" value={s.loss_pct} onChange={(e) => setS({ ...s, loss_pct: e.target.value })} /></label>
        <h3 className="sub-h"><Target size={18} />Yo'qolish rejasi<small>normativ yo'qolish, resursga nisbatan %</small></h3>
        <label className="field"><span>Umumiy reja, % (tumanga alohida reja berilmasa shu ishlatiladi; bo'sh — reja yo'q)</span><input type="number" min="0" max="100" step="0.1" value={s.target_pct ?? ''} onChange={(e) => setS({ ...s, target_pct: e.target.value })} /></label>
        <small className="hint">Reja belgilansa, dashboard reytingida har bir tuman rejadan qancha past/yuqori ekani ko'rsatiladi.</small>
        <small className="hint">Chegaradan oshgan tumanlar jadvalda ⚠ belgisi bilan ajratiladi. Manfiy qiymat va «normativ yo'qolish resursdan katta» holatlari doim belgilanadi. Bular xato emas — faqat e'tibor uchun.</small>
        <div className="spacer" />
        <button className="btn primary" disabled={busy} onClick={save}><Save size={16} />Saqlash</button>
      </section>
    </div>
  )
}

// ---------------------------------------------------------------- sahifa
export default function Loss({ section = 'jadval' }) {
  const { can } = useAuth()
  const nav = useNavigate()
  const [sp, setSp] = useSearchParams()
  const [meta, setMeta] = useState(null)
  const [err, setErr] = useState('')
  const [dist, setDist] = useState(null)
  const S = SECTIONS[section]
  const tabs = S.tabs.filter((t) => can(t.perm))
  const tab = tabs.find((t) => t.k === sp.get('t'))?.k || tabs[0]?.k
  const reloadMeta = useCallback(async () => { try { setMeta(await api.get('/loss/meta')) } catch (e) { setErr(e.message) } }, [])
  useEffect(() => { reloadMeta() }, [reloadMeta])
  const set = (o, replace = true) => setSp((cur) => { const n = new URLSearchParams(cur); Object.entries(o).forEach(([k, v]) => (v ? n.set(k, v) : n.delete(k))); return n }, { replace })
  if (err) return <div className="card pad"><Empty icon={Database}>{err}</Empty></div>
  if (!meta) return <Spinner />
  const latest = meta.months[0]?.period
  const sel = meta.months.some((m) => m.period === sp.get('m')) ? sp.get('m') : latest
  const needsMonth = ['oylik', 'oyma', 'yil'].includes(tab)
  const noMonths = meta.months.length === 0
  const emptyBox = (txt) => <div className="card pad"><Empty icon={Database}>{txt}{can('loss.add') && <> <button className="btn primary sm" onClick={() => nav(`${BASE}/sozlamalar?t=kiritish`)}>Birinchi oyni kiritish</button></>}</Empty></div>
  const openDist = can('loss.analysis') && meta.months.length ? (key, name) => setDist({ key, name }) : null
  return (
    <DistCtx.Provider value={openDist}>
    <div className="loss">
      <div className="card head-card"><i className="loss-ic"><S.icon size={26} /></i><div className="titles"><h2 className="ttl">{S.title}</h2><p className="sub">{S.sub} Bu bo'lim ASKUE ma'lumotlaridan alohida.</p></div></div>
      {tabs.length > 1 && <div className="tabs scroll" role="tablist">{tabs.map((t) => (
        <button key={t.k} role="tab" aria-selected={t.k === tab} className={`tab ${t.k === tab ? 'on' : ''}`} onClick={() => set({ t: t.k === tabs[0].k ? '' : t.k })}><t.icon size={18} /><span>{t.label}</span></button>))}</div>}
      {needsMonth && noMonths && emptyBox('Hali birorta oy kiritilmagan.')}
      {tab === 'oylik' && sel && <>
        <MonthChips months={meta.months} sel={sel} onPick={(m) => set({ m })} />
        <MonthTab key={sel} period={sel} can={can} goEdit={() => nav(`${BASE}/sozlamalar?t=kiritish&m=${sel}`)} set={set} reloadMeta={reloadMeta} /></>}
      {tab === 'yillik' && (noMonths ? emptyBox('Hali birorta oy kiritilmagan.') : <YearTab meta={meta} can={can} />)}
      {tab === 'solishtirish' && (noMonths ? emptyBox('Solishtirish uchun oy kiritilmagan.') : <CompareTab months={meta.months} />)}
      {(tab === 'oyma' || tab === 'yil') && sel && <>
        <div className="home-bar"><CalendarRange size={16} />Oy:
          <select value={sel} onChange={(e) => set({ m: e.target.value })}>{meta.months.map((m) => <option key={m.period} value={m.period}>{m.label}</option>)}</select>
          <span className="mut">{meta.months.length} oy kiritilgan</span></div>
        <Dash mode={tab} period={sel} /></>}
      {tab === 'kiritish' && <Entry key={sp.get('m') || 'new'} meta={meta} initial={sp.get('m') || ''} can={can}
        onSaved={async (p) => { await reloadMeta(); nav(`${BASE}/jadval?m=${p}`) }} />}
      {tab === 'tarix' && <HistoryTab months={meta.months} />}
      {tab === 'sozlamalar' && <SettingsTab reloadMeta={reloadMeta} />}
      {!tab && <div className="card pad denied">Bu bo'limga kirish uchun ruxsat berilmagan.</div>}
      {dist && <DistrictModal dkey={dist.key} name={dist.name} year0={(sel || latest).slice(0, 4)} onClose={() => setDist(null)} />}
    </div>
    </DistCtx.Provider>
  )
}
