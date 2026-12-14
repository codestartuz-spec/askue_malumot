import { lazy, Suspense, useEffect, useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { UserPlus, ShieldCheck, Ban, CheckCircle2, KeyRound, Crown, Phone, Send, Trash2, Search, ChevronDown, Users as UsersIcon, UserCheck, UserX, Wand2, X, MapPinned, Save, ChevronRight, IdCard, Briefcase, Wrench, Building2, KeySquare, SlidersHorizontal, Eye, CalendarClock } from 'lucide-react'
import { api } from '../api'
import { useAuth } from '../auth'
import { Modal, Spinner, useToast } from '../ui'
import { dt } from '../fmt'

export const initials = (u) => (u.full_name || u.username || '?').trim().split(/\s+/).slice(0, 2).map((w) => w[0]).join('').toUpperCase()
export const hue = (s) => [...s].reduce((a, c) => (a * 31 + c.charCodeAt(0)) % 360, 7)

/** Ruxsatlar muharriri. allowed — faqat shu kodlar (tuman lavozimi doirasi); fresh — «Yangi» (sadmin hali ko'rmagan) kodlar;
 *  base — alohida istisno rejimi: lavozim ruxsatlari, farqlari «+ istisno» / «− istisno» deb belgilanadi. */
export function PermEditor({ catalog: cat0, presets: pre0, value, onChange, allowed, fresh, base, title = 'Ruxsatlar', collapsed }) {
  const catalog = useMemo(() => (allowed ? cat0.filter((p) => allowed.has(p.code)) : cat0), [cat0, allowed])
  const presets = useMemo(() => (allowed ? pre0.map((p) => ({ ...p, codes: p.codes.filter((c) => allowed.has(c)) })).filter((p) => p.codes.length) : pre0), [pre0, allowed])
  const groups = useMemo(() => [...new Set(catalog.map((p) => p.group))], [catalog])
  const [open, setOpen] = useState(() => new Set(fresh?.size ? groups.filter((g) => catalog.some((p) => p.group === g && fresh.has(p.code))) 
    : base ? groups.filter((g) => catalog.some((p) => p.group === g && value.includes(p.code) !== base.has(p.code))) : collapsed ? [] : groups))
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
  const groupPreset = (g, codes, only) => {
    const v = new Set(value.filter((c) => catalog.find((x) => x.code === c)?.group !== g || (only && !c.startsWith(only))))
    codes.forEach((c) => v.add(c))
    onChange([...up(down(v))])
  }
  const globalPresets = presets.filter((p) => !p.group)
  return (
    <>
      <div className="perm-title"><ShieldCheck size={17} />{title} <span className="perm-count">{value.filter((c) => catalog.some((p) => p.code === c)).length} / {catalog.length}</span>
        {fresh?.size > 0 && <span className="tag amber pe-new-n">{fresh.size} ta yangi ruxsat</span>}</div>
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
          const nNew = fresh ? items.filter((p) => fresh.has(p.code)).length : 0
          const nDiff = base ? items.filter((p) => set.has(p.code) !== base.has(p.code)).length : 0
          return (
            <div key={g} className={`pa ${isOpen ? 'open' : ''} ${n ? 'has' : ''}`}>
              <button className="pa-h" onClick={() => setOpen((s) => { const x = new Set(s); x.has(g) ? x.delete(g) : x.add(g); return x })}>
                <b>{g}</b>{nNew > 0 && <span className="pe-new">{nNew} yangi</span>}{nDiff > 0 && <span className="pe-diff">{nDiff} istisno</span>}<span className={`pa-n ${n === items.length ? 'all' : n ? 'some' : ''}`}>{n} / {items.length}</span><ChevronDown size={16} className="pa-ch" /></button>
              {isOpen && (
                <div className="pa-b">
                  <div className="pa-tools">
                    {presets.filter((p) => p.group === g).map((p) => <button key={p.name} className="pa-pre" title={p.hint} onClick={() => groupPreset(g, p.codes, p.only)}><Wand2 size={12} />{p.name}</button>)}
                    <button onClick={() => group(g, true)}>Hammasini belgilash</button><button onClick={() => group(g, false)}>Olib tashlash</button></div>
                  {g.startsWith("Yo'qotishlar") && <div className="pa-note">Menyuda: <b>Yo'qotishlar</b> ← «jadval» ruxsati • <b>Yo'qotishlar → Dashboard</b> ← «dashboard» ruxsati • <b>Kiritish va sozlamalar</b> ← kiritish, tarix yoki sozlamalar ruxsatlaridan biri. Sahifa ichidagi tablar ham shu ruxsatlarga qarab ko'rinadi.</div>}
                  {items.map((p) => {
                    const d = base && set.has(p.code) !== base.has(p.code) ? (set.has(p.code) ? 'add' : 'del') : ''
                    return (
                    <label key={p.code} className={`check perm ${d ? `pe-${d}` : ''}`}><input type="checkbox" checked={set.has(p.code)} onChange={() => toggle(p)} />
                      <span><b>{p.name}{fresh?.has(p.code) && <em className="pe-new">Yangi</em>}{d === 'add' && <em className="pe-mk add">+ istisno</em>}{d === 'del' && <em className="pe-mk del">− istisno</em>}</b><small>{p.desc}{p.needs ? ` • «${name(p.needs)}» ruxsati ham kerak` : ''}</small></span></label>)
                  })}
                </div>)}
            </div>)
        })}
      </div>
    </>
  )
}

