import { useEffect } from 'react'
import { Navigate, useLocation, useSearchParams } from 'react-router-dom'
import { FileBarChart2, Globe2, ListChecks, Map as MapIcon, MapPinned, UploadCloud } from 'lucide-react'
import { useAuth } from '../auth'
import { PdfDynPage, REPUBLIC_PROPS } from './Republic'
import { NATION_PROPS } from './Nation'
import { AgView } from './Ag'
import { PdfUpload } from './Upload'
import { DynListUpload } from './DynList'

// v25c: «Dinamika & AG» — tablar: R-Dinamika, Dinamika, R-AG, AG va oxirida «Ma'lumot yuklash».
// «Ma'lumot yuklash» ichida 5 ta yuklash tabi (?u=): R-Dinamika, Dinamika, Nomma-nom ro'yxatlar, R-AG, AG.
export const TABS = [
  { k: 'r-dinamika', label: 'R-Dinamika', icon: Globe2, perm: 'nation' },
  { k: 'dinamika', label: 'Dinamika', icon: MapIcon, perm: 'republic' },
  { k: 'r-ag', label: 'R-AG', icon: FileBarChart2, perm: 'ag' },
  { k: 'ag', label: 'AG', icon: MapPinned, perm: 'agq' },
]
export const UPS = [
  { k: 'r-dinamika', label: 'R-Dinamika', icon: Globe2, perm: 'nation', kind: 'nation', sub: NATION_PROPS.uploadSub },
  { k: 'dinamika', label: 'Dinamika', icon: MapIcon, perm: 'republic', kind: 'resp', sub: REPUBLIC_PROPS.uploadSub },
  { k: 'royxat', label: "Nomma-nom ro'yxatlar", icon: ListChecks, perm: 'republic', lists: true,
    sub: "Dinamika PDF bilan keladigan Excel fayllar (1 tadan 11 tagacha). Faqat Qashqadaryo HETK qatorlari saqlanadi; ro'yxatlarni shu yerdan Telegramga yuborish mumkin." },
  { k: 'r-ag', label: 'R-AG', icon: FileBarChart2, perm: 'ag', kind: 'ag', sub: "Respublika AG PDF'ini (barcha HETK, «Farq: 20.02.2023 - …», «Billingda откл.Status» ustuni bilan) yuklang." },
  { k: 'ag', label: 'AG', icon: MapPinned, perm: 'agq', kind: 'agq', sub: "Qashqadaryo AG PDF'ini (tumanlar kesimida, «Billingda откл.Status» ustuni bilan) yuklang." },
]
export const VIEW_PATH = '/dinamika-ag'
const DEFAULT = 'dinamika'

/** Yuklash sahifasiga havola: k — TABS yoki UPS kaliti. */
export const up = (k) => `${VIEW_PATH}?t=yuklash${k && k !== 'yuklash' ? `&u=${k}` : ''}`

function TabBar({ all, t, go, sub }) {
  return (
    <div className={`tabs da-tabs ${sub ? 'tabs-sub cas-sub da-sub' : ''}`} role="tablist" style={sub ? { '--n': all.length } : undefined}>
      {all.map((x) => <button key={x.k} role="tab" aria-selected={x.k === t} className={`tab ${x.k === t ? 'on' : ''}`}
        onClick={() => go(x.k)}><x.icon size={sub ? 16 : 18} /><span>{x.label}</span></button>)}
      {!sub && <i className="tab-glow" style={{ '--i': Math.max(0, all.findIndex((x) => x.k === t)), '--n': all.length }} />}
    </div>)
}

/** «Dinamika & AG»: jadval sahifalari (har bir tab ichida o'z filtri, yuklab olish va Telegram) + «Ma'lumot yuklash». */
export default function DinamikaAg() {
  const { can } = useAuth()
  const [sp, setSp] = useSearchParams()
  const ups = UPS.filter((x) => can(`${x.perm}.upload`))
  const all = [...TABS.filter((x) => can(`${x.perm}.view`)),
    ...(ups.length ? [{ k: 'yuklash', label: "Ma'lumot yuklash", icon: UploadCloud }] : [])]
  const want = sp.get('t')
  const t = (all.find((x) => x.k === want) || all.find((x) => x.k === DEFAULT) || all[0] || {}).k
  const u = t === 'yuklash' ? (ups.find((x) => x.k === sp.get('u')) || ups[0]).k : ''
  useEffect(() => {
    window.scrollTo(0, 0)
    document.querySelector('.da-tabs:not(.da-sub) .tab.on')?.scrollIntoView({ block: 'nearest', inline: 'nearest' })   // telefonda tanlangan tab ko'rinsin
  }, [t, u])
  if (!t) return <div className="card pad denied">Bu bo'limga kirish uchun ruxsat berilmagan.</div>
  const bar = <TabBar all={all} t={t} go={(k) => setSp(k === DEFAULT ? {} : { t: k }, { replace: true })} />
  if (t === 'yuklash') {
    const x = ups.find((y) => y.k === u)
    return (
      <div className="dyn rep upl">
        {bar}
        {ups.length > 1 && <TabBar sub all={ups} t={u} go={(k) => setSp({ t: 'yuklash', u: k }, { replace: true })} />}
        <div className="card head-card"><div className="titles"><h2 className="ttl">{x.label} — ma'lumot yuklash</h2><p className="sub">{x.sub}</p></div></div>
        {x.lists ? <div className="da-lists"><DynListUpload /></div> : <PdfUpload key={x.kind} kind={x.kind} />}
      </div>)
  }
  if (t === 'r-dinamika') return <PdfDynPage key={t} {...NATION_PROPS} view="jadval" tabBar={bar} upTo={up(t)} />
  if (t === 'dinamika') return <PdfDynPage key={t} {...REPUBLIC_PROPS} view="jadval" tabBar={bar} upTo={up(t)} />
  if (t === 'r-ag') return <AgView key={t} tabBar={bar} base="/ag" perm="ag" fileLabel="AG_dinamikasi" hint="AG markazi yuborgan asl PDF fayl" upTo={up(t)} />
  return <AgView key={t} tabBar={bar} base="/agq" perm="agq" fileLabel="AG_Qashqadaryo" scope="Qashqadaryo HETK" hint="Qashqadaryo AG asl PDF fayli" upTo={up(t)} />
}

/** Eski manzillar (/respublika-dinamikasi, /respublika, /ag, /yuklash, /malumot-yuklash) → «Dinamika & AG». */
export function OldRedirect({ tab }) {
  const loc = useLocation()
  const sp = new URLSearchParams(loc.search)
  let k = tab
  if (tab === 'ag-old') k = (sp.get('t') === 'agq' || sp.get('u') === 'agq') ? 'ag' : 'r-ag'
  if (tab === 'upload') return <Navigate to={up({ dinamika: 'dinamika', ag: 'r-ag' }[sp.get('t')] || sp.get('t') || '')} replace />
  if (sp.get('t') === 'yuklash') return <Navigate to={up(k)} replace />
  return <Navigate to={`${VIEW_PATH}${k === DEFAULT ? '' : `?t=${k}`}`} replace />
}
