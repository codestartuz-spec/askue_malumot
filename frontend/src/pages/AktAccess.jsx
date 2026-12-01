import { useEffect, useMemo, useState } from 'react'
import { MapPinned, Save, Search, ShieldCheck, Users as UsersIcon, X } from 'lucide-react'
import { api } from '../api'
import { Empty, Spinner, useToast } from '../ui'

/** Tuman huquqlari: xodim qaysi tumanlar aktlarini ko'ra oladi (faqat sadmin belgilaydi) */
export default function AktAccess() {
  const toast = useToast()
  const [d, setD] = useState(null)
  const [sc, setSc] = useState({})     // uid -> {mode, codes}
  const [orig, setOrig] = useState({})
  const [q, setQ] = useState('')
  const [busy, setBusy] = useState(false)
  const load = () => api.get('/akt/access').then((r) => {
    setD(r)
    const m = Object.fromEntries(r.users.map((u) => [u.id, { mode: u.mode, codes: u.codes }]))
    setSc(m); setOrig(JSON.parse(JSON.stringify(m)))
  }).catch((e) => toast(e.message, 'err'))
  useEffect(() => { load() }, [])
  const users = useMemo(() => (d?.users || []).filter((u) => `${u.username} ${u.full_name || ''}`.toLowerCase().includes(q.trim().toLowerCase())), [d, q])
  if (!d) return <Spinner />
  const dirty = (id) => JSON.stringify(sc[id]) !== JSON.stringify(orig[id])
  const nDirty = d.users.filter((u) => dirty(u.id)).length
  const set = (id, o) => setSc((s) => ({ ...s, [id]: { ...s[id], ...o } }))
  const tog = (id, code) => { const c = new Set(sc[id].codes); c.has(code) ? c.delete(code) : c.add(code); set(id, { mode: 'selected', codes: [...c] }) }
  const save = async () => {
    setBusy(true)
    try {
      for (const u of d.users.filter((x) => dirty(x.id))) await api.put(`/akt/access/${u.id}`, sc[u.id])
      toast('Tuman huquqlari saqlandi'); await load()
    } catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  const act = d.districts.filter((x) => x.active)
  return (
    <section className="card pad akt-acc">
      <h3 className="akt-h3"><ShieldCheck size={18} />Tuman huquqlari<small>xodim faqat belgilangan tumanlar aktlarini ko'radi; Sadmin — barcha tumanlar</small></h3>
      <div className="akt-lst-bar">
        <label className="akt-search"><Search size={15} /><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Xodimni qidirish…" />
          {q && <button className="x" onClick={() => setQ('')} aria-label="Tozalash"><X size={14} /></button>}</label>
        <span className="grow" />
        <button className="btn primary" disabled={!nDirty || busy} onClick={save}><Save size={16} />Saqlash{nDirty ? ` (${nDirty})` : ''}</button>
      </div>
      {users.length === 0 ? <Empty icon={UsersIcon}>Xodim topilmadi</Empty> : (
        <div className="akt-acc-l">
          {users.map((u) => {
            const s = sc[u.id]
            return (
              <div key={u.id} className={`akt-acc-r ${dirty(u.id) ? 'dirty' : ''} ${u.is_active ? '' : 'off'}`}>
                <div className="who"><b>{u.full_name || u.username}</b><small>{u.username}{!u.is_active && ' • bloklangan'}</small>
                  <span className={`pa-n ${u.akt.length ? 'some' : ''}`}>{u.akt.length ? `${u.akt.length} ta akt ruxsati` : 'akt ruxsati yo\'q'}</span></div>
                <div className="sel">
                  <div className="seg">
                    <button className={s.mode === 'all' ? 'on' : ''} onClick={() => set(u.id, { mode: 'all', codes: [] })}>Barcha tumanlar</button>
                    <button className={s.mode === 'selected' ? 'on' : ''} onClick={() => set(u.id, { mode: 'selected' })}>Tanlangan</button>
                  </div>
                  {s.mode === 'selected' && (
                    <div className="chips">
                      {act.map((x) => <button key={x.code} className={`chip ${s.codes.includes(x.code) ? 'on' : ''}`} onClick={() => tog(u.id, x.code)} title={x.code}><MapPinned size={12} />{x.name}</button>)}
                      {s.codes.length === 0 && <small className="neg">Hech bir tuman tanlanmagan — xodim aktlarni ko'rmaydi</small>}
                    </div>)}
                </div>
              </div>)
          })}
        </div>)}
    </section>
  )
}
