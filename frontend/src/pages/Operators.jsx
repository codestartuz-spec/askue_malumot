import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { RadioTower, Layers, Cpu, Gauge, UploadCloud, Archive, Download, Search, X, Trash2, GitCompare, Clock, Database, AlertTriangle,
  ArrowUp, ArrowDown, ArrowUpDown, Eye, FileSpreadsheet, History } from 'lucide-react'
import { api, download, qs, uploadForm } from '../api'
import { useAuth } from '../auth'
import { Confirm, Empty, Modal, Pager, Spinner, useDebounced, useToast } from '../ui'
import { dt } from '../fmt'
import { f0, SortMark, sortAttrs, sortRows, useColSort } from '../kit'

// ---------------------------------------------------------------- yordamchilar
const dmy = (iso) => (iso ? iso.slice(0, 10).split('-').reverse().join('.') : '')
const KIND = { dcu: 'Konsentrator', meter: 'Hisoblagich' }
const TABS = {
  jami: { kind: 'all', label: 'Jami SIM kartalar', icon: Layers, title: 'Jami: konsentrator + hisoblagichlar', sub: "Ikkala jadvalning umumiy ko'rinishi: aloqa operatorlari kesimida online va offline qurilmalar." },
  dcu: { kind: 'dcu', label: 'Konsentrator', icon: Cpu, title: 'Konsentratorlar (DCU)', sub: "Konsentratorlarning aloqa holati, offline muddati va aloqa operatorlari bo'yicha jadvali." },
  meter: { kind: 'meter', label: 'Hisoblagichlar', icon: Gauge, title: 'Hisoblagichlar', sub: "Hisoblagichlarning aloqa holati, offline muddati va aloqa operatorlari bo'yicha jadvali." },
  yuklash: { label: "Ma'lumot yuklash", icon: UploadCloud, title: "Ma'lumot yuklash", sub: "CAS'dan olingan «Online Device Monitoring» Excel faylini yuklash: qurilmalar sinxronlanadi." },
  arxiv: { label: 'Arxiv', icon: Archive, title: 'Arxiv', sub: "Yuklash tarixi: har bir sana bo'yicha jadvalni ko'rish yoki joriy holat bilan solishtirish." },
}
// Raqam ustiga bosganda ro'yxat filtri
const SPEC = {
  j: { t: 'Jami' }, on: { status: 'on', t: 'Online' }, off: { status: 'off', t: 'Offline jami' },
  b1: { status: 'off', bucket: 'b1', t: 'Offline 1-30 kun' }, b2: { status: 'off', bucket: 'b2', t: 'Offline 31-90 kun' },
  b3: { status: 'off', bucket: 'b3', t: 'Offline 90+ kun' },
  uc: { oper: 'Ucell', t: 'Ucell' }, bl: { oper: 'Beeline', t: 'Beeline' }, mo: { oper: 'Mobi UZ', t: 'Mobi UZ' },
  uz: { oper: 'Uzmobile', t: 'Uzmobile' }, nm: { oper: 'Nomolum', t: 'Aloqa operatori noma\'lum' },
}
const BAD_UP = new Set(['off', 'b1', 'b2', 'b3', 'nm'])        // ko'payishi yomon
const GOOD_UP = new Set(['on'])                                // ko'payishi yaxshi

function Updated({ last, kinds }) {
  const ks = kinds.filter((k) => last?.[k])
  if (!ks.length) return <span className="akt-upd none"><Clock size={15} />Hali fayl yuklanmagan</span>
  return (
    <span className="akt-upd" title={ks.map((k) => `${KIND[k]}: ${last[k].filename} (${last[k].by})`).join('\n')}>
      <Clock size={15} />Oxirgi yangilanish: {ks.map((k, i) => <span key={k}>{i > 0 && ' • '}{KIND[k]} <b>{dt(last[k].stamp)}</b></span>)}
    </span>
  )
}

// ---------------------------------------------------------------- nomma-nom ro'yxat (modal)
const LCOLS = [['esp', 'ESP', 'l'], ['sub', 'Podstansiya', 'l'], ['feeder', 'Fider', 'l'], ['tr', 'TP'], ['devno', 'Qurilma raqami'], ['kind', 'Turi'],
  ['online', 'Holati'], ['seen_at', 'Oxirgi aloqa'], ['days', 'Offline kun'], ['oper', 'Operator'], ['ip', 'IP'], ['mgr', "Mas'ul xodim", 'l']]

