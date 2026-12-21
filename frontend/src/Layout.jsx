import { useEffect, useState } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import { Home, Table2, MapPinned, Users, LogOut, KeyRound, Menu, Database, X, ChevronDown, Zap, Globe2, UserRound, Phone, Send, ClipboardList, TrendingDown, LayoutDashboard, SlidersHorizontal, FileSpreadsheet, Eye, EyeOff, ChevronRight, Smartphone, Warehouse, Bot, ClipboardCheck, Download, RotateCw, ServerCog, FolderCog, UploadCloud } from 'lucide-react'
import { useAuth } from './auth'
import { Confirm, Logo, Modal, useToast } from './ui'
import EnergyBackground from './bg'
import { api } from './api'
import { dmy, dt } from './fmt'
import { promptInstall, usePwa } from './pwa'
import { InstallHelp } from './pages/InstallApp'
import SignBox from './pages/ZvSign'
import SeasonFx, { useSeason } from './Season'

const NAV = [
  { to: '/', icon: Home, label: 'Bosh sahifa', end: true },
  { group: "ASKUE ma'lumoti" },
  { to: '/dinamika-ag', icon: Globe2, label: 'Dinamika & AG', any: ['nation.view', 'republic.view', 'ag.view', 'agq.view'] },
  { to: '/malumot-yuklash', icon: UploadCloud, label: "Ma'lumot yuklash", any: ['nation.upload', 'republic.upload', 'ag.upload', 'agq.upload'] },
  { to: '/dinamika', icon: Table2, label: 'CAS Dinamika', any: ['view.konsentrator', 'view.aloqa', 'view.obxod', 'data.upload', 'gen.view', 'settings.manage', 'brigade.view', 'daily.view', 'op.view', 'op.upload'] },
  { to: '/xarita', icon: MapPinned, label: 'Xarita', perm: 'map.view' },
  { group: "Yo'qotishlar" },
  { to: '/yoqotishlar/jadval', icon: TrendingDown, label: "Yo'qotishlar", perm: 'loss.view' },
  { to: '/yoqotishlar/dashboard', icon: LayoutDashboard, label: 'Dashboard', perm: 'loss.analysis' },
  { to: '/yoqotishlar/sozlamalar', icon: SlidersHorizontal, label: 'Kiritish va sozlamalar', any: ['loss.add', 'loss.history', 'loss.settings'] },
  { group: 'Elektron aktlar' },
  { to: '/aktlar/jadval', icon: FileSpreadsheet, label: 'Elektron akt', perm: 'akt.view' },
  { to: '/aktlar/dashboard', icon: LayoutDashboard, label: 'Dashboard', perm: 'akt.analysis' },
  { to: '/aktlar/sozlamalar', icon: SlidersHorizontal, label: 'Yuklash va sozlamalar', any: ['akt.upload', 'akt.settings'] },
  { group: 'Zayavkalar' },
  { to: '/zayavkalar/svod', icon: LayoutDashboard, label: 'Zayavkalar svodi', perm: 'zv.view' },
  { to: '/zayavkalar/royxat', icon: ClipboardList, label: 'Zayavkalar', perm: 'zv.view' },
  { to: '/zayavkalar/sim', icon: Smartphone, label: 'SIM kartalar', perm: 'zv.view' },
  { to: '/zayavkalar/ombor', icon: Warehouse, label: 'Ombor', perm: 'zv.stock' },
  { group: 'Boshqaruv' },
  { to: '/xabarlar', icon: Send, label: 'Xabar yuborish', any: ['telegram.message', 'telegram.journal', 'settings.manage'] },
  { to: '/bot', icon: Bot, label: 'Telegram Bot', perm: 'telegram.bot' },
  { to: '/tizim-sozlamalari', icon: ServerCog, label: 'Tizim sozlamalari', any: ['system.view', 'backup.manage', 'audit.view'] },
  { to: '/loyiha-sozlamalari', icon: FolderCog, label: 'Loyiha sozlamalari', any: ['districts.manage', 'terms.manage', 'zv.settings'] },
  { to: '/xodimlar', icon: Users, label: 'Xodimlar va ruxsatlar', perm: 'users.manage' },
  { to: '/arizalar', icon: ClipboardCheck, label: 'Arizalar', perm: 'users.apply' },
]

