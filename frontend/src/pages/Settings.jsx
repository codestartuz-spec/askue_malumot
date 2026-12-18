import { useSearchParams } from 'react-router-dom'
import { Activity, DatabaseBackup, MapPinned, MonitorSmartphone, ScrollText, BookOpenCheck, Smartphone, Sparkles } from 'lucide-react'
import { useAuth } from '../auth'
import SystemStatus from './SystemStatus'
import Backup from './Backup'
import Districts from './Districts'
import Devices from './Devices'
import Audit from './Audit'
import TermsAdmin from './Terms'
import { ZvSettingsPage } from './Zayavka'
import SeasonSettings from './SeasonSettings'

// Sozlamalar ikki bo'limda: «Tizim sozlamalari» (server, zaxira, qurilmalar, jurnal) va «Loyiha sozlamalari»
// (tumanlar, shartlar, zayavkalar fakturasi). Bot va guruhlar — «Xabar yuborish» bo'limida.
export const SECTIONS = {
  tizim: { title: 'Tizim sozlamalari', sub: "Tizim va server holati, zaxira nusxa, qurilmalar, harakatlar jurnali va header bezaklari." },
  loyiha: { title: 'Loyiha sozlamalari', sub: "Tumanlar, foydalanish shartlari va zayavkalar fakturasi sozlamalari." },
}
export const TIZIM_PERMS = ['system.view', 'backup.manage', 'audit.view']
export const LOYIHA_PERMS = ['districts.manage', 'terms.manage', 'zv.settings']

export default function Settings({ section = 'tizim' }) {
  const { user, can } = useAuth()
  const [sp, setSp] = useSearchParams()
  const ALL = {
    tizim: [
      can('system.view') && { k: 'tizim', label: 'Tizim va server holati', icon: Activity },
      can('backup.manage') && { k: 'zaxira', label: 'Zaxira nusxa', icon: DatabaseBackup },
      user.is_super && { k: 'qurilmalar', label: 'Qurilmalar', icon: MonitorSmartphone },
      can('audit.view') && { k: 'jurnal', label: 'Harakatlar jurnali', icon: ScrollText },
      user.is_super && { k: 'bezak', label: 'Bezaklar', icon: Sparkles },
    ],
    loyiha: [
      can('districts.manage') && { k: 'tumanlar', label: 'Tumanlar', icon: MapPinned },
      can('terms.manage') && { k: 'shartlar', label: 'Shartlar', icon: BookOpenCheck },
      can('zv.settings') && { k: 'zayavka', label: 'Zayavkalar (faktura)', icon: Smartphone },
    ],
  }
  const TABS = ALL[section].filter(Boolean)
  const tab = TABS.find((t) => t.k === sp.get('t'))?.k || TABS[0]?.k
  const S = SECTIONS[section]

  return (
    <div className="settings">
      <div className="card head-card">
        <div className="titles"><h2 className="ttl">{S.title}</h2>
          <p className="sub">{S.sub}</p></div>
      </div>

      <div className="tabs" role="tablist">
        {TABS.map((t) => (
          <button key={t.k} role="tab" aria-selected={t.k === tab} className={`tab ${t.k === tab ? 'on' : ''}`} onClick={() => setSp({ t: t.k }, { replace: true })}>
            <t.icon size={18} /><span>{t.label}</span></button>))}
        <i className="tab-glow" style={{ '--i': TABS.findIndex((t) => t.k === tab), '--n': TABS.length }} />
      </div>

      {tab === 'tizim' && <SystemStatus />}
      {tab === 'zaxira' && <Backup />}
      {tab === 'tumanlar' && <Districts />}
      {tab === 'qurilmalar' && <Devices />}
      {tab === 'jurnal' && <Audit />}
      {tab === 'bezak' && <SeasonSettings />}
      {tab === 'shartlar' && <TermsAdmin />}
      {tab === 'zayavka' && <ZvSettingsPage />}

    </div>
  )
}

