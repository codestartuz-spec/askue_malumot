import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { LayoutDashboard, ClipboardList, Smartphone, Warehouse, Search, Plus, Download, X, Database, ScanBarcode, PackagePlus,
  FileSpreadsheet, History, ShieldCheck, Ban, Undo2, Wrench, Unplug, ArrowRightLeft, CircleAlert, Trash2, Send, Clock, RefreshCw,
  CheckCircle2, XCircle, MapPinned, Eye, FileText, MinusCircle, Settings2, Wand2, ListOrdered, PenLine, Signature,
  BarChart3, Eraser, Hourglass, Inbox, PackageCheck, ShieldAlert, Lock, RadioTower, Power, Shuffle } from 'lucide-react'
import { api, download, openFile, qs, uploadForm } from '../api'
import { useAuth } from '../auth'
import { Confirm, Empty, Modal, Pager, Spinner, useDebounced, useToast } from '../ui'
import { dt } from '../fmt'
import { f0 } from '../kit'
import SignBox from './ZvSign'
import SignPad from './ZvSignPad'
import ZvStats from './ZvStats'
import CasPage, { CasBox, CasCell, CasKpi, CasOpts } from './ZvCas'

// ---------------------------------------------------------------- umumiy
const OPS = ['ucell', 'beeline', 'mobiuz', 'uzmobile']
const VOPS = ['ucell', 'beeline', 'uzmobile', 'mobiuz']          // svod ustunlari tartibi (Excel namunasidagidek)
const OP_SHORT = { ucell: 'Ucell', beeline: 'Beeline', uzmobile: 'Uzmobile', mobiuz: 'MobiUz' }
const ST_TONE = { stock: 'gray', issued: 'amber', installed: 'green', broken: 'red', lost: 'red', blocked: 'dark', deleted: 'dark' }
const RQ_TONE = { new: 'blue', sign: 'amber', done: 'green', cancel: 'red' }
const SECTIONS = {
  svod: { icon: LayoutDashboard, title: 'Zayavkalar svodi', sub: "Tumanlar va aloqa operatorlari kesimida: zayavka, berilgan, o'rnatilgan va o'rnatilmagan SIMlar — real vaqtda; «Statistika» tabida oylar kesimidagi dinamika. Raqamni bossangiz, nomma-nom ro'yxat ochiladi." },
  royxat: { icon: ClipboardList, title: 'Zayavkalar', sub: "Bir zayavkada 4 ta operatorgacha. Markaz zayavkani ombordagi SIMlardan to'liq beradi — hisob varaq faktura avtomatik shakllanadi; zayavka bergan xodim yoki shu tumanning xodimlari fakturani «Imzolash» tugmasi bilan ekranda imzolaydi." },
  sim: { icon: Smartphone, title: 'SIM kartalar', sub: "Barcha SIM kartalar: holati, tumani, qurilmasi, kim va qachon bergan/o'rnatgan. O'rnatish, demontaj, buzilgan/yo'qolgan xabari va tasdiqlash." },
  ombor: { icon: Warehouse, title: 'Markaziy ombor', sub: "Omborda qolgan SIMlar va kirim: raqamlar oralig'i (birinchi–oxirgi), Excel, nusxa-joylash yoki skaner; kirimlar tarixi." },
  qidiruv: { icon: Search, title: 'Qidiruv', sub: "SIM kartaning shtrix-kod raqami (ICCID) yoki qurilma raqami bo'yicha: hozir qayerda, qaysi qurilmada va to'liq tarixi." },
  cas: { icon: RadioTower, title: 'CAS tekshiruvi', sub: "CAS «Online Device Monitoring» fayllari (konsentratorlar va GPRS hisoblagichlar) bilan solishtirish: tumanga berilgan SIMning ICCID'i CAS'da aynan topilsa — avtomatik o'rnatiladi; o'rnatilgan qurilmalar holati (Online/Offline) va ogohlantirishlar." },
}
const digits = (s) => String(s || '').replace(/\D/g, '')
const splitIds = (txt) => String(txt || '').split(/[\s,;]+/).map(digits).filter(Boolean)
const luhnOk = (s) => { let t = 0; for (let i = 0; i < s.length; i++) { let d = +s[s.length - 1 - i]; if (i % 2) { d *= 2; if (d > 9) d -= 9 } t += d } return t % 10 === 0 }
// Oraliq: birinchi va oxirgi raqam orasidagi barcha ICCID. Ikkalasi ham Luhn nazorat raqami bilan (19–20 xona) bo'lsa —
// asosiy qism oshiriladi va nazorat raqami qayta hisoblanadi; aks holda butun raqam ketma-ket oshiriladi.
function rangeIds(a0, b0) {
  const a = digits(a0), b = digits(b0)
  if (a.length < 18 || a.length > 20 || a.length !== b.length) throw new Error("Ikkala raqam bir xil uzunlikda (18–20 xona) bo'lishi kerak")
  const lu = a.length >= 19 && luhnOk(a) && luhnOk(b)
  const ba = lu ? a.slice(0, -1) : a, bb = lu ? b.slice(0, -1) : b
  const x = BigInt(ba), y = BigInt(bb)
  if (y < x) throw new Error("Oxirgi raqam birinchisidan kichik")
  if (y - x >= 5000n) throw new Error("Bir martada ko'pi bilan 5000 ta raqam")
  const out = []
  for (let v = x; v <= y; v++) {
    const body = v.toString().padStart(ba.length, '0')
    out.push(lu ? body + [...'0123456789'].find((d) => luhnOk(body + d)) : body)
  }
  return out
}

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
      {mode === 'stock' && <RangeAdd onAdd={add} />}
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

function RangeAdd({ onAdd }) {
  const toast = useToast()
  const [r, setR] = useState({ a: '', b: '' })
  let n = 0, err = ''
  if (digits(r.a) && digits(r.b)) { try { n = rangeIds(r.a, r.b).length } catch (e) { err = e.message } }
  const go = () => { try { onAdd(rangeIds(r.a, r.b)); toast(`${n} ta raqam qo'shildi`); setR({ a: '', b: '' }) } catch (e) { toast(e.message, 'err') } }
  return (
    <div className="zv-range">
      <span className="zv-range-t"><ListOrdered size={15} />Oraliq (fakturadagi birinchi va oxirgi ICC):</span>
      <input value={r.a} onChange={(e) => setR({ ...r, a: e.target.value })} placeholder="Birinchi: 899989900278154325" inputMode="numeric" />
      <span>—</span>
      <input value={r.b} onChange={(e) => setR({ ...r, b: e.target.value })} placeholder="Oxirgi: 899989900278154354" inputMode="numeric" />
      <button type="button" className="btn ghost sm" disabled={!n} onClick={go}><Plus size={14} />{n ? `${n} ta qo'shish` : "Qo'shish"}</button>
      {err && <small className="zv-red">{err}</small>}
    </div>)
}

function Errors({ res }) {
  if (!res || res.ok) return null
  return (
    <div className="alert warn zv-errs"><CircleAlert size={18} /><div><b>{res.message}</b>
      <ul>{res.errors.slice(0, 50).map((e, i) => <li key={i}>{e.iccid && <code>{e.iccid}</code>} {e.error}</li>)}</ul></div></div>)
}

// ---------------------------------------------------------------- SIM ro'yxati (svoddan ochiladigan oyna)
function SimListModal({ meta, params, title, onClose }) {
  const toast = useToast()
  const [page, setPage] = useState(1)
  const [d, setD] = useState(null)
  useEffect(() => {
    api.get(`/zayavka/sims${qs({ ...params, page, size: 50 })}`).then(setD).catch((e) => toast(e.message, 'err'))
  }, [params, page, toast])
  const dl = async () => { try { await download(`/zayavka/sims/download${qs(params)}`, 'SIM_kartalar.xlsx') } catch (e) { toast(e.message, 'err') } }
  return (
    <Modal wide title={title} icon={Smartphone} onClose={onClose}>
      {!d ? <Spinner /> : !d.total ? <Empty icon={Smartphone}>Ro'yxat bo'sh</Empty> : (
        <>
          <div className="tbl-scroll"><table className="loss-tbl akt-tbl zv-tbl zv-list">
            <thead><tr><th>№</th><th>ICCID</th><th>Operator</th><th>Omborga kirim</th><th>Holat</th><th>Tuman</th><th>Zayavka / faktura</th><th>Olingan (berilgan)</th>
              <th>Qurilma</th><th>CAS holati</th><th>O'rnatilgan</th><th title="O'rnatilmaganlar: berilganidan beri kun">Kun</th></tr></thead>
            <tbody>{d.items.map((s, i) => (
              <tr key={s.id}><td>{(page - 1) * d.size + i + 1}</td><td className="l"><code>{s.iccid}</code></td>
                <td className="l"><span className={`zv-dot ${s.oper}`} />{s.oper_name}</td>
                <td className="l">{s.received_at ? <>{dt(s.received_at)}<small className="mut"> · {s.receipt_doc}{s.received_by && ` · ${s.received_by}`}</small></> : ''}</td>
                <td className="l"><Badge tone={ST_TONE[s.status]}>{s.status_name}</Badge>{s.report_kind && <Badge tone="red">tasdiq kutilmoqda</Badge>}</td>
                <td className="l">{s.district}</td>
                <td className="l">{s.request_id ? <>№{s.request_id}{s.faktura_no && <small className="mut"> · faktura №{s.faktura_no}</small>}</> : ''}</td>
                <td className="l">{s.issued_at ? <>{dt(s.issued_at)}<small className="mut"> · {s.issued_by}</small></> : ''}</td>
                <td className="l">{s.device_no ? <code>{s.device_no}</code> : s.last_device ? <small className="mut">oxirgi: {s.last_device}</small> : ''}</td>
                <td className="l zc-td"><CasCell s={s} meta={meta} /></td>
                <td className="l">{s.installed_at && s.status === 'installed' ? <>{dt(s.installed_at)}<small className="mut"> · {s.installed_by}</small></> : ''}</td>
                <td className={s.days > 30 ? 'zv-red' : ''}>{s.days ?? ''}</td></tr>))}</tbody></table></div>
          <div className="zv-foot"><small className="hint">Jami: <b>{f0(d.total)}</b> ta SIM</small><span className="grow" />
            {meta.can.download && <button className="btn ghost sm" onClick={dl}><Download size={14} />Excel</button>}
            <Pager page={page} size={d.size} total={d.total} onPage={setPage} /></div>
        </>)}
    </Modal>)
}