function ProfileModal({ onClose }) {
  const { user, reload, can } = useAuth()
  const toast = useToast()
  const [f, setF] = useState({ full_name: user.full_name || '', phone: user.phone || '', chat_id: user.chat_id || '' })
  const [busy, setBusy] = useState(false)
  const save = async () => {
    setBusy(true)
    try { await api.patch('/auth/profile', f); await reload(); toast('Profil saqlandi'); onClose() }
    catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  return (
    <Modal title="Mening profilim" icon={UserRound} onClose={onClose}
      footer={<><button className="btn ghost" onClick={onClose}>Bekor qilish</button><button className="btn primary" disabled={busy} onClick={save}>Saqlash</button></>}>
      <label className="field"><span>F.I.Sh.</span><input value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} /></label>
      <label className="field"><span><Phone size={14} />Telefon raqami</span><input value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} placeholder="+998 90 123 45 67" inputMode="tel" /></label>
      <label className="field"><span><Send size={14} />Telegram chat ID</span><input value={f.chat_id} onChange={(e) => setF({ ...f, chat_id: e.target.value })} placeholder="Masalan: 123456789" inputMode="numeric" />
        <small className="hint">Chat ID'ni bilish uchun Telegram'da ASKUE botiga <b>/start</b> yuboring — bot chat ID'ni yozib beradi. Parolni unutsangiz, shu chat orqali tiklaysiz.</small></label>
      {can('zv.issue') && (user.is_super || user.role === 'admin') && <SignBox path="/zayavka/sign/me" title="Imzo (Zayavkalar — hisob varaq faktura uchun)"
        hint="SIM berishda fakturaga avtomatik qo'yiladi; imzo bo'lmasa SIM berib bo'lmaydi. Oq qog'ozdagi imzo rasmi (PNG/JPG, 2 MB gacha) — oq fon avtomatik olib tashlanadi." />}
    </Modal>
  )
}

function PassField({ label, value, onChange, autoComplete }) {
  const [show, setShow] = useState(false)
  return (
    <label className="field"><span>{label}</span>
      <div className="pw-wrap">
        <input type={show ? 'text' : 'password'} value={value} onChange={onChange} autoComplete={autoComplete} />
        <button type="button" className="pw-eye" onClick={() => setShow((v) => !v)} aria-label={show ? 'Parolni yashirish' : "Parolni ko'rsatish"} title={show ? 'Yashirish' : "Ko'rsatish"}>
          {show ? <EyeOff size={18} /> : <Eye size={18} />}</button>
      </div></label>
  )
}

