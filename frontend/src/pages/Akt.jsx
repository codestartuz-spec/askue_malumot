import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { ClipboardList, LayoutDashboard, SlidersHorizontal, CalendarRange, Clock, Download, FileSpreadsheet, UploadCloud, History, MapPinned,
  Search, X, ChevronDown, ChevronUp, Plus, Trash2, Save, Info, AlertTriangle, ArrowUp, ArrowDown, ArrowUpDown, XCircle, Database,
  FileText, Gauge, Zap, Scale } from 'lucide-react'
import { api, download, qs, uploadForm } from '../api'
import { useAuth } from '../auth'
import { Empty, Modal, Pager, Spinner, useDebounced, useToast } from '../ui'
import { dt } from '../fmt'
import { Donut, HBars, LineChart } from '../charts'
import { Card, DownloadSelect, Kpi, SortTh, useSort, f0 } from '../kit'

// ---------------------------------------------------------------- yordamchilar
const f1 = (v) => (v === null || v === undefined ? '—' : v.toLocaleString('ru-RU', { minimumFractionDigits: 1, maximumFractionDigits: 1 }))
const pc = (v) => (v === null || v === undefined ? '—' : `${v.toFixed(1).replace('.', ',')}%`)
const dmyt = (iso) => dt(iso)
const iso10 = (iso) => (iso || '').slice(0, 10)
const MET = { n: { i: 0, label: 'Aktlar soni', unit: '', fmt: (v) => f0(v) },
  summa: { i: 1, label: "Summa, mln so'm", unit: "mln so'm", fmt: (v) => f1(v / 1e6) },
  kwt: { i: 2, label: "kVt·soat, ming", unit: 'ming kVt·soat', fmt: (v) => f1(v / 1e3) } }
const TONE = { all: 'jami', Jismoniy: 'axoli', Yuridik: 'yuridik' }
const TITLE = { all: 'Jami (barchasi)', Jismoniy: 'Aholi', Yuridik: 'Yuridik' }
const ST_COLOR = { 'Yuborildi': '#1d6fff', 'Rad etildi': '#e31e24', 'Yaratildi': '#f59e0b', 'Amalga Oshirildi': '#16a34a', 'Tanlangan': '#8b5cf6',
  'Tasdiqlangan': '#0891b2', 'Qaytarilgan': '#db2777', "Ko'rib chiqish uchun qabul qilindi": '#64748b' }

const SECTIONS = {
  jadval: { icon: ClipboardList, title: 'Elektron akt', sub: "Tuman va holatlar bo'yicha elektron aktlar svodi: Jami, Aholi, Yuridik. Raqamni bossangiz, nomma-nom ro'yxat ochiladi." },
  dashboard: { icon: LayoutDashboard, title: 'Elektron akt: dashboard', sub: "Aktlar soni va summasi, holatlar, oylar dinamikasi, tumanlar va moddalar bo'yicha ko'rsatkichlar." },
  sozlamalar: { icon: SlidersHorizontal, title: 'Yuklash va sozlamalar', sub: "Oxirgi holatdagi Excel faylni yuklash, yuklash tarixi va tuman kodlari nomlari." },
}

/** Oxirgi yangilanish belgisi (barcha akt sahifalarida) */
function Updated({ last }) {
  if (!last) return <span className="akt-upd none"><Clock size={15} />Hali fayl yuklanmagan</span>
  return <span className="akt-upd" title={`Yuklagan: ${last.by}, ${dmyt(last.uploaded_at)} • ${last.filename}`}><Clock size={15} />Oxirgi yangilanish: <b>{dmyt(last.at)}</b></span>
}

// ---------------------------------------------------------------- nomma-nom ro'yxat (modal)
const LCOLS = [['serial', 'Seriya raqami', 'l'], ['district', 'Tuman', 'l'], ['abonent', 'Abonent'], ['firm', 'Korxona / F.I.Sh.', 'l'], ['turi', 'Turi'],
  ['created_at', 'Yaratilgan'], ['sent_at', 'Yuborilgan'], ['kwt', 'kVt·soat'], ['summa', "Summa, so'm"], ['article', 'Modda'], ['status', 'Holati'],
  ['billing_status', 'Billing'], ['address', 'Manzil', 'l']]

