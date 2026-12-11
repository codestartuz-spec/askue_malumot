import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { LayoutDashboard, ClipboardList, Smartphone, Warehouse, Search, Plus, Download, X, Database, ScanBarcode, PackagePlus,
  FileSpreadsheet, History, ShieldCheck, Ban, Undo2, Wrench, Unplug, ArrowRightLeft, CircleAlert, Trash2, Send, Clock, RefreshCw,
  CheckCircle2, XCircle, MapPinned, Eye } from 'lucide-react'
import { api, download, qs, uploadForm } from '../api'
import { useAuth } from '../auth'
import { Confirm, Empty, Modal, Pager, Spinner, useDebounced, useToast } from '../ui'
import { dt } from '../fmt'
import { f0 } from '../kit'

// ---------------------------------------------------------------- umumiy
const OPS = ['ucell', 'beeline', 'mobiuz', 'uzmobile']
const ST_TONE = { stock: 'gray', issued: 'amber', installed: 'green', broken: 'red', lost: 'red', blocked: 'dark' }
const RQ_TONE = { new: 'blue', partial: 'amber', done: 'green', closed: 'gray', cancel: 'red' }
const SECTIONS = {
  svod: { icon: LayoutDashboard, title: 'SIM kartalar svodi', sub: "Tumanlar va aloqa operatorlari kesimida: zayavka, berilgan, o'rnatilgan va o'rnatilmagan SIMlar — real vaqtda. Raqamni bossangiz, nomma-nom ro'yxat ochiladi." },
  royxat: { icon: ClipboardList, title: 'Zayavkalar', sub: "Tumanlar zayavkasi (operator va soni). Markaz ombordagi SIMlarni zayavka bo'yicha beradi — to'liq yoki qisman; zayavkasiz SIM berilmaydi." },
  sim: { icon: Smartphone, title: 'SIM kartalar', sub: "Barcha SIM kartalar: holati, tumani, qurilmasi, kim va qachon bergan/o'rnatgan. O'rnatish, demontaj, buzilgan/yo'qolgan xabari va tasdiqlash." },
  ombor: { icon: Warehouse, title: 'Markaziy ombor', sub: "Operatordan olingan SIMlarni omborga kirim qilish (shtrix-kod skaneri, nusxa-joylash yoki Excel) va kirimlar tarixi." },
  qidiruv: { icon: Search, title: 'Qidiruv', sub: "SIM kartaning shtrix-kod raqami (ICCID) yoki qurilma raqami bo'yicha: hozir qayerda, qaysi qurilmada va to'liq tarixi." },
}
const digits = (s) => String(s || '').replace(/\D/g, '')
const splitIds = (txt) => String(txt || '').split(/[\s,;]+/).map(digits).filter(Boolean)

function Badge({ tone, children }) { return <span className={`zv-badge ${tone || 'gray'}`}>{children}</span> }

function useMeta() {
  const [meta, setMeta] = useState(null)
  const [err, setErr] = useState('')
  const reload = useCallback(async () => { try { setMeta(await api.get('/zayavka/meta')) } catch (e) { setErr(e.message) } }, [])
  useEffect(() => { reload() }, [reload])
  return { meta, err, reload }
}

const Sel = ({ label, value, onChange, children }) => (
  <label>{label}<select value={value} onChange={(e) => onChange(e.target.value)}>{children}</select></label>)

function DistrictOpts({ meta }) { return meta.districts.map((d) => <option key={d.id} value={d.id}>{d.name}</option>) }
function OperOpts({ meta }) { return OPS.map((o) => <option key={o} value={o}>{meta.opers[o]}</option>) }

