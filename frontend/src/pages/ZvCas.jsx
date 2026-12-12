// Zayavkalar → CAS tekshiruvi: CAS «Online Device Monitoring» fayllarini yuklash (konsentratorlar va GPRS hisoblagichlar),
// SIMlarning CAS holati (Online / Offline / CAS'da yo'q) va ogohlantirishlar. Aloqa operatorlari bo'limiga bog'liq emas.
import { useCallback, useEffect, useRef, useState } from 'react'
import { RadioTower, UploadCloud, FileSpreadsheet, Wifi, WifiOff, CircleAlert, MapPinned, ArrowRightLeft, Lock, Wand2,
  RefreshCw, History, CheckCircle2, CircleHelp } from 'lucide-react'
import { api, uploadForm } from '../api'
import { Empty, Spinner, useToast } from '../ui'
import { dt } from '../fmt'
import { f0 } from '../kit'

const W_ICON = { dist: MapPinned, dev: ArrowRightLeft, busy: Lock, none: CircleAlert }
const out1 = (name, j) => (j?.status === 'done' ? { name, ok: true, ...j.result } : { name, ok: false, err: j?.error || 'Xatolik' })

// Jadval katagi: holat nishoni + qurilma ma'lumoti (DCU: tuman · fider · TP; hisoblagich: tuman · hisob raqami) + ogohlantirishlar
export function CasCell({ s, meta }) {
  const c = s.cas
  const warns = s.cas_warn || []
  if (!s.cas_state && !warns.length) {
    return s.status === 'installed' ? <small className="mut">tekshirilmagan</small> : null
  }
  return (
    <div className="zc-cell">
      {s.cas_state === 'on' && <span className="zc-st on"><Wifi size={12} />Online</span>}
      {s.cas_state === 'off' && <span className="zc-st off"><WifiOff size={12} />Offline{c?.days != null && c.days > 0 && ` · ${c.days} kun`}</span>}
      {s.cas_state === 'none' && <span className="zc-st none"><CircleAlert size={12} />CAS dasturiga kiritilmagan</span>}
      {c && <small className="zc-dev">{c.kind === 'dcu'
        ? [c.esp, c.feeder, c.tr && `TP ${c.tr}`].filter(Boolean).join(' · ')
        : [c.esp, c.account && `h/r ${c.account}`].filter(Boolean).join(' · ')}{c.seen_at && <i> · {dt(c.seen_at)}</i>}</small>}
      {warns.map((w) => { const I = W_ICON[w] || CircleAlert; return <small key={w} className="zc-warn"><I size={12} />{meta.cas_warns?.[w] || w}</small> })}
      {s.cas_note && warns.length > 0 && <small className="zc-note">{s.cas_note}</small>}
    </div>)
}

// Qidiruv kartasidagi blok
export function CasBox({ s, meta, dev }) {
  const c = dev || s?.cas
  if (!c && !s?.cas_state && !(s?.cas_warn || []).length) return null
  return (
    <div className="zc-box">
      <div className="zc-box-h"><RadioTower size={15} /><b>CAS ma'lumoti</b>{s && <CasCell s={{ ...s, cas: null }} meta={meta} />}</div>
      {c && <div className="zv-card-g zc-g">
        <div><small>Qurilma</small><b>{c.kind_name}</b><em>{c.online ? 'Online' : `Offline${c.days ? ` · ${c.days} kun` : ''}`}</em></div>
        <div><small>Tuman (CAS)</small><b>{c.esp || '—'}</b></div>
        {c.kind === 'dcu'
          ? <><div><small>Podstansiya / fider</small><b>{c.feeder || '—'}</b><em>{c.sub}</em></div><div><small>TP</small><b>{c.tr || '—'}</b>{c.iccid && <em>ICCID: {c.iccid}</em>}</div></>
          : <div><small>Hisob raqami</small><b>{c.account || '—'}</b></div>}
        <div><small>Oxirgi aloqa</small><b>{c.seen_at ? dt(c.seen_at) : '—'}</b></div>
      </div>}
    </div>)
}