export const ROLE_ORDER = ['admin', 'rahbar', 'bolim', 'tuman', 'muhandis', 'mehmon']
const ymd = (d) => { const x = new Date(d); x.setMinutes(x.getMinutes() - x.getTimezoneOffset()); return x.toISOString().slice(0, 10) }
const addDays = (n) => { const d = new Date(); d.setDate(d.getDate() + n); return ymd(d) }
/** Mehmon muddati: «12.01.2027 gacha · 5 kun qoldi» yoki «Muddati tugagan» */
export function GuestTerm({ u, short }) {
  if (!u.expires_at) return <span className="tag red"><CalendarClock size={12} />Muddat yo'q</span>
  const d = new Date(u.expires_at)
  const left = Math.ceil((d - new Date()) / 86400000)
  const day = d.toLocaleDateString('ru-RU')
  if (u.expired) return <span className="tag red"><CalendarClock size={12} />Muddati tugagan · {day}</span>
  return <span className={`tag ${left <= 3 ? 'amber' : 'pink'}`}><CalendarClock size={12} />{day} gacha{!short && <> · {left} kun qoldi</>}</span>
}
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
export function UserForm({ u, role0, catalog, presets, roles, onSaved, onCancel }) {
  const toast = useToast()
  const { user: me, reload } = useAuth()
  const isNew = !u
  const [districts, setDistricts] = useState([])
  useEffect(() => { api.get('/districts').then((r) => setDistricts(r.items)).catch(() => {}) }, [])
  const [starters, setStarters] = useState([])
  useEffect(() => { api.get('/telegram/starters').then(setStarters).catch(() => {}) }, [])
  const [pos, setPos] = useState(null)
  useEffect(() => { api.get('/positions').then(setPos).catch(() => setPos({ items: [], tuman_allowed: [] })) }, [])
  const init = () => ({ username: '', full_name: u?.full_name || '', password: '', phone: u?.phone || '', chat_id: u?.chat_id || '', tabel: u?.tabel || '',
    role: u?.role || role0 || (me.is_super ? 'admin' : 'tuman'), district_mode: u?.district_mode || 'selected', districts: u?.districts || [],
    perms: u?.own_perms || ['view.konsentrator', 'view.aloqa', 'view.obxod', 'loss.view', 'loss.analysis'],
    position_id: u?.position_id || null, perm_add: u?.perm_add || [], perm_del: u?.perm_del || [],
    expires: u?.expires_at && !u?.expired ? u.expires_at.slice(0, 10) : addDays(30) })
  const [f, setF] = useState(init)
  const [exOpen, setExOpen] = useState(false)
  useEffect(() => { setF(init()); setExOpen(!!(u?.perm_add?.length || u?.perm_del?.length)) }, [u?.id, u?.role, u?.full_name, u?.phone, u?.chat_id, u?.tabel, u?.district_mode, u?.position_id, JSON.stringify(u?.districts), JSON.stringify(u?.own_perms), JSON.stringify(u?.perm_add), JSON.stringify(u?.perm_del), u?.expires_at])
  const bolims = (pos?.items || []).filter((p) => p.kind === 'bolim')
  const curPos = f.role === 'bolim' ? bolims.find((p) => p.id === f.position_id) : (pos?.items || []).find((p) => p.key === f.role)
  const tumanSet = useMemo(() => new Set(pos?.tuman_allowed || []), [pos])
  const guestSet = useMemo(() => new Set(pos?.guest_allowed || []), [pos])
  const guest = f.role === 'mehmon'
  const expChanged = guest && (!u || u.role !== 'mehmon' || u.expired || !u.expires_at || u.expires_at.slice(0, 10) !== f.expires)
  const baseSet = useMemo(() => new Set(curPos?.perms || []), [curPos])
  // istisno rejimi: ko'rinadigan qiymat = lavozim + qo'shilgan − olingan; o'zgarishi lavozimga nisbatan farq sifatida saqlanadi
  const exValue = useMemo(() => [...new Set([...(curPos?.perms || []), ...f.perm_add])].filter((c) => !f.perm_del.includes(c)), [curPos, f.perm_add, f.perm_del])
  const setEx = (v) => { const s = new Set(v); setF((x) => ({ ...x, perm_add: v.filter((c) => !baseSet.has(c)), perm_del: [...baseSet].filter((c) => !s.has(c)) })) }
  const [busy, setBusy] = useState(false)
  const self = u?.id === me.id
  const save = async () => {
    setBusy(true)
    try {
      const roleBody = u?.is_super || self ? {} : { role: f.role, district_mode: isTuman(f.role) ? f.district_mode : 'all', districts: f.districts,
        ...(f.role === 'bolim' ? { position_id: f.position_id } : {}),
        ...(guest && expChanged ? { expires: f.expires } : {}),
        ...(f.role === 'admin' && me.is_super ? { perms: f.perms } : {}),
        ...(f.role !== 'admin' && me.is_super ? { perm_add: f.perm_add, perm_del: f.perm_del } : {}) }
      if (isNew) await api.post('/users', { username: f.username, full_name: f.full_name, password: f.password, phone: f.phone, chat_id: f.chat_id, tabel: f.tabel, ...roleBody })
      else await api.patch(`/users/${u.id}`, { full_name: f.full_name, phone: f.phone, chat_id: f.chat_id, tabel: f.tabel, ...roleBody, ...(f.password ? { password: f.password } : {}) })
      toast('Saqlandi'); setF((x) => ({ ...x, password: '' })); if (self) reload(); onSaved?.()
    } catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  const bad = busy || (isNew && (!f.username || !f.password)) || (isTuman(f.role) && f.district_mode === 'selected' && f.districts.length === 0 && !u?.is_super)
    || (f.role === 'bolim' && !f.position_id && !u?.is_super && !self) || (guest && !f.expires)
  const nEx = f.perm_add.length + f.perm_del.length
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
        <div className="perm-title"><ShieldCheck size={17} />Lavozim</div>
        <div className="rl-roles">{ROLE_ORDER.filter((r) => roles[r] && (me.is_super || (r !== 'admin' && r !== 'mehmon'))).map((r) => (
          <button key={r} className={`rl-role ${f.role === r ? 'on' : ''}`} onClick={() => setF({ ...f, role: r, district_mode: isTuman(r) ? 'selected' : 'all', perm_add: r === f.role ? f.perm_add : [], perm_del: r === f.role ? f.perm_del : [] })}>
            <b>{roles[r].title}</b><small>{roles[r].hint}</small></button>))}</div>
        {f.role === 'bolim' && <label className="field uf-pos"><span><Building2 size={14} />Bo'lim lavozimi</span>
          <select value={f.position_id || ''} onChange={(e) => setF({ ...f, position_id: Number(e.target.value) || null })}>
            <option value="">— bo'limni tanlang —</option>{bolims.map((p) => <option key={p.id} value={p.id}>{p.name} ({p.perms.length} ta ruxsat)</option>)}</select>
          {pos && bolims.length === 0 && <small className="hint warn">Bo'lim lavozimlari yo'q — sadmin «Ruxsatlar» tabida qo'shadi.</small>}</label>}
        {guest && <div className="uf-guest">
          <div className="perm-title"><CalendarClock size={17} />Amal qilish muddati</div>
          <div className="uf-guest-row">
            <input type="date" value={f.expires} min={addDays(0)} max={addDays(730)} onChange={(e) => setF({ ...f, expires: e.target.value })} aria-label="Muddat" />
            {[[7, '1 hafta'], [30, '1 oy'], [90, '3 oy'], [180, '6 oy'], [365, '1 yil']].map(([n, t]) => (
              <button key={n} type="button" className={`chip ${f.expires === addDays(n) ? 'on' : ''}`} onClick={() => setF({ ...f, expires: addDays(n) })}>{t}</button>))}
            {u?.role === 'mehmon' && <GuestTerm u={u} />}
          </div>
          <small className="hint">Shu kun oxirigacha kira oladi, keyin hisob avtomatik bloklanadi. Qayta faollashtirish uchun yangi sanani tanlab saqlang. Mehmon parolni o'zi o'zgartira olmaydi, uni faqat sadmin almashtiradi.</small>
        </div>}
        {isTuman(f.role) && <DistrictPicker districts={districts} mode={f.district_mode} ids={f.districts} onChange={(m, ids) => setF({ ...f, district_mode: m, districts: ids })} />}
        {f.role === 'admin' && me.is_super && <PermEditor catalog={catalog} presets={presets} value={f.perms} onChange={(perms) => setF({ ...f, perms })} />}
        {f.role === 'admin' && !me.is_super && <small className="hint">Admin ruxsatlarini faqat sadmin belgilaydi.</small>}
        {f.role !== 'admin' && curPos && <div className="uf-posinfo"><KeySquare size={16} /><span>Ruxsatlar <b>«{curPos.name}»</b> lavozimidan keladi: <b>{curPos.perms.length} ta</b>
          {nEx > 0 && <> + alohida istisno ({f.perm_add.length > 0 && `+${f.perm_add.length}`}{f.perm_add.length > 0 && f.perm_del.length > 0 && ' / '}{f.perm_del.length > 0 && `−${f.perm_del.length}`})</>}.
          {me.is_super ? " Lavozim ruxsatlari «Ruxsatlar» tabida o'zgartiriladi." : ' Lavozim ruxsatlarini faqat sadmin belgilaydi.'}</span></div>}
        {f.role !== 'admin' && curPos && me.is_super && (
          <div className={`uf-ex ${exOpen ? 'open' : ''}`}>
            <button type="button" className="uf-ex-h" onClick={() => setExOpen(!exOpen)}><SlidersHorizontal size={16} /><b>Alohida istisno</b>
              <small>faqat shu xodim uchun lavozimga qo'shimcha yoki undan olib tashlangan ruxsatlar</small>{nEx > 0 && <span className="pe-diff">{nEx} ta</span>}<ChevronDown size={16} /></button>
            {exOpen && <>
              <PermEditor collapsed={!nEx} catalog={catalog} presets={[]} value={exValue} onChange={setEx} base={baseSet} allowed={isTuman(f.role) ? tumanSet : guest ? guestSet : null} title="Xodimning ruxsatlari" />
              {nEx > 0 && <button type="button" className="btn ghost sm" onClick={() => setF({ ...f, perm_add: [], perm_del: [] })}><X size={14} />Istisnoni olib tashlash</button>}</>}
          </div>)}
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

const ROLE_TAG = { admin: 'amber', rahbar: 'blue', bolim: 'violet', tuman: 'green', muhandis: 'teal', mehmon: 'pink' }
const Positions = lazy(() => import('./Positions'))

// Xodimlar tablari: Adminlar (sadmin + admin), Rahbarlar, Bo'lim xodimlari, Tuman xodimlari (rahbari + muhandisi), Ruxsatlar (faqat sadmin)
const TABS = [
  { k: 'adm', t: 'Adminlar', icon: ShieldCheck, has: (u) => u.is_super || u.role === 'admin', role0: 'admin' },
  { k: 'rah', t: 'Rahbarlar', icon: Briefcase, has: (u) => !u.is_super && u.role === 'rahbar', role0: 'rahbar' },
  { k: 'bol', t: "Bo'lim xodimlari", icon: Building2, has: (u) => !u.is_super && u.role === 'bolim', role0: 'bolim' },
  { k: 'tum', t: 'Tuman xodimlari', icon: MapPinned, has: (u) => !u.is_super && isTuman(u.role), role0: 'tuman' },
  { k: 'meh', t: 'Mehmonlar', icon: Eye, has: (u) => !u.is_super && u.role === 'mehmon', role0: 'mehmon', superOnly: true },
  { k: 'rux', t: 'Ruxsatlar', icon: KeySquare, has: () => false, sadmin: true },
]
const tabOf = (u) => TABS.find((t) => t.has(u))?.k || 'adm'
const live = (u) => u.is_active && !u.expired

export default function Users() {
  const { boot, user: me } = useAuth()
  const toast = useToast()
  const nav = useNavigate()
  const [sp, setSp] = useSearchParams()
  const tabs = TABS.filter((t) => !(t.sadmin || t.superOnly) || me.is_super)
  const tab = tabs.some((t) => t.k === sp.get('tab')) ? sp.get('tab') : 'adm'
  const [list, setList] = useState(null)
  const [add, setAdd] = useState(false)
  const [q, setQ] = useState('')
  const [flt, setFlt] = useState('all')
  const [role, setRole] = useState('')            // Tuman xodimlari: tuman | muhandis
  const [bpos, setBpos] = useState('')            // Bo'lim xodimlari: lavozim bo'yicha
  const [dist, setDist] = useState('')            // Tuman xodimlari: tuman bo'yicha
  const [dlist, setDlist] = useState([])
  const roles = boot.roles || {}
  const dnames = useMemo(() => Object.fromEntries(dlist.map((d) => [d.id, d.name])), [dlist])
  const load = () => api.get('/users').then(setList).catch((e) => toast(e.message, 'err'))
  useEffect(() => { load() }, [])
  useEffect(() => { api.get('/districts').then((r) => setDlist(r.items)).catch(() => {}) }, [list])
  const goTab = (k, r = '') => { setSp(k === 'adm' ? {} : { tab: k }, { replace: true }); setRole(r); setDist(''); setBpos(''); setFlt('all') }
  const all = list || []
  const T = TABS.find((t) => t.k === tab)
  const inTab = all.filter((u) => tabOf(u) === tab)
  const inDist = (u) => !dist || u.district_mode === 'all' || u.districts.includes(Number(dist))
  const base = inTab.filter((u) => (!role || u.role === role) && (tab !== 'tum' || inDist(u)) && (!bpos || String(u.position_id) === bpos))
  const bposList = useMemo(() => [...new Map(all.filter((u) => u.role === 'bolim' && u.position_id).map((u) => [u.position_id, u.position_name])).entries()], [list])
  const shown = base.filter((u) => (flt === 'all' || (flt === 'on' ? live(u) : !live(u))) &&
    (!q.trim() || `${u.username} ${u.full_name} ${u.phone} ${u.tabel || ''}`.toLowerCase().includes(q.trim().toLowerCase())))
  const nOn = base.filter(live).length
  // statistika: har bir rol bo'yicha jami / faol / bloklangan
  const stat = (fn) => { const x = all.filter(fn); return { n: x.length, on: x.filter(live).length } }
  const ST = [
    { k: 'sadmin', t: 'Sadmin', icon: Crown, cls: 'amber', s: stat((u) => u.is_super), go: () => goTab('adm') },
    { k: 'admin', t: 'Admin', icon: ShieldCheck, cls: 'amber', s: stat((u) => !u.is_super && u.role === 'admin'), go: () => goTab('adm') },
    { k: 'rahbar', t: 'Rahbar', icon: Briefcase, cls: 'blue', s: stat((u) => !u.is_super && u.role === 'rahbar'), go: () => goTab('rah') },
    { k: 'bolim', t: "Bo'lim xodimi", icon: Building2, cls: 'violet', s: stat((u) => !u.is_super && u.role === 'bolim'), go: () => goTab('bol') },
    { k: 'tuman', t: roles.tuman?.title || 'Tuman rahbari', icon: MapPinned, cls: 'green', s: stat((u) => !u.is_super && u.role === 'tuman'), go: () => goTab('tum', 'tuman') },
    { k: 'muhandis', t: roles.muhandis?.title || 'Tuman muhandisi', icon: Wrench, cls: 'teal', s: stat((u) => !u.is_super && u.role === 'muhandis'), go: () => goTab('tum', 'muhandis') },
    ...(me.is_super ? [{ k: 'mehmon', t: 'Mehmon', icon: Eye, cls: 'pink', s: stat((u) => !u.is_super && u.role === 'mehmon'), go: () => goTab('meh') }] : []),
  ]
  // Tuman xodimlari: har bir tumandagi rahbar / muhandis soni
  const perDist = useMemo(() => dlist.map((d) => {
    const x = all.filter((u) => !u.is_super && isTuman(u.role) && (u.district_mode === 'all' || u.districts.includes(d.id)))
    return { ...d, r: x.filter((u) => u.role === 'tuman').length, m: x.filter((u) => u.role === 'muhandis').length }
  }), [dlist, list])
  const open = (u) => nav(`/xodimlar/${u.id}`)
  const tum = tab === 'tum'
  return (
    <div className="usr">
      <div className="card head-card">
        <div className="titles"><h2 className="ttl">Xodimlar va ruxsatlar</h2><p className="sub">{tab === 'rux' ? "Lavozimlarning umumiy ruxsatlari: bir lavozimdagi xodimlar bir xil ma'lumotni ko'radi. Har bir o'zgarish jurnalga yoziladi." : "Xodimni tanlang — uning kartochkasida umumiy ma'lumot, sozlamalar (lavozim, tuman, istisno) va jurnallar bor."}</p></div>
        <div className="usr-kpis">{ST.map((x) => (
          <button key={x.k} type="button" className={`usr-kpi ${x.cls} ${(x.k === role) || (tab === 'adm' && !role && ['sadmin', 'admin'].includes(x.k)) || (tab === 'rah' && x.k === 'rahbar') || (tab === 'bol' && x.k === 'bolim') || (tab === 'meh' && x.k === 'mehmon') ? 'on' : ''}`} onClick={x.go}>
            <span className="ic"><x.icon size={18} /></span>
            <span className="tx"><small>{x.t}</small><b>{x.s.n}</b><em><i className="g" />{x.s.on} faol{x.s.n - x.s.on > 0 && <> · <i className="r" />{x.s.n - x.s.on} bloklangan</>}</em></span>
          </button>))}
          <div className="usr-kpi total"><span className="ic"><UsersIcon size={18} /></span><span className="tx"><small>Jami xodimlar</small><b>{list ? all.length : '…'}</b>
            <em>{all.filter((u) => u.is_active).length} faol</em></span></div>
        </div>
        <div className="usr-tabs" role="tablist">{tabs.map((t) => (
          <button key={t.k} role="tab" aria-selected={tab === t.k} className={`usr-tab ${tab === t.k ? 'on' : ''} ${t.sadmin ? 'rux' : ''}`} onClick={() => goTab(t.k)}>
            <t.icon size={16} /><span>{t.t}</span>{!t.sadmin && <b>{all.filter((u) => tabOf(u) === t.k).length}</b>}</button>))}
        </div>
        {tab !== 'rux' && <div className="filters">
          <div className="usr-stats">
            <button className={`us ${flt === 'all' ? 'on' : ''}`} onClick={() => setFlt('all')}><UsersIcon size={16} /><b>{list ? base.length : '…'}</b>Hammasi</button>
            <button className={`us green ${flt === 'on' ? 'on' : ''}`} onClick={() => setFlt('on')}><UserCheck size={16} /><b>{nOn}</b>Faol</button>
            <button className={`us red ${flt === 'off' ? 'on' : ''}`} onClick={() => setFlt('off')}><UserX size={16} /><b>{base.length - nOn}</b>Bloklangan</button>
          </div>
          {tum && <select className="usr-role" value={role} onChange={(e) => setRole(e.target.value)} aria-label="Lavozim"><option value="">Barcha lavozimlar</option>
            {TUMAN_ROLES.map((r) => <option key={r} value={r}>{roles[r]?.title || r}</option>)}</select>}
          {tab === 'bol' && bposList.length > 0 && <select className="usr-role" value={bpos} onChange={(e) => setBpos(e.target.value)} aria-label="Bo'lim"><option value="">Barcha bo'limlar</option>
            {bposList.map(([id, n]) => <option key={id} value={id}>{n}</option>)}</select>}
          {tum && <select className="usr-role" value={dist} onChange={(e) => setDist(e.target.value)} aria-label="Tuman"><option value="">Barcha tumanlar</option>
            {dlist.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select>}
          <div className="searchbar sm usr-search"><Search size={16} /><input placeholder={tum ? 'Login, ism, tabel yoki telefon…' : 'Login, ism yoki telefon…'} value={q} onChange={(e) => setQ(e.target.value)} /></div>
          <div className="spacer" /><button className="btn primary usr-add" onClick={() => setAdd(true)}><UserPlus size={17} /><span>{tab === 'meh' ? "Mehmon qo'shish" : "Xodim qo'shish"}</span></button>
        </div>}
      </div>
      {tab === 'rux' && <Suspense fallback={<Spinner />}><Positions /></Suspense>}
      {tum && list && (
        <div className="card usr-dist">
          <div className="usr-dist-h"><MapPinned size={15} /><b>Tumanlar bo'yicha</b><small className="mut">tuman rahbari / muhandisi · bosilsa, shu tuman xodimlari</small></div>
          <div className="usr-dist-l">{perDist.map((d) => (
            <button key={d.id} type="button" className={`ud-chip ${String(d.id) === dist ? 'on' : ''} ${d.r + d.m === 0 ? 'zero' : ''}`} onClick={() => setDist(String(d.id) === dist ? '' : String(d.id))}>
              <span>{d.name}</span><b title={roles.tuman?.title}>{d.r}</b><b className="m" title={roles.muhandis?.title}>{d.m}</b></button>))}</div>
        </div>)}
      {tab === 'rux' ? null : !list ? <Spinner /> : shown.length === 0 ? <div className="card pad mut">Xodim topilmadi.</div> : (
        <div className="card tcard"><div className="tbl-scroll"><table className={`list usr-tbl usr-${tab}`}>
          <thead><tr><th>#</th><th>Xodim</th><th>Lavozim</th>{tum && <th>Tabel</th>}{tum && <th>Tumanlar</th>}{!tum && <th>{tab === 'meh' ? 'Muddat' : 'Ruxsatlar'}</th>}<th>Telefon</th><th>Oxirgi kirish</th><th>Holat</th><th /></tr></thead>
          <tbody>{shown.map((u, i) => (
            <tr key={u.id} className={`usr-row ${u.is_active ? '' : 'off'}`} onClick={() => open(u)} tabIndex={0} onKeyDown={(e) => e.key === 'Enter' && open(u)}>
              <td className="mut">{i + 1}</td>
              <td><div className="usr-who"><div className="uc-av sm" style={{ '--h': hue(u.username) }}>{initials(u)}</div>
                <div><b>{u.full_name || u.username}</b><small>{u.is_super && <Crown size={12} className="crown" />}@{u.username}</small></div></div></td>
              <td>{u.is_super ? <span className="tag amber"><Crown size={12} />Sadmin</span> : <span className={`tag ${ROLE_TAG[u.role] || ''}`}>{u.role === 'admin' ? roles.admin?.title : u.position_name || roles[u.role]?.title || u.role}</span>}
                {(u.perm_add?.length > 0 || u.perm_del?.length > 0) && <span className="tag amber usr-ex" title={`Alohida istisno: +${u.perm_add.length} / −${u.perm_del.length}`}>istisno</span>}</td>
              {tum && <td className="mono">{u.tabel || <em className="mut">—</em>}</td>}
              {tum && <td>{u.district_mode === 'all' ? <b>Hamma</b>
                : u.districts.length === 0 ? <em className="mut">yo'q</em>
                : <span title={u.districts.map((id) => dnames[id]).join(', ')}>{u.districts.slice(0, 2).map((id) => dnames[id] || `#${id}`).join(', ')}{u.districts.length > 2 && <span className="tag blue">+{u.districts.length - 2}</span>}</span>}</td>}
              {!tum && <td>{tab === 'meh' ? <GuestTerm u={u} short /> : u.is_super ? 'Barchasi' : `${u.perms.length} ta`}</td>}
              <td className="nowrap">{u.phone || <em className="mut">—</em>}</td>
              <td className="mut nowrap">{u.last_login ? dt(u.last_login) : 'hali kirmagan'}</td>
              <td>{!u.is_active ? <span className="tag red"><Ban size={13} />Bloklangan</span> : u.expired ? <span className="tag red"><CalendarClock size={13} />Muddati tugagan</span> : <span className="tag green"><CheckCircle2 size={13} />Faol</span>}</td>
              <td className="usr-go"><ChevronRight size={18} /></td>
            </tr>))}</tbody></table></div>
          <div className="pager-wrap"><span className="mut">{T.t}: {shown.length} / {inTab.length}</span></div></div>)}
      {add && <Modal wide icon={UserPlus} title={tab === 'meh' ? "Yangi mehmon qo'shish" : "Yangi xodim qo'shish"} onClose={() => setAdd(false)}>
        <UserForm u={null} role0={T.role0 === 'admin' && !me.is_super ? 'rahbar' : T.role0} catalog={boot.perms} presets={boot.presets || []} roles={roles} onCancel={() => setAdd(false)} onSaved={() => { setAdd(false); load() }} /></Modal>}
    </div>
  )
}