// svoddagi «Zayavka» raqami → zayavkalar ro'yxati (bekor qilinganidan boshqa barchasi)
function ReqListModal({ meta, params, title, onClose }) {
  const toast = useToast()
  const [rows, setRows] = useState(null)
  const [view, setView] = useState(null)
  useEffect(() => { api.get(`/zayavka/requests${qs(params)}`).then(setRows).catch((e) => toast(e.message, 'err')) }, [params, toast])
  const dl = async () => { try { await download(`/zayavka/requests/download${qs(params)}`, 'Zayavkalar.xlsx') } catch (e) { toast(e.message, 'err') } }
  const tot = (rows || []).reduce((a, r) => a + (params.oper ? (r.lines[params.oper]?.qty || 0) : r.qty), 0)
  return (
    <Modal wide title={title} icon={ClipboardList} onClose={onClose}>
      {!rows ? <Spinner /> : !rows.length ? <Empty icon={ClipboardList}>Zayavka yo'q</Empty> : (
        <>
          <div className="tbl-scroll"><table className="loss-tbl akt-tbl zv-tbl zv-list">
            <thead><tr><th>№</th><th>Tuman</th>{VOPS.map((o) => <th key={o} className={`zv-op ${o}`}>{OP_SHORT[o]}</th>)}<th>Jami</th><th>Holat</th>
              <th>Zayavka bergan</th><th>Berilgan</th><th>Faktura</th><th /></tr></thead>
            <tbody>{rows.map((r) => (
              <tr key={r.id}><td>{r.id}</td><td className="l">{r.district}</td>
                {VOPS.map((o) => <td key={o}>{r.lines[o]?.qty ? f0(r.lines[o].qty) : ''}</td>)}<td><b>{f0(r.qty)}</b></td>
                <td className="l"><Badge tone={RQ_TONE[r.status]}>{r.status_name}</Badge></td>
                <td className="l zv-who">{r.created_name}<small className="mut">{dt(r.created_at)}</small></td>
                <td className="l zv-who">{r.issued_at ? <>{r.giver_name || r.issued_by}<small className="mut">{dt(r.issued_at)}</small></> : ''}</td>
                <td className="l">{r.faktura_no ? <>№{r.faktura_no}{r.signed && <small className="zv-green"> · imzolangan</small>}</> : ''}</td>
                <td><button className="btn ghost sm" title="Ko'rish" onClick={() => setView(r.id)}><Eye size={14} /></button></td></tr>))}</tbody></table></div>
          <div className="zv-foot"><small className="hint">Zayavkalar: <b>{rows.length}</b> ta · so'ralgan SIM: <b>{f0(tot)}</b></small><span className="grow" />
            {meta.can.download && <button className="btn ghost sm" onClick={dl}><Download size={14} />Excel</button>}</div>
        </>)}
      {view && <RequestDetail meta={meta} id={view} onClose={() => setView(null)} />}
    </Modal>)
}

