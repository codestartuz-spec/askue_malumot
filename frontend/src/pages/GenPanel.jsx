import { useCallback, useEffect, useRef, useState } from 'react'
import { UploadCloud, Cog, DatabaseZap, CheckCircle2, XCircle, Loader2, RotateCw, Trash2, Download, FileSpreadsheet, FileArchive, Plus, AlertTriangle, X, Clock } from 'lucide-react'
import { api, download, putChunk } from '../api'
import { useAuth } from '../auth'
import { Confirm, useToast } from '../ui'
import { dmy, dt } from '../fmt'

const today = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10)
const mb = (n) => (n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`)
const eta = (sec) => (sec >= 3600 ? `${Math.floor(sec / 3600)} soat ${Math.round((sec % 3600) / 60)} daq` : sec >= 60 ? `${Math.round(sec / 60)} daq` : `${Math.round(sec)} s`)
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const PAR = 3, RETRY = 5

async function sha256(buf) {
  try {
    if (!crypto?.subtle) return ''
    const h = await crypto.subtle.digest('SHA-256', buf)
    return [...new Uint8Array(h)].map((b) => b.toString(16).padStart(2, '0')).join('')
  } catch { return '' }
}

const SLOT_HELP = {
  archive: 'Bir nechta fayl bo‘lishi mumkin', metering: 'Bir nechta fayl bo‘lishi mumkin',
  direct: 'Har kuni yangisi', nometer: 'I — hisoblagich, M — kunlar soni', area: '', comm: '', online: 'Aloqa operatorlaridan alohida',
}

function Slot({ slot, files, up, can, run, onPick, onRetry, onRemove, onRecheck }) {
  const inp = useRef()
  const editable = can && run.gen.state !== 'queued' && run.gen.state !== 'running' && run.gen.state !== 'done'
  const mine = files.filter((f) => f.slot === slot.slot)
  return (
    <div className={`gp-slot ${mine.length && mine.every((f) => f.status === 'ok') ? 'ok' : ''}`}>
      <div className="gp-slot-h">
        <div><b>{slot.title}</b><small>{SLOT_HELP[slot.slot]}</small></div>
        {editable && (
          <>
            <button className="btn" onClick={() => inp.current.click()}><UploadCloud size={16} />{slot.multi ? 'Fayl qo‘shish' : mine.length ? 'Almashtirish' : 'Tanlash'}</button>
            <input ref={inp} type="file" accept=".xlsx" multiple={slot.multi} hidden
              onChange={(e) => { const fs = [...e.target.files]; e.target.value = ''; if (fs.length) onPick(slot.slot, fs) }} />
          </>
        )}
      </div>
      {mine.length === 0 && <div className="gp-empty">Fayl tanlanmagan</div>}
      {mine.map((f) => {
        const u = up[f.id]
        const done = f.status === 'ok' ? f.chunks : (u?.done ?? f.received)
        const pct = f.status === 'ok' || f.status === 'checking' ? 100 : Math.min(100, Math.round((done / f.chunks) * 100))
        const st = u?.err ? 'error' : f.status
        return (
          <div key={f.id} className={`gp-file ${st}`}>
            <div className="gp-file-top">
              <span className="gp-ic">
                {st === 'ok' ? <CheckCircle2 size={16} /> : st === 'error' ? <XCircle size={16} /> : <Loader2 size={16} className="spin" />}
              </span>
              <span className="gp-name" title={f.name}>{f.name}</span>
              <span className="gp-size">{mb(f.size)}</span>
              {editable && st === 'error' && !u?.busy && <button className="btn sm" onClick={() => onRetry(f)}><RotateCw size={14} />Qayta urinish</button>}
              {editable && f.status === 'uploading' && !u?.busy && <button className="btn sm" onClick={() => onRetry(f)}><RotateCw size={14} />Davom ettirish</button>}
              {editable && f.status === 'error' && !u?.err && <button className="btn sm" onClick={() => onRecheck(f)}>Qayta tekshirish</button>}
              {editable && <button className="icon-btn danger" title="O‘chirish" onClick={() => onRemove(f)}><Trash2 size={15} /></button>}
            </div>
            {(f.status === 'uploading' || u?.busy) && (
              <div className="gp-bar"><i style={{ width: `${pct}%` }} /><em>{done}/{f.chunks} bo‘lak · {pct}%</em></div>
            )}
            {u?.wait && <div className="gp-wait">Navbatda — avvalgi fayllar yuborilgach boshlanadi</div>}
            {u?.note && <div className="gp-warn"><AlertTriangle size={13} />{u.note}</div>}
            {f.status === 'checking' && <div className="gp-note"><Loader2 size={13} className="spin" /> Fayl tekshirilmoqda…</div>}
            {(u?.err || f.error) && <div className="gp-err">{u?.err || f.error}</div>}
            {f.warn && <div className="gp-warn"><AlertTriangle size={13} />{f.warn}</div>}
            {f.status === 'ok' && f.info?.declared != null && <div className="gp-note">Hisobotda e’lon qilingan qatorlar: {f.info.declared}</div>}
          </div>
        )
      })}
    </div>
  )
}

export default function GenPanel() {
  const { can } = useAuth()
  const toast = useToast()
  const [meta, setMeta] = useState(null)
  const [runs, setRuns] = useState([])
  const [sel, setSel] = useState(null)
  const [date, setDate] = useState(today())
  const [excel, setExcel] = useState(true)
  const [up, setUp] = useState({})            // fileId -> {done, busy, err}
  const [log, setLog] = useState('')
  const [ask, setAsk] = useState(null)
  const alive = useRef(true)
  const ctl = useRef({})                       // fileId -> AbortController

  const load = useCallback(async () => {
    try {
      const r = await api.get('/generator/runs')
      if (!alive.current) return
      setRuns(r.items)
      setSel((s) => (s && r.items.some((x) => x.id === s) ? s : r.items[0]?.id ?? null))
    } catch (e) { /* tarmoq xatosi: keyingi so'rovda */ }
  }, [])

  useEffect(() => {
    alive.current = true
    api.get('/generator/meta').then(setMeta).catch(() => {})
    load()
    return () => { alive.current = false; Object.values(ctl.current).forEach((c) => c.abort()) }
  }, [load])

  const run = runs.find((r) => r.id === sel)
  const active = run && (run.gen.state === 'queued' || run.gen.state === 'running' ||
    run.files.some((f) => f.status === 'checking') || ['queued', 'running'].includes(run.apply.state) || Object.values(up).some((u) => u.busy))
  useEffect(() => {
    if (!active) return undefined
    const t = setInterval(load, 2000)
    return () => clearInterval(t)
  }, [active, load])

  useEffect(() => {
    if (!run || !['running', 'done', 'error'].includes(run.gen.state)) { setLog(''); return undefined }
    let stop = false
    const go = async () => {
      const r = await api.text(`/generator/runs/${run.id}/log?tail=200`).catch(() => '')
      if (!stop) setLog(r)
    }
    go()
    if (run.gen.state !== 'running') return () => { stop = true }
    const t = setInterval(go, 3000)
    return () => { stop = true; clearInterval(t) }
  }, [run?.id, run?.gen.state])

  const create = async () => {
    try {
      const r = await api.post('/generator/runs', { snap_date: date, excel })
      await load(); setSel(r.id)
    } catch (e) { toast(e.message, 'err') }
  }

  // Fayllar ketma-ket yuboriladi (har birida PAR ta parallel bo'lak): sekin tarmoqda hammasi birdan to'xtab qolmasin
  const queue = useRef(Promise.resolve())
  const sent = useRef({})                      // fileId -> yuborilgan bayt (jami hisob uchun)
  const picked = useRef({})                    // fileId -> File (sahifa yangilanmaguncha qayta tanlash shart emas)
  const speed = useRef({ t0: 0, pts: [] })
  const [stat, setStat] = useState(null)       // {sent,total,bps}
  const totals = useRef({})

  const tick = useCallback(() => {
    const now = Date.now()
    const done = Object.values(sent.current).reduce((a, b) => a + b, 0)
    const total = Object.values(totals.current).reduce((a, b) => a + b, 0)
    const pts = speed.current.pts
    pts.push([now, done])
    while (pts.length > 2 && now - pts[0][0] > 15000) pts.shift()
    const bps = pts.length > 1 ? Math.max(0, (done - pts[0][1]) / ((now - pts[0][0]) / 1000)) : 0
    setStat(total > 0 && done < total ? { sent: done, total, bps } : null)
  }, [])
  useEffect(() => {
    const t = setInterval(tick, 1000)
    return () => clearInterval(t)
  }, [tick])

  const sendFile = (rid, fid, file, chunkSize, chunks, have) => {
    picked.current[fid] = file
    totals.current[fid] = file.size
    sent.current[fid] = have.reduce((a, i) => a + Math.min(chunkSize, file.size - i * chunkSize), 0)
    setUp((s) => ({ ...s, [fid]: { done: have.length, busy: true, wait: true, err: null } }))
    const job = async () => {
      const ac = new AbortController(); ctl.current[fid] = ac
      const st = { done: have.length, busy: true, wait: false, err: null }
      const upd = (p) => setUp((s) => (s[fid] ? { ...s, [fid]: { ...s[fid], ...p } } : s))
      upd({ wait: false })
      const todo = []
      for (let i = 0; i < chunks; i += 1) if (!have.includes(i)) todo.push(i)
      const live = {}                            // bo'lak -> hozir yuborilgan bayt
      const base = sent.current[fid]
      let failed = null
      const worker = async () => {
        while (todo.length && !failed && !ac.signal.aborted) {
          const i = todo.shift()
          const blob = file.slice(i * chunkSize, (i + 1) * chunkSize)
          const sha = await sha256(await blob.arrayBuffer())
          let ok = false
          for (let a = 0; a < RETRY && !ok; a += 1) {
            try {
              live[i] = 0
              await putChunk(`/generator/runs/${rid}/files/${fid}/chunks/${i}`, blob, sha, ac.signal, (n) => {
                live[i] = n
                sent.current[fid] = base + Object.values(live).reduce((x, y) => x + y, 0)
              })
              ok = true
            } catch (e) {
              live[i] = 0
              if (e.name === 'AbortError') { failed = e; return }
              if (e.retry === false || a === RETRY - 1) { failed = e; return }
              upd({ note: `${e.message} — qayta uriniladi (${a + 1}/${RETRY - 1})` })
              await sleep(1000 * 2 ** a)
            }
          }
          st.done += 1
          live[i] = blob.size
          sent.current[fid] = base + Object.values(live).reduce((x, y) => x + y, 0)
          upd({ done: st.done, note: null })
        }
      }
      await Promise.all(Array.from({ length: Math.min(PAR, todo.length || 1) }, worker))
      delete ctl.current[fid]
      if (failed) {
        if (failed.name !== 'AbortError') upd({ busy: false, err: `Yuklashda xatolik: ${failed.message}` })
        delete totals.current[fid]
        return
      }
      try {
        await api.post(`/generator/runs/${rid}/files/${fid}/complete`, {})
        setUp((s) => { const n = { ...s }; delete n[fid]; return n })
        delete picked.current[fid]
      } catch (e) { upd({ busy: false, err: e.message }) }
      delete totals.current[fid]
      load()
    }
    queue.current = queue.current.then(job, job)
  }

  const onPick = async (slot, files) => {
    for (const file of files) {
      try {
        const f = await api.post(`/generator/runs/${run.id}/files`, { slot, name: file.name, size: file.size })
        await load()
        sendFile(run.id, f.id, file, f.chunk_size, f.chunks, f.received)
      } catch (e) { toast(`${file.name}: ${e.message}`, 'err') }
    }
  }
  // "Qayta urinish" / "Davom ettirish": fayl shu sahifada hali xotirada bo'lsa — darrov; aks holda uni qayta tanlash kerak
  const [retry, setRetry] = useState(null)
  const retryRef = useRef()
  const resend = async (f, file) => {
    try {
      const r = await api.post(`/generator/runs/${run.id}/files`, { slot: f.slot, name: file.name, size: file.size })
      sendFile(run.id, r.id, file, r.chunk_size, r.chunks, r.received)
    } catch (er) { toast(er.message, 'err') }
  }
  const onRetry = (f) => { if (picked.current[f.id]) resend(f, picked.current[f.id]); else setRetry(f) }
  useEffect(() => { if (retry) retryRef.current?.click() }, [retry])
  const onRetryFile = async (e) => {
    const file = e.target.files[0]; e.target.value = ''
    const f = retry; setRetry(null)
    if (!file || !f) return
    if (file.name !== f.name || file.size !== f.size) { toast('Boshqa fayl tanlandi — avval shu faylni o‘chirib, yangisini qo‘shing', 'err'); return }
    resend(f, file)
  }
  const onRemove = async (f) => {
    ctl.current[f.id]?.abort()
    try { await api.del(`/generator/runs/${run.id}/files/${f.id}`); setUp((s) => { const n = { ...s }; delete n[f.id]; return n }); load() }
    catch (e) { toast(e.message, 'err') }
  }
  const onRecheck = async (f) => { try { await api.post(`/generator/runs/${run.id}/files/${f.id}/recheck`, {}); load() } catch (e) { toast(e.message, 'err') } }

  const post = async (path, ok) => {
    try { await api.post(`/generator/runs/${run.id}/${path}`, {}); if (ok) toast(ok); load() } catch (e) { toast(e.message, 'err') }
  }
  const apply = async (force = false) => {
    setAsk(null)
    try { await api.post(`/generator/runs/${run.id}/apply${force ? '?force=true' : ''}`, {}); toast('Bazani yangilash navbatga qo‘yildi'); load() }
    catch (e) {
      if (/Ogohlantirish/.test(e.message)) setAsk({ msg: e.message })
      else toast(e.message, 'err')
    }
  }
  const delRun = async () => {
    const r = ask; setAsk(null)
    try { await api.del(`/generator/runs/${r.id}`); toast('Ish o‘chirildi'); setSel(null); load() } catch (e) { toast(e.message, 'err') }
  }

  const g = run?.gen, a = run?.apply
  const groups = meta ? ['details', 'area'].map((k) => ({ k, label: k === 'details' ? 'Details uchun' : 'Area uchun', slots: meta.slots.filter((s) => s.group === k) })) : []
  const only = run?.opts?.only
  const canEdit = can('gen.upload')

  return (
    <div className="gp">
      <div className="card pad gp-top">
        <div className="gp-new">
          <label>Hisobot sanasi<input type="date" value={date} max={today()} onChange={(e) => setDate(e.target.value)} /></label>
          <label className="gp-chk"><input type="checkbox" checked={excel} onChange={(e) => setExcel(e.target.checked)} />Excel ham tayyorlansin</label>
          {can('gen.upload') && <button className="btn primary" onClick={create} disabled={!date}><Plus size={16} />Yangi ish</button>}
        </div>
        {runs.length > 0 && (
          <div className="gp-runs">
            {runs.map((r) => (
              <button key={r.id} className={`gp-run ${r.id === sel ? 'on' : ''} ${r.gen.state}`} onClick={() => setSel(r.id)}>
                <b>#{r.id} · {dmy(r.snap_date)}</b>
                <small>{r.gen.state === 'done' ? (r.apply.state === 'done' ? 'bazaga qo‘llangan' : 'generatsiya tayyor') : r.gen.state === 'running' ? 'generatsiya…' : r.gen.state === 'queued' ? 'navbatda' : r.gen.state === 'error' ? 'xatolik' : 'fayllar yuklanmoqda'}</small>
              </button>))}
          </div>
        )}
      </div>

      {!run && <div className="card pad gp-hint">Boshlash uchun hisobot sanasini tanlab, «Yangi ish» tugmasini bosing.</div>}

      {run && (
        <>
          <section className="card pad gp-step">
            <h3><span className="gp-n">1</span><UploadCloud size={18} />Fayllarni yuklash <small>{run.created_by} · {dt(run.created_at)}</small></h3>
            <p className="gp-sub">Har bir fayl 8 MB li bo‘laklarga bo‘lib yuboriladi; xatolik bo‘lsa avtomatik qayta uriniladi, sahifa yangilansa ham yuklangan qismi saqlanadi.</p>
            {groups.filter((x) => !only || only === x.k).map((x) => (
              <div key={x.k} className="gp-group">
                <h4>{x.label}</h4>
                <div className="gp-slots">
                  {x.slots.map((s) => <Slot key={s.slot} slot={s} files={run.files} up={up} can={canEdit} run={run} onPick={onPick} onRetry={onRetry} onRemove={onRemove} onRecheck={onRecheck} />)}
                </div>
              </div>))}
            <input ref={retryRef} type="file" accept=".xlsx" hidden onChange={onRetryFile} />
            {retry && <div className="gp-note">«{retry.name}» faylini qayta tanlang…</div>}
            {stat && (
              <div className="gp-speed">
                <b>Yuborilmoqda: {mb(stat.sent)} / {mb(stat.total)}</b>
                <span>Tezlik: {stat.bps > 0 ? `${(stat.bps / 1048576).toFixed(2)} MB/s` : 'aniqlanmoqda…'}</span>
                {stat.bps > 0 && <span>Qolgan vaqt: ~{eta((stat.total - stat.sent) / stat.bps)}</span>}
              </div>)}
            {run.upload.missing.length > 0 && <div className="gp-note">Yetishmayapti: {run.upload.missing.join(', ')}</div>}
          </section>

          <section className="card pad gp-step">
            <h3><span className="gp-n">2</span><Cog size={18} />Generatsiya</h3>
            {g.state === 'none' && (
              <div className="gp-row">
                <p className="gp-sub">Barcha fayllar tayyor bo‘lgach ishga tushiring. Muvaffaqiyatli tugagach xom fayllar serverdan o‘chiriladi, natija {meta?.keep_days ?? 7} kun saqlanadi.</p>
                {can('gen.run') && <button className="btn primary" disabled={!run.upload.ready} onClick={() => post('generate', 'Generatsiya navbatga qo‘yildi')}><Cog size={16} />Generatsiyani boshlash</button>}
              </div>)}
            {(g.state === 'queued' || g.state === 'running') && (
              <>
                <div className="gp-bar big"><i style={{ width: `${g.progress}%` }} /><em>{g.state === 'queued' ? 'Navbat kutilmoqda…' : `${g.stage} · ${Math.round(g.progress)}%`}</em></div>
                {can('gen.run') && <button className="btn" onClick={() => post('cancel', 'Bekor qilinmoqda')}><X size={16} />Bekor qilish</button>}
              </>)}
            {g.state === 'error' && (
              <>
                <div className="gp-err"><XCircle size={15} />{g.message || 'Xatolik'}</div>
                <p className="gp-sub">Xom fayllar o‘chirilmagan — qayta yuklamasdan yana urinib ko‘rishingiz mumkin.</p>
                {can('gen.run') && <button className="btn primary" disabled={!run.upload.ready} onClick={() => post('generate', 'Generatsiya navbatga qo‘yildi')}><RotateCw size={16} />Qayta ishga tushirish</button>}
              </>)}
            {g.state === 'done' && (
              <div className="gp-done">
                <CheckCircle2 size={18} />Tayyor ({dt(g.finished_at)}). Xom fayllar o‘chirilgan. Natija {g.expires_at ? dt(g.expires_at) : ''} gacha saqlanadi.
              </div>)}
            {g.stats && (
              <div className="gp-stats">
                {g.stats.area && <span>Area: <b>{g.stats.area.rows ?? g.stats.area.total ?? ''}</b></span>}
                {g.stats.details && <span>Details: <b>{g.stats.details.rows}</b> qator</span>}
                {g.stats.seconds != null && <span><Clock size={13} />{Math.round(g.stats.seconds)} s</span>}
              </div>)}
            {log && <pre className="gp-log">{log}</pre>}
            {g.outputs.length > 0 && can('gen.download') && (
              <div className="gp-files">
                {g.outputs.map((o) => (
                  <button key={o.name} className="gp-dl" onClick={() => download(`/generator/runs/${run.id}/download/${encodeURIComponent(o.name)}`, o.name).catch((e) => toast(e.message, 'err'))}>
                    {o.kind === 'excel' ? <FileSpreadsheet size={15} /> : <FileArchive size={15} />}<span>{o.name}</span><small>{mb(o.size)}</small><Download size={14} />
                  </button>))}
              </div>)}
          </section>

          <section className="card pad gp-step">
            <h3><span className="gp-n">3</span><DatabaseZap size={18} />Bazani yangilash</h3>
            {g.state !== 'done' && <p className="gp-sub">Generatsiya tugagach shu yerda bazaga qo‘llash tugmasi chiqadi.</p>}
            {g.state === 'done' && a.state === 'none' && (
              <div className="gp-row">
                <p className="gp-sub">Natija {dmy(run.snap_date)} sanasi uchun serverdagi ma’lumotlarni yangilaydi.</p>
                {can('gen.apply') && g.out_ready && <button className="btn primary" onClick={() => apply(false)}><DatabaseZap size={16} />Bazaga qo‘llash</button>}
              </div>)}
            {(a.state === 'queued' || a.state === 'running') && <div className="gp-bar big"><i style={{ width: `${a.progress}%` }} /><em>{a.state === 'queued' ? 'Navbatda…' : `${a.stage} · ${Math.round(a.progress)}%`}</em></div>}
            {a.state === 'done' && <div className="gp-done"><CheckCircle2 size={18} />Baza yangilandi ({dt(a.applied_at)})
              {can('gen.apply') && g.out_ready && <button className="btn sm" onClick={() => apply(true)}>Qayta qo‘llash</button>}</div>}
            {a.state === 'error' && (
              <>
                <div className="gp-err"><XCircle size={15} />{a.message || 'Xatolik'}</div>
                {can('gen.apply') && g.out_ready && <button className="btn primary" onClick={() => apply(true)}><RotateCw size={16} />Qayta urinish</button>}
              </>)}
          </section>

          {can('gen.delete') && !['queued', 'running'].includes(g.state) && (
            <div className="gp-foot"><button className="btn danger" onClick={() => setAsk({ id: run.id, del: true })}><Trash2 size={15} />Bu ishni o‘chirish</button></div>)}
        </>
      )}

      {ask?.del && <Confirm title="Ishni o‘chirish" danger ok="O‘chirish" onOk={delRun} onCancel={() => setAsk(null)}>#{ask.id} ishi va undagi barcha fayllar serverdan o‘chiriladi.</Confirm>}
      {ask?.msg && <Confirm title="Ogohlantirish" ok="Davom etish" onOk={() => apply(true)} onCancel={() => setAsk(null)}>{ask.msg.replace(/^Ogohlantirish:\s*/, '')}</Confirm>}
    </div>
  )
}
