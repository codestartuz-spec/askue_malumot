import { useEffect, useMemo, useState } from 'react'
import { MapPinned, Plus, Pencil, Trash2, Save, Link2, Users as UsersIcon } from 'lucide-react'
import { api } from '../api'
import { Empty, Modal, Spinner, useToast } from '../ui'

const SRC = { nom: 'CAS / PDF nomi', coato: 'Akt kodi (COATO)', loss: "Yo'qotishlar kaliti" }

function NameModal({ d, onClose, onSaved }) {
  const toast = useToast()
  const [name, setName] = useState(d?.name || '')
  const [active, setActive] = useState(d?.active ?? true)
  const [busy, setBusy] = useState(false)
  const save = async () => {
    setBusy(true)
    try {
      if (d) await api.patch(`/districts/${d.id}`, { name, active, pos: d.pos })
      else await api.post('/districts', { name, active })
      toast('Saqlandi'); onSaved(); onClose()
    } catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  return (
    <Modal icon={d ? Pencil : Plus} title={d ? 'Tumanni tahrirlash' : "Tuman qo'shish"} onClose={onClose}
      footer={<><button className="btn ghost" onClick={onClose}>Bekor qilish</button><button className="btn primary" disabled={busy || name.trim().length < 2} onClick={save}>Saqlash</button></>}>
      <label className="field"><span>Tuman nomi</span><input value={name} onChange={(e) => setName(e.target.value)} autoFocus /></label>
      <label className="check"><input type="checkbox" checked={active} onChange={(e) => setActive(e.target.checked)} /><span>Faol (tanlash ro'yxatlarida ko'rinadi)</span></label>
    </Modal>
  )
}

/** Tumanning bo'limlardagi kalitlari: qaysi CAS nomi, akt kodi va yo'qotish kaliti shu tumanga tegishli */
function KeysModal({ d, onClose, onSaved }) {
  const toast = useToast()
  const [src, setSrc] = useState(null)
  const [sel, setSel] = useState(() => new Set(d.keys.map((k) => `${k.source}|${k.key}`)))
  const [busy, setBusy] = useState(false)
  useEffect(() => { api.get('/districts/sources').then(setSrc).catch((e) => toast(e.message, 'err')) }, [])
  const flip = (k) => setSel((s) => { const x = new Set(s); x.has(k) ? x.delete(k) : x.add(k); return x })
  const save = async () => {
    setBusy(true)
    try {
      await api.put(`/districts/${d.id}/keys`, { keys: [...sel].map((s) => { const i = s.indexOf('|'); return { source: s.slice(0, i), key: s.slice(i + 1) } }) })
      toast('Bog\'lanishlar saqlandi'); onSaved(); onClose()
    } catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  return (
    <Modal wide icon={Link2} title={`«${d.name}» — bo'limlarga bog'lash`} onClose={onClose}
      footer={<><button className="btn ghost" onClick={onClose}>Bekor qilish</button><button className="btn primary" disabled={busy} onClick={save}><Save size={16} />Saqlash</button></>}>
      {!src ? <Spinner /> : Object.keys(SRC).map((s) => (
        <div key={s} className="dk-grp"><div className="perm-title">{SRC[s]}</div>
          <div className="rl-grid">{(src[s] || []).map((x) => {
            const id = `${s}|${x.key}`
            const other = x.district_id && x.district_id !== d.id
            return (<label key={id} className={`check rl-d ${sel.has(id) ? 'on' : ''}`}><input type="checkbox" checked={sel.has(id)} onChange={() => flip(id)} />
              <span>{x.label}{other && <em> — {x.district}</em>}</span></label>)
          })}{(src[s] || []).length === 0 && <span className="mut">Hozircha ma'lumot yo'q</span>}</div></div>))}
      <small className="hint">Boshqa tumanga bog'langan kalit tanlansa, u shu tumanga ko'chiriladi. Xodim tumanga biriktirilganda ana shu kalitlar bo'yicha ma'lumot ko'rinadi.</small>
    </Modal>
  )
}

export default function Districts() {
  const toast = useToast()
  const [list, setList] = useState(null)
  const [edit, setEdit] = useState(undefined)
  const [keys, setKeys] = useState(null)
  const [del, setDel] = useState(null)
  const load = () => api.get('/districts').then((r) => setList(r.items)).catch((e) => toast(e.message, 'err'))
  useEffect(() => { load() }, [])
  const remove = async () => {
    try { const r = await api.del(`/districts/${del.id}`); toast(`«${del.name}» o'chirildi${r.users ? ` (${r.users} ta xodimdan olib tashlandi)` : ''}`); setDel(null); load() }
    catch (e) { toast(e.message, 'err') }
  }
  const by = useMemo(() => (d, s) => d.keys.filter((k) => k.source === s).length, [])
  return (
    <div className="usr">
      <div className="card head-card">
        <div className="titles"><h2 className="ttl">Tumanlar</h2><p className="sub">Yagona tumanlar ro'yxati. Tuman rahbarlari shu ro'yxatdagi tumanlarga biriktiriladi; har bir tuman CAS, aktlar, yo'qotishlar va AG bo'limlaridagi nomlarga bog'lanadi.</p></div>
        <div className="filters"><div className="spacer" /><button className="btn primary" onClick={() => setEdit(null)}><Plus size={17} />Tuman qo'shish</button></div>
      </div>
      {!list ? <Spinner /> : list.length === 0 ? <Empty icon={MapPinned}>Tumanlar yo'q</Empty> : (
        <div className="card pad"><table className="tbl dk-tbl"><thead><tr><th>#</th><th>Tuman</th><th>CAS / PDF</th><th>Akt</th><th>Yo'qotish</th><th>Xodimlar</th><th /></tr></thead>
          <tbody>{list.map((d, i) => (
            <tr key={d.id} className={d.active ? '' : 'off'}>
              <td>{i + 1}</td><td><b>{d.name}</b>{!d.active && <span className="tag red">nofaol</span>}</td>
              <td>{by(d, 'nom') ? <span className="tag green">{by(d, 'nom')}</span> : <span className="tag amber">bog'lanmagan</span>}</td>
              <td>{by(d, 'coato') ? <span className="tag green">{by(d, 'coato')}</span> : <span className="tag amber">—</span>}</td>
              <td>{by(d, 'loss') ? <span className="tag green">{by(d, 'loss')}</span> : <span className="tag amber">—</span>}</td>
              <td><UsersIcon size={13} /> {d.users}</td>
              <td className="dk-acts"><button className="btn ghost sm" onClick={() => setKeys(d)}><Link2 size={14} />Bog'lash</button>
                <button className="btn ghost sm" onClick={() => setEdit(d)}><Pencil size={14} />Nomi</button>
                <button className="btn ghost sm del" onClick={() => setDel(d)}><Trash2 size={14} />O'chirish</button></td>
            </tr>))}</tbody></table></div>)}
      {edit !== undefined && <NameModal d={edit} onClose={() => setEdit(undefined)} onSaved={load} />}
      {keys && <KeysModal d={keys} onClose={() => setKeys(null)} onSaved={load} />}
      {del && (
        <Modal icon={Trash2} title="Tumanni o'chirish" onClose={() => setDel(null)}
          footer={<><button className="btn ghost" onClick={() => setDel(null)}>Bekor qilish</button><button className="btn danger" onClick={remove}><Trash2 size={16} />O'chirish</button></>}>
          <div className="confirm-body"><b>{del.name}</b> tumani ro'yxatdan o'chiriladi{del.users > 0 && <>, va unga biriktirilgan <b>{del.users} ta xodim</b>dan olib tashlanadi</>}. Hisobot ma'lumotlarining o'zi o'chmaydi.</div>
        </Modal>)}
    </div>
  )
}
