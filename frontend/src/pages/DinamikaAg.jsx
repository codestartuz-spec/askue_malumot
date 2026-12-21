import { useEffect } from 'react'
import { Navigate, useLocation, useSearchParams } from 'react-router-dom'
import { FileBarChart2, Globe2, Map as MapIcon, MapPinned } from 'lucide-react'
import { useAuth } from '../auth'
import { PdfDynPage, REPUBLIC_PROPS } from './Republic'
import { NATION_PROPS } from './Nation'
import { AgView, UPLOADS } from './Ag'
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

function useTab(section) {
  const { can } = useAuth()
  const [sp, setSp] = useSearchParams()
  const act = section === 'yuklash' ? 'upload' : 'view'
  const all = TABS.filter((x) => can(`${x.perm}.${act}`))
  const want = sp.get('t')
  const t = (all.find((x) => x.k === want) || all.find((x) => x.k === DEFAULT) || all[0] || {}).k
  const bar = all.length > 0 && (
    <div className="tabs da-tabs" role="tablist">
      {all.map((x) => <button key={x.k} role="tab" aria-selected={x.k === t} className={`tab ${x.k === t ? 'on' : ''}`}
        onClick={() => setSp(x.k === DEFAULT ? {} : { t: x.k }, { replace: true })}><x.icon size={18} /><span>{x.label}</span></button>)}
      <i className="tab-glow" style={{ '--i': Math.max(0, all.findIndex((x) => x.k === t)), '--n': all.length }} />
    </div>)
  return { t, bar }
}

const up = (k) => `${UP_PATH}${k === DEFAULT ? '' : `?t=${k}`}`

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

const UP = {
  'r-dinamika': { kind: 'nation', title: 'R-Dinamika', sub: NATION_PROPS.uploadSub },
  dinamika: { kind: 'resp', title: 'Dinamika', sub: REPUBLIC_PROPS.uploadSub, lists: true },
  'r-ag': { kind: 'ag', title: 'R-AG (Respublika AG)', sub: UPLOADS.ag.sub },
  ag: { kind: 'agq', title: 'AG (Qashqadaryo AG)', sub: UPLOADS.agq.sub },
}

function UploadTab({ t, bar }) {
  const u = UP[t]
  return (
    <div className="dyn rep upl">
      {bar}
      <div className="card head-card"><div className="titles"><h2 className="ttl">{u.title} — ma'lumot yuklash</h2><p className="sub">{u.sub}</p></div></div>
      <PdfUpload key={t} kind={u.kind} extra={u.lists ? <DynListUpload /> : null} />
    </div>)
}

/** Eski manzillar (/respublika-dinamikasi, /respublika, /ag, /yuklash) → yangi sahifalar. */
export function OldRedirect({ tab }) {
  const loc = useLocation()
  const sp = new URLSearchParams(loc.search)
  let k = tab
  if (tab === 'ag-old') k = (sp.get('t') === 'agq' || sp.get('u') === 'agq') ? 'ag' : 'r-ag'
  const isUp = sp.get('t') === 'yuklash'
  const base = isUp ? UP_PATH : VIEW_PATH
  return <Navigate to={`${base}${k === DEFAULT ? '' : `?t=${k}`}`} replace />
}