// Filtr tanlovi (SIM kartalar sahifasi)
export function CasOpts() {
  return (<>
    <option value="">Hammasi</option><option value="on">Online</option><option value="off">Offline</option>
    <option value="none">CAS dasturiga kiritilmagan</option><option value="warn">Barcha ogohlantirishlar</option>
    <option value="dist">Boshqa tumanda</option><option value="dev">SIM CAS'da boshqa qurilmada</option>
    <option value="busy">Qurilmada boshqa SIM</option><option value="auto">CAS orqali avtomatik o'rnatilgan</option>
    <option value="unchecked">Tekshirilmagan</option></>)
}

// Svoddagi xulosa kartasi
export function CasKpi({ cas, onOpen }) {
  if (!cas || !(cas.last?.dcu || cas.last?.meter)) return null
  const k = cas.counts
  const btn = (key, label, v, cls) => <button type="button" className={`zc-chip ${cls}`} disabled={!v} onClick={() => onOpen(key, label)}>{label}: <b>{f0(v)}</b></button>
  return (
    <div className="zv-kpi zv-anim zc-kpi"><small><RadioTower size={14} />CAS holati (o'rnatilganlar)</small>
      <div className="zc-chips">
        {btn('on', 'Online', k.on, 'on')}{btn('off', 'Offline', k.off, 'off')}{btn('none', "CAS'da yo'q", k.none, 'none')}
        {btn('warn', 'Ogohlantirish', k.warn, 'warn')}
      </div>
      <em>Oxirgi fayl: {cas.last.dcu ? dt(cas.last.dcu.stamp) : '—'} (DCU) · {cas.last.meter ? dt(cas.last.meter.stamp) : '—'} (hisoblagich)</em>
    </div>)
}

// CAS tekshiruvi sahifasi
export default function CasPage({ meta, ListModal }) {
  const toast = useToast()
  const [d, setD] = useState(null)
  const [busy, setBusy] = useState(null)        // { name, p (0–100), stage } — yuklash va orqa fondagi ish
  const [res, setRes] = useState(null)
  const [lst, setLst] = useState(null)
  const [drag, setDrag] = useState(false)
  const inp = useRef(null)
  const alive = useRef(true)
  const load = useCallback(() => api.get('/zayavka/cas').then((x) => { setD(x); return x }).catch((e) => toast(e.message, 'err')), [toast])
  useEffect(() => () => { alive.current = false }, [])
  // Orqa fondagi vazifa tugaguncha holatini (foizda) kuzatadi. Sahifadan chiqib ketilsa ham server ishni davom ettiradi.
  const follow = useCallback(async (job, name) => {
    let j = job
    while (alive.current && j && (j.status === 'queued' || j.status === 'running')) {
      setBusy({ name: name || j.filename, p: j.progress, stage: j.stage })
      await new Promise((r) => setTimeout(r, 900))
      try { j = await api.get(`/zayavka/cas/jobs/${j.id}`) } catch { /* tarmoq uzilishi — qayta urinadi */ }
    }
    return j
  }, [])
  const busyRef = useRef(false)
  useEffect(() => {
    load().then((x) => {
      const act = x?.jobs?.find((j) => j.status === 'queued' || j.status === 'running')
      if (act && !busyRef.current) {                       // sahifaga qaytilganda — davom etayotgan ishni ko'rsatish
        busyRef.current = true
        follow(act).then((j) => { busyRef.current = false; setBusy(null); if (j) { setRes([out1(j.filename, j)]); load() } })
      }
    })
  }, [load, follow])
  const can = meta.can.cas
  const run = async (items) => {
    busyRef.current = true
    const out = []
    for (const it of items) {
      try {
        setBusy({ name: it.name, p: 0, stage: it.file ? 'Serverga yuklanmoqda…' : 'Navbatga qo\'yilmoqda…' })
        let job
        if (it.file) {
          const fd = new FormData()
          fd.append('file', it.file)
          job = await uploadForm('/zayavka/cas/upload', fd, (p) => setBusy({ name: it.name, p: 0, up: Math.round(p * 100), stage: 'Serverga yuklanmoqda…' }))
        } else job = await api.post('/zayavka/cas/recheck', {})
        out.push(out1(it.name, await follow(job, it.name)))
      } catch (e) { out.push({ name: it.name, ok: false, err: e.message }) }
    }
    busyRef.current = false
    if (!alive.current) return
    setBusy(null)
    setRes(out)
    const bad = out.filter((x) => !x.ok).length
    if (bad) toast(`${bad} ta ish xato bilan tugadi`, 'err')
    else toast('Tayyor: CAS fayllari tekshirildi')
    load()
  }
  const send = (files) => {
    const list = [...files].filter((f) => /\.xlsx$/i.test(f.name))
    if (!list.length) { toast('Faqat .xlsx fayl yuklanadi', 'err'); return }
    list.sort((a, b) => a.name.localeCompare(b.name))       // fayl nomidagi vaqt bo'yicha (eskisi oldin)
    run(list.map((f) => ({ name: f.name, file: f })))
  }
  const recheck = () => run([{ name: 'Qayta tekshiruv' }])
  if (!d) return <Spinner />
  const k = d.counts
  const open = (cas, title) => setLst({ params: { cas }, title: `CAS: ${title}` })
  const card = (key, label, v, cls, Icon, hint) => (
    <button type="button" className={`zv-kpi zv-anim zv-kbtn ${cls}`} disabled={!v} onClick={() => open(key, label)}>
      <small><Icon size={14} />{label}</small><b>{f0(v)}</b>{hint && <em>{hint}</em>}</button>)
  return (
    <>
      <div className="zv-kpis zc-kpis">
        {card('on', 'Online', k.on, 'green', Wifi, "o'rnatilgan SIMlar qurilmasi")}
        {card('off', 'Offline', k.off, 'red', WifiOff, 'aloqa yo\'q')}
        {card('none', 'CAS dasturiga kiritilmagan', k.none, 'red', CircleAlert, "qurilma ikkala faylda ham yo'q")}
        {card('dist', 'Boshqa tumanda', k.dist, 'amber', MapPinned, "CAS'dagi tumani boshqa")}
        {card('dev', 'SIM boshqa qurilmada', k.dev, 'amber', ArrowRightLeft, "CAS'da boshqa raqamda")}
        {card('busy', 'Qurilmada boshqa SIM', k.busy, 'amber', Lock, "avtomatik o'rnatilmadi")}
        {card('auto', "Avtomatik o'rnatilgan", k.auto, 'blue', Wand2, 'ICCID aynan mos kelgan')}
        {k.unchecked > 0 && card('unchecked', 'Tekshirilmagan', k.unchecked, 'dark', CircleHelp, d.both ? '' : 'ikkala fayl ham yuklanishi kerak')}
      </div>
      <section className="card pad zc-files">
        <h3 className="zc-h"><FileSpreadsheet size={17} />Amaldagi CAS fayllari</h3>
        <div className="zc-last">
          {Object.entries(d.kinds).map(([kind, name]) => {
            const u = d.last[kind]
            return (
              <div key={kind} className={`zc-lf ${u ? '' : 'empty'}`}>
                <b>{name}</b>
                {u ? <><span>Fayl holati: <b>{dt(u.stamp)}</b></span><span className="mut">{f0(u.rows)} ta qurilma{kind === 'dcu' && ` · ICCID ko'rsatilgan: ${f0(u.sims)}`}</span>
                  <span className="mut">Yuklangan: {dt(u.uploaded_at)} · {u.by}</span></>
                  : <span className="mut">Hali yuklanmagan</span>}
              </div>)
          })}
        </div>
        {!d.both && <div className="alert warn zc-al"><CircleAlert size={15} />«CAS dasturiga kiritilmagan» ogohlantirishi ikkala fayl (konsentratorlar va hisoblagichlar) yuklangandan keyin chiqadi.</div>}
        {can && (
          <div className={`zc-drop ${drag ? 'drag' : ''}`} onDragOver={(e) => { e.preventDefault(); setDrag(true) }} onDragLeave={() => setDrag(false)}
            onDrop={(e) => { e.preventDefault(); setDrag(false); if (!busy) send(e.dataTransfer.files) }}>
            <UploadCloud size={30} />
            <b>CAS «Online Device Monitoring» fayllarini tashlang yoki tanlang</b>
            <span className="mut">Konsentratorlar va GPRS hisoblagichlar fayli — birga yoki alohida, istalgan vaqtda. Har turdan eng oxirgi fayl amalda qoladi.</span>
            <div className="zc-btns">
              <button className="btn primary" disabled={!!busy} onClick={() => inp.current?.click()}><UploadCloud size={16} />Fayl tanlash</button>
              <button className="btn ghost" disabled={!!busy || !(d.last.dcu || d.last.meter)} onClick={recheck} title="SIMlarni amaldagi fayllar bilan qayta solishtirish"><RefreshCw size={15} />Qayta tekshirish</button>
            </div>
            <input ref={inp} type="file" accept=".xlsx" multiple hidden onChange={(e) => { send(e.target.files); e.target.value = '' }} />
            {busy && <div className="zc-prog">
              <div className="zc-prog-h"><span>{busy.name}</span><b>{busy.up != null ? `${busy.up}%` : `${Math.round(busy.p)}%`}</b></div>
              <div className="zc-bar"><i style={{ width: `${busy.up != null ? busy.up : busy.p}%` }} className={busy.up != null ? 'up' : ''} /></div>
              <em>{busy.stage}{busy.up == null && ' · orqa fonda ishlamoqda — sahifadan chiqib ketsangiz ham davom etadi'}</em></div>}
          </div>)}
        {res && <ul className="zc-res">{res.map((r, i) => (
          <li key={i} className={r.ok ? 'ok' : 'bad'}>{r.ok ? <CheckCircle2 size={15} /> : <CircleAlert size={15} />}<b>{r.name}</b>
            {r.ok ? <span>{(r.uploads || []).map((u) => `${u.kind_name}: ${f0(u.rows)}`).join(', ')}{r.uploads?.length ? ' · ' : ''}avtomatik o'rnatildi: <b>{f0(r.auto)}</b> · ogohlantirishli SIM: <b>{f0(r.warn)}</b>
              {r.unknown_esp?.length > 0 && <em> · tumani aniqlanmagan nomlar: {r.unknown_esp.join(', ')}</em>}</span> : <span>{r.err}</span>}</li>))}</ul>}
      </section>
      {can && d.history.length > 0 && (
        <section className="card tcard">
          <h3 className="zc-h pad-h"><History size={17} />Yuklash tarixi</h3>
          <div className="tbl-scroll"><table className="loss-tbl akt-tbl zv-tbl">
            <thead><tr><th>Fayl turi</th><th>Fayl holati</th><th>Qurilmalar</th><th>ICCID bor</th><th>Avto o'rnatildi</th><th>Ogohlantirish</th><th>Yuklangan</th><th>Fayl</th></tr></thead>
            <tbody>{d.history.map((u) => (
              <tr key={u.id}><td className="l">{u.kind_name}</td><td>{dt(u.stamp)}</td><td>{f0(u.rows)}</td><td>{u.kind === 'dcu' ? f0(u.sims) : ''}</td>
                <td>{f0(u.auto)}</td><td>{f0(u.warn)}</td><td className="l">{dt(u.uploaded_at)}<small className="mut"> · {u.by}</small></td><td className="l"><small>{u.filename}</small></td></tr>))}</tbody>
          </table></div>
        </section>)}
      {!can && !(d.last.dcu || d.last.meter) && <div className="card pad"><Empty icon={RadioTower}>Hali CAS fayli yuklanmagan</Empty></div>}
      {lst && <ListModal meta={meta} params={lst.params} title={lst.title} onClose={() => setLst(null)} />}
    </>)
}