function DevList({ params, title, onClose, can }) {
  const toast = useToast()
  const [q, setQ] = useState('')
  const dq = useDebounced(q, 400)
  const [sort, setSort] = useState({ k: 'esp', dir: 'asc' })
  const [page, setPage] = useState(1)
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')
  const size = 50
  const query = useMemo(() => ({ ...params, q: dq, sort: sort.k, dir: sort.dir }), [params, dq, sort])
  useEffect(() => { setPage(1) }, [query])
  useEffect(() => {
    let live = true
    setD(null); setErr('')
    api.get(`/operators/list${qs({ ...query, page, size })}`).then((r) => live && setD(r)).catch((e) => live && setErr(e.message))
    return () => { live = false }
  }, [query, page])
  const tog = (k) => setSort((s) => (s.k !== k ? { k, dir: 'asc' } : { k, dir: s.dir === 'asc' ? 'desc' : 'asc' }))
  const dl = async () => { try { await download(`/operators/list/download${qs(query)}`, 'Qurilmalar.xlsx') } catch (e) { toast(e.message, 'err') } }
  const cols = LCOLS.filter(([k]) => k !== 'kind' || params.kind === 'all')
  return (
    <Modal wide icon={FileSpreadsheet} title={title} onClose={onClose}>
      <div className="akt-lst">
        <div className="akt-lst-bar">
          <label className="akt-search"><Search size={15} /><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Qidirish: qurilma raqami, podstansiya, fider, TP, xodim, IP…" />
            {q && <button className="x" onClick={() => setQ('')} aria-label="Tozalash"><X size={14} /></button>}</label>
          <span className="grow" />
          {d && <span className="mut"><b>{f0(d.total)}</b> ta qurilma</span>}
          {can('op.download') && <button className="btn primary sm" onClick={dl} disabled={!d || !d.total}><Download size={15} />Excelga yuklab olish</button>}
        </div>
        {err ? <Empty icon={Database}>{err}</Empty> : !d ? <Spinner /> : (
          <>
            <div className="tbl-scroll akt-lst-scroll"><table className="loss-tbl akt-tbl op-lst">
              <thead><tr>{cols.map(([k, t, c]) => {
                const on = sort.k === k
                const Ic = !on ? ArrowUpDown : sort.dir === 'asc' ? ArrowUp : ArrowDown
                return <th key={k} className={`srt ${on ? 'on' : ''} ${c || ''}`} onClick={() => tog(k === 'online' ? 'online' : k)} title="Tartiblash"><span className="srt-i">{t}<Ic size={12} className="srt-ic" /></span></th>
              })}</tr></thead>
              <tbody>
                {d.rows.length === 0 && <tr><td colSpan={cols.length} className="mut">Qurilmalar topilmadi</td></tr>}
                {d.rows.map((r) => (
                  <tr key={`${r.kind}-${r.devno}`}>
                    <td className="l">{r.esp}</td><td className="l">{r.sub}</td><td className="l">{r.feeder}</td><td>{r.tr}</td><td>{r.devno}</td>
                    {params.kind === 'all' && <td>{r.kind}</td>}
                    <td><span className={`op-st ${r.status === 'Online' ? 'on' : 'off'}`}>{r.status}</span></td>
                    <td>{r.seen_at ? dt(r.seen_at) : '—'}</td><td>{r.days === null ? '—' : r.days === 0 ? 'bugun' : r.days}</td>
                    <td>{r.oper}</td><td>{r.ip}</td><td className="l">{r.mgr}</td>
                  </tr>))}
              </tbody></table></div>
            <Pager page={page} size={size} total={d.total} onPage={setPage} />
          </>)}
      </div>
    </Modal>
  )
}

// ---------------------------------------------------------------- jadval
function Delta({ k, v, p }) {
  const d = v - p
  if (!d) return null
  const tone = BAD_UP.has(k) ? (d > 0 ? 'bad' : 'good') : GOOD_UP.has(k) ? (d > 0 ? 'good' : 'bad') : 'neu'
  return <small className={`op-dlt ${tone}`}>{d > 0 ? '+' : '−'}{f0(Math.abs(d))}</small>
}

