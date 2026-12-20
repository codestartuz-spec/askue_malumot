import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { AlertTriangle, CheckCircle2, ClipboardList, FileSpreadsheet, ListChecks, Loader2, MapPinned, Phone, Rocket, Search, RefreshCw, UploadCloud, WifiOff, X, CalendarDays, BarChart3, TrendingDown } from 'lucide-react'
import { api, download, putChunk, qs } from '../api'
import { useAuth } from '../auth'
import { Empty, Modal, Pager, Spinner, useDebounced, useToast } from '../ui'
import { dmy, dt, num } from '../fmt'
import { Delta } from './DynPage'

// v22: Dinamika (Qashqadaryo PDF) nomma-nom ro'yxatlari — jadvaldagi raqam bosilganda shu raqamni tashkil etgan
// hisoblagich / TP ro'yxati (oxirgi yuklangan Excel fayllardan, faqat Qashqadaryo). CAS Dinamika bilan aralashmaydi.

/** Ro'yxatlar holati (qaysi tur qaysi sanaga yuklangan) va bosiladigan kataklar xaritasi. */
export function useDynLists(enabled = true) {
  const [meta, setMeta] = useState(null)
  const load = useCallback(() => { if (enabled) api.get('/dynlist/meta').then(setMeta).catch(() => setMeta(null)) }, [enabled])
  useEffect(() => { load() }, [load])
  // katak bosiladimi: ro'yxat bor va uning sanasi jadvalda tanlangan sanaga teng
  const canOpen = useCallback((n, i, b) => {
    const ks = meta?.spec?.[`${n}:${i}`]
    return !!(ks && b && ks.every((k) => meta.files?.[k]?.date === b))
  }, [meta])
  const dates = useMemo(() => [...new Set(Object.values(meta?.files || {}).map((f) => f.date).filter(Boolean))].sort(), [meta])
  return { meta, load, canOpen, dates, has: dates.length > 0 }
}

const isTel = (k) => k === 'Telefon'
const isGps = (k) => k === 'GPS'

function Val({ c, v }) {
  const { can } = useAuth()
  if (v === null || v === undefined || v === '') return <span className="mut">—</span>
  if (c.t === 'n') return num(v) === '' ? String(v) : (Number.isInteger(v) ? num(v) : String(v).replace('.', ','))
  if (isTel(c.k)) {
    return <span className="dl-tels">{String(v).split(/[,;]+/).map((t) => t.trim()).filter(Boolean).map((t) => {
      const d = t.replace(/[^\d+]/g, '')
      const href = d.startsWith('+') ? d : d.length === 9 ? `+998${d}` : `+${d}`
      return <a key={t} href={`tel:${href}`}><Phone size={12} />{t}</a>
    })}</span>
  }
  if (isGps(c.k)) {
    const m = String(v).match(/^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$/)
    if (!m) return <span className="mut">—</span>
    if (!can('map.view')) return <span className="mono">{m[1]}, {m[2]}</span>
    return <a className="dl-gps" href={`https://www.google.com/maps?q=${m[1]},${m[2]}`} target="_blank" rel="noopener noreferrer"><MapPinned size={14} />Xarita</a>
  }
  if (c.k === 'Holati' && (v === 'Online' || v === 'Offline')) return <span className={`tag ${v === 'Online' ? 'green' : 'red'}`}>{v}</span>
  if (c.k === 'Muammo') return <span className="dl-mu">{String(v).split(', ').map((x) => <i key={x}>{x}</i>)}</span>
  return String(v)
}

