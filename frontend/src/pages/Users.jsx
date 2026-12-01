import { useEffect, useMemo, useState } from 'react'
import { UserPlus, Pencil, ShieldCheck, Ban, CheckCircle2, KeyRound, Crown, Phone, Send, Trash2, Search, Clock, ChevronDown, Users as UsersIcon, UserCheck, UserX, Wand2, X, MapPinned } from 'lucide-react'
import { api } from '../api'
import { useAuth } from '../auth'
import { Modal, Spinner, useToast } from '../ui'
import { dt } from '../fmt'

const initials = (u) => (u.full_name || u.username || '?').trim().split(/\s+/).slice(0, 2).map((w) => w[0]).join('').toUpperCase()
const hue = (s) => [...s].reduce((a, c) => (a * 31 + c.charCodeAt(0)) % 360, 7)

function PermEditor({ catalog, presets, value, onChange }) {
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
                  {g === "Yo'qotishlar" && <div className="pa-note">Menyuda: <b>Yo'qotishlar jadvali</b> ← «jadval» ruxsati • <b>Yo'qotishlar dashboardi</b> ← «dashboard» ruxsati • <b>Kiritish va sozlamalar</b> ← kiritish, tarix yoki sozlamalar ruxsatlaridan biri. Sahifa ichidagi tablar ham shu ruxsatlarga qarab ko'rinadi.</div>}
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

const ROLE_ORDER = ['admin', 'rahbar', 'tuman']

/** Tuman rahbari uchun: «hamma tuman» yoki tanlangan tumanlar */
function DistrictPicker({ districts, mode, ids, onChange }) {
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

function UserModal({ u, catalog, presets, roles, onClose, onSaved }) {
  const toast = useToast()
  const { user: me } = useAuth()
  const isNew = !u
  const [districts, setDistricts] = useState([])
  useEffect(() => { api.get('/districts').then((r) => setDistricts(r.items)).catch(() => {}) }, [])
  const [starters, setStarters] = useState([])
  useEffect(() => { api.get('/telegram/starters').then(setStarters).catch(() => {}) }, [])
  const [f, setF] = useState({ username: '', full_name: u?.full_name || '', password: '', phone: u?.phone || '', chat_id: u?.chat_id || '', role: u?.role || (me.is_super ? 'admin' : 'tuman'), district_mode: u?.district_mode || 'selected', districts: u?.districts || [],
    perms: u?.own_perms || ['view.konsentrator', 'view.aloqa', 'view.obxod', 'loss.view', 'loss.analysis'] })
  const [busy, setBusy] = useState(false)
  const save = async () => {
    setBusy(true)
    try {
      const roleBody = u?.is_super ? {} : { role: f.role, district_mode: f.role === 'tuman' ? f.district_mode : 'all', districts: f.districts,
        ...(f.role === 'admin' && me.is_super ? { perms: f.perms } : {}) }
      if (isNew) await api.post('/users', { username: f.username, full_name: f.full_name, password: f.password, phone: f.phone, chat_id: f.chat_id, ...roleBody })
      else await api.patch(`/users/${u.id}`, { full_name: f.full_name, phone: f.phone, chat_id: f.chat_id, ...(u.id === me.id ? {} : roleBody), ...(f.password ? { password: f.password } : {}) })
      toast('Saqlandi'); onSaved(); onClose()
    } catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  return (
    <Modal wide icon={isNew ? UserPlus : Pencil} title={isNew ? "Yangi xodim qo'shish" : `Xodim: ${u.username}`} onClose={onClose}
      footer={<><button className="btn ghost" onClick={onClose}>Bekor qilish</button><button className="btn primary" disabled={busy || (isNew && (!f.username || !f.password)) || (f.role === 'tuman' && f.district_mode === 'selected' && f.districts.length === 0)} onClick={save}>Saqlash</button></>}>
      <div className="two">
        {isNew && <label className="field"><span>Login</span><input value={f.username} onChange={(e) => setF({ ...f, username: e.target.value })} autoComplete="off" /></label>}
        <label className="field"><span>F.I.Sh.</span><input value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} /></label>
        <label className="field"><span><Phone size={14} />Telefon raqami</span><input value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} placeholder="+998 90 123 45 67" inputMode="tel" /></label>
        <label className="field"><span><Send size={14} />Telegram chat ID</span><input value={f.chat_id} onChange={(e) => setF({ ...f, chat_id: e.target.value })} placeholder="Botga /start bosganda keladi" inputMode="numeric" />
          {starters.length > 0 && <select className="sel-sm" value="" onChange={(e) => e.target.value && setF({ ...f, chat_id: e.target.value })}><option value="">Botga /start bosganlardan tanlash…</option>{starters.map((s) => <option key={s.chat_id} value={s.chat_id}>{s.name || s.username || s.chat_id} ({s.chat_id})</option>)}</select>}</label>
        <label className="field"><span><KeyRound size={14} />{isNew ? 'Parol' : 'Yangi parol (ixtiyoriy)'}</span><input type="text" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} autoComplete="new-password" /></label>
      </div>
      {u?.is_super ? <small className="hint">Sadmin barcha ruxsatlarga ega — ularni o'zgartirib bo'lmaydi.</small> : u?.id === me.id ? <small className="hint">O'zingizning rol va ruxsatlaringizni o'zgartira olmaysiz.</small> : (<>
        <div className="perm-title"><ShieldCheck size={17} />Rol</div>
        <div className="rl-roles">{ROLE_ORDER.filter((r) => roles[r] && (me.is_super || r !== 'admin')).map((r) => (
          <button key={r} className={`rl-role ${f.role === r ? 'on' : ''}`} onClick={() => setF({ ...f, role: r, district_mode: r === 'tuman' ? 'selected' : 'all' })}>
            <b>{roles[r].title}</b><small>{roles[r].hint}</small></button>))}</div>
        {f.role === 'tuman' && <DistrictPicker districts={districts} mode={f.district_mode} ids={f.districts} onChange={(m, ids) => setF({ ...f, district_mode: m, districts: ids })} />}
        {f.role === 'admin' && me.is_super && <PermEditor catalog={catalog} presets={presets} value={f.perms} onChange={(perms) => setF({ ...f, perms })} />}
        {f.role !== 'admin' && <small className="hint">Ruxsatlar rol bilan avtomatik belgilanadi: ko'rish, tahlil, solishtirish va yuklab olish. Yuklash, o'chirish, sozlamalar va Telegram — berilmaydi.</small>}
        {f.role === 'admin' && <small className="hint">Bog'liq ruxsatlar avtomatik belgilanadi (masalan, UB bo'limini tahrirlash uchun «UB bo'limlari sahifasi» kerak). Ruxsat berilmasa — sahifa menyuda ko'rinmaydi va server ham so'rovni rad etadi.</small>}</>)}
    </Modal>
  )
}

function DeleteModal({ u, onClose, onDone }) {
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

function UserCard({ u, catalog, roles, dnames, onEdit, onToggle, onDelete }) {
  const [more, setMore] = useState(false)
  const fixed = u.role === 'rahbar' || u.role === 'tuman'
  const groups = useMemo(() => {
    const g = {}
    catalog.forEach((p) => { if (u.perms.includes(p.code)) (g[p.group] ||= []).push(p) })
    return g
  }, [u, catalog])
  const h = hue(u.username)
  return (
    <div className={`ucard ${u.is_active ? '' : 'off'} ${u.is_super ? 'super' : ''}`}>
      <div className="uc-top">
        <div className="uc-av" style={{ '--h': h }}>{initials(u)}</div>
        <div className="uc-id">
          <b>{u.full_name || u.username}</b>
          <span>{u.is_super && <Crown size={13} className="crown" />}@{u.username}</span>
        </div>
        {!u.is_super && <span className={`tag ${u.role === 'admin' ? 'amber' : u.role === 'rahbar' ? 'blue' : 'green'}`}>{roles[u.role]?.title || u.role}</span>}
        {u.is_active ? <span className="tag green"><CheckCircle2 size={13} />Faol</span> : <span className="tag red"><Ban size={13} />Bloklangan</span>}
      </div>
      <div className="uc-info">
        <div><Phone size={14} />{u.phone || <em>telefon kiritilmagan</em>}</div>
        <div><Send size={14} />{u.chat_id ? <span className="mono">{u.chat_id}</span> : <em>Telegram ulanmagan</em>}</div>
        <div><Clock size={14} />{u.last_login ? dt(u.last_login) : <em>hali kirmagan</em>}</div>
      </div>
      {u.role === 'tuman' && (
        <div className="uc-dist"><MapPinned size={14} />{u.district_mode === 'all' ? <b>Barcha tumanlar</b>
          : u.districts.length === 0 ? <em className="mut">tuman biriktirilmagan</em>
          : <span className="tags">{u.districts.slice(0, 4).map((id) => <span key={id} className="tag">{dnames[id] || `#${id}`}</span>)}{u.districts.length > 4 && <span className="tag blue">+{u.districts.length - 4}</span>}</span>}</div>)}
      <div className="uc-perms">
        <div className="uc-ph"><ShieldCheck size={15} />{u.is_super ? <b>Barcha ruxsatlar</b> : <b>{u.perms.length} ta ruxsat{fixed ? ' (rol bo\'yicha)' : ''}</b>}
          {!u.is_super && u.perms.length > 0 && <button className="lnk" onClick={() => setMore(!more)}>{more ? 'Yig\'ish' : 'Batafsil'}</button>}</div>
        {u.is_super ? <small className="mut">Sadmin cheklanmagan, ruxsatlari o'zgarmaydi</small>
          : u.perms.length === 0 ? <em className="mut">Ruxsat berilmagan — faqat bosh sahifa</em>
          : <div className="uc-groups">{Object.entries(groups).map(([g, ps]) => (
            <div key={g} className="ucg"><span className="ucg-t">{g}</span>
              <div className="tags">{(more ? ps : ps.slice(0, 0)).map((p) => <span key={p.code} className="tag">{p.name}</span>)}
                {!more && <span className="tag blue">{ps.length} ta</span>}</div></div>))}</div>}
      </div>
      <div className="uc-acts">
        <button className="btn ghost sm" onClick={() => onEdit(u)}><Pencil size={15} />Tahrirlash</button>
        {!u.is_super && <>
          <button className="btn ghost sm" onClick={() => onToggle(u)}>{u.is_active ? <><Ban size={15} />Bloklash</> : <><UserCheck size={15} />Faollashtirish</>}</button>
          <button className="btn ghost sm del" onClick={() => onDelete(u)}><Trash2 size={15} />O'chirish</button></>}
      </div>
    </div>
  )
}

export default function Users() {
  const { boot } = useAuth()
  const toast = useToast()
  const [list, setList] = useState(null)
  const [edit, setEdit] = useState(undefined)   // undefined = yopiq, null = yangi
  const [del, setDel] = useState(null)
  const [q, setQ] = useState('')
  const [flt, setFlt] = useState('all')
  const [dnames, setDnames] = useState({})
  useEffect(() => { api.get('/districts').then((r) => setDnames(Object.fromEntries(r.items.map((d) => [d.id, d.name])))).catch(() => {}) }, [list])
  const load = () => api.get('/users').then(setList).catch((e) => toast(e.message, 'err'))
  useEffect(() => { load() }, [])
  const toggle = async (u) => { try { await api.patch(`/users/${u.id}`, { is_active: !u.is_active }); load() } catch (e) { toast(e.message, 'err') } }
  const shown = (list || []).filter((u) => (flt === 'all' || (flt === 'on' ? u.is_active : !u.is_active)) &&
    (!q.trim() || `${u.username} ${u.full_name} ${u.phone}`.toLowerCase().includes(q.trim().toLowerCase())))
  const nOn = (list || []).filter((u) => u.is_active).length
  return (
    <div className="usr">
      <div className="card head-card">
        <div className="titles"><h2 className="ttl">Xodimlar va ruxsatlar</h2><p className="sub">Rollar: Admin (ruxsatlarni sadmin belgilaydi), Rahbar (hamma ma'lumotni ko'radi va yuklab oladi), Tuman rahbari (faqat biriktirilgan tumanlar).</p></div>
        <div className="filters">
          <div className="usr-stats">
            <button className={`us ${flt === 'all' ? 'on' : ''}`} onClick={() => setFlt('all')}><UsersIcon size={16} /><b>{list?.length ?? '…'}</b>Hammasi</button>
            <button className={`us green ${flt === 'on' ? 'on' : ''}`} onClick={() => setFlt('on')}><UserCheck size={16} /><b>{nOn}</b>Faol</button>
            <button className={`us red ${flt === 'off' ? 'on' : ''}`} onClick={() => setFlt('off')}><UserX size={16} /><b>{list ? list.length - nOn : '…'}</b>Bloklangan</button>
          </div>
          <div className="searchbar sm usr-search"><Search size={16} /><input placeholder="Login, ism yoki telefon…" value={q} onChange={(e) => setQ(e.target.value)} /></div>
          <div className="spacer" /><button className="btn primary" onClick={() => setEdit(null)}><UserPlus size={17} />Xodim qo'shish</button>
        </div>
      </div>
      {!list ? <Spinner /> : shown.length === 0 ? <div className="card pad mut">Xodim topilmadi.</div> : (
        <div className="ucards">{shown.map((u) => <UserCard key={u.id} u={u} catalog={boot.perms} roles={boot.roles || {}} dnames={dnames} onEdit={setEdit} onToggle={toggle} onDelete={setDel} />)}</div>)}
      {edit !== undefined && <UserModal u={edit} catalog={boot.perms} presets={boot.presets || []} roles={boot.roles || {}} onClose={() => setEdit(undefined)} onSaved={load} />}
      {del && <DeleteModal u={del} onClose={() => setDel(null)} onDone={load} />}
    </div>
  )
}