function OpTable({ tab, date, cmp, can, onList }) {
  const T = TABS[tab]
  const toast = useToast()
  const sort = useColSort()
  const [d, setD] = useState(null)
  const [c, setC] = useState(null)
  const [err, setErr] = useState('')
  useEffect(() => { sort.clear() }, [tab, sort.clear])
  useEffect(() => {
    let live = true
    setErr('')
    const get = (dd) => api.get(`/operators/table${qs({ kind: T.kind, date: dd })}`)
    Promise.all([get(date), cmp ? get(cmp) : Promise.resolve(null)]).then(([a, b]) => { if (live) { setD(a); setC(b) } })
      .catch((e) => live && (setErr(e.message), setD(null)))
    return () => { live = false }
  }, [T.kind, date, cmp])
  const rows = useMemo(() => {
    if (!d) return []
    const cm = c ? Object.fromEntries(c.rows.map((r) => [r.key, r.v])) : null
    const list = d.rows.map((r) => ({ ...r, p: cm ? (cm[r.key] || {}) : null }))
    return sortRows(list, sort.s, (r) => (sort.s.k === 'name' ? r.name : r.v[sort.s.k]))
  }, [d, c, sort.s])
  if (err) return <div className="card pad"><Empty icon={Database}>{err}</Empty></div>
  if (!d) return <Spinner />
  if (d.empty) return <div className="card pad"><Empty icon={FileSpreadsheet}>{date ? "Tanlangan sanagacha yuklangan fayl yo'q." : "Hali fayl yuklanmagan."} {can('op.upload') && !date ? "«Ma'lumot yuklash» bo'limidan Online Device Monitoring faylini yuklang." : ''}</Empty></div>
  const canList = can('op.list') && !date && !cmp
  const cell = (k, v, key, p, name) => (
    <td key={k} className={k === 'j' || k === 'off' ? 'jm' : ''}>
      {canList && v > 0
        ? <button type="button" className="cell-link" onClick={() => onList({ kind: T.kind, esp: key, ...SPEC[k], title: [T.label.replace('Jami SIM kartalar', 'Jami'), name, SPEC[k].t].filter(Boolean).join(' • ') })}>{f0(v)}</button>
        : (v ? f0(v) : '')}
      {p && <Delta k={k} v={v} p={p[k] || 0} />}
    </td>)
  const th = (k, label, extra = {}) => <th {...extra} {...sortAttrs(sort, k)}>{label}<SortMark sort={sort} k={k} /></th>
  const P = c ? { ...Object.fromEntries(Object.keys(d.total).map((k) => [k, c.total[k] || 0])) } : null
  const dl = async () => { try { await download(`/operators/table/download${qs({ kind: T.kind, date })}`, 'Aloqa_operatorlari.xlsx') } catch (e) { toast(e.message, 'err') } }
  const asof = Object.entries(d.asof).filter(([, a]) => a)
  return (
    <>
      <section className={`card tcard akt-blk jami op-blk`}>
        <div className="tbl-scroll"><table className="loss-tbl akt-tbl op-tbl">
          <thead>
            <tr>
              {th('name', 'T(SH)ET', { rowSpan: 3, className: 'l akt-h0' })}
              {th('j', 'Jami', { rowSpan: 3 })}
              <th colSpan={10} className="akt-grp">shundan</th>
            </tr>
            <tr>
              {th('on', 'Online', { rowSpan: 2 })}
              <th colSpan={4} className="akt-grp">Offline</th>
              <th colSpan={5} className="akt-grp">Aloqa operatori kesimida</th>
            </tr>
            <tr>
              {th('off', 'Jami')}{th('b1', '1-30')}{th('b2', '30-90')}{th('b3', '90+')}
              {th('uc', 'Ucell')}{th('bl', 'Beeline')}{th('mo', 'Mobi UZ')}{th('uz', 'Uzmobile')}{th('nm', 'Nomolum')}
            </tr>
          </thead>
          <tbody>
            <tr className="tot"><td className="l">ҲЭТ АЖ бўйича жами</td>{Object.keys(SPEC).map((k) => cell(k, d.total[k], '', P, ''))}</tr>
            {rows.map((r) => (
              <tr key={r.key}><td className="l">{r.name}</td>{Object.keys(SPEC).map((k) => cell(k, r.v[k], r.key, r.p, r.name))}</tr>))}
          </tbody></table></div>
      </section>
      <div className="op-foot">
        <small className="hint">
          «Offline jami» — barcha offline qurilmalar (bugun offline bo'lganlar ham). «1-30» = 1–30 kun, «30-90» = 31–90 kun, «90+» = 90 kundan ortiq; bugun offline bo'lganlar faqat «Offline jami»ga kiradi. Aloqa operatori barcha qurilmalar (Jami) bo'yicha; UMS = Mobi UZ.
          {(date || cmp) && " Arxivdagi sanalarda nomma-nom ro'yxat ko'rsatilmaydi (u faqat joriy holat uchun)."}
          {asof.length > 0 && <> Ma'lumot: {asof.map(([k, a]) => `${KIND[k]} ${dt(a.stamp)}`).join(', ')}.</>}
        </small>
        <span className="grow" />
        {can('op.download') && <button className="btn ghost sm" onClick={dl}><Download size={15} />Jadvalni Excelga</button>}
      </div>
    </>
  )
}

// ---------------------------------------------------------------- yuklash
function Upload({ meta, onDone }) {
  const toast = useToast()
  const fileRef = useRef(null)
  const [up, setUp] = useState(null)
  const [res, setRes] = useState(null)
  const [warn, setWarn] = useState(null)
  const send = async (f, force) => {
    setRes(null); setUp(0)
    const fd = new FormData()
    fd.append('file', f)
    try {
      const r = await uploadForm(`/operators/upload${force ? '?force=true' : ''}`, fd, setUp)
      setRes(r); toast("Fayl yuklandi, ma'lumot yangilandi"); await onDone()
    } catch (e) {
      if (e.message.startsWith('Ogohlantirish')) setWarn({ f, msg: e.message })
      else toast(e.message, 'err')
    } finally { setUp(null); if (fileRef.current) fileRef.current.value = '' }
  }
  const pick = (f) => { if (f) send(f, false) }
  return (
    <section className="card pad akt-up">
      <div className="akt-up-h"><UploadCloud size={22} /><div><b>Online Device Monitoring faylini yuklash</b>
        <small>CAS'dan yuklab olingan Excel (konsentrator va hisoblagichlar bitta yoki alohida faylda bo'lishi mumkin). Fayl <b>ustun nomi bilan emas, katak o'rni bilan</b> o'qiladi — CAS tili o'zgarsa ham ishlaydi. Har bir qurilma raqami joriy ma'lumot bilan solishtiriladi: yangilari qo'shiladi, o'zgarganlari yangilanadi, faylda yo'qlari o'chiriladi. Hisobot vaqti fayl nomidan olinadi.</small></div></div>
      <input ref={fileRef} type="file" accept=".xlsx" hidden onChange={(e) => pick(e.target.files[0])} />
      <div className="akt-up-act">
        <button className="btn primary" disabled={up !== null} onClick={() => fileRef.current.click()}><UploadCloud size={16} />{up !== null ? `Yuklanmoqda… ${Math.round(up * 100)}%` : 'Excel faylni tanlash'}</button>
        <Updated last={meta.last} kinds={['dcu', 'meter']} />
      </div>
      {up === 1 && <div className="mut">Fayl o'qilmoqda va qurilmalar sinxronlanmoqda…</div>}
      {res && (
        <>
          {res.no_stamp && <div className="alert warn"><AlertTriangle size={16} />Fayl nomida sana topilmadi (masalan, …_02122026_090436.xlsx) — hisobot vaqti sifatida hozirgi vaqt olindi.</div>}
          {res.items.map((it) => (
            <div key={it.id} className="akt-res">
              <div className="pt"><b>{KIND[it.kind]}</b><small>{dt(it.stamp)}</small></div>
              <div className="pt"><b>{f0(it.rows)}</b><small>faylda qurilma</small></div>
              <div className="pt green"><b>+{f0(it.new)}</b><small>yangi</small></div>
              <div className="pt amber"><b>{f0(it.changed)}</b><small>o'zgargan</small></div>
              <div className="pt red"><b>−{f0(it.removed)}</b><small>o'chirilgan</small></div>
              {Object.keys(it.changes?.status || {}).length > 0 && <div className="trn"><small>Holat o'zgarishlari:</small>{Object.entries(it.changes.status).map(([k, v]) => <span key={k}>{k}: <b>{f0(v)}</b></span>)}</div>}
              {Object.keys(it.changes?.unknown_oper || {}).length > 0 && <div className="alert warn"><AlertTriangle size={16} />Tanilmagan operator nomlari «Nomolum»ga yozildi: {Object.entries(it.changes.unknown_oper).map(([k, v]) => `${k} (${v})`).join(', ')}.</div>}
              {(it.changes?.dup > 0 || it.changes?.skipped > 0) && <small className="hint">Fayldagi takroriy qurilma raqami: {it.changes.dup}, o'qilmagan qator: {it.changes.skipped}.</small>}
            </div>))}
        </>)}
      {warn && <Confirm danger title="To'liq hisobot emas" ok="Baribir yuklash" onOk={() => { const w = warn; setWarn(null); send(w.f, true) }} onCancel={() => setWarn(null)}>{warn.msg}</Confirm>}
    </section>
  )
}

// ---------------------------------------------------------------- arxiv
function ArchiveTab({ meta, can, reload, onView, onCompare }) {
  const toast = useToast()
  const [hist, setHist] = useState(null)
  const [open, setOpen] = useState(null)
  const [del, setDel] = useState(null)
  const load = useCallback(() => api.get('/operators/uploads').then((r) => setHist(r.items)).catch(() => setHist([])), [])
  useEffect(() => { load() }, [load, meta])
  const latest = useMemo(() => {
    const s = new Set(); const seen = new Set()
    for (const h of hist || []) if (!seen.has(h.kind)) { seen.add(h.kind); s.add(h.id) }
    return s
  }, [hist])
  const remove = async () => {
    try { await api.del(`/operators/uploads/${del.id}`); toast("Arxivdan o'chirildi"); setDel(null); await reload(); load() } catch (e) { toast(e.message, 'err'); setDel(null) }
  }
  const acts = can('op.compare') || can('op.delete')
  return (
    <section className="card tcard">
      <h3 className="akt-h3"><History size={18} />Yuklash tarixi</h3>
      {!hist ? <Spinner /> : (
        <div className="tbl-scroll"><table className="loss-tbl akt-tbl">
          <thead><tr><th>Hisobot vaqti</th><th>Turi</th><th>Yuklangan</th><th>Kim</th><th className="l">Fayl</th><th>Qurilma</th><th>Yangi</th><th>O'zgargan</th><th>O'chirilgan</th>{acts && <th>Amal</th>}</tr></thead>
          <tbody>
            {hist.length === 0 && <tr><td colSpan={acts ? 10 : 9} className="mut">Hali fayl yuklanmagan</td></tr>}
            {hist.map((h) => (
              <>
                <tr key={h.id} className="clk" onClick={() => setOpen(open === h.id ? null : h.id)}>
                  <td>{dt(h.stamp)}</td><td>{h.kind_name}</td><td>{dt(h.uploaded_at)}</td><td>{h.by}</td><td className="l op-fn" title={h.filename}>{h.filename}</td>
                  <td>{f0(h.rows)}</td><td className="pos">{h.new ? `+${f0(h.new)}` : ''}</td><td>{h.changed ? f0(h.changed) : ''}</td><td className="neg">{h.removed ? `−${f0(h.removed)}` : ''}</td>
                  {acts && (
                    <td className="op-acts" onClick={(e) => e.stopPropagation()}>
                      {can('op.compare') && <button className="btn ghost sm" title="Shu sanadagi jadvalni ko'rish" onClick={() => onView(h.day)}><Eye size={14} />Ko'rish</button>}
                      {can('op.compare') && !latest.has(h.id) && <button className="btn ghost sm" title="Joriy holatni shu sana bilan solishtirish" onClick={() => onCompare(h.day)}><GitCompare size={14} />Solishtirish</button>}
                      {can('op.delete') && !latest.has(h.id) && <button className="btn ghost sm danger" title="Arxivdan o'chirish" onClick={() => setDel(h)}><Trash2 size={14} /></button>}
                    </td>)}
                </tr>
                {open === h.id && <tr key={`${h.id}-d`} className="akt-det"><td colSpan={acts ? 10 : 9}>
                  {Object.keys(h.changes?.status || {}).length ? <div className="trn">{Object.entries(h.changes.status).map(([k, v]) => <span key={k}>{k}: <b>{f0(v)}</b></span>)}</div> : <span className="mut">Holat o'zgarishlari yo'q</span>}</td></tr>}
              </>))}
          </tbody></table></div>)}
      <small className="hint">Arxivdan faqat jadval yig'indilari saqlanadi. Oxirgi yuklash joriy holatni ko'rsatadi, shuning uchun uni o'chirib bo'lmaydi.</small>
      {del && <Confirm danger title="Arxivdan o'chirish" ok="O'chirish" onOk={remove} onCancel={() => setDel(null)}>
        {del.kind_name} • {dt(del.stamp)} sanadagi jadval yig'indisi arxivdan o'chiriladi. Qurilmalarning joriy holatiga ta'sir qilmaydi.</Confirm>}
    </section>
  )
}

// ---------------------------------------------------------------- sahifa
export default function Operators() {
  const { can } = useAuth()
  const [meta, setMeta] = useState(null)
  const [err, setErr] = useState('')
  const [tab, setTab] = useState(null)
  const [date, setDate] = useState('')
  const [cmp, setCmp] = useState('')
  const [lst, setLst] = useState(null)
  const reload = useCallback(async () => { try { setMeta(await api.get('/operators/meta')) } catch (e) { setErr(e.message) } }, [])
  useEffect(() => { reload() }, [reload])
  const tabs = ['jami', 'dcu', 'meter'].filter(() => can('op.view')).concat(can('op.upload') ? ['yuklash'] : [], can('op.view') ? ['arxiv'] : [])
  const cur = tabs.includes(tab) ? tab : tabs[0]
  const T = TABS[cur]
  const isTable = cur === 'jami' || cur === 'dcu' || cur === 'meter'
  const days = useMemo(() => (!meta ? [] : (cur === 'dcu' || cur === 'meter' ? meta.days[cur] : meta.all_days)).slice().reverse(), [meta, cur])
  const go = (t) => { setTab(t); setDate(''); setCmp('') }
  if (err) return <div className="card pad"><Empty icon={Database}>{err}</Empty></div>
  if (!meta) return <Spinner />
  if (!cur) return <div className="card pad denied">Bu bo'limga kirish uchun ruxsat berilmagan.</div>
  return (
    <div className="loss akt op">
      <div className="card head-card"><i className="loss-ic akt-ic"><RadioTower size={26} /></i><div className="titles"><h2 className="ttl">Aloqa operatorlari</h2><p className="sub">{T.sub}</p></div></div>
      <div className="tabs scroll" role="tablist">{tabs.map((t) => {
        const I = TABS[t].icon
        return <button key={t} role="tab" aria-selected={t === cur} className={`tab ${t === cur ? 'on' : ''}`} onClick={() => go(t)}><I size={18} /><span>{TABS[t].label}</span></button>
      })}</div>
      {isTable && (
        <div className="home-bar akt-bar">
          <Updated last={meta.last} kinds={T.kind === 'all' ? ['dcu', 'meter'] : [T.kind]} />
          <span className="sep" />
          {can('op.compare') && days.length > 1 && (
            <>
              <label>Sana:
                <select value={date} onChange={(e) => { setDate(e.target.value); if (e.target.value === cmp) setCmp('') }}>
                  <option value="">Joriy holat</option>{days.map((d) => <option key={d} value={d}>{dmy(d)}</option>)}</select></label>
              <label><GitCompare size={14} /> Solishtirish:
                <select value={cmp} onChange={(e) => setCmp(e.target.value)}>
                  <option value="">Yo'q</option>{days.filter((d) => d !== date).map((d) => <option key={d} value={d}>{dmy(d)} bilan</option>)}</select></label>
              {(date || cmp) && <button className="btn ghost sm" onClick={() => { setDate(''); setCmp('') }}><X size={14} />Tozalash</button>}
            </>)}
        </div>)}
      {isTable && <OpTable tab={cur} date={date} cmp={cmp} can={can} onList={setLst} />}
      {cur === 'yuklash' && <Upload meta={meta} onDone={reload} />}
      {cur === 'arxiv' && <ArchiveTab meta={meta} can={can} reload={reload} onView={(d) => { setTab('jami'); setDate(d); setCmp('') }} onCompare={(d) => { setTab('jami'); setDate(''); setCmp(d) }} />}
      {lst && <DevList params={{ kind: lst.kind, esp: lst.esp, status: lst.status, bucket: lst.bucket, oper: lst.oper }} title={lst.title} can={can} onClose={() => setLst(null)} />}
    </div>
  )
}
