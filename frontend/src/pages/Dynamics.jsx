import { lazy, Suspense, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { LayoutDashboard, Activity, Table2, HardHat, ClipboardList, RadioTower, UploadCloud, Download, FileSpreadsheet, FileText, Send, ChevronDown, SlidersHorizontal } from 'lucide-react'
import { download, qs } from '../api'
import { useAuth } from '../auth'
import { Spinner, useToast } from '../ui'
import DynPage from './DynPage'
import SendReport from './SendReport'
import { DailyUpload } from './Upload'
import AppSettings from './AppSettings'

const Brigades = lazy(() => import('./Brigades'))
const Daily = lazy(() => import('./Daily'))
const Operators = lazy(() => import('./Operators'))
const CasDash = lazy(() => import('./CasDash'))

// Jadval tabidagi jadvallar (har biri o'z ruxsati bilan)
const TABLE_PERMS = [['konsentrator', 'view.konsentrator'], ['aloqa', 'view.aloqa'], ['obxod', 'view.obxod']]

const VIEW = TABLE_PERMS.map((x) => x[1])
// Yuqori tablar (?t=): «CAS dinamika» ichida o'z tablari bor (?v=)
const TABS = [
  { k: 'cas', label: 'CAS dinamika', icon: Activity, any: [...VIEW, 'data.upload', 'gen.view', 'settings.manage'] },
  { k: 'ub', label: "UB bo'limlari", icon: HardHat, perm: 'brigade.view' },
  { k: 'kunlik', label: 'Kunlik topshiriq', icon: ClipboardList, perm: 'daily.view' },
  { k: 'operator', label: 'Aloqa operatorlari', icon: RadioTower, any: ['op.view', 'op.upload'] },
]
const SUB = [
  { k: 'dashboard', label: 'Dashboard', icon: LayoutDashboard, any: VIEW },
  { k: 'jadval', label: 'Jadval', icon: Table2, any: VIEW },
  { k: 'yuklash', label: "Ma'lumot yuklash", icon: UploadCloud, any: ['data.upload', 'gen.view'] },
  { k: 'umumiy', label: 'Umumiy sozlamalar', icon: SlidersHorizontal, perm: 'settings.manage' },
]
const allowed = (can) => (t) => (t.any ? t.any.some(can) : can(t.perm))

export default function Dynamics() {
  const { can } = useAuth()
  const toast = useToast()
  const [sp, setSp] = useSearchParams()
  const [open, setOpen] = useState(false)
  const [send, setSend] = useState(null)
  const [busy, setBusy] = useState('')
  const tabs = TABS.filter(allowed(can))
  const subs = SUB.filter(allowed(can))
  const raw = sp.get('t')
  const old = TABLE_PERMS.some((x) => x[0] === raw)   // eski havolalar: ?t=konsentrator|aloqa|obxod -> CAS dinamika → Jadval
  const legacy = old ? 'jadval' : SUB.some((x) => x.k === raw) ? raw : ''   // eski ?t=jadval|yuklash|umumiy
  const table = tabs.find((t) => t.k === (legacy ? 'cas' : raw))?.k || tabs[0]?.k
  const sub = subs.find((x) => x.k === (legacy || sp.get('v')))?.k || subs[0]?.k
  const tables = TABLE_PERMS.filter((x) => can(x[1])).map((x) => x[0])
  const esp = sp.get('esp') || '', from = sp.get('from') || '', to = sp.get('to') || ''
  const set = (k, v) => setSp((o) => { const p = new URLSearchParams(o); if (v) p.set(k, v); else p.delete(k); return p }, { replace: true })
  if (!table) return <div className="card pad denied">«CAS Dinamika» bo'limini ko'rish uchun ruxsat berilmagan.</div>

  const dl = async (fmt, data) => {
    setOpen(false); setBusy(fmt)
    try { await download(`/reports/download${qs({ kind: esp ? 'district' : 'region', esp_id: esp, fmt, date_from: data?.base, date_to: data?.to })}`, `dinamika.${fmt}`) }
    catch (e) { toast(e.message, 'err') } finally { setBusy('') }
  }

  const go = (k, v) => setSp((o) => {
    const p = new URLSearchParams(o)
    p.delete('d')
    if (k === tabs[0].k) p.delete('t'); else p.set('t', k)
    if (v && v !== subs[0]?.k) p.set('v', v); else p.delete('v')
    return p
  }, { replace: true })
  const tabBar = (
    <>
      <div className="tabs" role="tablist">
        {tabs.map((t) => (
          <button key={t.k} role="tab" aria-selected={t.k === table} className={`tab ${t.k === table ? 'on' : ''}`} onClick={() => go(t.k)}>
            <t.icon size={18} /><span>{t.label}</span>
          </button>))}
        <i className="tab-glow" style={{ '--i': tabs.findIndex((t) => t.k === table), '--n': tabs.length }} />
      </div>
      {table === 'cas' && subs.length > 1 && (
        <div className="tabs tabs-sub cas-sub" role="tablist" aria-label="CAS dinamika" style={{ '--n': subs.length }}>
          {subs.map((t) => (
            <button key={t.k} role="tab" aria-selected={t.k === sub} className={`tab ${t.k === sub ? 'on' : ''}`} onClick={() => go('cas', t.k)}>
              <t.icon size={16} /><span>{t.label}</span>
            </button>))}
        </div>)}
    </>
  )

  const actions = (data) => (can('report.download') || can('telegram.send')) && (
    <div className="dl-wrap">
      {can('report.download') && (
        <div className="dl">
          <button className="btn ghost" disabled={!data?.rows?.length || !!busy} onClick={() => setOpen(!open)}>
            <Download size={16} />{busy ? 'Tayyorlanmoqda…' : 'Yuklab olish'}<ChevronDown size={15} /></button>
          {open && (
            <div className="dl-menu" onMouseLeave={() => setOpen(false)}>
              <small>{esp ? `${data?.esp?.label} — brigadalar kesimida` : 'Butun viloyat — tumanlar kesimida'}</small>
              <button onClick={() => dl('xlsx', data)}><FileSpreadsheet size={17} />Excel (.xlsx)</button>
              <button onClick={() => dl('pdf', data)}><FileText size={17} />PDF</button>
            </div>)}
        </div>)}
      {can('telegram.send') && <button className="btn primary" disabled={!data?.rows?.length} onClick={() => setSend({ from: data?.base, to: data?.to })}><Send size={16} />Telegramga yuborish</button>}
    </div>
  )

  const page = (el, cls) => <div className={`dyn-host ${cls}`}>{tabBar}<Suspense fallback={<Spinner />}>{el}</Suspense></div>
  if (table === 'ub') return page(<Brigades />, 'host-ub')
  if (table === 'kunlik') return page(<Daily />, 'host-daily')
  if (table === 'operator') return page(<Operators />, 'host-op')
  if (sub === 'umumiy') return <div className="settings">{tabBar}<AppSettings /></div>
  if (sub === 'yuklash') return <div className="upl">{tabBar}<DailyUpload /></div>
  if (sub === 'dashboard') return <div className="dyn rep rdash">{tabBar}<Suspense fallback={<Spinner />}><CasDash /></Suspense></div>

  return (
    <>
      <DynPage tables={tables} focus={old ? raw : ''} esp={esp} setEsp={(v) => set('esp', v)} from={from} setFrom={(v) => set('from', v)}
        to={to} setTo={(v) => set('to', v)} tabs={tabBar} actions={actions} />
      {send && <SendReport espId={esp} dates={send} onClose={() => setSend(null)} />}
    </>
  )
}
