import { useCallback, useEffect, useRef, useState } from 'react'
import { Eye, Download, UploadCloud, FileArchive, CheckCircle2, XCircle, Clock, Loader2, AlertTriangle, CalendarDays, X, Rocket, Server, Globe2, FileText, Trash2, FileBarChart2, MapPinned } from 'lucide-react'
import { api, download, openFile, uploadForm } from '../api'
import { useAuth } from '../auth'
import { Confirm, useToast } from '../ui'
import { dmy, dt, num } from '../fmt'
import GenPanel from './GenPanel'

const dateFromName = (n = '') => {
  const m = n.match(/(\d{2})-(\d{2})-(\d{4})/)
  return m ? `${m[3]}-${m[2]}-${m[1]}` : ''
}

function Drop({ label, hint, file, onFile, icon: Icon, accept = '.gz,.csv', multiple = false }) {
  const ref = useRef(null)
  const [over, setOver] = useState(false)
  return (
    <div className={`drop ${over ? 'over' : ''} ${file ? 'has' : ''}`}
      onClick={() => ref.current.click()}
      onDragOver={(e) => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)}
      onDrop={(e) => { e.preventDefault(); setOver(false); const fs = [...e.dataTransfer.files]; fs.length && onFile(multiple ? fs : fs[0]) }}>
      <input ref={ref} type="file" accept={accept} multiple={multiple} hidden onChange={(e) => { const fs = [...e.target.files]; fs.length && onFile(multiple ? fs : fs[0]); e.target.value = '' }} />
      <div className="drop-ic"><Icon size={30} /></div>
      <b>{label}</b>
      {file ? (<><span className="fname"><FileArchive size={15} />{file.name}</span><small>{file.size != null ? `${(file.size / 1048576).toFixed(1)} MB` : file.note}</small>
        <button className="icon-btn x" onClick={(e) => { e.stopPropagation(); onFile(null) }} title="Olib tashlash"><X size={16} /></button></>)
        : <small>{hint}</small>}
    </div>
  )
}

const PART = /^(.*?)\.part(\d+)-of-(\d+)(\.csv(?:\.gz)?)$/i
// Fayllar ro'yxati -> { name, size, note, error } (generator qismlari bo'lsa to'liqligini tekshiradi)
function group(files) {
  if (!files || !files.length) return null
  const mb = (files.reduce((a, f) => a + f.size, 0) / 1048576).toFixed(1)
  if (files.length === 1) {
    const m = files[0].name.match(PART)
    const err = m && +m[3] > 1 ? `${m[3]} qismdan faqat bittasi tanlangan — hammasini birga tanlang` : ''
    return { name: files[0].name, size: files[0].size, error: err }
  }
  const ms = files.map((f) => f.name.match(PART))
  if (ms.some((m) => !m)) return { name: `${files.length} ta fayl`, size: null, note: `${mb} MB`, error: "Bir nechta fayl faqat generator qismlari bo'lsa qabul qilinadi (…part001-of-008)" }
  const total = +ms[0][3]
  if (ms.some((m) => m[1] !== ms[0][1] || +m[3] !== total)) return { name: `${files.length} ta fayl`, size: null, note: `${mb} MB`, error: 'Turli fayllarning qismlari aralashib ketgan' }
  const have = new Set(ms.map((m) => +m[2]))
  const miss = []; for (let i = 1; i <= total; i++) if (!have.has(i)) miss.push(String(i).padStart(3, '0'))
  return { name: `${ms[0][1]}${ms[0][4]} — ${files.length}/${total} qism`, size: null, note: `${mb} MB`, error: miss.length ? `Yetishmayotgan qism: ${miss.join(', ')}` : '' }
}

const STATUS = {
  queued: { t: 'Navbatda', c: 'amber', i: Clock },
  running: { t: 'Bajarilmoqda', c: 'blue', i: Loader2 },
  done: { t: 'Tayyor', c: 'green', i: CheckCircle2 },
  error: { t: 'Xatolik', c: 'red', i: XCircle },
}

