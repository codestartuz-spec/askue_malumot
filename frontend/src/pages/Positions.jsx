import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Briefcase, Building2, Download, History, Info, MapPinned, Pencil, Plus, Save, ScrollText, Search, ShieldCheck, Trash2, Undo2, Users as UsersIcon, X, AlertTriangle, ChevronRight, Eye } from 'lucide-react'
import { api, download, qs } from '../api'
import { useAuth } from '../auth'
import { Empty, Modal, Pager, Spinner, useDebounced, useToast } from '../ui'
import { dt } from '../fmt'
import { PermEditor } from './Users'

const same = (a, b) => a.length === b.length && a.every((x) => b.includes(x))
const ICON = { rahbar: Briefcase, tuman: MapPinned, muhandis: MapPinned, mehmon: Eye }

/** Ruxsatlar jurnali jadvali — Ruxsatlar tabida (hammasi) va xodim kartochkasida (url = /users/{id}/permlog) */
export function PermLog({ url = '/positions/log', full = true, title = 'Ruxsatlar jurnali' }) {
  const toast = useToast()
  const { boot } = useAuth()
  const names = useMemo(() => Object.fromEntries((boot.perms || []).map((p) => [p.code, p.name])), [boot])
  const [f, setF] = useState({ q: '', target: '', action: '', date_from: '', date_to: '' })
  const [page, setPage] = useState(1)
  const [d, setD] = useState(null)
  const [open, setOpen] = useState(null)
  const q = useDebounced(f.q)
  const params = full ? { ...f, q } : { action: f.action }
  const key = JSON.stringify(params)
  useEffect(() => { setPage(1) }, [key])
  useEffect(() => {
    let alive = true
    api.get(`${url}${qs({ page, size: 30, ...params })}`).then((r) => alive && setD(r)).catch((e) => toast(e.message, 'err'))
    return () => { alive = false }
  }, [url, page, key])
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const dirty = Object.values(f).some(Boolean)
  const acts = d?.actions || {}
  const exp = () => download(`${url}${qs({ ...params, export: true })}`, 'ruxsatlar-jurnali.xlsx').catch((e) => toast(e.message, 'err'))
  const list = (codes, cls) => codes.length > 0 && <div className="pl-codes">{codes.slice(0, open ? 999 : 4).map((c) => <span key={c} className={`tag ${cls}`}>{names[c] || c}</span>)}</div>
  return (
    <>
      <div className="card aud-filters pl-filters">
        {full && <label className="aud-search"><Search size={16} /><input value={f.q} onChange={set('q')} placeholder="Qidirish: lavozim, xodim, kim, IP…" /></label>}
        {full && <select value={f.target} onChange={set('target')} aria-label="Obyekt"><option value="">Lavozim va xodimlar</option><option value="position">Lavozimlar</option><option value="user">Xodimlar</option></select>}
        <select value={f.action} onChange={set('action')} aria-label="Amal"><option value="">Barcha amallar</option>{Object.entries(acts).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
        {full && <input type="date" value={f.date_from} onChange={set('date_from')} aria-label="Sanadan" />}
        {full && <input type="date" value={f.date_to} onChange={set('date_to')} aria-label="Sanagacha" />}
        {dirty && <button className="btn ghost" onClick={() => setF({ q: '', target: '', action: '', date_from: '', date_to: '' })}><X size={15} />Tozalash</button>}
        <div className="spacer" />
        <button className="btn ghost" onClick={exp} disabled={!d?.total}><Download size={15} />Excel</button>
      </div>
      <div className="card tcard">
        {!d ? <Spinner /> : d.items.length === 0 ? <Empty icon={ScrollText}>{dirty ? 'Filtrga mos yozuv topilmadi' : `${title}da hali yozuv yo'q`}</Empty> : (
          <div className="tbl-scroll"><table className="list pl-tbl">
            <thead><tr><th>Vaqt</th><th>Kim</th>{full && <th>Obyekt</th>}<th>Amal</th><th>O'zgarish</th><th>IP</th></tr></thead>
            <tbody>{d.items.map((r) => (
              <tr key={r.id} onClick={() => setOpen(open === r.id ? null : r.id)} className={open === r.id ? 'on' : ''}>
                <td className="mut nowrap">{dt(r.created_at)}</td>
                <td className="nowrap"><b>{r.username}</b></td>
                {full && <td><span className={`tag ${r.target === 'position' ? 'blue' : 'teal'}`}>{r.target === 'position' ? 'Lavozim' : 'Xodim'}</span> {r.target_name}</td>}
                <td className="nowrap">{acts[r.action] || r.action}</td>
                <td className="pl-ch">
                  {(r.before || r.after) && <div className="pl-ba">{r.before && <span className="mut">{r.before}</span>}{r.before && r.after && <ChevronRight size={13} />}{r.after && <b>{r.after}</b>}</div>}
                  {open === r.id || (r.added.length + r.removed.length) <= 8 ? <>{list(r.added, 'green')}{list(r.removed, 'red')}</>
                    : <small className="mut">+{r.added.length} / −{r.removed.length} ruxsat — bosib ko'ring</small>}
                </td>
                <td className="mono nowrap mut">{r.ip}</td>
              </tr>))}</tbody>
          </table></div>)}
        {d && <div className="pager-wrap"><span className="mut">Jami: {d.total.toLocaleString('uz')}</span><Pager page={page} size={30} total={d.total} onPage={setPage} /></div>}
      </div>
    </>
  )
}

function ConfirmSave({ pos, pv, names, onOk, onClose, busy }) {
  return (
    <Modal icon={ShieldCheck} title={`«${pos.name}» ruxsatlarini saqlash`} onClose={onClose}
      footer={<><button className="btn ghost" onClick={onClose}>Bekor qilish</button><button className="btn primary" disabled={busy} onClick={onOk}><Save size={16} />Tasdiqlash va saqlash</button></>}>
      <div className="confirm-body ps-confirm">
        <div className={`ps-aff ${pv.users ? 'warn' : ''}`}><UsersIcon size={18} /><b>{pv.users} ta xodimga ta'sir qiladi</b>
          {pv.names.length > 0 && <small>{pv.names.join(', ')}{pv.users > pv.names.length ? ` va yana ${pv.users - pv.names.length} ta` : ''}</small>}</div>
        {pv.added.length > 0 && <><h5 className="ps-h add">+ {pv.added.length} ta ruxsat qo'shiladi</h5><div className="tags">{pv.added.map((c) => <span key={c} className="tag green">{names[c] || c}</span>)}</div></>}
        {pv.removed.length > 0 && <><h5 className="ps-h del">− {pv.removed.length} ta ruxsat olib tashlanadi</h5><div className="tags">{pv.removed.map((c) => <span key={c} className="tag red">{names[c] || c}</span>)}</div></>}
        {pv.added.length + pv.removed.length === 0 && <p className="mut">Ruxsatlar o'zgarmaydi — faqat «Yangi» belgilari olinadi.</p>}
        <small className="hint">Bog'liq ruxsatlar avtomatik qo'shilgan. O'zgarish ruxsatlar jurnaliga yoziladi.</small>
      </div>
    </Modal>
  )
}

function NewPos({ onClose, onDone }) {
  const toast = useToast()
  const [n, setN] = useState('')
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const go = async () => {
    setBusy(true)
    try { const p = await api.post('/positions', { name: n, note }); toast(`«${p.name}» qo'shildi`); onDone(p) } catch (e) { toast(e.message, 'err'); setBusy(false) }
  }
  return (
    <Modal icon={Plus} title="Yangi bo'lim lavozimi" onClose={onClose}
      footer={<><button className="btn ghost" onClick={onClose}>Bekor qilish</button><button className="btn primary" disabled={busy || n.trim().length < 2} onClick={go}><Plus size={16} />Qo'shish</button></>}>
      <label className="field"><span>Bo'lim nomi</span><input value={n} onChange={(e) => setN(e.target.value)} placeholder="masalan: Metrologiya bo'limi" autoFocus /></label>
      <label className="field"><span>Izoh (ixtiyoriy)</span><input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Bo'lim vazifasi" /></label>
      <small className="hint">Lavozim ruxsatlarsiz yaratiladi — keyin kerakli bo'limlarni belgilaysiz. Bo'lim xodimlari butun viloyat ma'lumotini ko'radi.</small>
    </Modal>
  )
}

/** Xodimlar → Ruxsatlar (faqat sadmin): lavozimlar ro'yxati, umumiy ruxsatlar muharriri va jurnal */
export default function Positions() {
  const toast = useToast()
  const nav = useNavigate()
  const { boot } = useAuth()
  const names = useMemo(() => Object.fromEntries((boot.perms || []).map((p) => [p.code, p.name])), [boot])
  const [d, setD] = useState(null)
  const [sel, setSel] = useState(null)
  const [draft, setDraft] = useState([])
  const [view, setView] = useState('edit')        // edit | log
  const [add, setAdd] = useState(false)
  const [pv, setPv] = useState(null)
  const [busy, setBusy] = useState(false)
  const [ren, setRen] = useState(null)
  const [users, setUsers] = useState(null)
  const [del, setDel] = useState(false)
  const load = (keep) => api.get('/positions').then((r) => {
    setD(r)
    const p = r.items.find((x) => x.id === (keep ?? sel)) || r.items[0]
    if (p) { setSel(p.id); setDraft(p.perms) }
  }).catch((e) => toast(e.message, 'err'))
  useEffect(() => { load() }, [])
  const pos = d?.items.find((x) => x.id === sel)
  useEffect(() => { setUsers(null); if (pos) api.get(`/positions/${pos.id}/users`).then(setUsers).catch(() => setUsers([])) }, [pos?.id, pos?.users])
  const tumanSet = useMemo(() => new Set(d?.tuman_allowed || []), [d])
  const guestSet = useMemo(() => new Set(d?.guest_allowed || []), [d])
  const fresh = useMemo(() => new Set(pos?.new || []), [pos])
  if (!d) return <Spinner />
  const dirty = pos && (!same(draft, pos.perms) || pos.new.length > 0)
  const pick = (p) => {
    if (pos && !same(draft, pos.perms) && !window.confirm("Saqlanmagan o'zgarishlar bor. Boshqa lavozimga o'tilsinmi?")) return
    setSel(p.id); setDraft(p.perms); setView('edit'); setRen(null)
  }
  const preview = async () => {
    setBusy(true)
    try { setPv(await api.post(`/positions/${pos.id}/preview`, { perms: draft })) } catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  const save = async () => {
    setBusy(true)
    try { await api.patch(`/positions/${pos.id}`, { perms: draft }); toast('Ruxsatlar saqlandi'); setPv(null); await load(pos.id) }
    catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  const rename = async () => {
    try { await api.patch(`/positions/${pos.id}`, { name: ren.name, note: ren.note }); toast('Saqlandi'); setRen(null); load(pos.id) } catch (e) { toast(e.message, 'err') }
  }
  const remove = async () => {
    try { await api.del(`/positions/${pos.id}`); toast(`«${pos.name}» o'chirildi`); setDel(false); setSel(null); load(-1) } catch (e) { toast(e.message, 'err'); setDel(false) }
  }
  const sys = d.items.filter((p) => p.kind === 'system')
  const bol = d.items.filter((p) => p.kind === 'bolim')
  const Item = (p) => {
    const I = ICON[p.key] || Building2
    return (
      <button key={p.id} type="button" className={`ps-item ${p.id === sel ? 'on' : ''} ${p.scope}`} onClick={() => pick(p)}>
        <span className="ic"><I size={17} /></span>
        <span className="tx"><b>{p.name}</b><small>{p.perms.length} ta ruxsat · {p.users} ta xodim</small></span>
        {p.new.length > 0 && <span className="pe-new" title="Katalogga qo'shilgan, hali ko'rib chiqilmagan ruxsatlar">{p.new.length} yangi</span>}
      </button>)
  }
  return (
    <div className="ps">
      <aside className="card ps-side">
        <div className="ps-sec">Tizim lavozimlari</div>
        {sys.map(Item)}
        <div className="ps-sec">Bo'lim lavozimlari <small>butun viloyat</small></div>
        {bol.length === 0 && <p className="mut ps-empty">Hali bo'lim qo'shilmagan.</p>}
        {bol.map(Item)}
        <button className="btn ghost ps-add" onClick={() => setAdd(true)}><Plus size={16} />Bo'lim qo'shish</button>
        <div className="ps-adm"><Info size={14} /><span><b>Admin</b> — ruxsatlari har bir xodimga alohida belgilanadi (Adminlar tabi → xodim → Sozlamalar).</span></div>
        <button type="button" className={`ps-item log ${view === 'log' ? 'on' : ''}`} onClick={() => setView('log')}>
          <span className="ic"><History size={17} /></span><span className="tx"><b>Ruxsatlar jurnali</b><small>barcha o'zgarishlar, Excel</small></span></button>
      </aside>
      <section className="ps-main">
        {view === 'log' ? <PermLog /> : !pos ? <div className="card pad mut">Lavozimni tanlang.</div> : (
          <>
            <div className="card pad ps-head">
              {ren ? (
                <div className="ps-ren">
                  <input value={ren.name} onChange={(e) => setRen({ ...ren, name: e.target.value })} autoFocus aria-label="Nomi" />
                  <input value={ren.note} onChange={(e) => setRen({ ...ren, note: e.target.value })} placeholder="Izoh" aria-label="Izoh" />
                  <button className="btn primary sm" onClick={rename}><Save size={15} />Saqlash</button><button className="btn ghost sm" onClick={() => setRen(null)}><X size={15} /></button>
                </div>) : (
                <div className="ps-tt">
                  <h3>{pos.name}</h3>
                  <span className={`tag ${pos.scope === 'tuman' ? 'green' : pos.scope === 'mehmon' ? 'pink' : 'blue'}`}>{pos.scope === 'tuman' ? 'Tuman doirasi' : pos.scope === 'mehmon' ? "Faqat ko'rish" : 'Butun viloyat'}</span>
                  {pos.kind === 'system' && <span className="tag">Tizim lavozimi</span>}
                  <button className="btn ghost sm" onClick={() => setRen({ name: pos.name, note: pos.note })}><Pencil size={14} />Nomi</button>
                  {pos.kind === 'bolim' && <button className="btn ghost sm del" onClick={() => setDel(true)} disabled={pos.users > 0} title={pos.users ? "Xodimi bor lavozimni o'chirib bo'lmaydi" : ''}><Trash2 size={14} />O'chirish</button>}
                </div>)}
              <p className="sub">{pos.note || (pos.scope === 'mehmon'
                ? "Mehmon butun viloyat ma'lumotini faqat ko'radi va solishtiradi: R-Dinamika, Dinamika, R-AG, CAS Dinamika (nomma-nom ro'yxat bilan) va Xarita. Yuklab olish, Telegramga yuborish va asl PDF hech qachon berilmaydi; hisob muddati tugagach avtomatik bloklanadi."
                : pos.scope === 'tuman'
                ? "Tuman xodimlari faqat o'zlariga biriktirilgan tuman(lar) ma'lumotini ko'radi (Dinamika, R-Dinamika va R-AG — barcha tumanlar). Viloyat darajasidagi bo'limlar (yuklash, sozlamalar, Telegram, Kunlik topshiriq…) bu ro'yxatda yo'q."
                : pos.kind === 'bolim' ? "Bo'lim xodimlari belgilangan ruxsatlar doirasida butun viloyat ma'lumotini ko'radi va amallarni bajaradi." : "Rahbarlar belgilangan ruxsatlar doirasida butun viloyat ma'lumotini ko'radi.")}</p>
              <div className="ps-users">
                <UsersIcon size={15} /><b>{pos.users} ta xodim</b>
                {users?.slice(0, 12).map((u) => <button key={u.id} className={`chip ${u.is_active ? '' : 'off'}`} onClick={() => nav(`/xodimlar/${u.id}`)} title={u.exception ? 'Alohida istisnosi bor' : ''}>{u.full_name || u.username}{u.exception && <i className="ps-ex">istisno</i>}</button>)}
                {users && users.length > 12 && <span className="mut">+{users.length - 12}</span>}
                {pos.updated_by && <small className="mut ps-upd">Oxirgi o'zgarish: {pos.updated_by}, {dt(pos.updated_at)}</small>}
              </div>
            </div>
            {pos.new.length > 0 && <div className="card ps-fresh"><AlertTriangle size={17} /><span><b>{pos.new.length} ta yangi ruxsat</b> katalogga qo'shilgan — avtomatik berilmagan. Ko'rib chiqib, keraklisini belgilang va saqlang.</span></div>}
            <div className="card pad">
              <PermEditor key={pos.id} collapsed catalog={boot.perms} presets={boot.presets || []} value={draft} onChange={setDraft} allowed={pos.scope === 'tuman' ? tumanSet : pos.scope === 'mehmon' ? guestSet : null} fresh={fresh}
                title="Lavozimning umumiy ruxsatlari" />
            </div>
            <div className={`card ps-bar ${dirty ? 'dirty' : ''}`}>
              <span className="mut">{same(draft, pos.perms) ? (pos.new.length ? "Yangi ruxsatlar ko'rib chiqilmagan" : "O'zgarish yo'q") : `+${draft.filter((c) => !pos.perms.includes(c)).length} / −${pos.perms.filter((c) => !draft.includes(c)).length} saqlanmagan o'zgarish`}</span>
              <div className="spacer" />
              <button className="btn ghost" disabled={same(draft, pos.perms)} onClick={() => setDraft(pos.perms)}><Undo2 size={16} />Bekor qilish</button>
              <button className="btn primary" disabled={!dirty || busy} onClick={preview}><Save size={16} />Saqlash</button>
            </div>
          </>)}
      </section>
      {pv && <ConfirmSave pos={pos} pv={pv} names={names} busy={busy} onOk={save} onClose={() => setPv(null)} />}
      {add && <NewPos onClose={() => setAdd(false)} onDone={(p) => { setAdd(false); load(p.id) }} />}
      {del && <Modal icon={Trash2} title="Bo'lim lavozimini o'chirish" onClose={() => setDel(false)}
        footer={<><button className="btn ghost" onClick={() => setDel(false)}>Bekor qilish</button><button className="btn danger" onClick={remove}><Trash2 size={16} />O'chirish</button></>}>
        <div className="confirm-body"><b>{pos.name}</b> lavozimi o'chiriladi. Unda xodim yo'q. Amal ruxsatlar jurnaliga yoziladi.</div></Modal>}
    </div>
  )
}
