import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Globe2, Radio, WifiOff, Unplug, Scale, Gauge, ArrowLeftRight, Receipt, UploadCloud, Send, Megaphone, AlertTriangle, CheckCircle2, MailCheck, FileText, FileDown, FileSpreadsheet, Image as ImageIcon, Table2, BarChart3, ListChecks } from 'lucide-react'
import { api } from '../api'
import { useAuth } from '../auth'
import { ChatTable, Modal, Spinner, useToast } from '../ui'
import { dmy } from '../fmt'
import { Cell } from './DynPage'
import { SortMark, colValue, headCols, sortAttrs, sortRows, useColSort } from '../kit'
import { PdfUpload } from './Upload'
import { PdfEmpty, PdfFilters, isBlocked, usePdfDyn } from './pdfDyn'
import { DynListModal, DynListUpload, P5Table, useDynLists } from './DynList'

export function SendModal({ a, b, mode, onClose, base = '/republic', title = "Qashqadaryo dinamikasini Telegram'ga yuborish", origHint = "Respublika yuborgan fayl, o'zgartirishsiz", images = 0 }) {
  const { can } = useAuth()
  const toast = useToast()
  const [chats, setChats] = useState(null)
  const [fmts, setFmts] = useState(new Set(images ? ['png', 'pdf'] : ['pdf']))
  const [sel, setSel] = useState(new Set())
  const [job, setJob] = useState(null)
  const [ack, setAck] = useState(true)
  const [busy, setBusy] = useState(false)
  const timer = useRef(null)
  useEffect(() => { api.get('/telegram/chats').then(setChats).catch((e) => { toast(e.message, 'err'); setChats([]) }); return () => clearInterval(timer.current) }, [])
  const tg = (setter, k) => setter((s) => { const n = new Set(s); n.has(k) ? n.delete(k) : n.add(k); return n })
  const poll = (id) => {
    clearInterval(timer.current)
    timer.current = setInterval(async () => {
      try {
        const j = await api.get(`/reports/send/${id}`)
        setJob(j)
        if (j.status !== 'running') { clearInterval(timer.current); setBusy(false); if (j.status === 'done') toast('Yuborish yakunlandi') }
      } catch { /* */ }
    }, 1200)
  }
  const go = async () => {
    setBusy(true)
    try { const r = await api.post(`${base}/send`, { fmts: [...fmts], chat_ids: [...sel], a, b, mode, ack }); setJob({ status: 'running', progress: 0, log: '' }); poll(r.id) }
    catch (e) { toast(e.message, 'err'); setBusy(false) }
  }
  return (
    <Modal wide icon={Send} title={title} onClose={busy ? () => {} : onClose}
      footer={<><div className="foot-info">{fmts.size} ta fayl{sel.size ? ` → ${sel.size} ta kanal` : ''}</div>
        <button className="btn ghost" onClick={onClose} disabled={busy}>Yopish</button>
        <button className="btn primary" disabled={busy || !fmts.size || !sel.size} onClick={go}><Send size={16} />Yuborish</button></>}>
      <div className="send-grid">
        <div>
          <div className="mp-sec dark">1. Qaysi formatda</div>
          <div className="opts">
            {images > 0 && <label className={`opt ${fmts.has('png') ? 'on' : ''}`}><input type="checkbox" checked={fmts.has('png')} onChange={() => tg(setFmts, 'png')} disabled={busy} /><i><ImageIcon size={20} /></i><span><b>Jadval rasmlari ({images} ta)</b><small>Har bir jadval alohida rasm; kanalga albom (karusel) bo'lib boradi</small></span></label>}
            <label className={`opt ${fmts.has('pdf') ? 'on' : ''}`}><input type="checkbox" checked={fmts.has('pdf')} onChange={() => tg(setFmts, 'pdf')} disabled={busy} /><i><FileText size={20} /></i><span><b>PDF</b><small>{dmy(b)} holatiga{a ? `, ${dmy(a)} bilan solishtirib` : ', oy boshidan dinamika'}</small></span></label>
            <label className={`opt ${fmts.has('orig') ? 'on' : ''}`}><input type="checkbox" checked={fmts.has('orig')} onChange={() => tg(setFmts, 'orig')} disabled={busy} /><i><FileDown size={20} /></i><span><b>Asl PDF</b><small>{origHint}</small></span></label>
            <label className={`opt ${fmts.has('xlsx') ? 'on' : ''}`}><input type="checkbox" checked={fmts.has('xlsx')} onChange={() => tg(setFmts, 'xlsx')} disabled={busy} /><i><FileSpreadsheet size={20} /></i><span><b>Excel</b><small>Jadval ko'rinishida</small></span></label>
          </div>
        </div>
        <div>
          <div className="mp-sec dark">2. Qaysi kanal yoki guruhga</div>
          {!chats ? <Spinner /> : chats.length === 0 ? (
            <div className="empty sm"><Megaphone size={30} /><div>Hali kanal yoki guruh qo'shilmagan.{can('settings.manage') ? <> <Link to="/xabarlar?t=bot" onClick={onClose}>Xabar yuborish → Bot va guruh sozlamalari</Link> bo'limidan qo'shing.</> : " Sadmin'ga murojaat qiling."}</div></div>
          ) : (
            <ChatTable chats={chats} sel={sel} busy={busy} onToggle={(id) => tg(setSel, id)} onAll={(v) => setSel(v ? new Set(chats.map((c) => c.id)) : new Set())} />)}
        </div>
      </div>
      <label className={`ack-opt ${ack ? 'on' : ''}`}><input type="checkbox" checked={ack} onChange={(e) => setAck(e.target.checked)} disabled={busy} />
        <i><MailCheck size={18} /></i><span><b>«Tanishdim» tugmasi</b><small>Xabar tagida tugma chiqadi; kim va qachon bosgani «Xabar yuborish → Jurnal» bo'limida ko'rinadi</small></span></label>
      {job && (<div className="send-prog"><div className="progress"><div className="bar" style={{ width: `${job.progress}%` }} /><span>{Math.round(job.progress)}%</span></div>
        <div className="send-log">{job.log.split('\n').filter(Boolean).map((l, i) => (
          <div key={i} className={l.startsWith('✗') ? 'bad' : 'ok'}>{l.startsWith('✗') ? <AlertTriangle size={14} /> : <CheckCircle2 size={14} />}<span>{l.slice(2)}</span></div>))}
          {job.status === 'running' && <div className="mut">Yuborilmoqda…</div>}</div></div>)}
    </Modal>
  )
}

// Qashqadaryo (tumanlar) va Respublika (viloyatlar) dinamikasi — bir xil jadval sahifasi.
// Har qanday ustun sarlavhasiga bosib saralash mumkin. rank: saralanganda o'rin raqami (1…14) chiqadi va Qashqadaryo qatori ajratiladi.
const PAGE_ICONS = [['konsentrator', Radio], ['aloqaga', WifiOff], ['tarmoqdan', Unplug], ['balans va yuk', Scale], ['obxod', Gauge], ['tafovut', ArrowLeftRight], ['billing', Receipt]]
const pageIcon = (name = '') => (PAGE_ICONS.find(([k]) => name.toLowerCase().includes(k)) || [0, FileText])[1]

// Bitta jadval kartochkasi: sarlavha + saralanadigan jadval (har bir jadvalning o'z saralashi bor)
function PdfTable({ p, no, region, rank, drill }) {
  const sort = useColSort()
  const sc = useMemo(() => headCols(p.head), [p])
  const rows = useMemo(() => {
    const r = (p.rows || []).map((x, i) => ({ ...x, _i: i }))
    const k = sort.s?.k
    if (k === undefined) return r.map((x) => ({ ...x, rk: 0 }))
    const col = k > 0 ? p.cols[k - 1] : null
    return sortRows(r, sort.s, (x) => (col ? colValue(col, x) : x.name)).map((x, i) => ({ ...x, rk: rank ? i + 1 : 0 }))
  }, [p, sort.s, rank])
  const Ic = pageIcon(p.short)
  return (
    <section className="card tcard pt-card" id={`pt-${p.n}`} style={{ animationDelay: `${Math.min(no, 4) * 70}ms` }}>
      <header className="pt-h"><i className="pt-no">{no}</i><span className="pt-ic"><Ic size={18} /></span><h3>{region} {p.title}</h3>
        {sort.s && <button type="button" className="btn ghost sm" onClick={sort.clear}>Saralashni bekor qilish</button>}</header>
      <div className="tbl-scroll">
        <table className={`dyn-table t-${p.key}`}>
          <thead>
            {p.head.map((hr, i) => (
              <tr key={i}>{hr.map((h, j) => (
                <th key={j} rowSpan={h.rs} colSpan={h.cs} {...sortAttrs(sort, sc[i]?.[j])} className={((i === 0 && j === 0 ? 'h-name ' : '') + (h.c || '')).split(' ').filter(Boolean).map((c) => (c === 'h-name' ? 'h-name' : 'h-' + c)).join(' ').replace('h-name', 'h-h-name')}><span>{h.l}</span><SortMark sort={sort} k={sc[i]?.[j]} /></th>))}</tr>))}
          </thead>
          <tbody>
            <tr className="total">
              <td className="name">Jami</td>
              {p.cols.map((c, i) => <Cell key={i} col={c} row={{ cur: p.cur, base: p.base }} total canDrill={!!drill?.can(p.n, c)} onDrill={() => drill.open(p.n, c, 'Jami')} />)}
            </tr>
            {rows.map((r) => (
              <tr key={r.id} className={rank && /qashqadaryo/i.test(r.name) ? 'me' : ''}>
                <td className="name">{r.rk > 0 && <b className={`rk r${r.rk <= 3 ? r.rk : ''}`}>{r.rk}</b>}{r.name}</td>
                {p.cols.map((c, i) => <Cell key={i} col={c} row={r} canDrill={!!drill?.can(p.n, c)} onDrill={() => drill.open(p.n, c, r.name)} />)}
              </tr>))}
          </tbody>
        </table>
      </div>
      {p.warn && <div className="note" style={{ color: '#b45309', fontWeight: 600 }}>{p.warn}</div>}
    </section>)
}

// Menyu: Jadval (barcha jadvallar ketma-ket) | Ma'lumot yuklash. Dashboard — Bosh sahifada (v21).
export function PdfDynPage({ base, perm, tab, fileLabel, scope, title, rank = false, images = false, Icon = Globe2, origHint, note, uploadKind, uploadSub, lists: withLists = false, p5 = false, unit = 'tuman' }) {
  const { boot, can } = useAuth()
  const [sp, setSp] = useSearchParams()
  const region = scope || boot?.region_name || ''
  const st = usePdfDyn(base, fileLabel)
  const { data, mode } = st
  const canView = !uploadKind || can(`${perm}.view`)
  const canUp = !!uploadKind && can(`${perm}.upload`)
  const t = sp.get('t')
  const onUp = canUp && (t === 'yuklash' || !canView)
  // v22: nomma-nom ro'yxatlar va 8-jadval (faqat Qashqadaryo Dinamika)
  const lists = useDynLists(withLists && canView && !onUp)
  const [dl, setDl] = useState(null)
  const colIdx = (c) => (c?.t === 'n' && /^c\d+$/.test(c.m) ? Number(c.m.slice(1)) : -1)
  const drill = withLists ? {
    can: (n, c) => lists.canOpen(n, colIdx(c), data?.b),
    open: (n, c, row) => setDl({ page: n, col: typeof c === 'number' ? c : colIdx(c), row }),
  } : null
  const items = [...(canView ? [{ k: 'jadval', label: 'Jadval', icon: Table2, on: !onUp, go: () => { setSp({ t: 'jadval' }, { replace: true }); if (onUp) st.load() } }] : []),
    ...(canUp ? [{ k: 'yuklash', label: "Ma'lumot yuklash", icon: UploadCloud, on: onUp, go: () => setSp({ t: 'yuklash' }, { replace: true }) }] : [])]
  const tabBar = items.length > 0 && (
    <div className="tabs" role="tablist">
      {items.map((x) => <button key={x.k} role="tab" aria-selected={x.on} className={`tab ${x.on ? 'on' : ''}`} onClick={x.go}><x.icon size={18} /><span>{x.label}</span></button>)}
      <i className="tab-glow" style={{ '--i': Math.max(0, items.findIndex((x) => x.on)), '--n': items.length }} />
    </div>)
  if (onUp) {
    return (
      <div className="dyn rep upl">
        {tabBar}
        <div className="card head-card"><div className="titles"><h2 className="ttl">{title} — ma'lumot yuklash</h2>
          <p className="sub">{uploadSub}</p></div></div>
        <PdfUpload kind={uploadKind} extra={withLists ? <DynListUpload /> : null} />
      </div>)
  }
  const pages = data?.pages || []
  const jump = (n) => document.getElementById(`pt-${n}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  return (
    <div className="dyn rep pt-all">
      {tabBar}
      <div className="card head-card">
        <div className="titles">
          <h2 className="ttl">{region} {title}</h2>
          <div className="dinamika">{'DINAMIKA'.split('').join(' ')}</div>
        </div>
        <PdfFilters st={st} region={region} perm={perm} firstLabel="Oy boshidan" origHint={origHint} images={images} />
      </div>
      {!data && !st.err ? <Spinner /> : isBlocked(st) ? <PdfEmpty st={st} perm={perm} tab={tab} icon={Icon} uploadTo={uploadKind ? `?t=yuklash` : undefined} /> : (<>
        {pages.length > 1 && (
          <nav className="pt-jump">{pages.map((p, i) => { const Ic = pageIcon(p.short); return (
            <button key={p.n} type="button" onClick={() => jump(p.n)}><i>{i + 1}</i><Ic size={14} />{p.short}</button>) })}
            {p5 && <button type="button" onClick={() => jump('p5')}><i>{pages.length + 1}</i><BarChart3 size={14} />Umuman aloqaga chiqmagan</button>}</nav>)}
        <div className="note pt-note">{data.a ? <>Kunlik dinamika (↑↓): oxirgi ikki yuklangan PDF — <b>{dmy(data.a)}</b> bilan <b>{dmy(data.b)}</b> o'rtasidagi o'zgarish.</> : <>Dinamika (↑↓): oy boshidan <b>{dmy(data.b)}</b> gacha ({note}). Oxirgi ikki kunni solishtirish uchun «Kunlik» ni tanlang.</>}</div>
        {withLists && lists.has && !lists.dates.includes(data.b) && (
          <div className="note dl-note"><ListChecks size={16} />Nomma-nom ro'yxat <b>{dmy(lists.dates[lists.dates.length - 1])}</b> holatiga — jadvaldagi raqamlar faqat shu sana tanlanganda bosiladi.</div>)}
        {pages.map((p, i) => <PdfTable key={`${p.n}-${data.b}-${data.a || ''}`} p={p} no={i + 1} region={region} rank={rank} drill={drill} />)}
        {p5 && <P5Table url={base} unit={unit} b={data.b} a={data.a} mode={mode} region={region} no={pages.length + 1} lists={withLists ? lists : null} onDrill={(n, c, row) => drill?.open(n, c, row)} />}
      </>)}
      {dl && <DynListModal page={dl.page} col={dl.col} row={dl.row} region={region} onClose={() => setDl(null)} />}
      {st.send && data && <SendModal a={data.a} b={data.b} mode={mode} base={base} images={images ? data.pages.length : 0}
        title={`${title}ni Telegram'ga yuborish`} onClose={() => st.setSend(false)} />}
    </div>
  )
}

export default function Republic() {
  return <PdfDynPage base="/republic" perm="republic" tab="resp" fileLabel="Qashqadaryo_dinamikasi" title="Dinamika"
    uploadKind="resp" uploadSub="Qashqadaryo HETK dinamikasi PDF'ini (tumanlar kesimida, oy boshidan oxirgi sanagacha) yuklang."
    origHint="Respublika markazi yuborgan asl PDF fayl" note="Qashqadaryo HETK PDF'i bo'yicha" lists p5 />
}