function JobTable({ jobs, onDelete }) {
  return (
    <div className="card tcard"><div className="tbl-scroll"><table className="list jobs-table">
      <thead><tr><th>Holat</th><th>№</th><th>Sana</th><th>Fayllar</th><th>Natija</th><th>Yuklagan</th><th /></tr></thead>
      <tbody>{jobs.map((j) => {
        const S = STATUS[j.status]
        const active = j.status === 'queued' || j.status === 'running'
        const st = j.stats || {}
        return (
          <tr key={j.id} className={`job-row ${j.status}`}>
            <td><span className={`tag ${S.c}`}><S.i size={14} className={j.status === 'running' ? 'spin' : ''} />{S.t}</span></td>
            <td className="b">#{j.id}</td>
            <td className="nowrap-d">{dmy(j.snap_date)}</td>
            <td className="job-files-c mut">{[j.area_name, j.details_name].filter(Boolean).map((n, i) => <div key={i}>{n}</div>)}
              {active && <><div className={`progress st-${j.status}`}><div className="bar" style={{ width: `${Math.max(j.progress, j.status === 'queued' ? 4 : 0)}%` }} /><span>{j.status === 'queued' ? 'Navbat kutilmoqda' : `${Math.round(j.progress)}%`}</span></div><div className="stage">{j.stage}</div></>}
              {j.status === 'error' && <div className="job-err"><AlertTriangle size={15} />{j.message}</div>}</td>
            <td className="job-stats">{j.status === 'done' && j.stats ? <>
              {st.area_rows != null && <span>TP: <b>{num(st.area_rows)}</b></span>}
              {st.meters != null && <span>Hisoblagich: <b>{num(st.meters)}</b></span>}
              {st.new_brigades > 0 && <span>Yangi brigada: <b>{st.new_brigades}</b></span>}
              {st.tp_removed > 0 && <span>O'chirilgan TP: <b>{num(st.tp_removed)}</b></span>}
              {st.meters_removed > 0 && <span>O'chirilgan hisoblagich: <b>{num(st.meters_removed)}</b></span>}
              {st.meters_without_tp > 0 && <span className="warn">TP topilmagan: <b>{num(st.meters_without_tp)}</b></span>}</> : <span className="mut">—</span>}</td>
            <td className="mut nowrap-d">{dt(j.created_at)}<div>{j.created_by}</div></td>
            <td className="acts">{onDelete && j.status !== 'running' && <button className="icon-btn danger" title="Yuklashni o'chirish" onClick={() => onDelete(j)}><Trash2 size={16} /></button>}</td>
          </tr>)})}</tbody>
    </table></div></div>
  )
}

// Qashqadaryo, Respublika va AG PDF'larini yuklash (hammasi bir xil jarayon)
const PDF_KINDS = {
  resp: { base: '/republic', icon: Globe2, label: 'Dinamika', noun: 'respublika', unit: 'jadval', col: 'Jadvallar', perm: 'republic.original',
    hint: 'Qashqadaryo_HETK_dynamic-01.11.2026--20.11.2026.pdf — oy boshidan oxirgi sanagacha',
    info: "PDF ichidagi viloyat «Жами» qatori va sana avtomatik o'qiladi. Har bir sana uchun bitta fayl saqlanadi; shu sana qayta yuklansa — yangilanadi. Kunma-kun solishtirish uchun har kuni yangi PDF yuklang." },
  nation: { base: '/nation', icon: Globe2, label: 'R-Dinamika', noun: 'respublika', unit: 'viloyat', col: 'Jadvallar', perm: 'nation.original',
    hint: 'R-Dynamic_01.11.2026--27.11.2026.pdf — oy boshidan oxirgi sanagacha (barcha viloyatlar)',
    info: "PDF ichidagi «Жами» va 14 viloyat qatori hamda sana avtomatik o'qiladi (1, 2, 3, 4, 6, 7 va 9-sahifalar; diagramma va SmartApp sahifalari o'tkazib yuboriladi). Har bir sana uchun bitta fayl saqlanadi; shu sana qayta yuklansa — yangilanadi. Kunma-kun solishtirish uchun har kuni yangi PDF yuklang." },
  ag: { base: '/ag', icon: FileBarChart2, label: 'Respublika AG', noun: 'AG', unit: 'hudud', col: 'Hududlar', perm: 'ag.original',
    hint: 'AG19-Dynamic_20.02.2023--01.12.2026.pdf — boshlang\'ich sanadan oxirgi sanagacha (barcha HETK)',
    info: "PDF ichidagi «Farq: 20.02.2023 - 17.11.2026» sanasi va barcha hududlar qatori avtomatik o'qiladi. Har bir sana uchun bitta fayl saqlanadi; shu sana qayta yuklansa — yangilanadi. Kunma-kun solishtirish uchun har kuni yangi PDF yuklang." },
  agq: { base: '/agq', icon: MapPinned, label: 'Qashqadaryo AG', noun: 'AG', unit: 'tuman', col: 'Tumanlar', perm: 'agq.original',
    hint: 'Qashqadaryo_HETK_AG19-20.02.2023--01.12.2026.pdf — boshlang\'ich sanadan oxirgi sanagacha (tumanlar kesimida)',
    info: "PDF ichidagi «Farq: 20.02.2023 - 01.12.2026» sanasi va Qashqadaryo HETK tumanlari qatori (oxirgi «Billingda откл.Status» ustuni bilan) avtomatik o'qiladi. Har bir sana uchun bitta fayl saqlanadi; shu sana qayta yuklansa — yangilanadi. Kunma-kun solishtirish uchun har kuni yangi PDF yuklang." },
}

export function PdfUpload({ kind, extra = null, col = false }) {
  const K = PDF_KINDS[kind]
  const toast = useToast()
  const { can } = useAuth()
  const [file, setFile] = useState(null)
  const [sending, setSending] = useState(null)      // 1-bosqich: serverga yuklash, 0..1
  const [list, setList] = useState(null)
  const [jobs, setJobs] = useState([])
  const [alive, setAlive] = useState(true)
  const [ask, setAsk] = useState(null)
  const seen = useRef(new Set())
  const first = useRef(true)
  const load = useCallback(() => api.get(K.base).then(setList).catch(() => setList([])), [K.base])
  const poll = useCallback(async () => {
    try {
      const r = await api.get(`${K.base}/jobs`)
      setJobs(r.items); setAlive(r.worker_alive)
      let fresh = false
      r.items.forEach((j) => {
        if (j.status === 'done' && !seen.current.has(j.id)) {
          if (!first.current) { fresh = true; toast(`Yuklandi: ${dmy(j.end)} (${j.pages} ta ${K.unit})${j.replaced ? ' — oldingisi yangilandi' : ''}`) }
          seen.current.add(j.id)
        }
      })
      first.current = false
      if (fresh) load()
    } catch { /* */ }
  }, [K.base, K.unit, load, toast])
  useEffect(() => { load() }, [load])
  const active = jobs.some((j) => j.status === 'queued' || j.status === 'running')
  useEffect(() => {
    poll()
    const id = setInterval(poll, active ? 1200 : 6000)
    return () => clearInterval(id)
  }, [poll, active])
  const go = async () => {
    const f = new FormData(); f.append('file', file); setSending(0)
    try {
      await uploadForm(`${K.base}/upload/start`, f, setSending)
      toast("Fayl serverga yuklandi. PDF'ni o'qish orqa fonda davom etadi — sahifani yopsangiz ham bo'ladi")
      setFile(null); poll()
    } catch (e) { toast(e.message, 'err') } finally { setSending(null) }
  }
  const del = async () => { const r = ask; setAsk(null); try { await api.del(`${K.base}/${r.id}`); toast(`${dmy(r.end)} o'chirildi`); load() } catch (e) { toast(e.message, 'err') } }
  const dismiss = (j) => api.del(`${K.base}/jobs/${j.id}`).then(poll).catch((e) => toast(e.message, 'err'))
  const view = (r) => openFile(`${K.base}/${r.id}/file?inline=1`).catch((e) => toast(e.message, 'err'))
  const dl = (r) => download(`${K.base}/${r.id}/file`, r.filename).catch((e) => toast(e.message, 'err'))
  const pending = jobs.filter((j) => j.status !== 'done')
  const empty = (!list || list.length === 0) && pending.length === 0 && sending === null
  const dates = (<>
    <h3 className="sec-title">Yuklangan sanalar</h3>
    {empty ? <div className="card pad mut">Hali {K.noun} PDF'i yuklanmagan.</div> : (
      <div className="card tcard"><div className="tbl-scroll"><table className="list jobs-table"><thead><tr><th>Holat</th><th>Sana</th><th>Davr</th><th>Fayl</th><th>{K.col}</th><th>Yuklagan</th><th /></tr></thead>
        <tbody>
          {sending !== null && <tr className="job-row running"><td><span className="tag blue"><Loader2 size={14} className="spin" />Yuklanmoqda</span></td><td className="mut">—</td><td className="mut">—</td>
            <td className="job-files-c mut"><div>{file?.name}</div><div className="progress st-running"><div className="bar" style={{ width: `${Math.max(sending * 100, 3)}%` }} /><span>{Math.round(sending * 100)}%</span></div><div className="stage">1/2 — fayl serverga yuklanmoqda</div></td>
            <td className="mut">—</td><td className="mut">—</td><td /></tr>}
          {pending.map((j) => {
            const S = STATUS[j.status]
            const run = j.status === 'queued' || j.status === 'running'
            return (<tr key={`j${j.id}`} className={`job-row ${j.status}`}>
              <td><span className={`tag ${S.c}`}><S.i size={14} className={j.status === 'running' ? 'spin' : ''} />{j.status === 'running' ? "PDF o'qilmoqda" : S.t}</span></td>
              <td className="mut">—</td><td className="mut">—</td>
              <td className="job-files-c mut"><div><FileText size={14} /> {j.filename}</div>
                {run && <><div className={`progress st-${j.status}`}><div className="bar" style={{ width: `${Math.max(j.progress, 4)}%` }} /><span>{j.status === 'queued' ? 'Navbat kutilmoqda' : `${Math.round(j.progress)}%`}</span></div><div className="stage">2/2 — {j.stage}</div></>}
                {j.status === 'error' && <div className="job-err"><AlertTriangle size={15} />{j.message}</div>}</td>
              <td className="mut">—</td><td className="mut nowrap-d">{dt(j.at)}<div>{j.by}</div></td>
              <td className="acts">{(j.status === 'error' || run) && <button className="icon-btn" title={run ? 'Bekor qilish' : 'Yopish'} onClick={() => dismiss(j)}><X size={16} /></button>}</td></tr>)
          })}
          {(list || []).map((r) => (<tr key={r.id} className="job-row done"><td><span className="tag green"><CheckCircle2 size={14} />Yuklandi</span></td>
            <td className="b">{dmy(r.end)}</td><td className="nowrap-d">{dmy(r.start)} – {dmy(r.end)}</td><td className="mut"><FileText size={14} /> {r.filename}</td><td>{r.pages}</td><td className="mut">{r.by} • {dt(r.at)}</td>
            <td className="acts">
              {can(K.perm) && r.has_file && <><button className="btn ghost sm" title="PDF'ni brauzerda ochish" onClick={() => view(r)}><Eye size={15} /><span>Ko'rish</span></button>
                <button className="btn ghost sm" title="PDF'ni yuklab olish" onClick={() => dl(r)}><Download size={15} /><span>Yuklab olish</span></button></>}
              {can(K.perm) && !r.has_file && <small className="mut">Fayl serverda yo'q</small>}
              {can('data.delete') && <button className="icon-btn danger" title="O'chirish" onClick={() => setAsk(r)}><Trash2 size={16} /></button>}</td></tr>))}
        </tbody></table></div></div>)}
  </>)
  const duo = !!extra || col          // v25b: col — «Ma'lumot yuklash» sahifasida ustun (kartochka + uning jadvali)
  const dead = !alive && active && <div className="alert"><Server size={18} />Worker (orqa fon jarayoni) ishlamayapti — PDF o'qilmay navbatda turib qoladi. Serverda worker'ni ishga tushiring.</div>
  return (<>
    {!col && dead}
    <div className={extra ? 'upl-duo' : col ? 'upl-col' : undefined}>
    <div className={`card pad ${duo ? 'upl-pdf' : ''}`}>
      {duo && <h4 className="upl-card-t"><K.icon size={18} />{K.label} (PDF)</h4>}
      {col && dead}
      <div className="drops one"><Drop icon={K.icon} label={`${K.label} (PDF)`} hint={K.hint} accept=".pdf" file={file} onFile={setFile} /></div>
      <div className="upl-row">
        <small className="hint">{K.info}</small>
        <div className="spacer" />
        <button className="btn primary big" disabled={!file || sending !== null} onClick={go}>
          <Rocket size={18} />{sending !== null ? `Serverga yuklanmoqda ${Math.round(sending * 100)}%` : 'Yuklashni boshlash'}</button>
      </div>
      {sending !== null && <div className="progress"><div className="bar" style={{ width: `${sending * 100}%` }} /></div>}
    </div>
    {extra}
    {duo && <div className="upl-dates">{dates}</div>}
    </div>
    {!duo && dates}
    {ask && <Confirm icon={Trash2} danger title={`${K.label} ma'lumotini o'chirish`} ok="Ha, o'chirish" onOk={del} onCancel={() => setAsk(null)}>
      <b>{dmy(ask.end)}</b> sanadagi {K.label.toLowerCase()} ({ask.filename}) o'chiriladi: jadval ma'lumoti va serverdagi PDF fayl. Qaytarib bo'lmaydi.
      <small className="hint">Kunlik solishtirish endi oldingi sanalar bilan hisoblanadi.</small></Confirm>}
  </>)
}

function FileUpload() {
  const { reload, can } = useAuth()
  const [ask, setAsk] = useState(null)
  const delJob = async () => {
    const j = ask; setAsk(null)
    try { const r = await api.del(`/uploads/jobs/${j.id}`); toast(r.snapshot_removed ? `#${j.id} va ${dmy(j.snap_date)} dinamikasi o'chirildi` : `#${j.id} o'chirildi`); poll(); reload() }
    catch (e) { toast(e.message, 'err') }
  }
  const toast = useToast()
  const [area, setArea] = useState(null)       // File[] | null
  const [details, setDetails] = useState(null)
  const [date, setDate] = useState('')
  const [sending, setSending] = useState(null)   // 0..1
  const [jobs, setJobs] = useState([])
  const [alive, setAlive] = useState(true)
  const wasActive = useRef(false)

  const poll = useCallback(async () => {
    try {
      const r = await api.get('/uploads/jobs')
      setJobs(r.items); setAlive(r.worker_alive)
      const act = r.items.some((j) => j.status === 'queued' || j.status === 'running')
      if (wasActive.current && !act) reload()
      wasActive.current = act
    } catch { /* */ }
  }, [reload])
  useEffect(() => {
    poll()
    const id = setInterval(poll, jobs.some((j) => j.status === 'queued' || j.status === 'running') ? 1500 : 6000)
    return () => clearInterval(id)
  }, [poll, jobs.some((j) => j.status === 'queued' || j.status === 'running')])

  const pick = (setter) => (fs) => { const arr = fs ? [].concat(fs) : null; setter(arr); const d = arr && dateFromName(arr[0].name); if (d) setDate(d) }
  const gA = group(area), gD = group(details)
  const problem = (gA && gA.error) || (gD && gD.error)
  const send = async () => {
    const f = new FormData()
    if (area) area.forEach((x) => f.append('area', x))
    if (details) details.forEach((x) => f.append('details', x))
    if (date) f.append('snap_date', date)
    setSending(0)
    try {
      await uploadForm('/uploads', f, setSending)
      toast("Fayllar qabul qilindi. Jarayon orqa fonda bajariladi — sahifani yopsangiz ham bo'ladi")
      setArea(null); setDetails(null); poll()
    } catch (e) { toast(e.message, 'err') } finally { setSending(null) }
  }
  return (
    <>
      <div className="card head-card">
        <div className="titles"><h2 className="ttl">Ma'lumot yuklash</h2>
          <p className="sub">Generator tayyorlagan <b>Area_…csv.gz</b> va <b>Details_…csv.gz</b> fayllarini yuklang. Yuklash navbat orqali orqa fonda bajariladi, kutib o'tirish shart emas.</p></div>
      </div>
      {!alive && <div className="alert"><Server size={18} />Worker (orqa fon jarayoni) ishlamayapti. <code>start.bat</code> orqali ishga tushiring — aks holda yuklangan fayllar navbatda turib qoladi.</div>}
      <div className="card pad">
        <div className="drops">
          <Drop icon={UploadCloud} label="Area fayli (konsentratorlar)" hint="Area_Qashqadaryo_HETK-…csv.gz (bir nechta qism bo'lsa — hammasini tanlang)" multiple file={gA} onFile={pick(setArea)} />
          <Drop icon={UploadCloud} label="Details fayli (hisoblagichlar)" hint="Details_…csv.gz yoki …part001-of-008 qismlari — hammasini birdan tanlang (Ctrl+A)" multiple file={gD} onFile={pick(setDetails)} />
        </div>
        <div className="upl-row">
          <label className="field inline"><span><CalendarDays size={15} />Ma'lumot sanasi</span><input type="date" value={date} onChange={(e) => setDate(e.target.value)} /></label>
          <small className="hint">Sana fayl nomidan olinadi. Shu sana uchun dinamika jadvali avtomatik saqlanadi; xuddi shu sana qayta yuklansa, u yangilanadi.</small>
          <div className="spacer" />
          <button className="btn primary big" disabled={(!area && !details) || !!problem || sending !== null} onClick={send}>
            <Rocket size={18} />{sending !== null ? `Yuborilmoqda ${Math.round(sending * 100)}%` : 'Yuklashni boshlash'}</button>
        </div>
        {sending !== null && <div className="progress"><div className="bar" style={{ width: `${sending * 100}%` }} /></div>}
        {problem && <div className="alert"><XCircle size={18} />{problem}</div>}
        {(area || details) && !(area && details) && <div className="hint warn-hint">Eslatma: dinamika to'g'ri bo'lishi uchun ikkala faylni birga yuklash tavsiya etiladi.</div>}
      </div>
      <h3 className="sec-title">Yuklashlar tarixi</h3>
      {jobs.length === 0 ? <div className="card pad mut">Hali yuklash bo'lmagan.</div> : <JobTable jobs={jobs} onDelete={can('data.delete') ? setAsk : null} />}
      {ask && <Confirm icon={Trash2} danger title="Yuklashni o'chirish" ok="Ha, o'chirish" onOk={delJob} onCancel={() => setAsk(null)}>
        <b>#{ask.id}</b> ({dmy(ask.snap_date)}) yuklash yozuvi va serverdagi fayllari o'chiriladi{ask.status === 'done' ? <>, shuningdek <b>{dmy(ask.snap_date)}</b> sanasining dinamika ma'lumoti ham (agar shu sana uchun boshqa yuklash bo'lmasa)</> : ''}.
        <small className="hint">Hozirgi hisoblagich va TP ro'yxatlari o'zgarmaydi — ular keyingi yuklash bilan yangilanadi. Qaytarib bo'lmaydi.</small></Confirm>}
    </>
  )
}

// «Ma'lumot yuklash»: Generatsiya (xom hisobotlardan, 3 bosqich) yoki tayyor fayl yuklash
export function DailyUpload() {
  const { can } = useAuth()
  const g = can('gen.view'), f = can('data.upload')
  const [mode, setMode] = useState(g ? 'gen' : 'file')
  if (g && f) {
    return (
      <>
        <div className="gp-seg" role="tablist">
          <button role="tab" aria-selected={mode === 'gen'} className={mode === 'gen' ? 'on' : ''} onClick={() => setMode('gen')}>Generatsiya (3 bosqich)</button>
          <button role="tab" aria-selected={mode === 'file'} className={mode === 'file' ? 'on' : ''} onClick={() => setMode('file')}>Tayyor fayl yuklash</button>
        </div>
        {mode === 'gen' ? <GenPanel /> : <FileUpload />}
      </>
    )
  }
  return g ? <GenPanel /> : <FileUpload />
}