function PasswordModal({ onClose }) {
  const toast = useToast()
  const [f, setF] = useState({ old_password: '', new_password: '' })
  const [busy, setBusy] = useState(false)
  const save = async () => {
    setBusy(true)
    try { await api.post('/auth/change-password', f); toast("Parol almashtirildi"); onClose() }
    catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  return (
    <Modal title="Parolni almashtirish" icon={KeyRound} onClose={onClose}
      footer={<><button className="btn ghost" onClick={onClose}>Bekor qilish</button><button className="btn primary" disabled={busy} onClick={save}>Saqlash</button></>}>
      <PassField label="Joriy parol" value={f.old_password} autoComplete="current-password" onChange={(e) => setF({ ...f, old_password: e.target.value })} />
      <PassField label="Yangi parol" value={f.new_password} autoComplete="new-password" onChange={(e) => setF({ ...f, new_password: e.target.value })} />
    </Modal>
  )
}

export default function Layout({ children }) {
  const { user, can, boot, logout } = useAuth()
  const season = useSeason(boot?.season_fx !== false)
  const [open, setOpen] = useState(false)
  const [collapsed, setCollapsed] = useState(() => { try { return localStorage.getItem('askue_side') === '0' } catch { return false } })
  const toggleSide = () => {
    if (window.matchMedia('(max-width:1000px)').matches) { setOpen((v) => !v); return }
    setCollapsed((v) => { const n = !v; try { localStorage.setItem('askue_side', n ? '0' : '1') } catch {} ; return n })
    setTimeout(() => window.dispatchEvent(new Event('resize')), 260)
  }
  const [menu, setMenu] = useState(false)
  const [pw, setPw] = useState(false)
  const [prof, setProf] = useState(false)
  const [bye, setBye] = useState(false)
  const [inst, setInst] = useState(false)
  const [spin, setSpin] = useState(false)
  const pwa = usePwa()
  const installApp = async () => { setMenu(false); if (!pwa.canPrompt || (await promptInstall()) === 'none') setInst(true) }
  const reload = () => { setSpin(true); window.location.reload() }
  const loc = useLocation()
  useEffect(() => { setOpen(false); setMenu(false) }, [loc.pathname])
  const items = NAV.filter((n) => n.group || (n.sadmin ? user.is_super : n.any ? n.any.some(can) : !n.perm || can(n.perm)))
  const shown = items.filter((n, i) => !n.group || (items[i + 1] && !items[i + 1].group))
  const sections = []
  shown.forEach((n) => { if (n.group) sections.push({ group: n.group, items: [] }); else if (sections.length && sections[sections.length - 1].group) sections[sections.length - 1].items.push(n); else sections.push(n) })
  const title = NAV.find((n) => n.to && (n.end ? loc.pathname === n.to : loc.pathname.startsWith(n.to)))?.label || ''
  const lu = boot?.last_upload
  // Akkordeon: bir vaqtda bitta bo'lim ochiq. Joriy sahifa bo'limi avtomatik ochiladi.
  const groupOf = (path) => { let g = ''; for (const n of shown) { if (n.group) g = n.group; else if (n.to && (n.end ? path === n.to : path.startsWith(n.to))) return g } return '' }
  const [openG, setOpenG] = useState(() => groupOf(loc.pathname))
  useEffect(() => { const g = groupOf(loc.pathname); if (g) setOpenG(g) }, [loc.pathname])
  // Harakatlar jurnali: ochilgan sahifa (server bir xil sahifani 1 daqiqada bir marta yozadi). Qisqa kechikish —
  // yo'naltirishlar (redirect) zanjiri alohida yozilmasin.
  useEffect(() => {
    let g = ''
    const n = NAV.find((x) => { if (x.group) g = x.group; return x.to && (x.end ? loc.pathname === x.to : loc.pathname.startsWith(x.to)) })
    const name = n ? (g && n.label !== g ? `${g} › ${n.label}` : n.label) : ''
    const tm = setTimeout(() => { api.post('/audit/visit', { path: loc.pathname + loc.search, title: name }).catch(() => {}) }, 700)
    return () => clearTimeout(tm)
  }, [loc.pathname, loc.search])
  return (
    <div className={`shell ${collapsed ? 'collapsed' : ''} dark-chrome ${loc.pathname === '/' ? 'home-dark' : ''} ${/^\/(dinamika-ag|malumot-yuklash)/.test(loc.pathname) ? 'da-dark' : ''}`}>
      <EnergyBackground calm />
      <aside className={`side ${open ? 'open' : ''}`}>
        <div className="side-logo">
          <Logo theme="dark" height={64} />
          <button className="icon-btn side-x" onClick={toggleSide} aria-label="Menyuni yopish" title="Menyuni yopish"><X size={20} /></button>
        </div>
        <div className="side-brand"><Zap size={14} /><span>ASKUE ma'lumot</span></div>
        <nav>
          {sections.map((sec) => sec.group ? (
            <div key={sec.group} className={`nav-sec ${openG === sec.group ? 'open' : ''}`}>
              <button type="button" className="nav-group nav-gh" aria-expanded={openG === sec.group} onClick={() => setOpenG(openG === sec.group ? '' : sec.group)}>
                <span>{sec.group}</span><ChevronRight size={15} className="nav-ch" /></button>
              {openG === sec.group && <div className="nav-body">{sec.items.map((n) => <NavLink key={n.to} to={n.to} end={n.end} className="nav-item"><n.icon size={19} /><span>{n.label}</span></NavLink>)}</div>}
            </div>
          ) : <NavLink key={sec.to} to={sec.to} end={sec.end} className="nav-item"><sec.icon size={19} /><span>{sec.label}</span></NavLink>)}
        </nav>
        <div className="side-foot">
          <div className="foot-line"><span className="pulse-dot" />{boot?.region_name || ''}</div>
        </div>
      </aside>
      {open && <div className="scrim" onClick={() => setOpen(false)} />}
      <div className="main">
        <header className={season ? `top season s-${season}` : 'top'}>
          <SeasonFx theme={season} />
          <button className="icon-btn menu-btn" onClick={toggleSide} aria-label="Menyu" title="Menyu"><Menu size={22} /></button>
          <h1 className="top-title">{title}</h1>
          <div className="top-right">
            {pwa.standalone && <button className={`icon-btn pwa-reload ${spin ? 'spin' : ''}`} onClick={reload} aria-label="Yangilash" title="Sahifani yangilash"><RotateCw size={19} /></button>}
            {user.role === 'mehmon' && <div className="guest-badge" title={user.expires_at ? `Mehmon hisobi ${new Date(user.expires_at).toLocaleDateString('ru-RU')} gacha amal qiladi` : ''}>
              <Eye size={15} /><span><b>Mehmon rejimi</b><small> · faqat ko'rish</small></span></div>}
            {lu && <div className="chip" title={`Yuklagan: ${lu.by}, ${dt(lu.finished_at)}`}><Database size={15} /><span>Ma'lumot: {dmy(lu.snap_date)}</span></div>}
            <div className="user" onClick={() => setMenu(!menu)}>
              <div className="avatar">{(user.full_name || user.username).slice(0, 1).toUpperCase()}</div>
              <div className="user-name"><b>{user.full_name || user.username}</b><small>{user.is_super ? 'Sadmin' : (boot?.roles?.[user.role]?.title || 'Xodim')}</small></div>
              <ChevronDown size={16} />
              {menu && (
                <div className="user-menu" onClick={(e) => e.stopPropagation()}>
                  <button onClick={() => { setProf(true); setMenu(false) }}><UserRound size={16} />Mening profilim</button>
                  {user.role !== 'mehmon' && <button onClick={() => { setPw(true); setMenu(false) }}><KeyRound size={16} />Parolni almashtirish</button>}
                  {!pwa.standalone && <button onClick={installApp}><Download size={16} />Ilovani o'rnatish</button>}
                  <button onClick={() => { setBye(true); setMenu(false) }}><LogOut size={16} />Chiqish</button>
                </div>
              )}
            </div>
          </div>
        </header>
        <main className={`content ${loc.pathname.startsWith('/xarita') ? 'content-map' : ''}`}>{children}</main>
        {!loc.pathname.startsWith('/xarita') && <footer className="app-foot">© {new Date().getFullYear()} • «CodeStart» MChJ tomonidan ishlab chiqilgan</footer>}
      </div>
      {pw && <PasswordModal onClose={() => setPw(false)} />}
      {prof && <ProfileModal onClose={() => setProf(false)} />}
      {inst && <InstallHelp onClose={() => setInst(false)} />}
      {bye && <Confirm icon={LogOut} title="Tizimdan chiqish" ok="Ha, chiqish" cancel="Qolish" danger onOk={logout} onCancel={() => setBye(false)}>
        Haqiqatan ham tizimdan chiqmoqchimisiz? <small className="hint">Saqlanmagan o'zgarishlar bo'lsa, yo'qolishi mumkin.</small></Confirm>}
    </div>
  )
}