// ---------------------------------------------------------------- svod (Excel namunasi ko'rinishida)
// [kalit, SIM ro'yxati filtri, nomi]
const LIST = { given: { status: 'owned', t: 'Berilgan' }, inst: { status: 'installed', t: "O'rnatilgan" }, notinst: { status: 'issued', t: "O'rnatilmagan" },
  a1: { status: 'issued', age: 'a1', t: "O'rnatilmagan, 0–7 kun" }, a2: { status: 'issued', age: 'a2', t: "O'rnatilmagan, 8–30 kun" },
  a3: { status: 'issued', age: 'a3', t: "O'rnatilmagan, 30 kundan ortiq" }, pending: { status: 'pending', t: 'Tasdiq kutilmoqda' },
  lost: { status: 'lost', t: "Nosozliklar — Yo'qolgan" }, broken: { status: 'broken', t: 'Nosozliklar — Nosoz (buzilgan)' },
  ret: { status: 'returned', t: 'Nosozliklar — Omborga qaytarilgan' } }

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
  const name = (row, op, t) => [row?.name || 'Jami', op === 'all' ? '' : meta.opers[op], t].filter(Boolean).join(' • ')
  const REQ = { req: ['live', 'Zayavkalar'], rgiven: ['given', 'Berilgan zayavkalar'], wait: ['new', 'Berilmagan zayavkalar'] }
  const CASL = { dcu: "O'rnatilgan — DCU (konsentrator)", meter: "O'rnatilgan — Meter (hisoblagich)", on: "O'rnatilgan — Online", off: "O'rnatilgan — Offline",
    none: 'Nosozliklar — CAS dasturida mavjud emas' }
  const open = (row, op, k) => {
    const base = { district_id: row?.id || '', oper: op === 'all' ? '' : op }
    if (REQ[k]) {
      setLst({ kind: 'req', params: { ...base, status: REQ[k][0] }, title: name(row, op, REQ[k][1]) })
      return
    }
    if (CASL[k]) {
      setLst({ kind: 'sim', params: { ...base, status: 'installed', cas: k }, title: name(row, op, CASL[k]) })
      return
    }
    const L = LIST[k]
    if (!L) return
    setLst({ kind: 'sim', params: { status: L.status, age: L.age || '', ...base }, title: name(row, op, L.t) })
  }
  const cell = (row, op, k, v, cls = '') => (
    <td key={`${op}-${k}`} className={cls}>
      {v > 0 ? <button type="button" className="cell-link" onClick={() => open(row, op, k)}>{f0(v)}</button> : ''}</td>)
  // 3 ta jadval: har biri uchun qatorlar (Jami + tumanlar)
  const rows = (fn) => [<tr key="tot" className="tot"><td className="l">Jami</td>{fn(null, d.total.all, d.total)}</tr>,
    ...d.rows.map((r) => <tr key={r.id}><td className="l">{r.name}</td>{fn(r, r.all, r.ops)}</tr>)]
  const t1 = (row, a, ops) => [cell(row, 'all', 'req', a.req, 'zv-c-zv b'),
    cell(row, 'all', 'rgiven', a.rgiven, 'zv-c-ber2 b'), ...VOPS.map((op) => cell(row, op, 'rgiven', ops[op].rgiven, 'zv-c-ber2')),
    cell(row, 'all', 'wait', a.wait, `zv-c-wait b ${a.wait ? 'zv-red' : ''}`), ...VOPS.map((op) => cell(row, op, 'wait', ops[op].wait, 'zv-c-wait'))]
  const t2 = (row, a, ops) => [cell(row, 'all', 'inst', a.inst, 'zv-c-orn b'), ...VOPS.map((op) => cell(row, op, 'inst', ops[op].inst, 'zv-c-orn')),
    cell(row, 'all', 'dcu', a.dcu, 'zv-c-dev'), cell(row, 'all', 'meter', a.meter, 'zv-c-dev'),
    cell(row, 'all', 'on', a.on, 'zv-c-on'), cell(row, 'all', 'off', a.off, `zv-c-off ${a.off ? 'zv-red' : ''}`),
    cell(row, 'all', 'none', a.nocas, `zv-c-nos zv-nos1 ${a.nocas ? 'zv-red' : ''}`), cell(row, 'all', 'lost', a.lost, `zv-c-nos ${a.lost ? 'zv-red' : ''}`),
    cell(row, 'all', 'ret', a.ret, 'zv-c-nos'), cell(row, 'all', 'broken', a.broken, `zv-c-nos ${a.broken ? 'zv-red' : ''}`)]
  const t3 = (row, a, ops) => [cell(row, 'all', 'notinst', a.notinst, `zv-c-no b ${a.notinst ? 'zv-red' : ''}`),
    ...VOPS.map((op) => cell(row, op, 'notinst', ops[op].notinst, 'zv-c-no')),
    cell(row, 'all', 'a1', a.a1, 'zv-c-no'), cell(row, 'all', 'a2', a.a2, 'zv-c-830'), cell(row, 'all', 'a3', a.a3, `zv-c-30 ${a.a3 ? 'zv-red' : ''}`)]
  const opH = (cls) => VOPS.map((o) => <th key={o} className={`${cls} zv-hop ${o}`}>{OP_SHORT[o]}</th>)
  const table = (n, head, body) => (
    <section className="card tcard zv-svt">
      <div className="tbl-scroll"><table className="loss-tbl akt-tbl zv-svod zv-svod2 zv-svod3">
        <colgroup><col className="zv-c-name" />{Array.from({ length: n }, (_, i) => <col key={i} />)}</colgroup>
        <thead>{head}</thead><tbody>{rows(body)}</tbody></table></div>
    </section>)
  const dl = async () => { try { await download('/zayavka/svod/download', 'SIM_svod.xlsx') } catch (e) { toast(e.message, 'err') } }
  const T = d.total.all
  const pctInst = T.given ? Math.round((T.inst / T.given) * 100) : 0
  return (
    <>
      <div className="zv-kpis zv-kpis6">
        <div className="zv-kpi zv-anim blue"><small><ClipboardList size={14} />Zayavka (jami)</small><b>{f0(T.req)}</b><em>berilishi kutilmoqda: {f0(T.wait)}</em></div>
        <div className="zv-kpi zv-anim dark"><small><Send size={14} />Berilgan</small><b>{f0(T.given)}</b><em>zayavkadan {T.req ? Math.round((T.given / T.req) * 100) : 0}%</em></div>
        <div className="zv-kpi zv-anim green"><small><PackageCheck size={14} />O'rnatilgan</small><b>{f0(T.inst)}</b>
          <em className="zv-meter"><i style={{ width: `${pctInst}%` }} /><span>{pctInst}%</span></em></div>
        <div className="zv-kpi zv-anim red"><small><Hourglass size={14} />O'rnatilmagan</small><b>{f0(T.notinst)}</b><em>30 kundan ortiq: <b className="zv-in">{f0(T.a3)}</b></em></div>
        {!meta.restricted && <div className="zv-kpi zv-anim blue"><small><Warehouse size={14} />Markaziy omborda</small><b>{f0(d.stock_all)}</b>
          <em>{VOPS.map((o) => `${OP_SHORT[o]}: ${f0(d.stock[o])}`).join(' · ')}</em></div>}
        <CasKpi cas={d.cas} onOpen={(cas, t) => setLst({ kind: 'sim', params: { cas }, title: `CAS: ${t}` })} />
        {d.pending > 0 && <button type="button" className="zv-kpi zv-anim amber zv-kbtn" onClick={() => open(null, 'all', 'pending')}><small><ShieldAlert size={14} />Buzilgan / yo'qolgan — tasdiq kutilmoqda</small><b>{f0(d.pending)}</b></button>}
      </div>
      <div className="home-bar akt-bar">
        <Clock size={15} /><span>Holat: <b>{dt(d.at)}</b> <span className="mut">(har 30 soniyada yangilanadi · raqamni bossangiz, ro'yxat ochiladi)</span></span>
        <span className="grow" />
        <button className="btn ghost sm" onClick={load}><RefreshCw size={14} />Yangilash</button>
        {meta.can.download && <button className="btn ghost sm" onClick={dl}><Download size={14} />Excel</button>}
      </div>
      {table(11, <>
        <tr><th rowSpan={3} className="zv-h-name">T(SH)ET</th><th colSpan={11} className="zv-h-zv">Zayavka</th></tr>
        <tr><th rowSpan={2} className="zv-h-zv">Jami</th><th colSpan={5} className="zv-h-ber2">Berilgan</th><th colSpan={5} className="zv-h-wait">Berilmagan</th></tr>
        <tr><th className="zv-h-ber2">Jami</th>{opH('zv-h-ber2')}<th className="zv-h-wait">Jami</th>{opH('zv-h-wait')}</tr></>, t1)}
      {table(13, <>
        <tr><th rowSpan={3} className="zv-h-name">T(SH)ET</th><th colSpan={9} className="zv-h-orn">O'rnatilgan</th><th colSpan={4} className="zv-h-nos zv-nos1">Nosozliklar</th></tr>
        <tr><th rowSpan={2} className="zv-h-orn">Jami</th><th colSpan={8} className="zv-h-orn">shundan</th>
          <th rowSpan={2} className="zv-h-nos zv-nos1" title="O'rnatilgan, lekin qurilma CAS fayllarida topilmadi">CAS dasturida mavjud emas</th>
          <th rowSpan={2} className="zv-h-nos">Yo'qolgan</th><th rowSpan={2} className="zv-h-nos" title="Shu tumandan omborga qaytarilgan (butun davr)">Qaytarilgan</th>
          <th rowSpan={2} className="zv-h-nos">Nosoz</th></tr>
        <tr>{opH('zv-h-orn')}<th className="zv-h-orn">DCU</th><th className="zv-h-orn">Meter</th><th className="zv-h-orn">Online</th><th className="zv-h-orn">Offline</th></tr></>, t2)}
      {table(8, <>
        <tr><th rowSpan={3} className="zv-h-name">T(SH)ET</th><th colSpan={8} className="zv-h-no">O'rnatilmagan</th></tr>
        <tr><th rowSpan={2} className="zv-h-no">Jami</th><th colSpan={7} className="zv-h-no">shundan</th></tr>
        <tr>{opH('zv-h-no')}<th className="zv-h-no">0-7 kun</th><th className="zv-h-830">8-30 kun</th><th className="zv-h-30">30+</th></tr></>, t3)}
      {lst?.kind === 'sim' && <SimListModal meta={meta} params={lst.params} title={lst.title} onClose={() => setLst(null)} />}
      {lst?.kind === 'req' && <ReqListModal meta={meta} params={lst.params} title={lst.title} onClose={() => setLst(null)} />}
    </>)
}

// ---------------------------------------------------------------- zayavkalar
const toN = (v) => { const n = parseInt(String(v ?? '').trim() || '0', 10); return Number.isFinite(n) && n > 0 ? n : 0 }

// avail — yangi zayavka uchun ombor qoldig'i: {oper: {stock, band, free}}; so'ralgan son bo'shdan oshmasligi kerak
function QtyGrid({ meta, value, onChange, max, avail }) {
  return (
    <div className="zv-qty">{OPS.map((o) => {
      const a = avail?.[o]
      const over = a && toN(value[o]) > a.free
      return (
        <label key={o} className={`zv-qty-i ${o} ${toN(value[o]) > 0 ? 'on' : ''} ${avail ? 'av' : ''} ${over ? 'over' : ''}`}>
          <span><i className={`zv-dot ${o}`} />{meta.opers[o]}{max && <small className="mut"> (hozir {max[o] || 0})</small>}</span>
          {a && <small className="zv-av" title="Omborda — jami; band — boshqa ochiq zayavkalarda so'ralgan; bo'sh — zayavka berish mumkin bo'lgan soni">
            omborda <b>{a.stock}</b> · band <b>{a.band}</b> · bo'sh <b className={a.free ? 'g' : 'r'}>{a.free}</b></small>}
          <input type="number" min={0} max={max ? max[o] || 0 : a ? a.free : 10000} value={value[o]} inputMode="numeric"
            onFocus={(e) => e.target.select()} onChange={(e) => onChange({ ...value, [o]: e.target.value })}
            disabled={(max && !max[o]) || (a && !a.free && !toN(value[o]))} />
        </label>)
    })}
    </div>)
}

function NewRequest({ meta, onClose, onDone }) {
  const toast = useToast()
  const [f, setF] = useState({ district_id: meta.districts.length === 1 ? String(meta.districts[0].id) : '', note: '' })
  const [q, setQ] = useState(Object.fromEntries(OPS.map((o) => [o, '0'])))
  const [busy, setBusy] = useState(false)
  const [av, setAv] = useState(null)
  const loadAv = useCallback(() => api.get('/zayavka/stock/avail').then(setAv).catch((e) => toast(e.message, 'err')), [toast])
  useEffect(() => { loadAv() }, [loadAv])
  const total = OPS.reduce((a, o) => a + toN(q[o]), 0)
  const over = av ? OPS.filter((o) => toN(q[o]) > av[o].free) : []
  const noFree = av && OPS.every((o) => !av[o].free)
  const save = async () => {
    setBusy(true)
    try {
      const r = await api.post('/zayavka/requests', { district_id: +f.district_id, qtys: Object.fromEntries(OPS.map((o) => [o, toN(q[o])])), note: f.note })
      toast(`Zayavka №${r.id} yuborildi (${r.qty} ta SIM)`); onDone()
    } catch (e) { toast(e.message, 'err'); loadAv() } finally { setBusy(false) }
  }
  return (
    <Modal title="Yangi zayavka" icon={Plus} onClose={onClose}
      footer={<><button className="btn ghost" onClick={onClose}>Bekor qilish</button><button className="btn primary" disabled={!f.district_id || total < 1 || busy || !av || over.length > 0} onClick={save}><Send size={16} />Yuborish{total > 0 && ` (${total} ta)`}</button></>}>
      <label className="field"><span>Tuman</span><select value={f.district_id} onChange={(e) => setF({ ...f, district_id: e.target.value })}>
        <option value="">— tanlang —</option><DistrictOpts meta={meta} /></select></label>
      <div className="field"><span>Aloqa operatorlari bo'yicha soni</span>
        <QtyGrid meta={meta} value={q} onChange={setQ} avail={av} />
        {over.length > 0
          ? <small className="hint zv-red">Omborda yetarli emas: {over.map((o) => `${meta.opers[o]} — bo'sh ${av[o].free} ta`).join(', ')}. Sonni kamaytiring.</small>
          : noFree ? <small className="hint zv-red">Hozir omborda bo'sh SIM karta yo'q — zayavka berib bo'lmaydi.</small>
            : <small className={`hint ${total < 1 ? 'zv-red' : ''}`}>{total < 1 ? "Kamida bitta operatorga son kiriting (0 yoki bo'sh — o'sha operator olinmaydi)" : `Jami: ${total} ta SIM karta`}</small>}</div>
      <label className="field"><span>Izoh (ixtiyoriy)</span><input value={f.note} maxLength={500} onChange={(e) => setF({ ...f, note: e.target.value })} placeholder="Masalan: yangi TP'lar uchun" /></label>
    </Modal>)
}

// Ombordagi SIMlardan belgilab berish: qo'lda yozish shart emas, «Avtomatik tanlash» ketma-ket N tasini belgilaydi
function StockPick({ meta, oper, need, sel, setSel }) {
  const toast = useToast()
  const [list, setList] = useState(null)
  const [q, setQ] = useState('')
  useEffect(() => { api.get(`/zayavka/stock${qs({ oper })}`).then(setList).catch((e) => { toast(e.message, 'err'); setList([]) }) }, [oper, toast])
  const set = useMemo(() => new Set(sel), [sel])
  const t = digits(q)
  const shown = useMemo(() => (list || []).filter((x) => !t || x.iccid.includes(t)), [list, t])
  const toggle = (ic) => setSel(set.has(ic) ? sel.filter((x) => x !== ic) : sel.length >= need ? sel : [...sel, ic])
  const auto = () => {
    const from = t && shown.length ? shown : list || []
    const free = from.filter((x) => !set.has(x.iccid)).map((x) => x.iccid)
    setSel([...sel, ...free].slice(0, need))
  }
  const onKey = (e) => {
    if (e.key !== 'Enter') return
    e.preventDefault()
    const hit = (list || []).find((x) => x.iccid === t)
    if (!hit) { toast(t ? `${t} — omborda ${meta.opers[oper]} SIMi sifatida topilmadi` : 'Raqam kiriting', 'err'); return }
    if (!set.has(t)) { if (sel.length >= need) { toast(`Kerakli son (${need} ta) to'ldi`, 'err'); return } setSel([...sel, t]) }
    setQ('')
  }
  const okc = sel.length === need
  return (
    <div className={`zv-pick ${okc ? 'ok' : ''}`}>
      <div className="zv-pick-h">
        <b><i className={`zv-dot ${oper}`} />{meta.opers[oper]}</b>
        <span>kerak <b>{need}</b> · tanlangan <b className={okc ? 'zv-green' : 'zv-red'}>{sel.length}</b> · omborda <b>{list ? list.length : '…'}</b></span>
        <span className="grow" />
        <button type="button" className="btn ghost sm" disabled={!list || sel.length >= need} onClick={auto}><Wand2 size={14} />Avtomatik tanlash</button>
        {sel.length > 0 && <button type="button" className="btn ghost sm" onClick={() => setSel([])}><X size={14} />Tozalash</button>}
      </div>
      {list && list.length < need && <div className="alert warn"><CircleAlert size={16} />Omborda {meta.opers[oper]} SIMi yetarli emas: kerak {need}, bor {list.length}. Avval omborga kirim qiling yoki zayavka sonini kamaytiring.</div>}
      <input className="zv-pick-q" value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={onKey} inputMode="numeric" placeholder="Qidirish yoki skanerlash (Enter — belgilash)" />
      {!list ? <Spinner /> : (
        <div className="zv-pick-list">{shown.slice(0, 1000).map((x) => (
          <label key={x.id} className={set.has(x.iccid) ? 'on' : ''}>
            <input type="checkbox" checked={set.has(x.iccid)} disabled={!set.has(x.iccid) && sel.length >= need} onChange={() => toggle(x.iccid)} />
            <code>{x.iccid}</code>{x.doc_no && <small className="mut">{x.doc_no}</small>}
          </label>))}
          {!shown.length && <div className="mut zv-pick-empty">Topilmadi</div>}
        </div>)}
    </div>)
}

function SetupWarn({ meta }) {
  if (meta.needs_sign && !meta.sign_ok) return <div className="alert warn"><PenLine size={16} />SIM berish va faktura uchun profilingizga imzo rasmi yuklang: yuqoridagi ism → «Mening profilim» → Imzo.</div>
  if (meta.setup) return <div className="alert warn"><Settings2 size={16} />Faktura sozlamalari to'liq emas: {meta.setup}. «Boshqaruv → Sozlamalar → Zayavkalar (faktura)» bo'limida to'ldiring.</div>
  return null
}

function IssueModal({ meta, req, onClose, onDone }) {
  const toast = useToast()
  const [sel, setSel] = useState(Object.fromEntries(req.opers.map((o) => [o, []])))
  const [res, setRes] = useState(null)
  const [busy, setBusy] = useState(false)
  const blocked = (meta.needs_sign && !meta.sign_ok) || !!meta.setup
  const ready = req.opers.every((o) => sel[o].length === req.lines[o].qty)
  const save = async () => {
    setBusy(true)
    try {
      const r = await api.post(`/zayavka/requests/${req.id}/issue`, { picks: sel })
      setRes(r)
      if (r.ok) { toast(`${r.issued} ta SIM ${req.district}ga berildi · faktura №${r.request.faktura_no}`); onDone(r.request) }
    } catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  return (
    <Modal wide title={`SIM berish — zayavka №${req.id}`} icon={Send} onClose={onClose}
      footer={<><button className="btn ghost" onClick={onClose}>Yopish</button><button className="btn primary" disabled={!ready || busy || blocked} onClick={save}><CheckCircle2 size={16} />{req.qty} ta SIMni berish va faktura</button></>}>
      <div className="zv-req-info"><b>{req.district}</b> · {req.opers.map((o) => `${meta.opers[o]} ${req.lines[o].qty} ta`).join(', ')} · jami <b>{req.qty} ta</b>
        {req.note && <div className="mut">«{req.note}»</div>}</div>
      <SetupWarn meta={meta} />
      <Errors res={res} />
      <div className="zv-picks">{req.opers.map((o) => <StockPick key={o} meta={meta} oper={o} need={req.lines[o].qty} sel={sel[o]} setSel={(v) => setSel((p) => ({ ...p, [o]: v }))} />)}</div>
      <small className="hint">Zayavka faqat to'liq beriladi. Omborda yetmasa — zayavka sonini «Kamaytirish» orqali o'zgartiring. Berilgach, hisob varaq faktura avtomatik shakllanadi.</small>
    </Modal>)
}

function ReduceModal({ meta, req, onClose, onDone }) {
  const toast = useToast()
  const cur = Object.fromEntries(OPS.map((o) => [o, req.lines[o]?.qty || 0]))
  const [q, setQ] = useState(Object.fromEntries(OPS.map((o) => [o, String(cur[o])])))
  const [reason, setReason] = useState('')
  const total = OPS.reduce((a, o) => a + Math.min(toN(q[o]), cur[o]), 0)
  const changed = OPS.some((o) => toN(q[o]) < cur[o])
  const over = OPS.some((o) => toN(q[o]) > cur[o])
  const save = async () => {
    try { await api.post(`/zayavka/requests/${req.id}/reduce`, { qtys: Object.fromEntries(req.opers.map((o) => [o, toN(q[o])])), reason }); toast('Zayavka soni kamaytirildi'); onDone() }
    catch (e) { toast(e.message, 'err') }
  }
  return (
    <Modal title={`Zayavka №${req.id} sonini kamaytirish`} icon={MinusCircle} onClose={onClose}
      footer={<><button className="btn ghost" onClick={onClose}>Qaytish</button><button className="btn primary" disabled={!changed || over || total < 1 || !reason.trim()} onClick={save}>Saqlash ({total} ta)</button></>}>
      <div className="zv-req-info"><b>{req.district}</b> · hozir jami {req.qty} ta. Sonni faqat kamaytirish mumkin.</div>
      <QtyGrid meta={meta} value={q} onChange={setQ} max={cur} />
      {over && <small className="hint zv-red">Sonni oshirib bo'lmaydi</small>}
      {total < 1 && <small className="hint zv-red">Kamida 1 ta qolishi kerak — butunlay kerak bo'lmasa, zayavkani bekor qiling</small>}
      <label className="field"><span>Sababi (majburiy, tarixda saqlanadi)</span><textarea rows={2} maxLength={250} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Masalan: omborda yetarli emas" /></label>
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

const openPdf = (path, toast) => openFile(path).catch((e) => toast(e.message, 'err'))

/** Berilgan zayavkani bekor qilish (markaz): tumanda turgan, o'rnatilmagan SIMlar belgilab omborga qaytariladi */
function CancelGiven({ meta, req, onClose, onDone }) {
  const toast = useToast()
  const [d, setD] = useState(null)
  const [pick, setPick] = useState(new Set())
  const [why, setWhy] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    api.get(`/zayavka/requests/${req.id}/sims`).then((x) => { setD(x); setPick(new Set(x.items.filter((s) => s.status === 'issued' && !s.report_kind).map((s) => s.id))) })
      .catch((e) => toast(e.message, 'err'))
  }, [req.id, toast])
  const can = (s) => s.status === 'issued' && !s.report_kind
  const inst = d ? d.items.filter((s) => s.status === 'installed').length : 0
  const flip = (id) => setPick((p) => { const x = new Set(p); x.has(id) ? x.delete(id) : x.add(id); return x })
  const ok = async () => {
    setBusy(true)
    try { await api.post(`/zayavka/requests/${req.id}/cancel`, { reason: why, return_ids: [...pick] }); toast(`Zayavka №${req.id} bekor qilindi${pick.size ? ` — ${pick.size} ta SIM omborga qaytdi` : ''}`); onDone() }
    catch (e) { toast(e.message, 'err'); setBusy(false) }
  }
  return (
    <Modal wide icon={XCircle} title={`Berilgan zayavka №${req.id}ni bekor qilish`} onClose={onClose}
      footer={<><button className="btn ghost" onClick={onClose}>Qaytish</button>
        <button className="btn danger" disabled={busy || !d || inst > 0 || !why.trim()} onClick={ok}><XCircle size={16} />Bekor qilish{pick.size > 0 && ` va ${pick.size} ta SIMni omborga qaytarish`}</button></>}>
      {!d ? <Spinner /> : <>
        <p className="zv-cg-info"><b>{req.district}</b> · faktura №{req.faktura_no} · berilgan: <b>{d.issued}</b> ta SIM
          {d.returned > 0 && <> · avval omborga qaytarilgan: <b>{d.returned}</b></>} · tumanda: <b>{d.items.length}</b></p>
        {inst > 0 && <div className="zv-warn"><CircleAlert size={16} />{inst} ta SIM o'rnatilgan — bekor qilishdan oldin ularni demontaj qiling (SIM kartalar → Demontaj).</div>}
        {d.items.length === 0 ? <p className="mut">Tumanda bu zayavkaning SIMlari qolmagan — barchasi omborga qaytarilgan. Zayavka shunchaki bekor qilinadi.</p> : <>
          <div className="zv-cg-tools"><b>Omborga qaytariladigan SIMlar: {pick.size} / {d.items.filter(can).length}</b>
            <button className="btn ghost sm" onClick={() => setPick(new Set(d.items.filter(can).map((s) => s.id)))}>Hammasi</button>
            <button className="btn ghost sm" onClick={() => setPick(new Set())}>Hech biri</button></div>
          <div className="zv-cg-list">{d.items.map((s) => (
            <label key={s.id} className={`check zv-cg-row ${can(s) ? '' : 'off'}`}><input type="checkbox" disabled={!can(s)} checked={pick.has(s.id)} onChange={() => flip(s.id)} />
              <span className="mono">{s.iccid}</span><span className="mut">{meta.opers[s.oper] || s.oper}</span>
              <Badge tone={ST_TONE[s.status]}>{s.status_name}</Badge></label>))}</div>
          <small className="hint">Belgilanmagan SIMlar tumanda qoladi. Bloklangan / buzilgan / yo'qolgan SIMlar holatini o'zgartirmaydi.</small></>}
        <label className="field"><span>Bekor qilish sababi</span><textarea rows={2} maxLength={300} value={why} onChange={(e) => setWhy(e.target.value)} placeholder="masalan: noto'g'ri tumanga yaratilgan" /></label>
        <small className="hint">Faktura raqami saqlanadi, PDF ustiga «BEKOR QILINGAN» yozuvi tushadi. Amal SIM tarixida va jurnalda qoladi.</small>
      </>}
    </Modal>)
}

/** Zayavkani boshqa tumanga o'tkazish (noto'g'ri tumanga yaratilgan bo'lsa) — SIMlari ham o'tadi, faktura qayta shakllanadi */
function MoveRequest({ meta, req, onClose, onDone }) {
  const toast = useToast()
  const [to, setTo] = useState('')
  const [why, setWhy] = useState('')
  const [busy, setBusy] = useState(false)
  const ok = async () => {
    setBusy(true)
    try { const r = await api.post(`/zayavka/requests/${req.id}/move`, { district_id: Number(to), reason: why }); toast(`Zayavka №${req.id} → ${r.district}`); onDone() }
    catch (e) { toast(e.message, 'err'); setBusy(false) }
  }
  return (
    <Modal icon={Shuffle} title={`Zayavka №${req.id} tumanini o'zgartirish`} onClose={onClose}
      footer={<><button className="btn ghost" onClick={onClose}>Qaytish</button><button className="btn primary" disabled={busy || !to || !why.trim()} onClick={ok}><Shuffle size={16} />O'zgartirish</button></>}>
      <p className="zv-cg-info">Hozirgi tuman: <b>{req.district}</b>{req.faktura_no ? <> · faktura №{req.faktura_no}</> : ''}</p>
      <label className="field"><span>Yangi tuman</span><select value={to} onChange={(e) => setTo(e.target.value)}><option value="">— tanlang —</option>
        {meta.districts.filter((x) => x.id !== req.district_id).map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
      <label className="field"><span>Sababi</span><textarea rows={2} maxLength={300} value={why} onChange={(e) => setWhy(e.target.value)} placeholder="masalan: noto'g'ri tumanga yaratilgan" /></label>
      <small className="hint">{req.status === 'sign' ? "Zayavkaning tumanda turgan SIMlari ham yangi tumanga o'tadi, faktura shu raqam bilan yangi «Qabul qiluvchi» bilan qayta shakllanadi. " : ''}O'zgarish SIM tarixida va jurnalda qoladi.</small>
    </Modal>)
}

function Lines({ meta, r }) {
  return <span className="zv-lines">{r.opers.map((o) => <span key={o} className="zv-ln"><i className={`zv-dot ${o}`} />{meta.opers[o]} <b>{r.lines[o].qty}</b>
    {r.lines[o].orig > r.lines[o].qty && <s className="mut">{r.lines[o].orig}</s>}</span>)}</span>
}

function RequestDetail({ meta, id, onClose }) {
  const toast = useToast()
  const [d, setD] = useState(null)
  useEffect(() => { api.get(`/zayavka/requests/${id}`).then(setD).catch((e) => toast(e.message, 'err')) }, [id, toast])
  const canFak = !(meta.needs_sign && !meta.sign_ok)
  return (
    <Modal wide title={`Zayavka №${id}`} icon={ClipboardList} onClose={onClose}>
      {!d ? <Spinner /> : (
        <>
          <div className="zv-req-info"><b>{d.district}</b> · <Lines meta={meta} r={d} /> · jami {d.qty} ta · <Badge tone={RQ_TONE[d.status]}>{d.status_name}</Badge>
            <div className="mut">Zayavka bergan: {d.created_name} ({d.created_by}), {dt(d.created_at)}{d.note && <> · «{d.note}»</>}</div>
            {d.issued_at && <div className="mut">Berib yuborgan: {d.giver_name || d.issued_by}, {dt(d.issued_at)} · faktura №{d.faktura_no}</div>}
            {d.signed && <div className="mut zv-green"><Signature size={13} /> Faktura imzolangan: {d.signed_name || d.signed_by}, {dt(d.signed_at)}</div>}
            {d.status === 'sign' && <div className="mut">Faktura imzolanishi kutilmoqda (zayavka bergan xodim yoki sadmin)</div>}
            {d.status === 'cancel' && <div className="mut">Bekor qilgan: {d.closed_by}, {dt(d.closed_at)}{d.close_reason && <> · «{d.close_reason}»</>}</div>}
            {(d.status === 'sign' || d.status === 'done') && <div className="zv-acts zv-mt">
              {canFak && <button className="btn ghost sm" onClick={() => openPdf(`/zayavka/requests/${d.id}/faktura`, toast)}><FileText size={14} />Faktura №{d.faktura_no}</button>}
              </div>}
          </div>
          {d.events.length > 0 && <ol className="zv-tl zv-mb">{d.events.slice().reverse().map((e) => (
            <li key={e.id}><span className="t">{dt(e.at)}</span><b>{e.action_name}</b>{e.note && <span className="nt">«{e.note}»</span>}<span className="u">{e.user}</span></li>))}</ol>}
          {!d.sims.length ? <Empty icon={Smartphone}>Hali SIM berilmagan</Empty> : (
            <div className="tbl-scroll"><table className="loss-tbl akt-tbl zv-tbl">
              <thead><tr><th>№</th><th>ICCID</th><th>Holat</th><th>Qurilma</th><th>O'rnatilgan</th></tr></thead>
              <tbody>{d.sims.map((s, i) => (
                <tr key={s.id}><td>{i + 1}</td><td className="l"><code>{s.iccid}</code><div className="zv-sub"><span className={`zv-dot ${s.oper}`} />{s.oper_name}</div></td>
                  <td className="l"><Badge tone={ST_TONE[s.status]}>{s.status_name}</Badge></td><td className="l">{s.device_no || ''}</td>
                  <td className="l">{s.status === 'installed' ? <>{dt(s.installed_at)} <small className="mut">· {s.installed_by}</small></> : ''}</td></tr>))}</tbody></table></div>)}
        </>)}
    </Modal>)
}

// zayavkalar statistikasi: kartochkalar (bekor qilinganlar hisobga olinmaydi)
function ReqStats({ stamp, onPick }) {
  const [d, setD] = useState(null)
  useEffect(() => { api.get('/zayavka/requests/stats').then(setD).catch(() => setD(null)) }, [stamp])
  if (!d) return null
  const ops = (o) => VOPS.map((k) => (
    <span key={k} className={`zv-st-op ${o[k] ? '' : 'z'}`}><i className={`zv-dot ${k}`} />{OP_SHORT[k]}<b>{f0(o[k])}</b></span>))
  return (
    <div className="zv-rstats">
      <button type="button" className="zv-rs zv-anim blue" onClick={() => onPick('')}>
        <i><Inbox size={22} /></i><div><small>Kelib tushgan zayavkalar</small><b>{f0(d.count)}</b>
          <em>yangi: {d.status.new} · imzo kutilmoqda: {d.status.sign} · yakunlangan: {d.status.done}{d.status.cancel ? ` · bekor: ${d.status.cancel}` : ''}</em></div></button>
      <div className="zv-rs zv-anim violet"><i><ClipboardList size={22} /></i><div><small>Jami so'ralgan SIM</small><b>{f0(d.need_all)}</b><div className="zv-st-ops">{ops(d.need)}</div></div></div>
      <button type="button" className="zv-rs zv-anim amber" onClick={() => onPick('new')}>
        <i><Hourglass size={22} /></i><div><small>Berilishi kerak (faol zayavkalar)</small><b>{f0(d.wait_all)}</b><div className="zv-st-ops">{ops(d.wait)}</div></div></button>
      <button type="button" className="zv-rs zv-anim green" onClick={() => onPick('sign')}>
        <i><Signature size={22} /></i><div><small>Imzo kutilmoqda</small><b>{f0(d.status.sign)}</b><em>berilgan SIM: {f0(d.given_all)}</em></div></button>
    </div>)
}

function Requests({ meta }) {
  const toast = useToast()
  const [flt, setFlt] = useState({ status: '', district_id: '', oper: '' })
  const [rows, setRows] = useState(null)
  const [modal, setModal] = useState(null)
  const load = useCallback(() => api.get(`/zayavka/requests${qs(flt)}`).then(setRows).catch((e) => toast(e.message, 'err')), [flt, toast])
  useEffect(() => { load() }, [load])
  const act = async (path, body, msg) => { try { await api.post(path, body); toast(msg); setModal(null); load() } catch (e) { toast(e.message, 'err') } }
  const dl = async () => { try { await download(`/zayavka/requests/download${qs(flt)}`, 'Zayavkalar.xlsx') } catch (e) { toast(e.message, 'err') } }
  const c = meta.can
  const canFak = !(meta.needs_sign && !meta.sign_ok)
  // imzolaydi: zayavka bergan xodim, shu tumanga biriktirilgan tuman xodimlari (ro'yxat ularga o'z tumanlari bilan keladi) yoki sadmin
  const canSign = (r) => r.status === 'sign' && (meta.is_super || meta.is_tuman || r.created_by === meta.me)
  const one = meta.restricted && meta.districts.length === 1
  const close = () => setModal(null)
  const done = () => { setModal(null); load() }
  return (
    <>
      {c.issue && <SetupWarn meta={meta} />}
      <ReqStats stamp={rows} onPick={(st) => setFlt({ ...flt, status: st })} />
      <div className="home-bar akt-bar zv-bar">
        <Sel label="Holat:" value={flt.status} onChange={(v) => setFlt({ ...flt, status: v })}>
          <option value="">Hammasi</option><option value="active">Faol (yangi va imzo kutilmoqda)</option>
          {Object.entries(meta.req_status).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Sel>
        {meta.districts.length > 1 && <Sel label="Tuman:" value={flt.district_id} onChange={(v) => setFlt({ ...flt, district_id: v })}>
          <option value="">Hammasi</option><DistrictOpts meta={meta} /></Sel>}
        <Sel label="Operator:" value={flt.oper} onChange={(v) => setFlt({ ...flt, oper: v })}><option value="">Hammasi</option><OperOpts meta={meta} /></Sel>
        <span className="grow" />
        {c.download && <button className="btn ghost sm" onClick={dl}><Download size={14} />Excel</button>}
        {c.request && <button className="btn primary sm" onClick={() => setModal({ t: 'new' })}><Plus size={14} />Yangi zayavka</button>}
      </div>
      <section className="card tcard">
        {!rows ? <Spinner /> : !rows.length ? <Empty icon={ClipboardList}>Zayavka yo'q</Empty> : (
          <div className="tbl-scroll"><table className="loss-tbl akt-tbl zv-tbl zv-reqs">
            <thead><tr><th>№</th>{!one && <th>Tuman</th>}{OPS.map((o) => <th key={o} className={`zv-op ${o}`}>{meta.opers[o]}</th>)}<th>Jami</th>
              <th>Holat</th><th>Faktura</th><th>Izoh</th><th>Zayavka bergan</th><th /></tr></thead>
            <tbody>{rows.map((r) => {
              const given = r.status === 'sign' || r.status === 'done'
              return (
                <tr key={r.id}>
                  <td>{r.id}</td>{!one && <td className="l">{r.district}</td>}
                  {OPS.map((o) => { const ln = r.lines[o]; return <td key={o}>{ln?.qty ? <b>{f0(ln.qty)}</b> : ''}{ln && ln.orig > ln.qty && <s className="mut zv-orig" title={`So'ralgan: ${ln.orig}`}>{ln.orig}</s>}</td> })}
                  <td><b>{f0(r.qty)}</b></td>
                  <td className="l"><Badge tone={RQ_TONE[r.status]}>{r.status_name}</Badge></td>
                  <td className="l">{r.faktura_no ? <span className="zv-fak">
                    {canFak ? <button className="cell-link" title="Fakturani ochish (PDF)" onClick={() => openPdf(`/zayavka/requests/${r.id}/faktura`, toast)}><FileText size={13} />№{r.faktura_no}</button> : <>№{r.faktura_no}</>}
                    {r.signed && <span className="zv-green zv-signed" title={`Imzoladi: ${r.signed_name || r.signed_by}, ${dt(r.signed_at)}`}><Lock size={12} />imzolangan</span>}</span> : ''}</td>
                  <td className="l zv-note" title={r.close_reason || r.note}>{r.note}{r.close_reason && <small className="mut"> · {r.close_reason}</small>}</td>
                  <td className="l zv-who" title={r.created_by}>{r.created_name}<small className="mut">{dt(r.created_at)}</small></td>
                  <td className="l zv-acts">
                    <button className="btn ghost sm" title="Ko'rish" onClick={() => setModal({ t: 'view', r })}><Eye size={14} /></button>
                    {r.status === 'new' && c.issue && <button className="btn primary sm" onClick={() => setModal({ t: 'issue', r })}><Send size={14} />Berish</button>}
                    {r.status === 'new' && c.issue && <button className="btn ghost sm" title="Sonini kamaytirish" onClick={() => setModal({ t: 'reduce', r })}><MinusCircle size={14} /></button>}
                    {r.status === 'new' && (c.issue || c.request) && <button className="btn ghost sm" onClick={() => setModal({ t: 'cancel', r })}><XCircle size={14} />Bekor</button>}
                    {given && c.issue && !meta.restricted && (r.status === 'sign' || meta.is_super) && <button className="btn ghost sm" title={r.status === 'done' ? "Imzolangan zayavkani bekor qilish (faqat sadmin)" : "Berilgan zayavkani bekor qilish (SIMlarni omborga qaytarish)"} onClick={() => setModal({ t: 'cancelg', r })}><XCircle size={14} /></button>}
                    {(r.status === 'new' || r.status === 'sign') && c.issue && !meta.restricted && <button className="btn ghost sm" title="Tumanni o'zgartirish" onClick={() => setModal({ t: 'move', r })}><Shuffle size={14} /></button>}
                    {canSign(r) && <button className="btn primary sm zv-signbtn" title="Fakturani imzolash" onClick={() => setModal({ t: 'sign', r })}><Signature size={14} />Imzolash</button>}
                    {given && r.signed && meta.is_super && <button className="btn ghost sm" title="Imzoni bekor qilish (qayta imzolash uchun)" onClick={() => setModal({ t: 'unsign', r })}><Eraser size={14} /></button>}
                  </td>
                </tr>)
            })}</tbody></table></div>)}
      </section>
      {modal?.t === 'new' && <NewRequest meta={meta} onClose={close} onDone={done} />}
      {modal?.t === 'issue' && <IssueModal meta={meta} req={modal.r} onClose={done} onDone={done} />}
      {modal?.t === 'reduce' && <ReduceModal meta={meta} req={modal.r} onClose={close} onDone={done} />}
      {modal?.t === 'sign' && <SignPad req={modal.r} onClose={close} onDone={done} />}
      {modal?.t === 'unsign' && <ReasonModal need danger title={`Faktura №${modal.r.faktura_no} imzosini bekor qilish`} okLabel="Imzoni bekor qilish"
        onClose={close} onOk={(v) => act(`/zayavka/requests/${modal.r.id}/unsign`, { reason: v }, 'Imzo bekor qilindi — fakturani qayta imzolash mumkin')} />}
      {modal?.t === 'cancelg' && <CancelGiven meta={meta} req={modal.r} onClose={close} onDone={done} />}
      {modal?.t === 'move' && <MoveRequest meta={meta} req={modal.r} onClose={close} onDone={done} />}
      {modal?.t === 'view' && <RequestDetail meta={meta} id={modal.r.id} onClose={close} />}
      {modal?.t === 'cancel' && <ReasonModal danger title={`Zayavka №${modal.r.id}ni bekor qilish`} okLabel="Bekor qilish"
        onClose={close} onOk={(v) => act(`/zayavka/requests/${modal.r.id}/cancel`, { reason: v }, 'Zayavka bekor qilindi')} />}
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

function HistoryModal({ iccid, meta, onClose }) {
  const toast = useToast()
  const [d, setD] = useState(null)
  useEffect(() => { api.get(`/zayavka/search${qs({ q: iccid })}`).then(setD).catch((e) => toast(e.message, 'err')) }, [iccid, toast])
  const s = d?.items.find((x) => x.iccid === iccid)
  return <Modal wide title={`SIM ${iccid}`} icon={History} onClose={onClose}>{!d ? <Spinner /> : s ? <SimCard s={s} meta={meta} /> : <Empty icon={Smartphone}>Topilmadi</Empty>}</Modal>
}

function Sims({ meta, initial }) {
  const toast = useToast()
  const EMPTY = { status: '', district_id: '', oper: '', q: '', age: '', in_from: '', in_to: '', cas: '' }
  const [flt, setFlt] = useState({ ...EMPTY, ...initial })
  const dq = useDebounced(flt.q, 400)
  const [page, setPage] = useState(1)
  const [d, setD] = useState(null)
  const [modal, setModal] = useState(null)
  const params = useMemo(() => ({ ...flt, q: digits(dq) }), [flt, dq])
  const load = useCallback(() => api.get(`/zayavka/sims${qs({ ...params, page, size: 100 })}`).then(setD).catch((e) => toast(e.message, 'err')), [params, page, toast])
  useEffect(() => { load() }, [load])
  useEffect(() => { setPage(1) }, [params])
  const act = async (path, body, msg) => { try { await api.post(path, body); toast(msg); setModal(null); load() } catch (e) { toast(e.message, 'err') } }
  const dead = (d?.items || []).filter((x) => x.status === 'blocked' || x.status === 'lost')
  const del = async (s, note = '') => { try { await api.del(`/zayavka/sims/${s.id}${qs({ note })}`); toast("O'chirildi"); setModal(null); load() } catch (e) { toast(e.message, 'err') } }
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
        <Sel label="CAS:" value={flt.cas} onChange={(v) => setFlt({ ...flt, cas: v })}><CasOpts /></Sel>
        <label><Search size={14} /><input value={flt.q} onChange={(e) => setFlt({ ...flt, q: e.target.value })} placeholder="ICCID yoki qurilma" inputMode="numeric" /></label>
        <label className="zv-dates" title="Omborga kirim qilingan sana (dan — gacha)">Kirim sanasi:<input type="date" value={flt.in_from} onChange={(e) => setFlt({ ...flt, in_from: e.target.value })} />
          <span>—</span><input type="date" value={flt.in_to} onChange={(e) => setFlt({ ...flt, in_to: e.target.value })} /></label>
        {Object.values(flt).some(Boolean) && <button className="btn ghost sm" onClick={() => setFlt(EMPTY)}><X size={14} />Tozalash</button>}
        <span className="grow" />
        {c.download && <button className="btn ghost sm" onClick={dl}><Download size={14} />Excel</button>}
        {c.download && <button className="btn ghost sm" onClick={dlh}><History size={14} />Tarix (Excel)</button>}
        {c.confirm && dead.length > 1 && <button className="btn ghost sm zv-react" title="Shu sahifadagi bloklangan / yo'qolgan SIMlarni qayta faollashtirish" onClick={() => setModal({ t: 'react', ids: dead.map((x) => x.id) })}><Power size={14} />Faollashtirish ({dead.length})</button>}
      </div>
      <section className="card tcard">
        {!d ? <Spinner /> : !d.total ? <Empty icon={Smartphone}>SIM karta topilmadi</Empty> : (
          <>
            <div className="tbl-scroll"><table className="loss-tbl akt-tbl zv-tbl">
              <thead><tr><th>ICCID (shtrix-kod) / kirim</th><th>Holat</th>{!one && <th>Tuman</th>}<th>Qurilma va CAS holati</th><th>Berilgan / o'rnatilgan</th><th>Amallar</th></tr></thead>
              <tbody>{d.items.map((s) => {
                const free = !s.report_kind
                return (
                  <tr key={s.id} className={s.report_kind ? 'zv-pend' : ''}>
                    <td className="l zv-c-id"><button type="button" className="cell-link" title="Tarixni ko'rish" onClick={() => setModal({ t: 'hist', s })}><code>{s.iccid}</code></button>
                      <div className="zv-sub"><span className={`zv-dot ${s.oper}`} />{s.oper_name}
                        {s.received_at && <small className="mut" title={`Omborga kirim: ${s.receipt_doc}${s.received_by ? ` · ${s.received_by}` : ''}`}> · kirim {dt(s.received_at)}</small>}</div></td>
                    <td className="l zv-c-st"><Badge tone={ST_TONE[s.status]}>{s.status_name}</Badge>
                      {s.days != null && <small className={`zv-days ${s.days > 30 ? 'zv-red' : ''}`}>{s.days} kun</small>}
                      {s.report_kind && <div className="zv-rep"><CircleAlert size={13} />{meta.status[s.report_kind]} — tasdiq kutilmoqda<small className="mut"> ({s.report_by}, {dt(s.report_at)}{s.report_note && `: ${s.report_note}`})</small></div>}</td>
                    {!one && <td className="l">{s.district}</td>}
                    <td className="l zc-td">{s.device_no ? <b className="zv-devno">{s.device_no}</b> : s.last_device ? <small className="mut">oxirgi: {s.last_device}</small> : ''}
                      <CasCell s={s} meta={meta} /></td>
                    <td className="l zv-when">{s.issued_at && <div><small className="mut">Berildi:</small> {dt(s.issued_at)}<small className="mut"> · {s.issued_by}</small></div>}
                      {s.status === 'installed' && <div><small className="mut">O'rnatildi:</small> {dt(s.installed_at)}<small className="mut"> · {s.installed_by}</small></div>}</td>
                    <td className="l zv-acts zv-acts1">
                      {c.install && free && s.status === 'issued' && <button className="btn primary sm" onClick={() => setModal({ t: 'install', s })}><Wrench size={14} />O'rnatish</button>}
                      {c.install && free && s.status === 'installed' && <button className="btn ghost sm" title="Boshqa qurilmaga ko'chirish" onClick={() => setModal({ t: 'install', s })}><ArrowRightLeft size={14} /></button>}
                      {c.install && free && s.status === 'installed' && <button className="btn ghost sm" title="Demontaj (qurilmadan olish)" onClick={() => setModal({ t: 'uninstall', s })}><Unplug size={14} /></button>}
                      {c.install && free && (s.status === 'issued' || s.status === 'installed') && <button className="btn ghost sm" title="Buzilgan / yo'qolgan" onClick={() => setModal({ t: 'report', s })}><CircleAlert size={14} /></button>}
                      {c.install && s.report_kind && <button className="btn ghost sm" title="Xabarni qaytarib olish" onClick={() => act(`/zayavka/sims/${s.id}/unreport`, {}, 'Xabar qaytarib olindi')}><Undo2 size={14} /></button>}
                      {c.confirm && s.report_kind && <button className="btn primary sm" onClick={() => setModal({ t: 'confirm', s })}><ShieldCheck size={14} />Tasdiqlash</button>}
                      {c.confirm && s.report_kind && <button className="btn ghost sm" onClick={() => setModal({ t: 'reject', s })}>Rad etish</button>}
                      {c.issue && free && s.status === 'issued' && <button className="btn ghost sm" title="Omborga qaytarib olish" onClick={() => setModal({ t: 'return', s })}><Warehouse size={14} /></button>}
                      {c.confirm && !['lost', 'blocked', 'deleted'].includes(s.status) && <button className="btn ghost sm" title="Bloklash" onClick={() => setModal({ t: 'block', s })}><Ban size={14} /></button>}
                      {c.confirm && ['lost', 'blocked'].includes(s.status) && <button className="btn ghost sm zv-react" title={s.status === 'lost' ? 'Topildi — qayta faollashtirish' : 'Qayta faollashtirish'} onClick={() => setModal({ t: 'react', ids: [s.id], s })}><Power size={14} />Faollashtirish</button>}
                      {meta.is_super && s.status === 'stock' && <button className="btn ghost sm" title={s.issued_at ? "Ombordan o'chirish (tarixi saqlanadi)" : "Xato kiritilgan — o'chirish"} onClick={() => setModal({ t: s.issued_at ? 'delh' : 'del', s })}><Trash2 size={14} /></button>}
                    </td>
                  </tr>)
              })}</tbody></table></div>
            <div className="zv-foot"><small className="hint">Jami: {f0(d.total)}</small><Pager page={page} size={d.size} total={d.total} onPage={setPage} /></div>
          </>)}
      </section>
      {modal?.t === 'react' && <ReasonModal title={modal.s ? `Qayta faollashtirish: ${modal.s.iccid}` : `${modal.ids.length} ta SIMni qayta faollashtirish`} okLabel="Faollashtirish" onClose={() => setModal(null)}
        onOk={(v) => act('/zayavka/sims/reactivate', { ids: modal.ids, note: v }, modal.ids.length > 1 ? `${modal.ids.length} ta SIM qayta faollashtirildi` : 'SIM qayta faollashtirildi')} />}
      {modal?.t === 'hist' && <HistoryModal iccid={modal.s.iccid} meta={meta} onClose={() => setModal(null)} />}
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
      {modal?.t === 'delh' && <ReasonModal danger need title={`Ombordan o'chirish: ${modal.s.iccid}`} okLabel="O'chirish" onClose={() => setModal(null)}
        onOk={(v) => del(modal.s, v)} />}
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
  const [lst, setLst] = useState(null)
  const [rows, setRows] = useState(null)
  const [sum, setSum] = useState(null)
  const load = useCallback(() => {
    api.get('/zayavka/receipts').then(setRows).catch((e) => toast(e.message, 'err'))
    api.get('/zayavka/stock/summary').then(setSum).catch(() => {})
  }, [toast])
  useEffect(() => { load() }, [load])
  const total = sum ? OPS.reduce((a, o) => a + sum[o], 0) : 0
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
      <div className="zv-kpis zv-stockk">
        <div className="zv-kpi blue"><small>Omborda jami</small><b>{sum ? f0(total) : '…'}</b><em>berilishi mumkin bo'lgan SIMlar</em></div>
        {OPS.map((o) => <div key={o} className={`zv-kpi op ${o} ${sum && !sum[o] ? 'zero' : ''}`}><small><i className={`zv-dot ${o}`} />{meta.opers[o]}</small>
          <b>{sum ? f0(sum[o]) : '…'}</b><em>{sum && !sum[o] ? 'omborda qolmagan' : 'omborda qolgan'}</em></div>)}
      </div>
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
            <thead><tr><th>№</th><th>Operator</th><th>Hujjat</th><th>Soni</th><th>Omborda qolgan</th><th>Izoh</th><th>Kiritgan</th><th /></tr></thead>
            <tbody>{rows.map((r) => (
              <tr key={r.id}><td>{r.id}</td><td className="l"><span className={`zv-dot ${r.oper}`} />{r.oper_name}</td>
                <td className="l">{r.doc_no}{r.doc_date && <small className="mut"> · {r.doc_date.split('-').reverse().join('.')}</small>}</td>
                <td>{f0(r.qty)}</td><td>{f0(r.in_stock)}</td><td className="l zv-note">{r.note}</td>
                <td className="l">{r.created_by}<small className="mut"> · {dt(r.created_at)}</small></td>
                <td><button className="btn ghost sm" title="Shu kirimdagi SIMlar ro'yxati" onClick={() => setLst(r)}><ListOrdered size={14} />SIMlar</button></td></tr>))}</tbody></table></div>)}
        {lst && <SimListModal meta={meta} params={{ receipt_id: lst.id }} title={`Kirim №${lst.id} — ${lst.oper_name}${lst.doc_no ? `, ${lst.doc_no}` : ''} (${dt(lst.created_at)})`} onClose={() => setLst(null)} />}
      </section>
    </>)
}

// ---------------------------------------------------------------- qidiruv
function SimCard({ s, meta }) {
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
      {meta && <CasBox s={s} meta={meta} />}
      <ol className="zv-tl">{s.events.slice().reverse().map((e) => (
        <li key={e.id}><span className="t">{dt(e.at)}</span><b>{e.action_name}</b>
          <span className="mut">{[e.district, e.device_no && `qurilma ${e.device_no}`, e.request_id && `zayavka №${e.request_id}`].filter(Boolean).join(' · ')}</span>
          {e.note && <span className="nt">«{e.note}»</span>}<span className="u">{e.user}</span></li>))}</ol>
    </div>)
}

function SearchPage({ meta }) {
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
      {d && (!d.items.length ? <div className="card pad"><Empty icon={Search}>«{d.q}» bo'yicha SIM karta topilmadi</Empty>
        {d.cas_device ? <CasBox dev={d.cas_device} meta={meta} /> : d.q.length === 12 && d.cas_both && <div className="alert warn zc-al"><CircleAlert size={15} />{d.q} qurilmasi CAS fayllarida yo'q (CAS dasturiga kiritilmagan)</div>}</div>
        : d.items.map((s) => <section key={s.id} className="card pad"><SimCard s={s} meta={meta} /></section>))}
    </>)
}

// ---------------------------------------------------------------- sozlamalar (faktura)
const SET_FIELDS = [
  ['supplier', "Ta'minotchi (tashkilot nomi)", 150], ['dept', "Bo'lim nomi (ta'minotchi ostida)", 300],
  ['head_post', 'Rahbar lavozimi', 200], ['head_name', 'Rahbar F.I.Sh.', 120],
  ['receiver_suffix', "Qabul qiluvchi: «{tuman} ...» qo'shimchasi", 30], ['purpose', 'Qabul qiluvchi ostidagi matn (maqsad)', 200],
]

// Arxivni tozalash (faqat sadmin): avval bazaning zaxira nusxasi, keyin zayavkalar/fakturalar/SIMlar/kirimlar/tarix o'chadi
const CLEAR_WORD = 'TOZALASH'
function ArchiveClear({ onDone }) {
  const toast = useToast()
  const [open, setOpen] = useState(false)
  const [w, setW] = useState('')
  const [busy, setBusy] = useState(false)
  const run = async () => {
    setBusy(true)
    try {
      const r = await api.post('/zayavka/archive/clear', { confirm: w })
      const x = r.deleted
      toast(`Arxiv tozalandi: ${x.zayavka} ta zayavka, ${x.sim} ta SIM, ${x.kirim} ta kirim. Zaxira: ${r.backup}`)
      setOpen(false); setW(''); onDone?.(r.settings)
    } catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  return (
    <section className="card pad zv-danger">
      <h3 className="akt-h3"><Trash2 size={18} />Arxivni tozalash</h3>
      <p className="zv-danger-t">Bo'limni noldan boshlash uchun: <b>barcha zayavkalar, hisob varaq fakturalar (imzolari bilan), SIM kartalar (ombordagilar ham),
        kirimlar va tarix</b> o'chiriladi, faktura raqamlash <b>1</b> dan boshlanadi. Sozlamalar va xodimlar imzo rasmlari saqlanadi.
        Tozalashdan oldin bazaning zaxira nusxasi avtomatik olinadi.</p>
      <button className="btn danger" onClick={() => setOpen(true)}><Trash2 size={16} />Arxivni tozalash</button>
      {open && <Modal title="Arxivni tozalash" icon={ShieldAlert} onClose={() => !busy && setOpen(false)}
        footer={<><button className="btn ghost" disabled={busy} onClick={() => setOpen(false)}>Qaytish</button>
          <button className="btn danger" disabled={busy || w.trim().toUpperCase() !== CLEAR_WORD} onClick={run}><Trash2 size={16} />{busy ? 'Zaxira olinmoqda…' : "O'chirish"}</button></>}>
        <div className="alert warn"><CircleAlert size={18} /><div>Bu amalni ortga qaytarib bo'lmaydi (faqat zaxira nusxadan tiklash mumkin).
          Tasdiqlash uchun quyiga <b>{CLEAR_WORD}</b> so'zini yozing.</div></div>
        <label className="field"><span>Tasdiqlash so'zi</span><input autoFocus value={w} onChange={(e) => setW(e.target.value)} placeholder={CLEAR_WORD} /></label>
      </Modal>}
    </section>)
}

function ZvSettings({ meta }) {
  const toast = useToast()
  const [d, setD] = useState(null)
  const [f, setF] = useState(null)
  const [busy, setBusy] = useState(false)
  const load = useCallback(() => api.get('/zayavka/settings').then((x) => { setD(x); setF(x) }).catch((e) => toast(e.message, 'err')), [toast])
  useEffect(() => { load() }, [load])
  if (!f) return <Spinner />
  const save = async () => {
    setBusy(true)
    try { const x = await api.put('/zayavka/settings', Object.fromEntries([...SET_FIELDS.map(([k]) => [k, f[k]]), ['footer', f.footer], ['start_no', f.start_no]])); setD(x); setF(x); toast('Sozlamalar saqlandi') }
    catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  const sample = () => openFile('/zayavka/settings/sample').catch((e) => toast(e.message, 'err'))
  return (
    <div className="zv-set">
      <section className="card pad">
        <h3 className="akt-h3"><FileText size={18} />Hisob varaq faktura matnlari</h3>
        <div className="zv-grid2">{SET_FIELDS.map(([k, t, n]) => (
          <label key={k} className="field"><span>{t}</span><input value={f[k]} maxLength={n} onChange={(e) => setF({ ...f, [k]: e.target.value })} /></label>))}</div>
        <label className="field"><span>Pastki ogohlantirish matni</span><textarea rows={3} maxLength={1500} value={f.footer} onChange={(e) => setF({ ...f, footer: e.target.value })} /></label>
        <div className="zv-grid2">
          <label className="field"><span>Faktura raqami shu sondan boshlansin</span><input type="number" min={1} value={f.start_no} onChange={(e) => setF({ ...f, start_no: e.target.value })} />
            <small className="hint">Keyingi faktura: <b>№{d.next_no}</b>{d.last_no > 0 && <> (oxirgisi №{d.last_no})</>}. Raqam har berishda avtomatik o'sib boradi; bu son oxirgi raqamdan katta bo'lsa, shundan davom etadi.</small></label>
        </div>
        <div className="zv-foot"><button className="btn ghost" onClick={sample}><Eye size={16} />Namuna faktura (PDF)</button><span className="grow" />
          <button className="btn primary" disabled={busy} onClick={save}><CheckCircle2 size={16} />Saqlash</button></div>
      </section>
      <section className="card pad">
        <h3 className="akt-h3"><PenLine size={18} />Rahbar imzosi</h3>
        <SignBox path="/zayavka/settings/head-sign" title={f.head_name || 'Rahbar'} onChange={load} />
        <small className="hint">Berib yuboruvchining imzosi uning profilidan (Mening profilim → Imzo yoki Xodimlar → xodim) olinadi; olib ketuvchi («Oldim») —
          fakturani ekranda imzolagan xodimning (zayavka bergan login yoki sadmin) imzosi, F.I.Sh. va telefoni.</small>
      </section>
      {meta.is_super && <ArchiveClear onDone={(x) => { if (x) { setD(x); setF(x) } }} />}
    </div>)
}

// Bo'lim ichidagi tablar (?t=...): «Zayavkalar svodi» — Svod | Statistika, «SIM kartalar» — SIM kartalar | Qidiruv | CAS tekshiruvi
const SUBTABS = {
  svod: [{ k: 'svod', label: 'Svod', icon: LayoutDashboard }, { k: 'statistika', label: 'Statistika', icon: BarChart3 }],
  sim: [{ k: 'sim', label: 'SIM kartalar', icon: Smartphone }, { k: 'qidiruv', label: 'Qidiruv', icon: Search }, { k: 'cas', label: 'CAS tekshiruvi', icon: RadioTower }],
}

function SubTabs({ tabs, cur, onPick }) {
  return (
    <div className="tabs" role="tablist">
      {tabs.map((x) => <button key={x.k} role="tab" aria-selected={x.k === cur} className={`tab ${x.k === cur ? 'on' : ''}`} onClick={() => onPick(x.k)}><x.icon size={18} /><span>{x.label}</span></button>)}
      <i className="tab-glow" style={{ '--i': tabs.findIndex((x) => x.k === cur), '--n': tabs.length }} />
    </div>)
}

// Boshqaruv → Sozlamalar → «Zayavkalar (faktura)» tabi
export function ZvSettingsPage() {
  const { meta, err } = useMeta()
  if (err) return <div className="card pad"><Empty icon={Database}>{err}</Empty></div>
  if (!meta) return <Spinner />
  return <div className="loss akt zv"><ZvSettings meta={meta} /></div>
}

// ---------------------------------------------------------------- sahifa
export default function Zayavka({ section }) {
  const { can } = useAuth()
  const { meta, err } = useMeta()
  const [sp, setSp] = useSearchParams()
  const subs = SUBTABS[section]
  const sub = subs ? (subs.find((x) => x.k === sp.get('t')) || subs[0]).k : section
  const view = section === 'svod' ? (sub === 'statistika' ? 'statistika' : 'svod') : sub
  const S = SECTIONS[section === 'sim' ? sub : section] || SECTIONS.svod
  const pick = (k) => setSp(k === subs[0].k ? {} : { t: k }, { replace: true })
  if (err) return <div className="card pad"><Empty icon={Database}>{err}</Empty></div>
  if (!meta) return <Spinner />
  return (
    <div className="loss akt zv">
      <div className="card head-card"><i className="loss-ic akt-ic"><S.icon size={26} /></i><div className="titles"><h2 className="ttl">{S.title}</h2><p className="sub">{S.sub}</p></div></div>
      {meta.restricted && <div className="alert info op-scope"><MapPinned size={16} />Sizga biriktirilgan tuman: <b>{meta.districts.map((d) => d.name).join(', ') || "hech qaysi tuman biriktirilmagan"}</b></div>}
      {subs && <SubTabs tabs={subs} cur={sub} onPick={pick} />}
      {view === 'svod' && <Svod meta={meta} />}
      {view === 'statistika' && <ZvStats meta={meta} />}
      {view === 'royxat' && <Requests meta={meta} />}
      {view === 'sim' && <Sims meta={meta} initial={{}} />}
      {view === 'ombor' && (can('zv.stock') ? <Stock meta={meta} /> : <div className="card pad denied">Bu sahifaga kirish uchun ruxsat berilmagan.</div>)}
      {view === 'qidiruv' && <SearchPage meta={meta} />}
      {view === 'cas' && <CasPage meta={meta} ListModal={SimListModal} />}
    </div>)
}
