import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { UserPlus, ShieldCheck, Ban, CheckCircle2, KeyRound, Crown, Phone, Send, Trash2, Search, ChevronDown, Users as UsersIcon, UserCheck, UserX, Wand2, X, MapPinned, Save, ChevronRight, IdCard } from 'lucide-react'
import { api } from '../api'
import { useAuth } from '../auth'
import { Modal, Spinner, useToast } from '../ui'
import { dt } from '../fmt'

export const initials = (u) => (u.full_name || u.username || '?').trim().split(/\s+/).slice(0, 2).map((w) => w[0]).join('').toUpperCase()
export const hue = (s) => [...s].reduce((a, c) => (a * 31 + c.charCodeAt(0)) % 360, 7)

export function PermEditor({ catalog, presets, value, onChange }) {
  const groups = useMemo(() => [...new Set(catalog.map((p) => p.group))], [catalog])
  const [open, setOpen] = useState(() => new Set(groups))
  const set = new Set(value)
  const name = (c) => catalog.find((x) => x.code === c)?.name
  // Bog'liqlik zanjiri (masalan: yangilash → kiritish → ko'rish) oxirigacha yopiladi
  const up = (v) => { let ch = true; while (ch) { ch = false; catalog.forEach((p) => { if (v.has(p.code) && p.needs && !v.has(p.needs)) { v.add(p.needs); ch = true } }) } return v }
  const down = (v) => { let ch = true; while (ch) { ch = false; catalog.forEach((p) => { if (v.has(p.code) && p.needs && !v.has(p.needs)) { v.delete(p.code); ch = true } }) } return v }
  const toggle = (p) => {
    const v = new Set(value)
    if (v.has(p.code)) { v.delete(p.code); down(v) } else { v.add(p.code); up(v) }
    onChange([...v])
  }
  const group = (g, on) => {
    const v = new Set(value)
    catalog.filter((p) => p.group === g).forEach((p) => (on ? v.add(p.code) : v.delete(p.code)))
    onChange([...(on ? up(v) : down(v))])
  }
  const preset = (codes) => onChange([...up(new Set(codes))])
  // Bo'lim ichidagi to'plam: faqat shu bo'lim ruxsatlarini almashtiradi, boshqalarga tegmaydi
  const groupPreset = (g, codes) => {
    const v = new Set(value.filter((c) => catalog.find((x) => x.code === c)?.group !== g))
    codes.forEach((c) => v.add(c))
    onChange([...up(down(v))])
  }
  const globalPresets = presets.filter((p) => !p.group)
  return (
    <>
      <div className="perm-title"><ShieldCheck size={17} />Ruxsatlar <span className="perm-count">{value.length} / {catalog.length}</span></div>
      <div className="presets">
        <span><Wand2 size={14} />Tez belgilash:</span>
        {globalPresets.map((p) => <button key={p.name} className="chip" title={p.hint} onClick={() => preset(p.codes)}>{p.name}</button>)}
        <button className="chip" onClick={() => preset(catalog.map((p) => p.code))}>Hammasi</button>
        <button className="chip danger" onClick={() => preset([])}><X size={12} />Tozalash</button>
      </div>
      <div className="perm-acc">
        {groups.map((g) => {
          const items = catalog.filter((p) => p.group === g)
          const n = items.filter((p) => set.has(p.code)).length
          const isOpen = open.has(g)
          return (
            <div key={g} className={`pa ${isOpen ? 'open' : ''} ${n ? 'has' : ''}`}>
              <button className="pa-h" onClick={() => setOpen((s) => { const x = new Set(s); x.has(g) ? x.delete(g) : x.add(g); return x })}>
                <b>{g}</b><span className={`pa-n ${n === items.length ? 'all' : n ? 'some' : ''}`}>{n} / {items.length}</span><ChevronDown size={16} className="pa-ch" /></button>
              {isOpen && (
                <div className="pa-b">
                  <div className="pa-tools">
                    {presets.filter((p) => p.group === g).map((p) => <button key={p.name} className="pa-pre" title={p.hint} onClick={() => groupPreset(g, p.codes)}><Wand2 size={12} />{p.name}</button>)}
                    <button onClick={() => group(g, true)}>Hammasini belgilash</button><button onClick={() => group(g, false)}>Olib tashlash</button></div>
                  {g === "Yo'qotishlar" && <div className="pa-note">Menyuda: <b>Yo'qotishlar</b> ← «jadval» ruxsati • <b>Yo'qotishlar → Dashboard</b> ← «dashboard» ruxsati • <b>Kiritish va sozlamalar</b> ← kiritish, tarix yoki sozlamalar ruxsatlaridan biri. Sahifa ichidagi tablar ham shu ruxsatlarga qarab ko'rinadi.</div>}
                  {items.map((p) => (
                    <label key={p.code} className="check perm"><input type="checkbox" checked={set.has(p.code)} onChange={() => toggle(p)} />
                      <span><b>{p.name}</b><small>{p.desc}{p.needs ? ` • «${name(p.needs)}» ruxsati ham kerak` : ''}</small></span></label>))}
                </div>)}
            </div>)
        })}
      </div>
    </>
  )
}

export const ROLE_ORDER = ['admin', 'rahbar', 'tuman', 'muhandis']
export const TUMAN_ROLES = ['tuman', 'muhandis']
export const isTuman = (r) => TUMAN_ROLES.includes(r)

/** Tuman rahbari uchun: «hamma tuman» yoki tanlangan tumanlar */
export function DistrictPicker({ districts, mode, ids, onChange }) {
  const set = new Set(ids)
  const flip = (id) => { const s = new Set(set); s.has(id) ? s.delete(id) : s.add(id); onChange(mode, [...s]) }
  return (
    <div className="rl-dist">
      <div className="perm-title"><MapPinned size={17} />Biriktirilgan tumanlar</div>
      <div className="rl-seg">
        <button className={mode === 'all' ? 'on' : ''} onClick={() => onChange('all', ids)}>Barcha tumanlar</button>
        <button className={mode === 'selected' ? 'on' : ''} onClick={() => onChange('selected', ids)}>Tanlangan tumanlar</button>
      </div>
      {mode === 'selected' && (
        <>
          <div className="rl-tools"><button onClick={() => onChange(mode, districts.map((d) => d.id))}>Hammasini belgilash</button><button onClick={() => onChange(mode, [])}>Tozalash</button>
            <span className="mut">{ids.length} / {districts.length} ta</span></div>
          <div className="rl-grid">{districts.map((d) => (
            <label key={d.id} className={`check rl-d ${set.has(d.id) ? 'on' : ''}`}><input type="checkbox" checked={set.has(d.id)} onChange={() => flip(d.id)} /><span>{d.name}{!d.active && <em> (nofaol)</em>}</span></label>))}
          </div>
          {ids.length === 0 && <small className="hint warn">Hech bo'lmaganda bitta tuman belgilang — aks holda xodim hech narsa ko'rmaydi.</small>}
        </>)}
    </div>
  )
}

/** Xodim formasi: yangi xodim (modal ichida) va xodim sahifasidagi «Sozlamalar» tabi uchun umumiy */
export function UserForm({ u, catalog, presets, roles, onSaved, onCancel }) {
  const toast = useToast()
  const { user: me, reload } = useAuth()
  const isNew = !u
  const [districts, setDistricts] = useState([])
  useEffect(() => { api.get('/districts').then((r) => setDistricts(r.items)).catch(() => {}) }, [])
  const [starters, setStarters] = useState([])
  useEffect(() => { api.get('/telegram/starters').then(setStarters).catch(() => {}) }, [])
  const init = () => ({ username: '', full_name: u?.full_name || '', password: '', phone: u?.phone || '', chat_id: u?.chat_id || '', tabel: u?.tabel || '',
    role: u?.role || (me.is_super ? 'admin' : 'tuman'), district_mode: u?.district_mode || 'selected', districts: u?.districts || [],
    perms: u?.own_perms || ['view.konsentrator', 'view.aloqa', 'view.obxod', 'loss.view', 'loss.analysis'] })
  const [f, setF] = useState(init)
  useEffect(() => { setF(init()) }, [u?.id, u?.role, u?.full_name, u?.phone, u?.chat_id, u?.tabel, u?.district_mode, JSON.stringify(u?.districts), JSON.stringify(u?.own_perms)])  
  const [busy, setBusy] = useState(false)
  const self = u?.id === me.id
  const save = async () => {
    setBusy(true)
    try {
      const roleBody = u?.is_super || self ? {} : { role: f.role, district_mode: isTuman(f.role) ? f.district_mode : 'all', districts: f.districts,
        ...(f.role === 'admin' && me.is_super ? { perms: f.perms } : {}) }
      if (isNew) await api.post('/users', { username: f.username, full_name: f.full_name, password: f.password, phone: f.phone, chat_id: f.chat_id, tabel: f.tabel, ...roleBody })
      else await api.patch(`/users/${u.id}`, { full_name: f.full_name, phone: f.phone, chat_id: f.chat_id, tabel: f.tabel, ...roleBody, ...(f.password ? { password: f.password } : {}) })
      toast('Saqlandi'); setF((x) => ({ ...x, password: '' })); if (self) reload(); onSaved?.()
    } catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  const bad = busy || (isNew && (!f.username || !f.password)) || (isTuman(f.role) && f.district_mode === 'selected' && f.districts.length === 0 && !u?.is_super)
  return (
    <>
      <div className="two">
        {isNew && <label className="field"><span>Login</span><input value={f.username} onChange={(e) => setF({ ...f, username: e.target.value })} autoComplete="off" /></label>}
        <label className="field"><span>F.I.Sh.</span><input value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} /></label>
        <label className="field"><span><IdCard size={14} />Tabel raqami</span><input value={f.tabel} onChange={(e) => setF({ ...f, tabel: e.target.value })} placeholder="masalan: 10229" autoComplete="off" /></label>
        <label className="field"><span><Phone size={14} />Telefon raqami</span><input value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} placeholder="+998 90 123 45 67" inputMode="tel" /></label>
        <label className="field"><span><Send size={14} />Telegram chat ID</span><input value={f.chat_id} onChange={(e) => setF({ ...f, chat_id: e.target.value })} placeholder="Botga /start bosganda keladi" inputMode="numeric" />
          {starters.length > 0 && <select className="sel-sm" value="" onChange={(e) => e.target.value && setF({ ...f, chat_id: e.target.value })}><option value="">Botga /start bosganlardan tanlash…</option>{starters.map((s) => <option key={s.chat_id} value={s.chat_id}>{s.name || s.username || s.chat_id} ({s.chat_id})</option>)}</select>}</label>
        <label className="field"><span><KeyRound size={14} />{isNew ? 'Parol' : 'Yangi parol (ixtiyoriy)'}</span><input type="text" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} autoComplete="new-password" /></label>
      </div>
      {u?.is_super ? <small className="hint">Sadmin barcha ruxsatlarga ega — ularni o'zgartirib bo'lmaydi.</small> : self ? <small className="hint">O'zingizning rol va ruxsatlaringizni o'zgartira olmaysiz.</small> : (<>
        <div className="perm-title"><ShieldCheck size={17} />Rol</div>
        <div className="rl-roles">{ROLE_ORDER.filter((r) => roles[r] && (me.is_super || r !== 'admin')).map((r) => (
          <button key={r} className={`rl-role ${f.role === r ? 'on' : ''}`} onClick={() => setF({ ...f, role: r, district_mode: isTuman(r) ? 'selected' : 'all' })}>
            <b>{roles[r].title}</b><small>{roles[r].hint}</small></button>))}</div>
        {isTuman(f.role) && <DistrictPicker districts={districts} mode={f.district_mode} ids={f.districts} onChange={(m, ids) => setF({ ...f, district_mode: m, districts: ids })} />}
        {f.role === 'admin' && me.is_super && <PermEditor catalog={catalog} presets={presets} value={f.perms} onChange={(perms) => setF({ ...f, perms })} />}
        {f.role === 'admin' && !me.is_super && <small className="hint">Admin ruxsatlarini faqat sadmin belgilaydi.</small>}
        {f.role !== 'admin' && <small className="hint">Ruxsatlar rol bilan avtomatik belgilanadi: ko'rish, tahlil, solishtirish va yuklab olish. Yuklash, o'chirish, sozlamalar va Telegram — berilmaydi.</small>}
        {f.role === 'admin' && <small className="hint">Bog'liq ruxsatlar avtomatik belgilanadi (masalan, UB bo'limini tahrirlash uchun «UB bo'limlari sahifasi» kerak). Ruxsat berilmasa — sahifa menyuda ko'rinmaydi va server ham so'rovni rad etadi.</small>}</>)}
      <div className="uf-bar">{onCancel && <button className="btn ghost" onClick={onCancel}>Bekor qilish</button>}
        <button className="btn primary" disabled={bad} onClick={save}><Save size={16} />Saqlash</button></div>
    </>
  )
}

export function DeleteModal({ u, onClose, onDone }) {
  const toast = useToast()
  const [t, setT] = useState('')
  const [busy, setBusy] = useState(false)
  const go = async () => {
    setBusy(true)
    try { await api.del(`/users/${u.id}`); toast(`«${u.username}» o'chirildi`); onDone(); onClose() }
    catch (e) { toast(e.message, 'err'); setBusy(false) }
  }
  return (
    <Modal icon={Trash2} title="Xodimni to'liq o'chirish" onClose={onClose}
      footer={<><button className="btn ghost" onClick={onClose}>Bekor qilish</button>
        <button className="btn danger" disabled={busy || t.trim().toLowerCase() !== u.username} onClick={go}><Trash2 size={16} />Butunlay o'chirish</button></>}>
      <div className="confirm-body">
        <b>{u.full_name || u.username}</b> (<code>{u.username}</code>) tizimdan butunlay o'chiriladi va u qayta kira olmaydi. Qaytarib bo'lmaydi.
        <small className="hint">Harakatlar jurnalidagi oldingi yozuvlar saqlanib qoladi. Vaqtincha to'xtatish kerak bo'lsa, o'chirmasdan «Bloklash» tugmasidan foydalaning.</small>
        <label className="field" style={{ marginTop: 12 }}><span>Tasdiqlash uchun loginni yozing: <b>{u.username}</b></span>
          <input value={t} onChange={(e) => setT(e.target.value)} autoFocus autoComplete="off" /></label>
      </div>
    </Modal>
  )
}

const ROLE_TAG = { admin: 'amber', rahbar: 'blue', tuman: 'green', muhandis: 'teal' }

export default function Users() {
  const { boot } = useAuth()
  const toast = useToast()
  const nav = useNavigate()
  const [list, setList] = useState(null)
  const [add, setAdd] = useState(false)
  const [q, setQ] = useState('')
  const [flt, setFlt] = useState('all')
  const [role, setRole] = useState('')
  const [dnames, setDnames] = useState({})
  const roles = boot.roles || {}
  const load = () => api.get('/users').then(setList).catch((e) => toast(e.message, 'err'))
  useEffect(() => { load() }, [])
  useEffect(() => { api.get('/districts').then((r) => setDnames(Object.fromEntries(r.items.map((d) => [d.id, d.name])))).catch(() => {}) }, [list])
  const shown = (list || []).filter((u) => (flt === 'all' || (flt === 'on' ? u.is_active : !u.is_active)) &&
    (!role || (role === 'sadmin' ? u.is_super : u.role === role && !u.is_super)) &&
    (!q.trim() || `${u.username} ${u.full_name} ${u.phone}`.toLowerCase().includes(q.trim().toLowerCase())))
  const nOn = (list || []).filter((u) => u.is_active).length
  const open = (u) => nav(`/xodimlar/${u.id}`)
  return (
    <div className="usr">
      <div className="card head-card">
        <div className="titles"><h2 className="ttl">Xodimlar va ruxsatlar</h2><p className="sub">Xodimni tanlang — uning kartochkasida umumiy ma'lumot, sozlamalar (rol, tuman, ruxsatlar) va harakatlar jurnali bor.</p></div>
        <div className="filters">
          <div className="usr-stats">
            <button className={`us ${flt === 'all' ? 'on' : ''}`} onClick={() => setFlt('all')}><UsersIcon size={16} /><b>{list?.length ?? '…'}</b>Hammasi</button>
            <button className={`us green ${flt === 'on' ? 'on' : ''}`} onClick={() => setFlt('on')}><UserCheck size={16} /><b>{nOn}</b>Faol</button>
            <button className={`us red ${flt === 'off' ? 'on' : ''}`} onClick={() => setFlt('off')}><UserX size={16} /><b>{list ? list.length - nOn : '…'}</b>Bloklangan</button>
          </div>
          <select className="usr-role" value={role} onChange={(e) => setRole(e.target.value)} aria-label="Rol"><option value="">Barcha rollar</option><option value="sadmin">Sadmin</option>{Object.entries(roles).map(([k, r]) => <option key={k} value={k}>{r.title}</option>)}</select>
          <div className="searchbar sm usr-search"><Search size={16} /><input placeholder="Login, ism yoki telefon…" value={q} onChange={(e) => setQ(e.target.value)} /></div>
          <div className="spacer" /><button className="btn primary" onClick={() => setAdd(true)}><UserPlus size={17} />Xodim qo'shish</button>
        </div>
      </div>
      {!list ? <Spinner /> : shown.length === 0 ? <div className="card pad mut">Xodim topilmadi.</div> : (
        <div className="card tcard"><div className="tbl-scroll"><table className="list usr-tbl">
          <thead><tr><th>#</th><th>Xodim</th><th>Rol</th><th>Tumanlar</th><th>Ruxsatlar</th><th>Telefon</th><th>Oxirgi kirish</th><th>Holat</th><th /></tr></thead>
          <tbody>{shown.map((u, i) => (
            <tr key={u.id} className={`usr-row ${u.is_active ? '' : 'off'}`} onClick={() => open(u)} tabIndex={0} onKeyDown={(e) => e.key === 'Enter' && open(u)}>
              <td className="mut">{i + 1}</td>
              <td><div className="usr-who"><div className="uc-av sm" style={{ '--h': hue(u.username) }}>{initials(u)}</div>
                <div><b>{u.full_name || u.username}</b><small>{u.is_super && <Crown size={12} className="crown" />}@{u.username}</small></div></div></td>
              <td>{u.is_super ? <span className="tag amber"><Crown size={12} />Sadmin</span> : <span className={`tag ${ROLE_TAG[u.role] || ''}`}>{roles[u.role]?.title || u.role}</span>}</td>
              <td>{u.is_super || !isTuman(u.role) ? <span className="mut">Hamma</span> : u.district_mode === 'all' ? <b>Hamma</b>
                : u.districts.length === 0 ? <em className="mut">yo'q</em>
                : <span title={u.districts.map((id) => dnames[id]).join(', ')}>{u.districts.slice(0, 2).map((id) => dnames[id] || `#${id}`).join(', ')}{u.districts.length > 2 && <span className="tag blue">+{u.districts.length - 2}</span>}</span>}</td>
              <td>{u.is_super ? 'Barchasi' : `${u.perms.length} ta`}</td>
              <td className="nowrap">{u.phone || <em className="mut">—</em>}</td>
              <td className="mut nowrap">{u.last_login ? dt(u.last_login) : 'hali kirmagan'}</td>
              <td>{u.is_active ? <span className="tag green"><CheckCircle2 size={13} />Faol</span> : <span className="tag red"><Ban size={13} />Bloklangan</span>}</td>
              <td className="usr-go"><ChevronRight size={18} /></td>
            </tr>))}</tbody></table></div>
          <div className="pager-wrap"><span className="mut">Ko'rsatilmoqda: {shown.length} / {list.length}</span></div></div>)}
      {add && <Modal wide icon={UserPlus} title="Yangi xodim qo'shish" onClose={() => setAdd(false)}>
        <UserForm u={null} catalog={boot.perms} presets={boot.presets || []} roles={roles} onCancel={() => setAdd(false)} onSaved={() => { setAdd(false); load() }} /></Modal>}
    </div>
  )
}
