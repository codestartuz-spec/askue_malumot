import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Ban, Bot, CheckCircle2, Pencil, Phone, Plus, RefreshCw, ScrollText, Search, Send, Trash2, UserCheck, Users, UsersRound } from 'lucide-react'
import { api } from '../api'
import { Confirm, Empty, Modal, Spinner, useToast } from '../ui'
import { dt } from '../fmt'
import TgBotLink from '../TgBot'
import Compose from './Compose'
import { Journal } from './Messages'

// Bot foydalanuvchilari (botga /start bosganlar) va bot guruhlari. Bot guruhiga xabar — har bir a'zoga bot orqali shaxsan.
const who = (u) => u.name || (u.username ? `@${u.username}` : u.chat_id)

function UsersTab({ users, groups, reload }) {
  const toast = useToast()
  const [q, setQ] = useState('')
  const [g, setG] = useState('')
  const [flt, setFlt] = useState('')
  const [sel, setSel] = useState(new Set())
  const [ask, setAsk] = useState(false)
  const [busy, setBusy] = useState(false)
  const gname = useMemo(() => Object.fromEntries(groups.map((x) => [x.id, x.name])), [groups])
  const shown = users.filter((u) => (!g || (g === '-' ? u.groups.length === 0 : u.groups.includes(Number(g))))
    && (!flt || (flt === 'staff' ? u.user : flt === 'guest' ? !u.user : flt === 'blocked' ? u.blocked : true))
    && (!q.trim() || `${u.name} ${u.username} ${u.phone} ${u.chat_id} ${u.user?.full_name || ''} ${u.user?.username || ''}`.toLowerCase().includes(q.trim().toLowerCase())))
  const all = shown.length > 0 && shown.every((u) => sel.has(u.chat_id))
  const flip = (id) => setSel((s) => { const n = new Set(s); n.has(id) ? n.delete(id) : n.add(id); return n })
  const run = async (fn, ok) => { setBusy(true); try { await fn(); toast(ok); setSel(new Set()); await reload() } catch (e) { toast(e.message, 'err') } finally { setBusy(false) } }
  const addTo = (gid) => gid && run(() => api.post(`/tgbot/groups/${gid}/members`, { chat_ids: [...sel], add: true }), `«${gname[gid]}» guruhiga qo'shildi`)
  const delFrom = (gid) => gid && run(() => api.post(`/tgbot/groups/${gid}/members`, { chat_ids: [...sel], add: false }), `«${gname[gid]}» guruhidan chiqarildi`)
  const nStaff = users.filter((u) => u.user).length, nBlocked = users.filter((u) => u.blocked).length
  return (
    <div className="card tcard">
      <div className="filters pad-f bu-f">
        <div className="chips">{[['', `Hammasi (${users.length})`], ['staff', `Xodimlar (${nStaff})`], ['guest', `Bog'lanmagan (${users.length - nStaff})`], ['blocked', `Bloklagan (${nBlocked})`]].map(([k, l]) => (
          <button key={k} className={`chip ${flt === k ? 'on' : ''}`} onClick={() => setFlt(k)}>{l}</button>))}</div>
        <select value={g} onChange={(e) => setG(e.target.value)}><option value="">Barcha guruhlar</option><option value="-">Guruhsiz</option>{groups.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select>
        <div className="searchbar sm"><Search size={16} /><input placeholder="Ism, @username, telefon yoki xodim…" value={q} onChange={(e) => setQ(e.target.value)} /></div>
      </div>
      {sel.size > 0 && <div className="bu-bar">
        <b>{sel.size} ta tanlandi</b>
        <select value="" disabled={busy || !groups.length} onChange={(e) => addTo(e.target.value)}><option value="">＋ Guruhga qo'shish…</option>{groups.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select>
        <select value="" disabled={busy || !groups.length} onChange={(e) => delFrom(e.target.value)}><option value="">－ Guruhdan chiqarish…</option>{groups.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select>
        <span className="grow" />
        <button className="btn ghost del sm" disabled={busy} onClick={() => setAsk(true)}><Trash2 size={14} />Ro'yxatdan o'chirish</button>
        <button className="btn ghost sm" onClick={() => setSel(new Set())}>Bekor qilish</button></div>}
      {shown.length === 0 ? <Empty icon={Bot}>{users.length ? 'Topilmadi.' : "Hali hech kim botga /start bosmagan."}</Empty> : (
        <div className="tbl-scroll"><table className="list bu-tbl">
          <thead><tr><th className="ck"><input type="checkbox" checked={all} onChange={(e) => setSel(e.target.checked ? new Set(shown.map((u) => u.chat_id)) : new Set())} aria-label="Hammasini tanlash" /></th>
            <th>Telegram foydalanuvchi</th><th>Telefon</th><th>Tizimdagi xodim</th><th>Bot guruhlari</th><th>Birinchi / oxirgi</th><th>Holat</th></tr></thead>
          <tbody>{shown.map((u) => (
            <tr key={u.chat_id} className={sel.has(u.chat_id) ? 'sel' : ''} onClick={() => flip(u.chat_id)}>
              <td className="ck"><input type="checkbox" checked={sel.has(u.chat_id)} onChange={() => flip(u.chat_id)} onClick={(e) => e.stopPropagation()} /></td>
              <td><b>{u.name || '—'}</b>{u.username && <small className="mut"> @{u.username}</small>}<div className="mono mut sm">{u.chat_id}</div></td>
              <td className="nowrap">{u.phone ? <><Phone size={13} /> {u.phone}</> : <span className="mut">—</span>}</td>
              <td>{u.user ? <span className="tag green" title={`@${u.user.username}`}><UserCheck size={12} />{u.user.full_name || u.user.username}</span> : <span className="mut">bog'lanmagan</span>}</td>
              <td>{u.groups.length ? <div className="tags">{u.groups.map((id) => <span key={id} className="tag blue">{gname[id]}</span>)}</div> : <span className="mut">—</span>}</td>
              <td className="nowrap mut sm">{u.first_seen ? dt(u.first_seen) : '—'}<br />{dt(u.last_seen)}</td>
              <td>{u.blocked ? <span className="tag red"><Ban size={12} />Botni bloklagan</span> : <span className="tag green"><CheckCircle2 size={12} />Faol</span>}</td>
            </tr>))}</tbody></table></div>)}
      {ask && <Confirm danger title="Ro'yxatdan o'chirish" ok="O'chirish" onCancel={() => setAsk(false)}
        onOk={() => { setAsk(false); run(() => api.post('/tgbot/users/delete', { chat_ids: [...sel] }), "O'chirildi") }}>
        {sel.size} ta foydalanuvchi bot ro'yxatidan va barcha bot guruhlaridan o'chirilsinmi? Ular botga qayta /start bossa, ro'yxatda yana paydo bo'ladi. Xodim profilidagi chat ID o'zgarmaydi.</Confirm>}
    </div>)
}

function GroupModal({ g, users, onClose, onSaved }) {
  const toast = useToast()
  const [f, setF] = useState({ name: g?.name || '', note: g?.note || '' })
  const [sel, setSel] = useState(() => new Set(users.filter((u) => g && u.groups.includes(g.id)).map((u) => u.chat_id)))
  const [q, setQ] = useState('')
  const [busy, setBusy] = useState(false)
  const shown = users.filter((u) => !q.trim() || `${u.name} ${u.username} ${u.phone} ${u.user?.full_name || ''}`.toLowerCase().includes(q.trim().toLowerCase()))
  const flip = (id) => setSel((s) => { const n = new Set(s); n.has(id) ? n.delete(id) : n.add(id); return n })
  const save = async () => {
    setBusy(true)
    try { const body = { ...f, chat_ids: [...sel] }; await (g ? api.put(`/tgbot/groups/${g.id}`, body) : api.post('/tgbot/groups', body)); toast('Saqlandi'); onSaved(); onClose() }
    catch (e) { toast(e.message, 'err'); setBusy(false) }
  }
  return (
    <Modal wide icon={UsersRound} title={g ? `Guruh: ${g.name}` : 'Yangi bot guruhi'} onClose={onClose}
      footer={<><span className="mut">{sel.size} ta a'zo</span><span className="grow" /><button className="btn ghost" onClick={onClose}>Bekor qilish</button>
        <button className="btn primary" disabled={busy || f.name.trim().length < 2} onClick={save}>Saqlash</button></>}>
      <div className="two">
        <label className="field"><span>Guruh nomi</span><input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} maxLength={120} placeholder="Masalan: Tuman muhandislari" autoFocus /></label>
        <label className="field"><span>Izoh</span><input value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} maxLength={300} /></label>
      </div>
      <div className="perm-title"><Users size={16} />A'zolar <span className="grow" />
        <button type="button" className="btn ghost sm" onClick={() => setSel(new Set([...sel, ...shown.map((u) => u.chat_id)]))}>Ko'ringanlarni belgilash</button>
        <button type="button" className="btn ghost sm" onClick={() => setSel(new Set())}>Tozalash</button></div>
      <div className="searchbar sm"><Search size={16} /><input placeholder="Qidirish…" value={q} onChange={(e) => setQ(e.target.value)} /></div>
      <div className="bu-pick">{shown.map((u) => (
        <label key={u.chat_id} className={`check bu-p ${sel.has(u.chat_id) ? 'on' : ''}`}><input type="checkbox" checked={sel.has(u.chat_id)} onChange={() => flip(u.chat_id)} />
          <span><b>{who(u)}</b><small>{u.user ? (u.user.full_name || u.user.username) : u.username ? `@${u.username}` : u.chat_id}{u.blocked ? ' · bloklagan' : ''}</small></span></label>))}
        {shown.length === 0 && <span className="mut">Topilmadi</span>}</div>
    </Modal>)
}

function GroupsTab({ users, groups, reload }) {
  const toast = useToast()
  const [edit, setEdit] = useState(null)        // null | 'new' | group
  const [del, setDel] = useState(null)
  return (<>
    <div className="row-btns"><button className="btn primary" onClick={() => setEdit('new')}><Plus size={16} />Yangi guruh</button>
      <span className="hint">Guruhga botga /start bosgan istalgan foydalanuvchini qo'shasiz. Bir kishi bir nechta guruhda bo'lishi mumkin.</span></div>
    {groups.length === 0 ? <div className="card pad"><Empty icon={UsersRound}>Hali bot guruhi yo'q.</Empty></div> : (
      <div className="bu-groups">{groups.map((g) => (
        <div key={g.id} className="card pad bu-g">
          <div className="bu-g-h"><UsersRound size={20} /><b>{g.name}</b><span className="grow" />
            <button className="icon-btn" title="Tahrirlash" onClick={() => setEdit(g)}><Pencil size={15} /></button>
            <button className="icon-btn danger" title="O'chirish" onClick={() => setDel(g)}><Trash2 size={15} /></button></div>
          {g.note && <p className="mut sm">{g.note}</p>}
          <div className="bu-g-n"><span><b>{g.members}</b> a'zo</span>{g.blocked > 0 && <span className="tag red">{g.blocked} bloklagan</span>}</div>
          <div className="tags">{users.filter((u) => u.groups.includes(g.id)).slice(0, 8).map((u) => <span key={u.chat_id} className="tag">{who(u)}</span>)}
            {g.members > 8 && <span className="tag blue">+{g.members - 8}</span>}</div>
          <small className="mut">{g.created_by} · {dt(g.created_at)}</small>
        </div>))}</div>)}
    {edit && <GroupModal g={edit === 'new' ? null : edit} users={users} onClose={() => setEdit(null)} onSaved={reload} />}
    {del && <Confirm danger title="Guruhni o'chirish" ok="O'chirish" onCancel={() => setDel(null)}
      onOk={() => { const g = del; setDel(null); api.del(`/tgbot/groups/${g.id}`).then(() => { toast("O'chirildi"); reload() }).catch((e) => toast(e.message, 'err')) }}>
      «{del.name}» guruhi o'chirilsinmi? A'zolar bot ro'yxatida qoladi.</Confirm>}
  </>)
}

export default function BotUsers() {
  const toast = useToast()
  const [sp, setSp] = useSearchParams()
  const [users, setUsers] = useState(null)
  const [groups, setGroups] = useState([])
  const load = () => Promise.all([api.get('/tgbot/users'), api.get('/tgbot/groups')]).then(([u, g]) => { setUsers(u); setGroups(g) }).catch((e) => toast(e.message, 'err'))
  useEffect(() => { load() }, [])
  const TABS = [{ k: 'royxat', label: 'Bot foydalanuvchilari', icon: Bot }, { k: 'guruhlar', label: 'Bot guruhlari', icon: UsersRound },
    { k: 'yuborish', label: 'Xabar yuborish', icon: Send }, { k: 'jurnal', label: 'Jurnal', icon: ScrollText }]
  const tab = TABS.find((t) => t.k === sp.get('t'))?.k || 'royxat'
  const chats = groups.map((g) => ({ id: g.id, title: g.name, kind: 'bot guruhi', members: g.members, is_active: g.members > 0 }))
  return (
    <div className="settings msgs bu">
      <div className="card head-card">
        <div className="titles"><h2 className="ttl">Telegram bot foydalanuvchilari</h2>
          <p className="sub">Botga /start bosganlar ro'yxati, bot guruhlari va ularga bot orqali shaxsiy xabar yuborish. Har bir xabar jurnalga yoziladi — kim va qachon «Tanishdim» bosgani ko'rinadi.</p></div>
        <div className="filters"><div className="spacer" /><TgBotLink label="Botga o'tish" /><button className="icon-btn" title="Yangilash" onClick={load}><RefreshCw size={16} /></button></div>
      </div>
      <div className="tabs" role="tablist">
        {TABS.map((t) => (
          <button key={t.k} role="tab" aria-selected={t.k === tab} className={`tab ${t.k === tab ? 'on' : ''}`} onClick={() => setSp({ t: t.k }, { replace: true })}>
            <t.icon size={18} /><span>{t.label}</span></button>))}
        <i className="tab-glow" style={{ '--i': TABS.findIndex((t) => t.k === tab), '--n': TABS.length }} />
      </div>
      {!users ? <Spinner /> : <>
        {tab === 'royxat' && <UsersTab users={users} groups={groups} reload={load} />}
        {tab === 'guruhlar' && <GroupsTab users={users} groups={groups} reload={load} />}
        {tab === 'yuborish' && <Compose bot chats={chats} endpoint="/tgbot/send" statusPath="/tgbot/send/" />}
        {tab === 'jurnal' && <Journal only="bot" />}
      </>}
    </div>)
}