// ---------------------------------------------------------------- skaner (ICCID ro'yxati) — kirim va berish uchun
function Scanner({ mode, requestId, items, setItems, limit, onStat }) {
  const toast = useToast()
  const [one, setOne] = useState('')
  const [paste, setPaste] = useState('')
  const [chk, setChk] = useState({})
  const ref = useRef(null)
  const key = items.join(',')
  const dk = useDebounced(key, 300)
  useEffect(() => {
    if (!dk) { setChk({}); return }
    let live = true
    api.post('/zayavka/check', { iccids: dk.split(','), mode, request_id: requestId || null })
      .then((r) => { if (live) setChk(Object.fromEntries(r.map((c, i) => [`${i}`, c]))) }).catch((e) => toast(e.message, 'err'))
    return () => { live = false }
  }, [dk, mode, requestId, toast])
  const add = (list) => {
    const fresh = list.filter(Boolean)
    if (!fresh.length) return
    setItems((a) => [...a, ...fresh])
  }
  const onKey = (e) => { if (e.key === 'Enter') { e.preventDefault(); add([digits(one)]); setOne('') } }
  const fromFile = async (f) => {
    if (!f) return
    const fd = new FormData()
    fd.append('file', f)
    try { const r = await uploadForm('/zayavka/parse-xlsx', fd); add(r.iccids); toast(`Fayldan ${r.iccids.length} ta raqam olindi`) } catch (e) { toast(e.message, 'err') }
  }
  const stat = useMemo(() => {
    const v = Object.values(chk)
    return { ok: v.filter((c) => c.state === 'ok').length, warn: v.filter((c) => c.state === 'warn').length, err: v.filter((c) => c.state === 'error').length,
      ready: v.length === items.length && dk === key }
  }, [chk, items.length, dk, key])
  useEffect(() => { onStat?.(stat) }, [stat, onStat])
  return (
    <div className="zv-scan">
      <div className="zv-scan-in">
        <label className="field inline grow"><span><ScanBarcode size={16} />Shtrix-kod (skaner yoki qo'lda, Enter)</span>
          <input ref={ref} autoFocus value={one} onChange={(e) => setOne(e.target.value)} onKeyDown={onKey} inputMode="numeric" placeholder="8999899002781545640" /></label>
        <button type="button" className="btn ghost sm" onClick={() => { add([digits(one)]); setOne(''); ref.current?.focus() }}><Plus size={14} />Qo'shish</button>
        {mode === 'stock' && <label className="btn ghost sm zv-file"><FileSpreadsheet size={14} />Excel'dan<input type="file" accept=".xlsx" hidden onChange={(e) => { fromFile(e.target.files[0]); e.target.value = '' }} /></label>}
      </div>
      <details className="zv-paste"><summary>Ko'p raqamni birdan joylash (Excel ustunidan nusxa)</summary>
        <textarea rows={4} value={paste} onChange={(e) => setPaste(e.target.value)} placeholder="Har qatorga bitta raqam" />
        <button type="button" className="btn ghost sm" onClick={() => { add(splitIds(paste)); setPaste('') }}><Plus size={14} />Ro'yxatga qo'shish</button>
      </details>
      <div className="zv-scan-sum">
        <b>{items.length}</b> ta{limit !== undefined && <> / qoldiq <b>{limit}</b></>}
        {stat.ok > 0 && <Badge tone="green">{stat.ok} to'g'ri</Badge>}
        {stat.warn > 0 && <Badge tone="amber">{stat.warn} ogohlantirish</Badge>}
        {stat.err > 0 && <Badge tone="red">{stat.err} xato</Badge>}
        {limit !== undefined && items.length > limit && <Badge tone="red">qoldiqdan ko'p</Badge>}
        <span className="grow" />
        {items.length > 0 && <button type="button" className="btn ghost sm" onClick={() => setItems([])}><X size={14} />Tozalash</button>}
      </div>
      {items.length > 0 && (
        <div className="zv-scan-list">{items.map((x, i) => {
          const c = chk[`${i}`]
          return (
            <div key={`${x}-${i}`} className={`zv-scan-row ${c?.state || ''}`}>
              <span className="n">{i + 1}</span><code>{x}</code><small>{c?.msg || ''}</small>
              <button type="button" className="icon-btn" aria-label="Olib tashlash" onClick={() => setItems((a) => a.filter((_, j) => j !== i))}><X size={14} /></button>
            </div>)
        }).reverse()}</div>)}
    </div>
  )
}

function Errors({ res }) {
  if (!res || res.ok) return null
  return (
    <div className="alert warn zv-errs"><CircleAlert size={18} /><div><b>{res.message}</b>
      <ul>{res.errors.slice(0, 50).map((e, i) => <li key={i}>{e.iccid && <code>{e.iccid}</code>} {e.error}</li>)}</ul></div></div>)
}

// ---------------------------------------------------------------- SIM ro'yxati (svoddan ochiladigan oyna)
function SimListModal({ params, title, onClose }) {
  const toast = useToast()
  const [page, setPage] = useState(1)
  const [d, setD] = useState(null)
  useEffect(() => {
    api.get(`/zayavka/sims${qs({ ...params, page, size: 50 })}`).then(setD).catch((e) => toast(e.message, 'err'))
  }, [params, page, toast])
  return (
    <Modal wide title={title} icon={Smartphone} onClose={onClose}>
      {!d ? <Spinner /> : !d.total ? <Empty icon={Smartphone}>Ro'yxat bo'sh</Empty> : (
        <>
          <div className="tbl-scroll"><table className="loss-tbl akt-tbl zv-tbl">
            <thead><tr><th>ICCID</th><th>Operator</th><th>Holat</th><th>Tuman</th><th>Qurilma</th><th>Berilgan</th><th>O'rnatilgan</th><th>Kun</th></tr></thead>
            <tbody>{d.items.map((s) => (
              <tr key={s.id}><td className="l"><code>{s.iccid}</code></td><td className="l">{s.oper_name}</td>
                <td className="l"><Badge tone={ST_TONE[s.status]}>{s.status_name}</Badge>{s.report_kind && <Badge tone="red">tasdiq kutilmoqda</Badge>}</td>
                <td className="l">{s.district}</td><td className="l">{s.device_no || ''}</td>
                <td className="l">{s.issued_at ? <>{dt(s.issued_at)}<small className="mut"> · {s.issued_by}</small></> : ''}</td>
                <td className="l">{s.installed_at && s.status === 'installed' ? <>{dt(s.installed_at)}<small className="mut"> · {s.installed_by}</small></> : ''}</td>
                <td>{s.days ?? ''}</td></tr>))}</tbody></table></div>
          <div className="zv-foot"><small className="hint">Jami: {f0(d.total)}</small><Pager page={page} size={d.size} total={d.total} onPage={setPage} /></div>
        </>)}
    </Modal>)
}

// ---------------------------------------------------------------- svod
const COLS_ALL = [['req', 'Zayavka'], ['wait', 'Berilishi kutilmoqda'], ['given', 'Berilgan'], ['inst', "O'rnatilgan"], ['notinst', "O'rnatilmagan"]]
const COLS_OP = [['req', 'Zayavka'], ['given', 'Berilgan'], ['inst', "O'rnatilgan"], ['notinst', "O'rnatilmagan"]]
const LIST = { given: { status: 'owned', t: 'Berilgan' }, inst: { status: 'installed', t: "O'rnatilgan" }, notinst: { status: 'issued', t: "O'rnatilmagan" },
  a1: { status: 'issued', age: 'a1', t: "O'rnatilmagan, 0–7 kun" }, a2: { status: 'issued', age: 'a2', t: "O'rnatilmagan, 8–30 kun" },
  a3: { status: 'issued', age: 'a3', t: "O'rnatilmagan, 30 kundan ortiq" }, pending: { status: 'pending', t: 'Tasdiq kutilmoqda' } }

function Svod({ meta }) {
  const toast = useToast()
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')
  const [lst, setLst] = useState(null)
  const load = useCallback(() => api.get('/zayavka/svod').then((x) => { setD(x); setErr('') }).catch((e) => setErr(e.message)), [])
  useEffect(() => {
    load()
    const t = setInterval(() => { if (!document.hidden) load() }, 30000)       // real vaqt: har 30 soniyada yangilanadi
    return () => clearInterval(t)
  }, [load])
  if (err) return <div className="card pad"><Empty icon={Database}>{err}</Empty></div>
  if (!d) return <Spinner />
  const open = (row, op, k) => {
    const L = LIST[k]
    if (!L) return
    setLst({ params: { status: L.status, age: L.age || '', district_id: row?.id || '', oper: op === 'all' ? '' : op },
      title: [row?.name || 'Jami', op === 'all' ? '' : meta.opers[op], L.t].filter(Boolean).join(' • ') })
  }
  const cell = (row, op, k, v, cls = '') => (
    <td key={`${op}-${k}`} className={`${cls} ${k === 'notinst' && v ? 'zv-red' : ''}`}>
      {LIST[k] && v > 0 ? <button type="button" className="cell-link" onClick={() => open(row, op, k)}>{f0(v)}</button> : (v ? f0(v) : '')}</td>)
  const line = (row, c, ops, tot) => (
    <tr key={row?.id || 'tot'} className={tot ? 'tot' : ''}>
      <td className="l">{row ? row.name : 'Jami'}</td>
      {COLS_ALL.map(([k]) => cell(row, 'all', k, c.all[k], 'zv-jm'))}
      {OPS.map((op) => COLS_OP.map(([k]) => cell(row, op, k, ops[op][k])))}
      {['a1', 'a2', 'a3', 'pending'].map((k) => cell(row, 'all', k, c.all[k]))}
    </tr>)
  const dl = async () => { try { await download('/zayavka/svod/download', 'SIM_svod.xlsx') } catch (e) { toast(e.message, 'err') } }
  return (
    <>
      <div className="zv-kpis">
        <div className="zv-kpi red"><small>O'rnatilmagan SIMlar</small><b>{f0(d.total.all.notinst)}</b><em>30 kundan ortiq: {f0(d.total.all.a3)}</em></div>
        <div className="zv-kpi amber"><small>Berilishi kutilmoqda (zayavka qoldig'i)</small><b>{f0(d.total.all.wait)}</b></div>
        <div className="zv-kpi green"><small>O'rnatilgan</small><b>{f0(d.total.all.inst)}</b><em>berilgan: {f0(d.total.all.given)}</em></div>
        {!meta.restricted && <div className="zv-kpi blue"><small>Markaziy omborda</small><b>{f0(d.stock_all)}</b>
          <em>{OPS.map((o) => `${meta.opers[o]}: ${f0(d.stock[o])}`).join(' · ')}</em></div>}
        {d.pending > 0 && <div className="zv-kpi dark"><small>Buzilgan / yo'qolgan — tasdiq kutilmoqda</small><b>{f0(d.pending)}</b></div>}
      </div>
      <div className="home-bar akt-bar">
        <Clock size={15} /><span>Holat: <b>{dt(d.at)}</b> <span className="mut">(har 30 soniyada yangilanadi)</span></span>
        <span className="grow" />
        <button className="btn ghost sm" onClick={load}><RefreshCw size={14} />Yangilash</button>
        {meta.can.download && <button className="btn ghost sm" onClick={dl}><Download size={14} />Excel</button>}
      </div>
      <section className="card tcard">
        <div className="tbl-scroll"><table className="loss-tbl akt-tbl zv-svod">
          <thead>
            <tr><th rowSpan={2} className="l">Tuman</th><th colSpan={COLS_ALL.length} className="zv-jm">Jami</th>
              {OPS.map((o) => <th key={o} colSpan={COLS_OP.length} className={`zv-op ${o}`}>{meta.opers[o]}</th>)}
              <th colSpan={3}>O'rnatilmaganlar necha kundan beri</th><th rowSpan={2}>Tasdiq kutilmoqda</th></tr>
            <tr>{COLS_ALL.map(([k, t]) => <th key={k} className="zv-jm">{t}</th>)}
              {OPS.map((o) => COLS_OP.map(([k, t]) => <th key={`${o}${k}`}>{t}</th>))}
              <th>0–7 kun</th><th>8–30 kun</th><th>30+ kun</th></tr>
          </thead>
          <tbody>
            {line(null, { all: d.total.all }, d.total, true)}
            {d.rows.map((r) => line(r, r, r.ops, false))}
          </tbody></table></div>
      </section>
      {lst && <SimListModal params={lst.params} title={lst.title} onClose={() => setLst(null)} />}
    </>)
}

// ---------------------------------------------------------------- zayavkalar
function NewRequest({ meta, onClose, onDone }) {
  const toast = useToast()
  const [f, setF] = useState({ district_id: meta.districts.length === 1 ? String(meta.districts[0].id) : '', oper: '', qty: '', note: '' })
  const [busy, setBusy] = useState(false)
  const save = async () => {
    setBusy(true)
    try {
      const r = await api.post('/zayavka/requests', { district_id: +f.district_id, oper: f.oper, qty: +f.qty, note: f.note })
      toast(`Zayavka №${r.id} yuborildi`); onDone()
    } catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  const ok = f.district_id && f.oper && +f.qty > 0
  return (
    <Modal title="Yangi zayavka" icon={Plus} onClose={onClose}
      footer={<><button className="btn ghost" onClick={onClose}>Bekor qilish</button><button className="btn primary" disabled={!ok || busy} onClick={save}><Send size={16} />Yuborish</button></>}>
      <label className="field"><span>Tuman</span><select value={f.district_id} onChange={(e) => setF({ ...f, district_id: e.target.value })}>
        <option value="">— tanlang —</option><DistrictOpts meta={meta} /></select></label>
      <label className="field"><span>Aloqa operatori</span>
        <div className="zv-opsel">{OPS.map((o) => <button type="button" key={o} className={`zv-opb ${o} ${f.oper === o ? 'on' : ''}`} onClick={() => setF({ ...f, oper: o })}>{meta.opers[o]}</button>)}</div></label>
      <label className="field"><span>Soni</span><input type="number" min={1} max={10000} value={f.qty} onChange={(e) => setF({ ...f, qty: e.target.value })} /></label>
      <label className="field"><span>Izoh (ixtiyoriy)</span><input value={f.note} maxLength={500} onChange={(e) => setF({ ...f, note: e.target.value })} placeholder="Masalan: yangi TP'lar uchun" /></label>
    </Modal>)
}

function IssueModal({ req, onClose, onDone }) {
  const toast = useToast()
  const [items, setItems] = useState([])
  const [res, setRes] = useState(null)
  const [busy, setBusy] = useState(false)
  const [st, setSt] = useState(null)
  const save = async () => {
    setBusy(true)
    try {
      const r = await api.post(`/zayavka/requests/${req.id}/issue`, { iccids: items })
      setRes(r)
      if (r.ok) { toast(`${r.issued} ta SIM ${req.district}ga berildi`); onDone() }
    } catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  return (
    <Modal wide title={`SIM berish — zayavka №${req.id}`} icon={Send} onClose={onClose}
      footer={<><button className="btn ghost" onClick={onClose}>Yopish</button><button className="btn primary" disabled={!items.length || busy || items.length > req.left || !st?.ready || st.err > 0} onClick={save}><CheckCircle2 size={16} />{items.length} ta SIMni berish</button></>}>
      <div className="zv-req-info"><b>{req.district}</b> · {req.oper_name} · so'ralgan {req.qty} ta, berilgan {req.issued} ta, <b>qoldiq {req.left} ta</b></div>
      <Errors res={res} />
      <Scanner mode="issue" requestId={req.id} items={items} setItems={setItems} limit={req.left} onStat={setSt} />
      <small className="hint">Faqat omborda turgan, shu operatorga tegishli SIMlar beriladi. Qoldiqdan kam bersangiz — zayavka «Qisman berildi» bo'ladi; qolganini keyin berasiz yoki zayavkani yopasiz.</small>
    </Modal>)
}

function ReasonModal({ title, need, onClose, onOk, okLabel = 'Tasdiqlash', danger }) {
  const [v, setV] = useState('')
  return (
    <Modal title={title} icon={CircleAlert} onClose={onClose}
      footer={<><button className="btn ghost" onClick={onClose}>Qaytish</button><button className={`btn ${danger ? 'danger' : 'primary'}`} disabled={need && !v.trim()} onClick={() => onOk(v)}>{okLabel}</button></>}>
      <label className="field"><span>Sababi / izoh{need ? '' : ' (ixtiyoriy)'}</span><textarea rows={3} value={v} maxLength={300} onChange={(e) => setV(e.target.value)} /></label>
    </Modal>)
}

function RequestDetail({ id, onClose }) {
  const toast = useToast()
  const [d, setD] = useState(null)
  useEffect(() => { api.get(`/zayavka/requests/${id}`).then(setD).catch((e) => toast(e.message, 'err')) }, [id, toast])
  return (
    <Modal wide title={`Zayavka №${id}`} icon={ClipboardList} onClose={onClose}>
      {!d ? <Spinner /> : (
        <>
          <div className="zv-req-info"><b>{d.district}</b> · {d.oper_name} · {d.qty} ta · <Badge tone={RQ_TONE[d.status]}>{d.status_name}</Badge>
            <div className="mut">Ochgan: {d.created_by}, {dt(d.created_at)}{d.note && <> · «{d.note}»</>}</div>
            {d.closed_by && <div className="mut">{d.status === 'cancel' ? 'Bekor qilgan' : 'Yopgan'}: {d.closed_by}, {dt(d.closed_at)}{d.close_reason && <> · «{d.close_reason}»</>}</div>}</div>
          {!d.sims.length ? <Empty icon={Smartphone}>Hali SIM berilmagan</Empty> : (
            <div className="tbl-scroll"><table className="loss-tbl akt-tbl zv-tbl">
              <thead><tr><th>ICCID</th><th>Holat</th><th>Berilgan</th><th>Qurilma</th><th>O'rnatilgan</th></tr></thead>
              <tbody>{d.sims.map((s) => (
                <tr key={s.id}><td className="l"><code>{s.iccid}</code></td><td className="l"><Badge tone={ST_TONE[s.status]}>{s.status_name}</Badge></td>
                  <td className="l">{dt(s.issued_at)} <small className="mut">· {s.issued_by}</small></td><td className="l">{s.device_no || ''}</td>
                  <td className="l">{s.status === 'installed' ? <>{dt(s.installed_at)} <small className="mut">· {s.installed_by}</small></> : ''}</td></tr>))}</tbody></table></div>)}
        </>)}
    </Modal>)
}

function Requests({ meta }) {
  const toast = useToast()
  const [flt, setFlt] = useState({ status: 'active', district_id: '', oper: '' })
  const [rows, setRows] = useState(null)
  const [modal, setModal] = useState(null)
  const load = useCallback(() => api.get(`/zayavka/requests${qs(flt)}`).then(setRows).catch((e) => toast(e.message, 'err')), [flt, toast])
  useEffect(() => { load() }, [load])
  const act = async (path, body, msg) => { try { await api.post(path, body); toast(msg); setModal(null); load() } catch (e) { toast(e.message, 'err') } }
  const dl = async () => { try { await download(`/zayavka/requests/download${qs(flt)}`, 'Zayavkalar.xlsx') } catch (e) { toast(e.message, 'err') } }
  return (
    <>
      <div className="home-bar akt-bar zv-bar">
        <Sel label="Holat:" value={flt.status} onChange={(v) => setFlt({ ...flt, status: v })}>
          <option value="active">Faol (yangi va qisman)</option><option value="">Hammasi</option>
          {Object.entries(meta.req_status).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Sel>
        {meta.districts.length > 1 && <Sel label="Tuman:" value={flt.district_id} onChange={(v) => setFlt({ ...flt, district_id: v })}>
          <option value="">Hammasi</option><DistrictOpts meta={meta} /></Sel>}
        <Sel label="Operator:" value={flt.oper} onChange={(v) => setFlt({ ...flt, oper: v })}><option value="">Hammasi</option><OperOpts meta={meta} /></Sel>
        <span className="grow" />
        {meta.can.download && <button className="btn ghost sm" onClick={dl}><Download size={14} />Excel</button>}
        {meta.can.request && <button className="btn primary sm" onClick={() => setModal({ t: 'new' })}><Plus size={14} />Yangi zayavka</button>}
      </div>
      <section className="card tcard">
        {!rows ? <Spinner /> : !rows.length ? <Empty icon={ClipboardList}>Zayavka yo'q</Empty> : (
          <div className="tbl-scroll"><table className="loss-tbl akt-tbl zv-tbl">
            <thead><tr><th>№</th><th>Tuman</th><th>Operator</th><th>Soni</th><th>Berilgan</th><th>Qoldiq</th><th>Holat</th><th>Izoh</th><th>Ochgan</th><th /></tr></thead>
            <tbody>{rows.map((r) => {
              const active = r.status === 'new' || r.status === 'partial'
              return (
                <tr key={r.id}>
                  <td>{r.id}</td><td className="l">{r.district}</td><td className="l"><span className={`zv-dot ${r.oper}`} />{r.oper_name}</td>
                  <td>{f0(r.qty)}</td><td>{r.issued ? f0(r.issued) : ''}</td><td className={r.left ? 'zv-red' : ''}>{r.left ? f0(r.left) : ''}</td>
                  <td className="l"><Badge tone={RQ_TONE[r.status]}>{r.status_name}</Badge></td>
                  <td className="l zv-note" title={r.close_reason || r.note}>{r.note}{r.close_reason && <small className="mut"> · {r.close_reason}</small>}</td>
                  <td className="l">{r.created_by}<small className="mut"> · {dt(r.created_at)}</small></td>
                  <td className="l zv-acts">
                    <button className="btn ghost sm" title="Ko'rish" onClick={() => setModal({ t: 'view', r })}><Eye size={14} /></button>
                    {active && meta.can.issue && <button className="btn primary sm" onClick={() => setModal({ t: 'issue', r })}><Send size={14} />Berish</button>}
                    {active && meta.can.issue && r.issued > 0 && <button className="btn ghost sm" onClick={() => setModal({ t: 'close', r })}>Yopish</button>}
                    {active && !r.issued && (meta.can.issue || meta.can.request) && <button className="btn ghost sm" onClick={() => setModal({ t: 'cancel', r })}><XCircle size={14} />Bekor</button>}
                  </td>
                </tr>)
            })}</tbody></table></div>)}
      </section>
      {modal?.t === 'new' && <NewRequest meta={meta} onClose={() => setModal(null)} onDone={() => { setModal(null); load() }} />}
      {modal?.t === 'issue' && <IssueModal req={modal.r} onClose={() => { setModal(null); load() }} onDone={() => { setModal(null); load() }} />}
      {modal?.t === 'view' && <RequestDetail id={modal.r.id} onClose={() => setModal(null)} />}
      {modal?.t === 'close' && <ReasonModal need title={`Zayavka №${modal.r.id}ni yopish (${modal.r.issued}/${modal.r.qty} berilgan)`} okLabel="Yopish"
        onClose={() => setModal(null)} onOk={(v) => act(`/zayavka/requests/${modal.r.id}/close`, { reason: v }, 'Zayavka yopildi')} />}
      {modal?.t === 'cancel' && <ReasonModal danger title={`Zayavka №${modal.r.id}ni bekor qilish`} okLabel="Bekor qilish"
        onClose={() => setModal(null)} onOk={(v) => act(`/zayavka/requests/${modal.r.id}/cancel`, { reason: v }, 'Zayavka bekor qilindi')} />}
    </>)
}

// ---------------------------------------------------------------- SIM kartalar
function InstallModal({ sim, onClose, onDone }) {
  const toast = useToast()
  const [dev, setDev] = useState('')
  const d = digits(dev)
  const save = async () => {
    try { await api.post(`/zayavka/sims/${sim.id}/install`, { device_no: d }); toast(`SIM ${d} qurilmasiga o'rnatildi`); onDone() } catch (e) { toast(e.message, 'err') }
  }
  return (
    <Modal title={sim.status === 'installed' ? "Boshqa qurilmaga ko'chirish" : "SIMni qurilmaga o'rnatish"} icon={Wrench} onClose={onClose}
      footer={<><button className="btn ghost" onClick={onClose}>Bekor qilish</button><button className="btn primary" disabled={d.length !== 12} onClick={save}><CheckCircle2 size={16} />Saqlash</button></>}>
      <div className="zv-req-info"><code>{sim.iccid}</code> · {sim.oper_name}{sim.device_no && <> · hozir: <b>{sim.device_no}</b></>}</div>
      <label className="field"><span>Hisoblagich yoki konsentrator raqami (12 xona)</span>
        <input autoFocus value={dev} inputMode="numeric" maxLength={16} onChange={(e) => setDev(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && d.length === 12 && save()} placeholder="123456789012" />
        <small className={`hint ${d && d.length !== 12 ? 'zv-red' : ''}`}>{d.length}/12 raqam</small></label>
    </Modal>)
}

function ReportModal({ sim, onClose, onDone }) {
  const toast = useToast()
  const [kind, setKind] = useState('broken')
  const [note, setNote] = useState('')
  const save = async () => {
    try { await api.post(`/zayavka/sims/${sim.id}/report`, { kind, note }); toast('Xabar markazga yuborildi — tasdiq kutilmoqda'); onDone() } catch (e) { toast(e.message, 'err') }
  }
  return (
    <Modal title="Buzilgan / yo'qolgan SIM haqida xabar" icon={CircleAlert} onClose={onClose}
      footer={<><button className="btn ghost" onClick={onClose}>Bekor qilish</button><button className="btn danger" onClick={save}><Send size={16} />Markazga yuborish</button></>}>
      <div className="zv-req-info"><code>{sim.iccid}</code> · {sim.oper_name}{sim.device_no && <> · qurilma {sim.device_no}</>}</div>
      <div className="zv-opsel">{[['broken', 'Buzilgan'], ['lost', "Yo'qolgan"]].map(([k, t]) => <button type="button" key={k} className={`zv-opb ${k === kind ? 'on' : ''}`} onClick={() => setKind(k)}>{t}</button>)}</div>
      <label className="field"><span>Izoh</span><textarea rows={3} maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} /></label>
      <small className="hint">Markaz tasdiqlaguncha SIM holati o'zgarmaydi.</small>
    </Modal>)
}

function QuickInstall({ onDone }) {
  const toast = useToast()
  const [iccid, setIccid] = useState('')
  const [sim, setSim] = useState(null)
  const find = async () => {
    const q = digits(iccid)
    if (q.length < 6) return
    try {
      const r = await api.get(`/zayavka/sims${qs({ q, size: 10 })}`)
      const s = r.items.find((x) => x.iccid === q) || (r.items.length === 1 ? r.items[0] : null)
      if (!s) toast('SIM topilmadi (yoki sizning tumaningizga berilmagan)', 'err')
      else if (s.status !== 'issued' && s.status !== 'installed') toast(`SIM holati: ${s.status_name}`, 'err')
      else setSim(s)
    } catch (e) { toast(e.message, 'err') }
  }
  return (
    <div className="card pad zv-quick">
      <ScanBarcode size={20} /><b>Tezkor o'rnatish:</b>
      <input value={iccid} onChange={(e) => setIccid(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && find()} placeholder="SIM shtrix-kodini skanerlang" inputMode="numeric" />
      <button className="btn primary sm" onClick={find}><Search size={14} />Topish</button>
      {sim && <InstallModal sim={sim} onClose={() => setSim(null)} onDone={() => { setSim(null); setIccid(''); onDone() }} />}
    </div>)
}

function HistoryModal({ iccid, onClose }) {
  const toast = useToast()
  const [d, setD] = useState(null)
  useEffect(() => { api.get(`/zayavka/search${qs({ q: iccid })}`).then(setD).catch((e) => toast(e.message, 'err')) }, [iccid, toast])
  const s = d?.items.find((x) => x.iccid === iccid)
  return <Modal wide title={`SIM ${iccid}`} icon={History} onClose={onClose}>{!d ? <Spinner /> : s ? <SimCard s={s} /> : <Empty icon={Smartphone}>Topilmadi</Empty>}</Modal>
}

function Sims({ meta, initial }) {
  const toast = useToast()
  const [flt, setFlt] = useState({ status: '', district_id: '', oper: '', q: '', age: '', ...initial })
  const dq = useDebounced(flt.q, 400)
  const [page, setPage] = useState(1)
  const [d, setD] = useState(null)
  const [modal, setModal] = useState(null)
  const params = useMemo(() => ({ ...flt, q: digits(dq) }), [flt, dq])
  const load = useCallback(() => api.get(`/zayavka/sims${qs({ ...params, page, size: 100 })}`).then(setD).catch((e) => toast(e.message, 'err')), [params, page, toast])
  useEffect(() => { load() }, [load])
  useEffect(() => { setPage(1) }, [params])
  const act = async (path, body, msg) => { try { await api.post(path, body); toast(msg); setModal(null); load() } catch (e) { toast(e.message, 'err') } }
  const del = async (s) => { try { await api.del(`/zayavka/sims/${s.id}`); toast("O'chirildi"); setModal(null); load() } catch (e) { toast(e.message, 'err') } }
  const dl = async () => { try { await download(`/zayavka/sims/download${qs(params)}`, 'SIM_kartalar.xlsx') } catch (e) { toast(e.message, 'err') } }
  const dlh = async () => { try { await download('/zayavka/events/download', 'SIM_tarixi.xlsx') } catch (e) { toast(e.message, 'err') } }
  const c = meta.can
  const one = meta.restricted && meta.districts.length === 1          // bitta tuman — «Tuman» ustuni kerak emas
  return (
    <>
      {c.install && <QuickInstall onDone={load} />}
      <div className="home-bar akt-bar zv-bar">
        <Sel label="Holat:" value={flt.status} onChange={(v) => setFlt({ ...flt, status: v, age: '' })}>
          <option value="">Hammasi</option><option value="pending">Tasdiq kutilmoqda</option>
          {Object.entries(meta.status).filter(([k]) => !meta.restricted || k !== 'stock').map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Sel>
        {meta.districts.length > 1 && <Sel label="Tuman:" value={flt.district_id} onChange={(v) => setFlt({ ...flt, district_id: v })}>
          <option value="">Hammasi</option><DistrictOpts meta={meta} /></Sel>}
        <Sel label="Operator:" value={flt.oper} onChange={(v) => setFlt({ ...flt, oper: v })}><option value="">Hammasi</option><OperOpts meta={meta} /></Sel>
        <label><Search size={14} /><input value={flt.q} onChange={(e) => setFlt({ ...flt, q: e.target.value })} placeholder="ICCID yoki qurilma" inputMode="numeric" /></label>
        {(flt.status || flt.district_id || flt.oper || flt.q || flt.age) && <button className="btn ghost sm" onClick={() => setFlt({ status: '', district_id: '', oper: '', q: '', age: '' })}><X size={14} />Tozalash</button>}
        <span className="grow" />
        {c.download && <button className="btn ghost sm" onClick={dl}><Download size={14} />Excel</button>}
        {c.download && <button className="btn ghost sm" onClick={dlh}><History size={14} />Tarix (Excel)</button>}
      </div>
      <section className="card tcard">
        {!d ? <Spinner /> : !d.total ? <Empty icon={Smartphone}>SIM karta topilmadi</Empty> : (
          <>
            <div className="tbl-scroll"><table className="loss-tbl akt-tbl zv-tbl">
              <thead><tr><th>ICCID (shtrix-kod)</th><th>Holat</th>{!one && <th>Tuman</th>}<th>Qurilma</th><th>Berilgan</th><th>O'rnatilgan</th><th>Kun</th><th>Amallar</th></tr></thead>
              <tbody>{d.items.map((s) => {
                const free = !s.report_kind
                return (
                  <tr key={s.id} className={s.report_kind ? 'zv-pend' : ''}>
                    <td className="l"><button type="button" className="cell-link" title="Tarixni ko'rish" onClick={() => setModal({ t: 'hist', s })}><code>{s.iccid}</code></button>
                      <div className="zv-sub"><span className={`zv-dot ${s.oper}`} />{s.oper_name}</div></td>
                    <td className="l"><Badge tone={ST_TONE[s.status]}>{s.status_name}</Badge>
                      {s.report_kind && <div className="zv-rep"><CircleAlert size={13} />{meta.status[s.report_kind]} — tasdiq kutilmoqda<small className="mut"> ({s.report_by}, {dt(s.report_at)}{s.report_note && `: ${s.report_note}`})</small></div>}</td>
                    {!one && <td className="l">{s.district}</td>}
                    <td className="l">{s.device_no ? <b>{s.device_no}</b> : s.last_device ? <small className="mut">oxirgi: {s.last_device}</small> : ''}</td>
                    <td className="l">{s.issued_at ? <>{dt(s.issued_at)}<small className="mut"> · {s.issued_by}</small></> : ''}</td>
                    <td className="l">{s.status === 'installed' ? <>{dt(s.installed_at)}<small className="mut"> · {s.installed_by}</small></> : ''}</td>
                    <td className={s.days > 30 ? 'zv-red' : ''}>{s.days ?? ''}</td>
                    <td className="l zv-acts">
                      {c.install && free && s.status === 'issued' && <button className="btn primary sm" onClick={() => setModal({ t: 'install', s })}><Wrench size={14} />O'rnatish</button>}
                      {c.install && free && s.status === 'installed' && <button className="btn ghost sm" title="Boshqa qurilmaga ko'chirish" onClick={() => setModal({ t: 'install', s })}><ArrowRightLeft size={14} /></button>}
                      {c.install && free && s.status === 'installed' && <button className="btn ghost sm" title="Demontaj (qurilmadan olish)" onClick={() => setModal({ t: 'uninstall', s })}><Unplug size={14} /></button>}
                      {c.install && free && (s.status === 'issued' || s.status === 'installed') && <button className="btn ghost sm" title="Buzilgan / yo'qolgan" onClick={() => setModal({ t: 'report', s })}><CircleAlert size={14} /></button>}
                      {c.install && s.report_kind && <button className="btn ghost sm" title="Xabarni qaytarib olish" onClick={() => act(`/zayavka/sims/${s.id}/unreport`, {}, 'Xabar qaytarib olindi')}><Undo2 size={14} /></button>}
                      {c.confirm && s.report_kind && <button className="btn primary sm" onClick={() => setModal({ t: 'confirm', s })}><ShieldCheck size={14} />Tasdiqlash</button>}
                      {c.confirm && s.report_kind && <button className="btn ghost sm" onClick={() => setModal({ t: 'reject', s })}>Rad etish</button>}
                      {c.issue && free && s.status === 'issued' && <button className="btn ghost sm" title="Omborga qaytarib olish" onClick={() => setModal({ t: 'return', s })}><Warehouse size={14} /></button>}
                      {c.confirm && !['lost', 'blocked'].includes(s.status) && <button className="btn ghost sm" title="Bloklash" onClick={() => setModal({ t: 'block', s })}><Ban size={14} /></button>}
                      {c.stock && s.status === 'stock' && !s.issued_at && <button className="btn ghost sm" title="Xato kiritilgan — o'chirish" onClick={() => setModal({ t: 'del', s })}><Trash2 size={14} /></button>}
                    </td>
                  </tr>)
              })}</tbody></table></div>
            <div className="zv-foot"><small className="hint">Jami: {f0(d.total)}</small><Pager page={page} size={d.size} total={d.total} onPage={setPage} /></div>
          </>)}
      </section>
      {modal?.t === 'hist' && <HistoryModal iccid={modal.s.iccid} onClose={() => setModal(null)} />}
      {modal?.t === 'install' && <InstallModal sim={modal.s} onClose={() => setModal(null)} onDone={() => { setModal(null); load() }} />}
      {modal?.t === 'report' && <ReportModal sim={modal.s} onClose={() => setModal(null)} onDone={() => { setModal(null); load() }} />}
      {modal?.t === 'uninstall' && <ReasonModal title={`Demontaj: ${modal.s.iccid} (${modal.s.device_no})`} okLabel="Demontaj" onClose={() => setModal(null)}
        onOk={(v) => act(`/zayavka/sims/${modal.s.id}/uninstall`, { note: v }, 'SIM qurilmadan olindi')} />}
      {modal?.t === 'confirm' && <ReasonModal title={`${meta.status[modal.s.report_kind]} deb tasdiqlash: ${modal.s.iccid}`} onClose={() => setModal(null)}
        onOk={(v) => act(`/zayavka/sims/${modal.s.id}/confirm`, { ok: true, note: v }, 'Tasdiqlandi')} />}
      {modal?.t === 'reject' && <ReasonModal danger title={`Xabarni rad etish: ${modal.s.iccid}`} okLabel="Rad etish" onClose={() => setModal(null)}
        onOk={(v) => act(`/zayavka/sims/${modal.s.id}/confirm`, { ok: false, note: v }, 'Rad etildi')} />}
      {modal?.t === 'return' && <ReasonModal title={`Omborga qaytarish: ${modal.s.iccid}`} okLabel="Qaytarish" onClose={() => setModal(null)}
        onOk={(v) => act(`/zayavka/sims/${modal.s.id}/return`, { note: v }, 'SIM omborga qaytarildi')} />}
      {modal?.t === 'block' && <ReasonModal danger need title={`Bloklash: ${modal.s.iccid}`} okLabel="Bloklash" onClose={() => setModal(null)}
        onOk={(v) => act(`/zayavka/sims/${modal.s.id}/block`, { note: v }, 'SIM bloklandi')} />}
      {modal?.t === 'del' && <Confirm danger icon={Trash2} title="SIMni ombordan o'chirish" ok="O'chirish" onCancel={() => setModal(null)} onOk={() => del(modal.s)}>
        <code>{modal.s.iccid}</code> xato kiritilgan deb o'chiriladi (tarixda qayd qoladi).</Confirm>}
    </>)
}

// ---------------------------------------------------------------- ombor (kirim)
function Stock({ meta }) {
  const toast = useToast()
  const [f, setF] = useState({ oper: '', doc_no: '', doc_date: new Date().toISOString().slice(0, 10), note: '' })
  const [items, setItems] = useState([])
  const [res, setRes] = useState(null)
  const [busy, setBusy] = useState(false)
  const [st, setSt] = useState(null)
  const [rows, setRows] = useState(null)
  const load = useCallback(() => api.get('/zayavka/receipts').then(setRows).catch((e) => toast(e.message, 'err')), [toast])
  useEffect(() => { load() }, [load])
  const save = async () => {
    setBusy(true)
    try {
      const r = await api.post('/zayavka/receipts', { ...f, iccids: items })
      setRes(r)
      if (r.ok) { toast(`Kirim №${r.id}: ${r.qty} ta SIM omborga qo'shildi${r.warn ? ` (${r.warn} tasida nazorat raqami mos emas)` : ''}`); setItems([]); load() }
    } catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  return (
    <>
      <section className="card pad zv-stock">
        <h3 className="akt-h3"><PackagePlus size={18} />Omborga kirim</h3>
        <div className="zv-grid">
          <label className="field"><span>Aloqa operatori</span>
            <div className="zv-opsel">{OPS.map((o) => <button type="button" key={o} className={`zv-opb ${o} ${f.oper === o ? 'on' : ''}`} onClick={() => setF({ ...f, oper: o })}>{meta.opers[o]}</button>)}</div></label>
          <label className="field"><span>Hujjat raqami</span><input value={f.doc_no} maxLength={60} onChange={(e) => setF({ ...f, doc_no: e.target.value })} placeholder="Yuk xati / dalolatnoma №" /></label>
          <label className="field"><span>Hujjat sanasi</span><input type="date" value={f.doc_date} onChange={(e) => setF({ ...f, doc_date: e.target.value })} /></label>
          <label className="field"><span>Izoh</span><input value={f.note} maxLength={300} onChange={(e) => setF({ ...f, note: e.target.value })} /></label>
        </div>
        <Errors res={res} />
        <Scanner mode="stock" items={items} setItems={setItems} onStat={setSt} />
        <div className="zv-foot"><span className="grow" />
          <button className="btn primary" disabled={!f.oper || !items.length || busy || !st?.ready || st.err > 0} onClick={save}><CheckCircle2 size={16} />{items.length} ta SIMni omborga kiritish</button></div>
      </section>
      <section className="card tcard">
        <h3 className="akt-h3 pad-h"><History size={18} />Kirimlar tarixi</h3>
        {!rows ? <Spinner /> : !rows.length ? <Empty icon={Warehouse}>Hali kirim yo'q</Empty> : (
          <div className="tbl-scroll"><table className="loss-tbl akt-tbl zv-tbl">
            <thead><tr><th>№</th><th>Operator</th><th>Hujjat</th><th>Soni</th><th>Omborda qolgan</th><th>Izoh</th><th>Kiritgan</th></tr></thead>
            <tbody>{rows.map((r) => (
              <tr key={r.id}><td>{r.id}</td><td className="l"><span className={`zv-dot ${r.oper}`} />{r.oper_name}</td>
                <td className="l">{r.doc_no}{r.doc_date && <small className="mut"> · {r.doc_date.split('-').reverse().join('.')}</small>}</td>
                <td>{f0(r.qty)}</td><td>{f0(r.in_stock)}</td><td className="l zv-note">{r.note}</td>
                <td className="l">{r.created_by}<small className="mut"> · {dt(r.created_at)}</small></td></tr>))}</tbody></table></div>)}
      </section>
    </>)
}

// ---------------------------------------------------------------- qidiruv
function SimCard({ s }) {
  return (
    <div className="zv-card">
      <div className="zv-card-h">
        <code className="big">{s.iccid}</code><span className={`zv-dot ${s.oper}`} />{s.oper_name}
        <Badge tone={ST_TONE[s.status]}>{s.status_name}</Badge>
        {s.report_kind && <Badge tone="red">{s.report_kind === 'broken' ? 'Buzilgan' : "Yo'qolgan"} — tasdiq kutilmoqda</Badge>}
      </div>
      <div className="zv-card-g">
        <div><small>Tuman</small><b>{s.district || (s.status === 'stock' ? 'Markaziy ombor' : '—')}</b></div>
        <div><small>Qurilma</small><b>{s.device_no || '—'}</b>{!s.device_no && s.last_device && <em>oxirgi: {s.last_device}</em>}</div>
        <div><small>Berilgan</small><b>{s.issued_at ? dt(s.issued_at) : '—'}</b>{s.issued_by && <em>{s.issued_by}{s.request_id && ` · zayavka №${s.request_id}`}</em>}</div>
        <div><small>O'rnatilgan</small><b>{s.status === 'installed' ? dt(s.installed_at) : '—'}</b>{s.status === 'installed' && <em>{s.installed_by}</em>}</div>
      </div>
      <ol className="zv-tl">{s.events.slice().reverse().map((e) => (
        <li key={e.id}><span className="t">{dt(e.at)}</span><b>{e.action_name}</b>
          <span className="mut">{[e.district, e.device_no && `qurilma ${e.device_no}`, e.request_id && `zayavka №${e.request_id}`].filter(Boolean).join(' · ')}</span>
          {e.note && <span className="nt">«{e.note}»</span>}<span className="u">{e.user}</span></li>))}</ol>
    </div>)
}

function SearchPage() {
  const toast = useToast()
  const [q, setQ] = useState('')
  const [d, setD] = useState(null)
  const [busy, setBusy] = useState(false)
  const run = async () => {
    const t = digits(q)
    if (t.length < 6) { toast('Kamida 6 ta raqam kiriting', 'err'); return }
    setBusy(true)
    try { setD(await api.get(`/zayavka/search${qs({ q: t })}`)) } catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  return (
    <>
      <div className="card pad zv-quick zv-search">
        <ScanBarcode size={22} />
        <input autoFocus value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && run()} placeholder="SIM shtrix-kodi (ICCID) yoki 12 xonali qurilma raqami" inputMode="numeric" />
        <button className="btn primary" disabled={busy} onClick={run}><Search size={16} />Qidirish</button>
      </div>
      {d && (!d.items.length ? <div className="card pad"><Empty icon={Search}>«{d.q}» bo'yicha SIM karta topilmadi</Empty></div>
        : d.items.map((s) => <section key={s.id} className="card pad"><SimCard s={s} /></section>))}
    </>)
}

// ---------------------------------------------------------------- sahifa
export default function Zayavka({ section }) {
  const { can } = useAuth()
  const { meta, err } = useMeta()
  const S = SECTIONS[section] || SECTIONS.svod
  if (err) return <div className="card pad"><Empty icon={Database}>{err}</Empty></div>
  if (!meta) return <Spinner />
  return (
    <div className="loss akt zv">
      <div className="card head-card"><i className="loss-ic akt-ic"><S.icon size={26} /></i><div className="titles"><h2 className="ttl">{S.title}</h2><p className="sub">{S.sub}</p></div></div>
      {meta.restricted && <div className="alert info op-scope"><MapPinned size={16} />Sizga biriktirilgan tuman: <b>{meta.districts.map((d) => d.name).join(', ') || "hech qaysi tuman biriktirilmagan"}</b></div>}
      {section === 'svod' && <Svod meta={meta} />}
      {section === 'royxat' && <Requests meta={meta} />}
      {section === 'sim' && <Sims meta={meta} initial={{}} />}
      {section === 'ombor' && (can('zv.stock') ? <Stock meta={meta} /> : <div className="card pad denied">Bu sahifaga kirish uchun ruxsat berilmagan.</div>)}
      {section === 'qidiruv' && <SearchPage />}
    </div>)
}
