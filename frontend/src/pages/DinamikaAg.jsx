import { useEffect } from 'react'
import { Navigate, useLocation, useSearchParams } from 'react-router-dom'
import { FileBarChart2, Globe2, Map as MapIcon, MapPinned } from 'lucide-react'
import { useAuth } from '../auth'
import { PdfDynPage, REPUBLIC_PROPS } from './Republic'
import { NATION_PROPS } from './Nation'
import { AgView } from './Ag'
import { PdfUpload } from './Upload'
import { DynListUpload } from './DynList'

// v25: «Dinamika & AG» (jadvallar) va «Ma'lumot yuklash» — bir xil 4 ta tab: R-Dinamika, Dinamika, R-AG, AG.
export const TABS = [
  { k: 'r-dinamika', label: 'R-Dinamika', icon: Globe2, perm: 'nation' },
  { k: 'dinamika', label: 'Dinamika', icon: MapIcon, perm: 'republic' },
  { k: 'r-ag', label: 'R-AG', icon: FileBarChart2, perm: 'ag' },
  { k: 'ag', label: 'AG', icon: MapPinned, perm: 'agq' },
]
export const VIEW_PATH = '/dinamika-ag'
export const UP_PATH = '/malumot-yuklash'
const DEFAULT = 'dinamika'

// «Ma'lumot yuklash»: 2 ta tab — Dinamika (R-Dinamika PDF | Dinamika PDF | nomma-nom ro'yxatlar) va AG (R-AG | AG)
export const UP_TABS = [
  { k: 'dinamika', label: 'Dinamika', icon: Globe2, perms: ['nation', 'republic'] },
  { k: 'ag', label: 'AG', icon: FileBarChart2, perms: ['ag', 'agq'] },
]
const UP_ALIAS = { 'r-dinamika': 'dinamika', 'r-ag': 'ag' }

function useTab(section) {
  const { can } = useAuth()
  const [sp, setSp] = useSearchParams()
  const isUp = section === 'yuklash'
  const all = isUp ? UP_TABS.filter((x) => x.perms.some((p) => can(`${p}.upload`))) : TABS.filter((x) => can(`${x.perm}.view`))
  const want = isUp ? (UP_ALIAS[sp.get('t')] || sp.get('t')) : sp.get('t')
  const t = (all.find((x) => x.k === want) || all.find((x) => x.k === DEFAULT) || all[0] || {}).k
  const bar = all.length > 0 && (
    <div className="tabs da-tabs" role="tablist">
      {all.map((x) => <button key={x.k} role="tab" aria-selected={x.k === t} className={`tab ${x.k === t ? 'on' : ''}`}
        onClick={() => setSp(x.k === DEFAULT ? {} : { t: x.k }, { replace: true })}><x.icon size={18} /><span>{x.label}</span></button>)}
      <i className="tab-glow" style={{ '--i': Math.max(0, all.findIndex((x) => x.k === t)), '--n': all.length }} />
    </div>)
  return { t, bar }
}

const up = (k) => { const u = UP_ALIAS[k] || k; return `${UP_PATH}${u === DEFAULT ? '' : `?t=${u}`}` }

/** «Dinamika & AG»: jadval sahifalari (har bir tab ichida o'z filtri, yuklab olish va Telegram). */
export default function DinamikaAg({ section = 'jadval' }) {
  const { t, bar } = useTab(section)
  useEffect(() => { window.scrollTo(0, 0) }, [t, section])
  if (!t) return <div className="card pad denied">Bu bo'limga kirish uchun ruxsat berilmagan.</div>
  if (section === 'yuklash') return <UploadTab t={t} bar={bar} />
  if (t === 'r-dinamika') return <PdfDynPage key={t} {...NATION_PROPS} view="jadval" tabBar={bar} upTo={up(t)} />
  if (t === 'dinamika') return <PdfDynPage key={t} {...REPUBLIC_PROPS} view="jadval" tabBar={bar} upTo={up(t)} />
  if (t === 'r-ag') return <AgView key={t} tabBar={bar} base="/ag" perm="ag" fileLabel="AG_dinamikasi" hint="AG markazi yuborgan asl PDF fayl" upTo={up(t)} />
  return <AgView key={t} tabBar={bar} base="/agq" perm="agq" fileLabel="AG_Qashqadaryo" scope="Qashqadaryo HETK" hint="Qashqadaryo AG asl PDF fayli" upTo={up(t)} />
}

const COLS = {
  dinamika: { title: 'Dinamika', sub: "R-Dinamika va Dinamika PDF'lari hamda Dinamika bilan keladigan nomma-nom ro'yxatlar (Excel).",
    items: [{ kind: 'nation', perm: 'nation' }, { kind: 'resp', perm: 'republic' }, { lists: true, perm: 'republic' }] },
  ag: { title: 'AG', sub: "R-AG (Respublika AG) va AG (Qashqadaryo AG) PDF'lari.", items: [{ kind: 'ag', perm: 'ag' }, { kind: 'agq', perm: 'agq' }] },
}

function UploadTab({ t, bar }) {
  const { can } = useAuth()
  const c = COLS[t]
  const items = c.items.filter((x) => can(`${x.perm}.upload`))
  return (
    <div className="dyn rep upl">
      {bar}
      <div className="card head-card"><div className="titles"><h2 className="ttl">{c.title} — ma'lumot yuklash</h2><p className="sub">{c.sub}</p></div></div>
      <div className="upl-duo upl-cols" style={{ '--n': items.length }}>
        {items.map((x) => (x.lists
          ? <div key="lists" className="upl-col"><DynListUpload /></div>
          : <PdfUpload key={x.kind} kind={x.kind} col />))}
      </div>
    </div>)
}

/** Eski manzillar (/respublika-dinamikasi, /respublika, /ag, /yuklash) → yangi sahifalar. */
export function OldRedirect({ tab }) {
  const loc = useLocation()
  const sp = new URLSearchParams(loc.search)
  let k = tab
  if (tab === 'ag-old') k = (sp.get('t') === 'agq' || sp.get('u') === 'agq') ? 'ag' : 'r-ag'
  if (sp.get('t') === 'yuklash') return <Navigate to={up(k)} replace />
  return <Navigate to={`${VIEW_PATH}${k === DEFAULT ? '' : `?t=${k}`}`} replace />
}