function ActList({ params, title, onClose, can }) {
  const toast = useToast()
  const [q, setQ] = useState('')
  const dq = useDebounced(q, 400)
  const [sort, setSort] = useState({ k: 'created_at', dir: 'desc' })
  const [page, setPage] = useState(1)
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')
  const [open, setOpen] = useState(null)
  const size = 50
  const query = useMemo(() => ({ ...params, q: dq, sort: sort.k, dir: sort.dir }), [params, dq, sort])
  useEffect(() => { setPage(1) }, [query])
  useEffect(() => {
    let live = true
    setD(null); setErr('')
    api.get(`/akt/acts${qs({ ...query, page, size })}`).then((r) => live && setD(r)).catch((e) => live && setErr(e.message))
    return () => { live = false }
  }, [query, page])
  const tog = (k) => setSort((s) => (s.k !== k ? { k, dir: 'asc' } : { k, dir: s.dir === 'asc' ? 'desc' : 'asc' }))
  const dl = async () => { try { await download(`/akt/acts/download${qs(query)}`, 'Aktlar.xlsx') } catch (e) { toast(e.message, 'err') } }
  return (
    <Modal wide icon={FileText} title={title} onClose={onClose}>
      <div className="akt-lst">
        <div className="akt-lst-bar">
          <label className="akt-search"><Search size={15} /><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Qidirish: seriya, abonent, nom, F.I.Sh., pasport, manzil…" />
            {q && <button className="x" onClick={() => setQ('')} aria-label="Tozalash"><X size={14} /></button>}</label>
          <span className="grow" />
          {d && <span className="mut"><b>{f0(d.total)}</b> ta akt • <b>{f1(d.summa / 1e6)}</b> mln so'm • <b>{f1(d.kwt / 1e3)}</b> ming kVt·soat</span>}
          {can('akt.download') && <button className="btn primary sm" onClick={dl} disabled={!d || !d.total}><Download size={15} />Excelga yuklab olish</button>}
        </div>
        {err ? <Empty icon={Database}>{err}</Empty> : !d ? <Spinner /> : (
          <>
            <div className="tbl-scroll akt-lst-scroll"><table className="loss-tbl akt-tbl">
              <thead><tr>{LCOLS.map(([k, t, c]) => {
                const on = sort.k === k
                const Ic = !on ? ArrowUpDown : sort.dir === 'asc' ? ArrowUp : ArrowDown
                return <th key={k} className={`srt ${on ? 'on' : ''} ${c || ''}`} onClick={() => tog(k)} title="Tartiblash"><span className="srt-i">{t}<Ic size={12} className="srt-ic" /></span></th>
              })}</tr></thead>
              <tbody>
                {d.rows.length === 0 && <tr><td colSpan={LCOLS.length} className="mut">Aktlar topilmadi</td></tr>}
                {d.rows.map((r) => (
                  <>
                    <tr key={r.serial} className={`clk ${open === r.serial ? 'sel' : ''}`} onClick={() => setOpen(open === r.serial ? null : r.serial)}>
                      <td className="l">{r.serial}</td><td className="l">{r.district}</td><td>{r.abonent || '—'}</td>
                      <td className="l">{r.turi === 'Yuridik' && r.firm && r.firm !== '-' ? r.firm : r.fio}</td><td>{r.turi}</td>
                      <td>{(r.created_at || '').slice(0, 10).split('-').reverse().join('.')}</td>
                      <td>{(r.sent_at || '').slice(0, 10).split('-').reverse().join('.') || '—'}</td>
                      <td>{f1(r.kwt)}</td><td>{f0(r.summa)}</td><td>{r.article}</td>
                      <td><span className={`akt-st ${r.status === 'Rad etildi' ? 'bad' : r.status === 'Yaratildi' ? 'warn' : ''}`}>{r.status}</span></td>
                      <td>{r.billing_status || '—'}</td><td className="l">{r.address}</td>
                    </tr>
                    {open === r.serial && (
                      <tr key={`${r.serial}-d`} className="akt-det"><td colSpan={LCOLS.length}>
                        <div className="akt-det-g">
                          <div><small>F.I.Sh.</small><b>{r.fio || '—'}</b></div><div><small>Pasport / STIR</small><b>{r.passport || '—'}</b></div>
                          <div><small>Korxona nomi</small><b>{r.firm || '—'}</b></div><div><small>Inspektor</small><b>{r.inspector || '—'}</b></div>
                          <div><small>Manba</small><b>{r.manba || '—'}</b></div><div><small>Muddati</small><b>{r.deadline ?? '—'}</b></div>
                          <div><small>Yaratilgan</small><b>{dmyt(r.created_at)}</b></div><div><small>Billingga kelgan</small><b>{r.billing_at ? dmyt(r.billing_at) : '—'}</b></div>
                          <div><small>Birinchi yuklangan</small><b>{dmyt(r.first_seen)}</b></div><div><small>Oxirgi o'zgargan</small><b>{dmyt(r.changed_at)}</b></div>
                          {r.note && <div className="w2"><small>Izoh (billing javobi)</small><b>{r.note}</b></div>}
                          <div className="w3"><small>Qoidabuzarlik tafsiloti</small><span>{r.detail || '—'}</span></div>
                        </div></td></tr>)}
                  </>))}
              </tbody></table></div>
            <Pager page={page} size={size} total={d.total} onPage={setPage} />
          </>)}
      </div>
    </Modal>
  )
}

// ---------------------------------------------------------------- svod jadvali
function cellVal(cells, code, turi, status, mi) {
  const byT = cells[code]
  if (!byT) return 0
  let s = 0
  for (const t of turi === 'all' ? Object.keys(byT) : [turi]) {
    const m = byT[t]
    if (!m) continue
    for (const [st, v] of Object.entries(m)) if (status === '_all' || st === status) s += v[mi]
  }
  return s
}

function Block({ kind, data, metric, onCell, cmp }) {
  const sort = useSort()
  const m = MET[metric]
  const cols = ['_all', ...data.statuses]
  const val = (c, st, src = data.cells) => cellVal(src, c, kind, st, m.i)
  const rows = data.districts.map((d) => ({ ...d, v: Object.fromEntries(cols.map((st) => [st, val(d.code, st)])), c: cmp ? Object.fromEntries(cols.map((st) => [st, val(d.code, st, cmp.cells)])) : null }))
  const tot = Object.fromEntries(cols.map((st) => [st, rows.reduce((a, r) => a + r.v[st], 0)]))
  const totC = cmp ? Object.fromEntries(cols.map((st) => [st, rows.reduce((a, r) => a + r.c[st], 0)])) : null
  const list = sort.apply(rows, (r, k) => (k === 'name' ? r.name : r.v[k]))
  const cell = (v, c, code, st) => {
    const empty = !v
    const dlt = cmp ? v - c : null
    const body = empty ? '' : m.fmt(v)
    const click = onCell && v > 0 && data.current
    return (
      <td key={st} className={st === '_all' ? 'jm' : ''}>
        {click ? <button type="button" className="cell-link" onClick={() => onCell({ coato: code, turi: kind === 'all' ? '' : kind, status: st === '_all' ? '' : st })}>{body}</button> : body}
        {cmp && dlt !== 0 && <small className={`dlt ${dlt > 0 ? 'up' : 'dn'}`}>{dlt > 0 ? '+' : '−'}{m.fmt(Math.abs(dlt))}</small>}
      </td>)
  }
  return (
    <section className={`card tcard akt-blk ${TONE[kind]}`}>
      <div className="tbl-scroll"><table className="loss-tbl akt-tbl">
        <thead>
          <tr><th rowSpan={1} className="l akt-h0">T(SH)ET</th><th colSpan={cols.length} className="akt-grp">{TITLE[kind]}</th></tr>
          <tr><SortTh sort={sort} k="name" className="l">Tuman</SortTh>{cols.map((st) => <SortTh key={st} sort={sort} k={st}>{st === '_all' ? 'Jami' : st}</SortTh>)}</tr>
        </thead>
        <tbody>
          <tr className="tot"><td className="l">ҲЭТ АЖ бўйича жами</td>{cols.map((st) => cell(tot[st], cmp ? totC[st] : 0, '', st))}</tr>
          {list.map((r) => <tr key={r.code}><td className="l">{r.name}</td>{cols.map((st) => cell(r.v[st], r.c ? r.c[st] : 0, r.code, st))}</tr>)}
        </tbody></table></div>
    </section>
  )
}

function Svod({ meta, can }) {
  const toast = useToast()
  const last = meta.last
  const lastDay = last ? iso10(last.at) : ''
  const [mode, setMode] = useState('created')
  const [frm, setFrm] = useState('')
  const [to, setTo] = useState('')
  const [day, setDay] = useState(lastDay)
  const [cmp, setCmp] = useState('')
  const [metric, setMetric] = useState('n')
  const [view, setView] = useState('all')
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')
  const [lst, setLst] = useState(null)
  const params = useMemo(() => (mode === 'asof' ? { mode, date: day, cmp } : { mode, from: frm, to }), [mode, frm, to, day, cmp])
  useEffect(() => {
    if (mode === 'asof' && !day) return undefined
    let live = true
    setErr('')
    api.get(`/akt/svod${qs(params)}`).then((r) => live && setD(r)).catch((e) => live && (setErr(e.message), setD(null)))
    return () => { live = false }
  }, [params, mode, day])
  const open = (c) => setLst({ ...c, ...(mode === 'created' ? { from: frm, to } : {}) })
  const exp = (fmt) => async () => {
    try { await download(`/akt/svod/download${qs({ ...params, metric, view, fmt })}`, `Akt_jadvali.${fmt}`) } catch (e) { toast(e.message, 'err') }
  }
  const kinds = view === 'all' ? ['all', 'Jismoniy', 'Yuridik'] : [view]
  const lt = lst && [lst.coato ? meta.districts.find((x) => x.code === lst.coato)?.name : 'Barcha tumanlar', lst.turi === 'Jismoniy' ? 'Aholi' : lst.turi, lst.status].filter(Boolean).join(' • ')
  return (
    <>
      <div className="home-bar akt-bar">
        <Updated last={last} />
        <span className="sep" />
        <label>Rejim:
          <select value={mode} onChange={(e) => setMode(e.target.value)}>
            <option value="created">Akt yaratilgan sana bo'yicha</option><option value="asof">O'sha kundagi holat</option></select></label>
        {mode === 'created' ? (
          <><label>Dan: <input type="date" value={frm} min={meta.min || undefined} max={to || undefined} onChange={(e) => setFrm(e.target.value)} /></label>
            <label>Gacha: <input type="date" value={to} min={frm || undefined} max={meta.max || undefined} onChange={(e) => setTo(e.target.value)} /></label>
            {(frm || to) && <button className="btn ghost sm" onClick={() => { setFrm(''); setTo('') }}><X size={14} />Hammasi</button>}</>
        ) : (
          <><label>Sana: <input type="date" value={day} onChange={(e) => setDay(e.target.value)} /></label>
            <label>Solishtirish sanasi: <input type="date" value={cmp} max={day || undefined} onChange={(e) => setCmp(e.target.value)} /></label>
            {cmp && <button className="btn ghost sm" onClick={() => setCmp('')}><X size={14} /></button>}</>)}
        <span className="grow" />
        <label>Ko'rsatkich: <select value={metric} onChange={(e) => setMetric(e.target.value)}>{Object.entries(MET).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}</select></label>
        <label>Blok: <select value={view} onChange={(e) => setView(e.target.value)}><option value="all">Hammasi</option><option value="all1">Faqat Jami</option>
          <option value="Jismoniy">Aholi</option><option value="Yuridik">Yuridik</option></select></label>
        {can('akt.download') && <DownloadSelect options={[{ label: 'Excel (.xlsx)', run: exp('xlsx') }, { label: 'PDF (.pdf)', run: exp('pdf') }]} />}
      </div>
      {err && <div className="card pad"><Empty icon={Database}>{err}</Empty></div>}
      {!err && !d && <Spinner />}
      {d?.empty && <div className="card pad"><Empty icon={CalendarRange}>Bu sanagacha yuklangan fayl yo'q.{d.first && <> Birinchi yuklash: <b>{dmyt(d.first)}</b>.</>}</Empty></div>}
      {d && !d.empty && (
        <>
          {mode === 'asof' && <div className="alert info"><Info size={17} />
            <span>Holat: <b>{dmyt(d.snap_at)}</b> dagi yuklash bo'yicha.{d.cmp && !d.cmp.empty && <> Solishtirish: <b>{dmyt(d.cmp.snap_at)}</b> (rangli raqam — farq).</>}
              {d.cmp?.empty && <> Solishtirish sanasigacha yuklash topilmadi.</>}
              {!d.current && can('akt.list') && <> Nomma-nom ro'yxat faqat oxirgi holat uchun ochiladi.</>}</span></div>}
          {kinds.map((k) => <Block key={k} kind={view === 'all1' ? 'all' : k} data={d} metric={metric} cmp={d.cmp && !d.cmp.empty ? d.cmp : null} onCell={can('akt.list') ? open : null} />)}
          <small className="hint">«Jami» ustuni — barcha holatlar yig'indisi. {can('akt.list') ? "Raqam ustiga bossangiz, shu tuman va holatdagi aktlar ro'yxati ochiladi. " : ''}Sarlavhani bosib ustun bo'yicha tartiblash mumkin.</small>
        </>)}
      {lst && <ActList params={lst} title={lt} can={can} onClose={() => setLst(null)} />}
    </>
  )
}

// ---------------------------------------------------------------- dashboard
const mlabel = (p) => `${p.slice(5)}.${p.slice(2, 4)}`

function Dash({ meta, can }) {
  const [frm, setFrm] = useState('')
  const [to, setTo] = useState('')
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')
  const [lst, setLst] = useState(null)
  const sort = useSort()
  useEffect(() => {
    let live = true
    setD(null); setErr('')
    api.get(`/akt/dashboard${qs({ from: frm, to })}`).then((r) => live && setD(r)).catch((e) => live && setErr(e.message))
    return () => { live = false }
  }, [frm, to])
  const open = (c) => can('akt.list') && setLst({ ...c, from: frm, to })
  const bar = (
    <div className="home-bar akt-bar"><Updated last={meta.last} /><span className="sep" />
      <CalendarRange size={16} />Akt yaratilgan sana:
      <label>Dan: <input type="date" value={frm} min={meta.min || undefined} max={to || undefined} onChange={(e) => setFrm(e.target.value)} /></label>
      <label>Gacha: <input type="date" value={to} min={frm || undefined} max={meta.max || undefined} onChange={(e) => setTo(e.target.value)} /></label>
      {(frm || to) && <button className="btn ghost sm" onClick={() => { setFrm(''); setTo('') }}><X size={14} />Hammasi</button>}
      <span className="grow" /><span className="mut">{d ? `${f0(d.total.n)} ta akt` : ''}</span></div>)
  if (err) return <>{bar}<div className="card pad"><Empty icon={Database}>{err}</Empty></div></>
  if (!d) return <>{bar}<Spinner /></>
  if (!d.total.n) return <>{bar}<div className="card pad"><Empty icon={Database}>{meta.last ? "Tanlangan davrda aktlar yo'q." : "Hali fayl yuklanmagan."}</Empty></div></>
  const dl = d.delta
  const rows = sort.apply(d.districts, (r, k) => r[k])
  const tot = d.total
  return (
    <>
      {bar}
      <div className="kpis k4">
        <Kpi icon={FileText} label="Jami aktlar" value={tot.n} d={dl ? dl.n : null} bad={false} tone="blue" sub={dl ? 'oldingi yuklashga nisbatan' : undefined} />
        <Kpi icon={Zap} label="Summa, mln so'm" value={Math.round(tot.summa / 1e6)} tone="green" sub={`${f1(tot.kwt / 1e3)} ming kVt·soat`} />
        <Kpi icon={XCircle} label="Rad etilgan" value={d.rej.n} d={dl ? dl.rej : null} bad tone="red" sub={`${pc(d.rej.pct)} • ${f1(d.rej.summa / 1e6)} mln so'm`} />
        <Kpi icon={Gauge} label="Yuborilmagan (Yaratildi)" value={d.draft} tone="amber" sub={`yuborilgan: ${f0(d.sent)}`} />
      </div>
      <div className="grid2">
        <Card icon={CalendarRange} title="Oylar bo'yicha aktlar" sub="akt yaratilgan oy; rad etilganlari alohida">
          <LineChart labels={d.months.map((m) => mlabel(m.period))} fmt={f0} series={[
            { name: 'Aktlar soni', color: '#1d6fff', values: d.months.map((m) => m.n) },
            { name: 'Rad etilgan', color: '#e31e24', values: d.months.map((m) => m.rej) }]} />
        </Card>
        <Card icon={Scale} title="Oylar bo'yicha summa" sub="mln so'm">
          <LineChart labels={d.months.map((m) => mlabel(m.period))} fmt={(v) => f0(v)} series={[
            { name: "Summa, mln so'm", color: '#16a34a', values: d.months.map((m) => Math.round(m.summa / 1e6)) }]} />
        </Card>
      </div>
      <div className="grid2">
        <Card icon={ClipboardList} title="Holatlar bo'yicha" sub="aktlar soni">
          <HBars items={d.statuses.filter((s) => d.by_status[s]).map((s) => ({ name: s, value: d.by_status[s][0], color: ST_COLOR[s] || '#64748b', sub: ` ${pc((d.by_status[s][0] / tot.n) * 100)}` }))} />
        </Card>
        <Card icon={FileText} title="Turi va moddalar" sub="axoli / yuridik; eng ko'p 10 modda">
          <Donut items={[{ name: 'Aholi', value: d.by_turi.Jismoniy?.[0] || 0, color: '#1d6fff' }, { name: 'Yuridik', value: d.by_turi.Yuridik?.[0] || 0, color: '#16a34a' }]} center={f0(tot.n)} sub="akt" />
          <HBars items={d.articles.map((a) => ({ name: a.article, value: a.n, sub: ` ${f1(a.summa / 1e6)} mln` }))} color="#8b5cf6" />
        </Card>
      </div>
      <section className="card tcard"><div className="tbl-scroll"><table className="loss-tbl akt-tbl">
        <thead><tr><SortTh sort={sort} k="name" className="l">Tuman</SortTh><SortTh sort={sort} k="n">Aktlar</SortTh><SortTh sort={sort} k="summa">Summa, mln so'm</SortTh>
          <SortTh sort={sort} k="kwt">kVt·soat, ming</SortTh><SortTh sort={sort} k="rej">Rad etilgan</SortTh><SortTh sort={sort} k="rej_pct">Rad, %</SortTh><SortTh sort={sort} k="draft">Yuborilmagan</SortTh></tr></thead>
        <tbody>
          <tr className="tot"><td className="l">ҲЭТ АЖ бўйича жами</td><td>{f0(tot.n)}</td><td>{f1(tot.summa / 1e6)}</td><td>{f1(tot.kwt / 1e3)}</td><td>{f0(d.rej.n)}</td><td>{pc(d.rej.pct)}</td><td>{f0(d.draft)}</td></tr>
          {rows.map((r) => (
            <tr key={r.code}><td className="l">{r.name}</td>
              <td>{can('akt.list') ? <button className="cell-link" onClick={() => open({ coato: r.code })}>{f0(r.n)}</button> : f0(r.n)}</td>
              <td>{f1(r.summa / 1e6)}</td><td>{f1(r.kwt / 1e3)}</td>
              <td>{r.rej && can('akt.list') ? <button className="cell-link" onClick={() => open({ coato: r.code, status: 'Rad etildi' })}>{f0(r.rej)}</button> : (r.rej ? f0(r.rej) : '')}</td>
              <td className={r.rej_pct >= 20 ? 'neg' : ''}>{pc(r.rej_pct)}</td>
              <td>{r.draft && can('akt.list') ? <button className="cell-link" onClick={() => open({ coato: r.code, status: 'Yaratildi' })}>{f0(r.draft)}</button> : (r.draft ? f0(r.draft) : '')}</td></tr>))}
        </tbody></table></div></section>
      {lst && <ActList params={lst} title={[lst.coato ? meta.districts.find((x) => x.code === lst.coato)?.name : '', lst.status].filter(Boolean).join(' • ') || 'Aktlar'} can={can} onClose={() => setLst(null)} />}
    </>
  )
}

// ---------------------------------------------------------------- yuklash va sozlamalar
function Upload({ meta, onDone, can }) {
  const toast = useToast()
  const fileRef = useRef(null)
  const [up, setUp] = useState(null)
  const [res, setRes] = useState(null)
  const [hist, setHist] = useState(null)
  const [open, setOpen] = useState(null)
  const load = useCallback(() => api.get('/akt/uploads').then((r) => setHist(r.items)).catch(() => setHist([])), [])
  useEffect(() => { load() }, [load])
  const pick = async (f) => {
    if (!f) return
    setRes(null); setUp(0)
    const fd = new FormData()
    fd.append('file', f)
    try {
      const r = await uploadForm('/akt/upload', fd, setUp)
      setRes(r); toast("Fayl yuklandi, ma'lumot yangilandi"); await onDone(); load()
    } catch (e) { toast(e.message, 'err') } finally { setUp(null); if (fileRef.current) fileRef.current.value = '' }
  }
  return (
    <>
      {can('akt.upload') && (
        <section className="card pad akt-up">
          <div className="akt-up-h"><UploadCloud size={22} /><div><b>Akt Excel faylini yuklash</b>
            <small>Har kuni oxirgi holatdagi <b>to'liq</b> fayl yuklanadi: yangi aktlar qo'shiladi, o'zgarganlari yangilanadi, faylda yo'q aktlar o'chiriladi. Jadval va dashboard oxirgi yuklangan fayl bo'yicha yangilanadi.</small></div></div>
          <input ref={fileRef} type="file" accept=".xlsx" hidden onChange={(e) => pick(e.target.files[0])} />
          <div className="akt-up-act">
            <button className="btn primary" disabled={up !== null} onClick={() => fileRef.current.click()}><UploadCloud size={16} />{up !== null ? `Yuklanmoqda… ${Math.round(up * 100)}%` : 'Excel faylni tanlash'}</button>
            <Updated last={meta.last} />
          </div>
          {up === 1 && <div className="mut">Fayl o'qilmoqda va ma'lumot yangilanmoqda…</div>}
          {res && (
            <div className="akt-res">
              <div className="pt"><b>{f0(res.rows)}</b><small>faylda aktlar</small></div>
              <div className="pt green"><b>+{f0(res.new)}</b><small>yangi</small></div>
              <div className="pt amber"><b>{f0(res.changed)}</b><small>o'zgargan</small></div>
              <div className="pt red"><b>−{f0(res.removed)}</b><small>o'chirilgan</small></div>
              {Object.keys(res.changes?.status || {}).length > 0 && <div className="trn"><small>Holat o'zgarishlari:</small>{Object.entries(res.changes.status).map(([k, v]) => <span key={k}>{k}: <b>{v}</b></span>)}</div>}
              {res.changes?.new_districts?.length > 0 && <div className="alert warn"><AlertTriangle size={16} />Yangi tuman kodlari qo'shildi: {res.changes.new_districts.join(', ')} — nomini «Tuman kodlari» bo'limida yozing.</div>}
              {(res.changes?.dup > 0 || res.changes?.skipped > 0 || res.changes?.bad_numbers > 0) && <small className="hint">Fayldagi takroriy seriya: {res.changes.dup}, o'qilmagan qator: {res.changes.skipped}, noto'g'ri son: {res.changes.bad_numbers}.</small>}
            </div>)}
        </section>)}
      <section className="card tcard">
        <h3 className="akt-h3"><History size={18} />Yuklash tarixi</h3>
        {!hist ? <Spinner /> : (
          <div className="tbl-scroll"><table className="loss-tbl akt-tbl">
            <thead><tr><th>Fayl sanasi</th><th>Yuklangan</th><th>Kim</th><th className="l">Fayl</th><th>Aktlar</th><th>Yangi</th><th>O'zgargan</th><th>O'chirilgan</th></tr></thead>
            <tbody>
              {hist.length === 0 && <tr><td colSpan={8} className="mut">Hali fayl yuklanmagan</td></tr>}
              {hist.map((h) => (
                <>
                  <tr key={h.id} className={Object.keys(h.changes?.status || {}).length ? 'clk' : ''} onClick={() => setOpen(open === h.id ? null : h.id)}>
                    <td>{h.stamp ? dmyt(h.stamp) : '—'}</td><td>{dmyt(h.uploaded_at)}</td><td>{h.by}</td><td className="l">{h.filename}</td>
                    <td>{f0(h.rows)}</td><td className="pos">{h.new ? `+${f0(h.new)}` : ''}</td><td>{h.changed ? f0(h.changed) : ''}</td><td className="neg">{h.removed ? `−${f0(h.removed)}` : ''}</td></tr>
                  {open === h.id && <tr key={`${h.id}-d`} className="akt-det"><td colSpan={8}>
                    {Object.keys(h.changes?.status || {}).length ? <div className="trn">{Object.entries(h.changes.status).map(([k, v]) => <span key={k}>{k}: <b>{v}</b></span>)}</div> : <span className="mut">Holat o'zgarishlari yo'q</span>}</td></tr>}
                </>))}
            </tbody></table></div>)}
      </section>
    </>
  )
}

function Districts({ reload }) {
  const toast = useToast()
  const [s, setS] = useState(null)
  const [busy, setBusy] = useState(false)
  const [nc, setNc] = useState({ code: '', name: '' })
  useEffect(() => { api.get('/akt/settings').then(setS).catch((e) => toast(e.message, 'err')) }, [toast])
  if (!s) return <Spinner />
  const upd = (i, o) => setS((x) => ({ ...x, districts: x.districts.map((d, j) => (j === i ? { ...d, ...o } : d)) }))
  const mv = (i, dir) => setS((x) => { const a = [...x.districts]; const j = i + dir; if (j < 0 || j >= a.length) return x; [a[i], a[j]] = [a[j], a[i]]; return { ...x, districts: a } })
  const add = () => {
    const c = nc.code.trim()
    if (!c) return toast('Tuman kodini kiriting', 'err')
    if (s.districts.some((d) => d.code === c)) return toast('Bunday kod bor', 'err')
    setS((x) => ({ ...x, districts: [...x.districts, { code: c, name: nc.name.trim(), active: true, n: 0, isNew: true }] })); setNc({ code: '', name: '' })
  }
  const save = async () => {
    setBusy(true)
    try { setS(await api.put('/akt/settings', { districts: s.districts.map(({ code, name, active }) => ({ code, name, active })) })); toast('Saqlandi'); reload() }
    catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  return (
    <section className="card pad akt-dist">
      <h3 className="akt-h3"><MapPinned size={18} />Tuman kodlari<small>fayldagi COATO kodi → tuman nomi; jadval tartibi shu yerdagidek</small></h3>
      <div className="akt-dl">
        {s.districts.map((d, i) => (
          <div key={d.code} className={`akt-dr ${d.active ? '' : 'off'}`}>
            <span className="no">{i + 1}</span><code>{d.code}</code>
            <input value={d.name} placeholder="Tuman nomi" onChange={(e) => upd(i, { name: e.target.value })} maxLength={120} />
            <span className="cnt" title="Aktlar soni">{f0(d.n)}</span>
            <label className="chk" title="Jadvalda ko'rinsin"><input type="checkbox" checked={d.active} onChange={(e) => upd(i, { active: e.target.checked })} />faol</label>
            <button className="icon-btn" disabled={i === 0} onClick={() => mv(i, -1)} aria-label="Yuqoriga"><ChevronUp size={16} /></button>
            <button className="icon-btn" disabled={i === s.districts.length - 1} onClick={() => mv(i, 1)} aria-label="Pastga"><ChevronDown size={16} /></button>
            <button className="icon-btn danger" disabled={d.n > 0} title={d.n > 0 ? "Aktlari bor tumanni o'chirib bo'lmaydi" : "O'chirish"}
              onClick={() => setS((x) => ({ ...x, districts: x.districts.filter((_, j) => j !== i) }))}><Trash2 size={16} /></button>
          </div>))}
      </div>
      <div className="akt-add"><input value={nc.code} onChange={(e) => setNc({ ...nc, code: e.target.value })} placeholder="Kod (masalan 10260)" maxLength={12} />
        <input value={nc.name} onChange={(e) => setNc({ ...nc, name: e.target.value })} placeholder="Tuman nomi" maxLength={120} />
        <button className="btn ghost" onClick={add}><Plus size={16} />Qo'shish</button></div>
      <small className="hint">Fayldagi yangi COATO kodi avtomatik ro'yxatga qo'shiladi (nomi bo'sh) — nomini shu yerda yozing. «Faol»ni o'chirsangiz, aktlari bo'lmagan tuman jadvalda ko'rinmaydi.</small>
      <div className="spacer" />
      <button className="btn primary" disabled={busy} onClick={save}><Save size={16} />Saqlash</button>
    </section>
  )
}

// ---------------------------------------------------------------- sahifa
export default function Akt({ section }) {
  const { can } = useAuth()
  const [meta, setMeta] = useState(null)
  const [err, setErr] = useState('')
  const [tab, setTab] = useState(null)
  const S = SECTIONS[section]
  const reload = useCallback(async () => { try { setMeta(await api.get('/akt/meta')) } catch (e) { setErr(e.message) } }, [])
  useEffect(() => { reload() }, [reload])
  const tabs = [can('akt.upload') && { k: 'yuklash', label: 'Excel yuklash', icon: UploadCloud }, can('akt.settings') && { k: 'tuman', label: 'Tuman kodlari', icon: MapPinned }].filter(Boolean)
  const cur = tabs.find((t) => t.k === tab)?.k || tabs[0]?.k
  if (err) return <div className="card pad"><Empty icon={Database}>{err}</Empty></div>
  if (!meta) return <Spinner />
  return (
    <div className="loss akt">
      <div className="card head-card"><i className="loss-ic akt-ic"><S.icon size={26} /></i><div className="titles"><h2 className="ttl">{S.title}</h2><p className="sub">{S.sub}</p></div></div>
      {section === 'sozlamalar' && tabs.length > 1 && <div className="tabs scroll" role="tablist">{tabs.map((t) => (
        <button key={t.k} role="tab" aria-selected={t.k === cur} className={`tab ${t.k === cur ? 'on' : ''}`} onClick={() => setTab(t.k)}><t.icon size={18} /><span>{t.label}</span></button>))}</div>}
      {section === 'jadval' && (meta.last ? <Svod meta={meta} can={can} /> : <div className="card pad"><Empty icon={FileSpreadsheet}>Hali akt fayli yuklanmagan. {can('akt.upload') ? "«Yuklash va sozlamalar» bo'limidan Excel faylni yuklang." : "Fayl yuklangach, jadval shu yerda chiqadi."}</Empty></div>)}
      {section === 'dashboard' && <Dash meta={meta} can={can} />}
      {section === 'sozlamalar' && cur === 'yuklash' && <Upload meta={meta} onDone={reload} can={can} />}
      {section === 'sozlamalar' && cur === 'tuman' && <Districts reload={reload} />}
      {section === 'sozlamalar' && !cur && <div className="card pad denied">Bu bo'limga kirish uchun ruxsat berilmagan.</div>}
    </div>
  )
}