/** Bosilgan katak ro'yxati: tumanlar chiplari, qidiruv, sahifalash, Excel (faqat ochilgan ro'yxat). */
export function DynListModal({ page, col, row: row0, region, onClose }) {
  const { can } = useAuth()
  const toast = useToast()
  const [row, setRow] = useState(row0 || 'Jami')
  const [q, setQ] = useState('')
  const dq = useDebounced(q)
  const [sec, setSec] = useState(0)
  const [off, setOff] = useState(0)
  const [data, setData] = useState(null)
  const [busy, setBusy] = useState(false)
  const [xl, setXl] = useState(false)
  const lim = 50
  useEffect(() => { setOff(0) }, [dq, row, sec])
  useEffect(() => {
    const ac = new AbortController()
    setBusy(true)
    api.get(`/dynlist/list${qs({ page, col, row, q: dq, off, lim })}`, ac.signal)
      .then((d) => { setData(d); setBusy(false) })
      .catch((e) => { if (e.name !== 'AbortError') { toast(e.message, 'err'); setBusy(false) } })
    return () => ac.abort()
  }, [page, col, row, dq, off])
  const s = data?.secs?.[Math.min(sec, (data?.secs?.length || 1) - 1)]
  const total = data ? data.secs.reduce((a, x) => a + x.total, 0) : 0
  const allN = data ? data.tumans.reduce((a, t) => a + t.n, 0) : 0
  const exp = async () => {
    setXl(true)
    try { await download(`/dynlist/list.xlsx${qs({ page, col, row, q: dq })}`, `${data?.name || 'royxat'}.xlsx`) } catch (e) { toast(e.message, 'err') } finally { setXl(false) }
  }
  const title = data ? `${data.name} — ${row === 'Jami' ? region : row}` : 'Nomma-nom ro\'yxat'
  return (
    <Modal wide icon={ListChecks} title={title} onClose={onClose}
      footer={<>
        <div className="foot-info">{data ? <>Jami: <b>{num(total)}</b> ta{data.secs.length > 1 && s ? <> · bu bo'limda {num(s.total)}</> : ''}</> : ''}</div>
        {can('report.download') && data && total > 0 && <button className="btn ghost" onClick={exp} disabled={xl}>{xl ? <Loader2 size={16} className="spin" /> : <FileSpreadsheet size={16} />}Excel</button>}
        {s && s.total > lim && <Pager page={Math.floor(off / lim) + 1} size={lim} total={s.total} onPage={(p) => setOff((p - 1) * lim)} />}
      </>}>
      <div className="dl-head">
        {s?.date && <span className="dl-date"><CalendarDays size={14} />Ro'yxat holati: <b>{dmy(s.date)}</b></span>}
        {s && <span className="dl-src"><ClipboardList size={14} />{s.title}</span>}
      </div>
      {data && data.tumans.length > 0 && (
        <div className="dl-chips" role="tablist" aria-label="Tuman">
          <button type="button" className={row === 'Jami' ? 'on' : ''} onClick={() => setRow('Jami')}>Jami<b>{num(allN)}</b></button>
          {data.tumans.map((t) => <button type="button" key={t.name} className={row === t.name ? 'on' : ''} onClick={() => setRow(t.name)}>{t.name}<b>{num(t.n)}</b></button>)}
        </div>)}
      {data && data.secs.length > 1 && (
        <div className="tabs tabs-sub dl-secs">{data.secs.map((x, i) => (
          <button key={`${x.kind}${x.flag}`} type="button" className={`tab ${i === sec ? 'on' : ''}`} onClick={() => setSec(i)}><span>{x.title}{x.flag ? ` — ${x.label}` : ''}</span><b className="dl-n">{num(x.total)}</b></button>))}</div>)}
      <div className="searchbar"><Search size={17} />
        <input placeholder="Hisoblagich, hisob raqami, TP yoki DCU raqami…" value={q} onChange={(e) => setQ(e.target.value)} />
        {busy && <RefreshCw size={16} className="spin" />}
      </div>
      {s?.hidden > 0 && <div className="note dl-hide">Shaxsiy ma'lumot ustunlari ({s.hidden} ta) mehmon hisobi uchun ko'rsatilmaydi.</div>}
      <div className="tbl-scroll dl-scroll">
        {!data ? <Spinner /> : !s || s.rows.length === 0 ? <Empty icon={Search}>{s && !s.date ? "Bu ro'yxat hali yuklanmagan" : 'Hech narsa topilmadi'}</Empty> : (
          <table className="list dl-tbl">
            <thead><tr><th>№</th><th>Tuman</th>{s.cols.map((c) => <th key={c.k} className={c.t === 'n' ? 'n' : ''}>{c.k}</th>)}</tr></thead>
            <tbody>{s.rows.map((r, i) => (
              <tr key={off + i}><td className="mut">{off + i + 1}</td><td className="dl-tu">{r.t}</td>
                {s.cols.map((c, j) => <td key={c.k} className={c.t === 'n' ? 'n' : /raqam|DCU|TP$/i.test(c.k) ? 'mono' : ''}><Val c={c} v={r.d[j]} /></td>)}</tr>))}</tbody>
          </table>)}
      </div>
    </Modal>)
}

/* ------------------------------------------------------------------ Yuklash kartasi */
async function sha256(buf) {
  if (!window.crypto?.subtle) return null
  const h = await window.crypto.subtle.digest('SHA-256', buf)
  return [...new Uint8Array(h)].map((b) => b.toString(16).padStart(2, '0')).join('')
}
const mb = (n) => `${(n / 1048576).toFixed(n > 10485760 ? 0 : 1).replace('.', ',')} MB`
const JST = { queued: ['blue', 'Navbatda'], running: ['blue', "O'qilmoqda"], done: ['green', 'Tayyor'], error: ['red', 'Xatolik'] }

/** «Ma'lumot yuklash» tabida: kunlik 11 ta nomma-nom Excel (har biri o'z turini almashtiradi). */
export function DynListUpload() {
  const toast = useToast()
  const { meta, load } = useDynLists(true)
  const [files, setFiles] = useState([])
  const [day, setDay] = useState('')
  const [pr, setPr] = useState(null)
  const [job, setJob] = useState(null)
  const [over, setOver] = useState(false)
  const ref = useRef(null)
  useEffect(() => { if (meta && !day) setDay(meta.default_date) }, [meta, day])
  useEffect(() => { if (meta?.job && !job) setJob(meta.job) }, [meta, job])
  const run = job && (job.status === 'queued' || job.status === 'running')
  useEffect(() => {
    if (!run) return undefined
    const id = setInterval(() => api.get(`/dynlist/jobs/${job.id}`).then((j) => {
      setJob(j)
      if (j.status === 'done') { load(); toast(`Ro'yxatlar yangilandi: ${j.result?.done?.length || 0} ta fayl`) }
      if (j.status === 'error') { load(); toast(j.error || 'Xatolik', 'err') }
    }).catch(() => {}), 1500)
    return () => clearInterval(id)
  }, [run, job?.id])
  const add = (list) => setFiles((old) => {
    const m = new Map(old.map((f) => [f.name, f]))
    ;[...list].filter((f) => /\.xlsx$/i.test(f.name)).forEach((f) => m.set(f.name, f))
    return [...m.values()].slice(0, 11)
  })
  const go = async () => {
    setPr(0)
    try {
      const st = await api.post('/dynlist/upload/start', { date: day, files: files.map((f) => ({ name: f.name, size: f.size })) })
      const cs = st.chunk_size
      const totalB = files.reduce((a, f) => a + f.size, 0)
      const live = {}
      const todo = []
      files.forEach((f, idx) => { for (let i = 0; i < st.files[idx].chunks; i += 1) todo.push([idx, i]) })
      const bump = () => setPr(Math.min(0.999, Object.values(live).reduce((a, b) => a + b, 0) / totalB))
      const worker = async () => {
        while (todo.length) {
          const [idx, i] = todo.shift()
          const blob = files[idx].slice(i * cs, (i + 1) * cs)
          const sha = await sha256(await blob.arrayBuffer())
          for (let a = 0; ; a += 1) {
            try {
              await putChunk(`/dynlist/upload/${st.token}/${idx}/${i}`, blob, sha, null, (n) => { live[`${idx}.${i}`] = n; bump() })
              live[`${idx}.${i}`] = blob.size; bump()
              break
            } catch (e) {
              live[`${idx}.${i}`] = 0
              if (e.retry === false || a >= 5) throw e
              await new Promise((r) => setTimeout(r, 1000 * 2 ** a))
            }
          }
        }
      }
      await Promise.all([worker(), worker(), worker()])
      setPr(1)
      const j = await api.post(`/dynlist/upload/${st.token}/finish`, {})
      setJob(j); setFiles([])
      toast("Fayllar serverga yuklandi — ro'yxatlar orqa fonda tayyorlanmoqda")
    } catch (e) { toast(e.message, 'err') } finally { setPr(null) }
  }
  const fm = meta?.files || {}
  const res = job?.status === 'done' ? job.result : null
  return (<>
    <h3 className="sec-title dl-sec-t"><ListChecks size={20} />Nomma-nom ro'yxatlar (Excel)</h3>
    <div className="card pad dl-up">
      <p className="dl-up-sub">PDF bilan birga keladigan Excel fayllar. Har bir fayl turi avtomatik aniqlanadi va faqat <b>Qashqadaryo HETK</b> qatorlari saqlanadi.
        Yangi fayl shu turdagi eski ro'yxatni to'liq almashtiradi; jadvaldagi raqamlar ro'yxat sanasi tanlangan sanaga teng bo'lganda bosiladi.</p>
      <div className={`drop ${over ? 'over' : ''} ${files.length ? 'has' : ''}`} onClick={() => !run && pr === null && ref.current.click()}
        onDragOver={(e) => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)}
        onDrop={(e) => { e.preventDefault(); setOver(false); add(e.dataTransfer.files) }}>
        <input ref={ref} type="file" accept=".xlsx" multiple hidden onChange={(e) => { add(e.target.files); e.target.value = '' }} />
        <div className="drop-ic"><UploadCloud size={30} /></div>
        <b>{files.length ? `${files.length} ta fayl tanlandi` : 'Fayllarni (1 tadan 11 tagacha) tashlang yoki tanlang'}</b>
        <small>TP Konsentratorlar obxodi · Aloqadan chiqib ketgan · Billing otkl. · Muammoli TP · Balans tafovut · CAS/Billing fayllari · Umuman aloqaga chiqmagan (.xlsx)</small>
      </div>
      {files.length > 0 && <div className="daily-files">{files.map((f) => (
        <div key={f.name} className="dfile ok"><FileSpreadsheet size={16} /><span><b title={f.name}>{f.name}</b><small>{mb(f.size)}</small></span>
          <button className="icon-btn" onClick={() => setFiles(files.filter((y) => y !== f))} title="Olib tashlash" disabled={pr !== null}><X size={15} /></button></div>))}</div>}
      <div className="upl-row dl-go">
        <label className="filter"><span><CalendarDays size={15} />Ro'yxat sanasi:</span>
          <input type="date" className="input" value={day} onChange={(e) => setDay(e.target.value)} disabled={pr !== null} /></label>
        <small className="hint">Odatda — shu kungi Dinamika PDF sanasi (oxirgi yuklangan PDF: {dmy(meta?.default_date)})</small>
        <div className="spacer" />
        <button className="btn primary big" disabled={!files.length || pr !== null || run || !day} onClick={go}>
          <Rocket size={18} />{pr !== null ? `Serverga yuklanmoqda ${Math.round(pr * 100)}%` : run ? "Ro'yxatlar tayyorlanmoqda…" : 'Yuklashni boshlash'}</button>
      </div>
      {pr !== null && <div className="progress"><div className="bar" style={{ width: `${pr * 100}%` }} /><span>{Math.round(pr * 100)}%</span></div>}
      {run && <div className="dl-job"><div className="progress st-running"><div className="bar" style={{ width: `${Math.max(job.progress, 4)}%` }} /><span>{Math.round(job.progress)}%</span></div><div className="stage">{job.stage}</div></div>}
      {res && (res.errors || []).length > 0 && <div className="alert dl-err"><AlertTriangle size={18} /><div>{res.errors.map((e) => <div key={e}>{e}</div>)}</div></div>}
      {job?.status === 'error' && <div className="alert dl-err"><AlertTriangle size={18} /><div>{job.error}</div></div>}
    </div>
    <div className="card tcard"><div className="tbl-scroll"><table className="list dl-files">
      <thead><tr><th>Ro'yxat</th><th>Holati</th><th className="n">Qashqadaryo</th><th className="n">Faylda jami</th><th>Fayl</th><th>Yuklagan</th></tr></thead>
      <tbody>{(meta?.kinds || []).map((k) => { const f = fm[k.k]; return (
        <tr key={k.k}><td className="b">{k.title}</td>
          <td>{f ? <span className="tag green"><CheckCircle2 size={13} />{dmy(f.date)}</span> : <span className="tag">Yuklanmagan</span>}</td>
          <td className="n b">{f ? num(f.rows) : ''}</td><td className="n mut">{f ? num(f.rows_total) : ''}</td>
          <td className="mut dl-fn" title={f?.filename}>{f?.filename || ''}</td><td className="mut">{f ? <>{f.by}<br /><small>{dt(f.at)}</small></> : ''}</td></tr>) })}</tbody>
    </table></div></div>
  </>)
}

/* ------------------------------------------------------------------ 8-jadval: PDF 5-beti */
const pctS = (a, b) => (b > 0 ? `${((a / b) * 100).toFixed(2).replace('.', ',')}%` : '')

function DayChart({ days }) {
  const [hov, setHov] = useState(null)
  if (!days?.length) return null
  const W = 860, H = 230, L = 46, R = 10, T = 14, B = 34
  const max = Math.max(...days.flatMap((d) => [d.long || 0, d.off || 0])) || 1
  const step = Math.pow(10, Math.floor(Math.log10(max)))
  const top = Math.ceil(max / step) * step
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((k) => k * top)
  const gw = (W - L - R) / days.length, bw = Math.min(16, gw * 0.36)
  const y = (v) => T + (H - T - B) * (1 - v / top)
  const h = hov !== null ? days[hov] : null
  return (
    <div className="p5-chart">
      <div className="p5-legend"><span><i className="lg-long" />Uzoq muddatdan beri o'chiq</span><span><i className="lg-off" />Aloqadan chiqib ketgan</span></div>
      <div className="p5-svgw" onMouseLeave={() => setHov(null)}>
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Kunlik dinamika">
          {ticks.map((t) => <g key={t}><line x1={L} x2={W - R} y1={y(t)} y2={y(t)} className="p5-grid" /><text x={L - 6} y={y(t) + 4} className="p5-tick" textAnchor="end">{num(t)}</text></g>)}
          {days.map((d, i) => {
            const cx = L + gw * i + gw / 2
            return (<g key={d.d} onMouseEnter={() => setHov(i)}>
              <rect x={L + gw * i} y={T} width={gw} height={H - T - B} className={`p5-hit ${hov === i ? 'on' : ''}`} />
              {d.long != null && <rect x={cx - bw - 1} y={y(d.long)} width={bw} height={y(0) - y(d.long)} rx="3" className="p5-b-long" />}
              {d.off != null && <rect x={cx + 1} y={y(d.off)} width={bw} height={y(0) - y(d.off)} rx="3" className="p5-b-off" />}
              <text x={cx} y={H - 14} className="p5-x" textAnchor="middle">{dmy(d.d).slice(0, 5)}</text>
            </g>)
          })}
        </svg>
        {h && <div className="p5-tip" style={{ left: `${((L + gw * hov + gw / 2) / W) * 100}%` }}><b>{dmy(h.d)}</b>
          <span><i className="lg-long" />Uzoq o'chiq: <b>{num(h.long)}</b></span><span><i className="lg-off" />Aloqadan chiqib ketgan: <b>{num(h.off)}</b></span></div>}
      </div>
    </div>)
}

function TopList({ t }) {
  if (!t?.rows?.length) return null
  const isOff = t.key === 'off'
  return (
    <div className="p5-top">
      <h4>{isOff ? <WifiOff size={16} /> : <TrendingDown size={16} />}{isOff ? 'Aloqadan chiqib ketgan hisoblagichlar' : "Uzoq vaqt o'chiq turgan hisoblagichlar"}<small>past ko'rsatkichli hududlar</small></h4>
      <ol>{t.rows.map((r, i) => (
        <li key={r.name}><i>{i + 1}</i><span>{r.name}</span><b>{num(r.v)}</b><Delta v={r.d} pol="bad" /></li>))}</ol>
    </div>)
}

/** 8-jadval — faqat PDF 5-betidagi ma'lumot (boshqa jadvallar bilan aralashtirilmaydi). */
export function P5Table({ b, a, mode, region, no, lists, onDrill }) {
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')
  const [sort, setSort] = useState(null)
  useEffect(() => {
    if (!b) return
    setErr('')
    api.get(`/republic/p5${qs({ b, a, mode })}`).then(setD).catch((e) => setErr(e.message))
  }, [b, a, mode])
  const cur = d?.cur, base = d?.base
  const rows = useMemo(() => {
    if (!cur) return []
    const bm = Object.fromEntries((base?.tumans || []).map((t) => [t.name, t]))
    const r = cur.tumans.map((t) => ({ ...t, bnc: bm[t.name]?.nc, bmu: bm[t.name]?.mu }))
    if (sort) r.sort((x, y) => (sort.k === 'name' ? x.name.localeCompare(y.name) : (x[sort.k] || 0) - (y[sort.k] || 0)) * sort.dir)
    return r
  }, [cur, base, sort])
  const ok = cur && d.b === b
  const sum = (k, arr) => arr.reduce((s, t) => s + (t[k] || 0), 0)
  const tnc = cur ? sum('nc', cur.tumans) : 0, tmu = cur ? sum('mu', cur.tumans) : 0
  const bnc = base ? sum('nc', base.tumans) : null, bmu = base ? sum('mu', base.tumans) : null
  const can0 = lists.canOpen(5, 0, b), can1 = lists.canOpen(5, 1, b)
  const th = (k, l, cls = '') => (
    <th className={`${cls} sortable`} onClick={() => setSort((s) => (s?.k === k ? (s.dir === -1 ? { k, dir: 1 } : null) : { k, dir: -1 }))}>
      <span>{l}</span>{sort?.k === k && <i className="p5-sm">{sort.dir === -1 ? '↓' : '↑'}</i>}</th>)
  const link = (v, can, col, row) => (v > 0 && can ? <button type="button" className="numlink" onClick={() => onDrill(5, col, row)}>{num(v)}</button> : num(v))
  return (
    <section className="card tcard pt-card p5-card" id="pt-p5" style={{ animationDelay: '280ms' }}>
      <header className="pt-h"><i className="pt-no">{no}</i><span className="pt-ic"><BarChart3 size={18} /></span>
        <h3>{region} jami hisoblagichlar va umuman aloqaga chiqmagan hisoblagichlar <small className="p5-src">PDF 5-bet</small></h3>
        {sort && <button type="button" className="btn ghost sm" onClick={() => setSort(null)}>Saralashni bekor qilish</button>}</header>
      {err ? <div className="note">{err}</div> : !d ? <Spinner /> : !ok ? (
        <div className="p5-none"><AlertTriangle size={18} />{dmy(b)} sanasidagi PDF'da 5-bet (diagrammalar) topilmadi yoki o'qilmadi.</div>) : (<>
        <div className="p5-kpis">
          <div className="p5-k"><span>Jami hisoblagichlar</span><b>{num(cur.total)}</b>{base && <Delta v={cur.total - base.total} pol="good" />}</div>
          <div className="p5-k ok"><span>Aloqaga chiqqan</span><b>{num(cur.chiqqan)}</b>{base && <Delta v={cur.chiqqan - base.chiqqan} pol="good" />}</div>
          <div className="p5-k bad"><span>Umuman aloqaga chiqmagan</span><b>{link(cur.chiqmagan, can0, 0, 'Jami')}</b><em>{cur.pct}</em>{base && <Delta v={cur.chiqmagan - base.chiqmagan} pol="bad" />}</div>
          <div className="p5-k warn"><span>Muammoli transformatorlar</span><b>{link(tmu, can1, 1, 'Jami')}</b>{base && <Delta v={tmu - bmu} pol="bad" />}</div>
        </div>
        <div className="note p5-note">{base ? <>↑↓ — <b>{dmy(d.a)}</b> holatiga nisbatan o'zgarish (PDF 5-betlari solishtirildi).</> : <>Solishtirish uchun shu oyda boshqa 5-betli PDF yo'q — o'zgarish ko'rsatilmaydi.</>}</div>
        <div className="tbl-scroll">
          <table className="dyn-table p5-tbl">
            <thead>
              <tr>{th('name', 'Tuman nomi', 'h-h-name')}{th('nc', 'Umuman aloqaga chiqmagan', 'h-red')}<th className="h-red">↑↓</th><th>Ulushi</th>{th('mu', 'Muammoli transformatorlar', 'h-amber')}<th className="h-amber">↑↓</th></tr>
            </thead>
            <tbody>
              <tr className="total"><td className="name">Jami</td><td className="c-red c-b">{link(tnc, can0, 0, 'Jami')}</td><td className="c-d"><Delta v={bnc == null ? null : tnc - bnc} pol="bad" /></td>
                <td className="c-pct">100%</td><td className="c-b">{link(tmu, can1, 1, 'Jami')}</td><td className="c-d"><Delta v={bmu == null ? null : tmu - bmu} pol="bad" /></td></tr>
              {rows.map((t) => (
                <tr key={t.name}><td className="name">{t.name}</td>
                  <td className="c-red c-b"><span className="p5-bar" style={{ '--w': `${tnc ? (t.nc / Math.max(...cur.tumans.map((x) => x.nc || 0))) * 100 : 0}%` }} />{link(t.nc, can0, 0, t.name)}</td>
                  <td className="c-d"><Delta v={t.bnc == null ? null : t.nc - t.bnc} pol="bad" /></td>
                  <td className="c-pct">{pctS(t.nc, tnc)}</td>
                  <td className="c-b">{link(t.mu, can1, 1, t.name)}</td>
                  <td className="c-d"><Delta v={t.bmu == null ? null : t.mu - t.bmu} pol="bad" /></td></tr>))}
            </tbody>
          </table>
        </div>
        {(cur.tops || []).length > 0 && <div className="p5-tops">{cur.tops.map((t) => <TopList key={t.key} t={t} />)}</div>}
        {(cur.days || []).length > 0 && (<div className="p5-days"><h4><BarChart3 size={16} />Kunlar kesimida: uzoq muddat o'chiq va aloqadan chiqib ketgan hisoblagichlar</h4><DayChart days={cur.days} /></div>)}
      </>)}
    </section>)
}

