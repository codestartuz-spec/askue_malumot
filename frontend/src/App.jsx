import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes, useSearchParams } from 'react-router-dom'
import { useAuth } from './auth'
import Layout from './Layout'
import Login from './pages/Login'
import { PasswordGate, TermsGate } from './pages/Terms'
import EnergyBackground from './bg'
import { Spinner } from './ui'

const Dynamics = lazy(() => import('./pages/Dynamics'))
const MapPage = lazy(() => import('./pages/MapPage'))
const DinamikaAg = lazy(() => import('./pages/DinamikaAg'))
const OldRedirect = lazy(() => import('./pages/DinamikaAg').then((m) => ({ default: m.OldRedirect })))
const Home = lazy(() => import('./pages/Home'))
const Messages = lazy(() => import('./pages/Messages'))
const Settings = lazy(() => import('./pages/Settings'))
const Users = lazy(() => import('./pages/Users'))
const Loss = lazy(() => import('./pages/Loss'))
const Akt = lazy(() => import('./pages/Akt'))
const Zayavka = lazy(() => import('./pages/Zayavka'))
const UserDetail = lazy(() => import('./pages/UserDetail'))
const Applications = lazy(() => import('./pages/Applications'))
const BotUsers = lazy(() => import('./pages/BotUsers'))

// Eski /sozlamalar?t=… havolalari yangi joyga yo'naltiriladi
function SettingsRedirect() {
  const [sp] = useSearchParams()
  const t = sp.get('t') || ''
  const to = t === 'bot' ? '/xabarlar?t=bot' : ['tumanlar', 'shartlar', 'zayavka'].includes(t) ? `/loyiha-sozlamalari?t=${t}`
    : `/tizim-sozlamalari${t ? `?t=${t}` : ''}`
  return <Navigate to={to} replace />
}

function Guard({ perm, any, sadmin, children }) {
  const { can, user } = useAuth()
  if (sadmin ? !user?.is_super : any ? !any.some(can) : perm && !can(perm)) return <div className="card pad denied">Bu sahifaga kirish uchun ruxsat berilmagan.</div>
  return children
}

export default function App() {
  const { user, loading } = useAuth()
  if (loading) return (<><EnergyBackground /><div className="boot"><Spinner label="Tizim yuklanmoqda…" /></div></>)
  if (!user) return <Login />
  if (user.must_change_pw) return <PasswordGate />
  if (user.terms_pending) return <TermsGate />
  return (
    <Layout>
      <Suspense fallback={<Spinner />}>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/xabarlar" element={<Guard any={['telegram.message', 'telegram.journal', 'settings.manage']}><Messages /></Guard>} />
          <Route path="/dinamika" element={<Dynamics />} />
          <Route path="/konsentratorlar" element={<Navigate to="/dinamika?t=konsentrator" replace />} />
          <Route path="/aloqa" element={<Navigate to="/dinamika?t=aloqa" replace />} />
          <Route path="/obxod" element={<Navigate to="/dinamika?t=obxod" replace />} />
          <Route path="/kunlik-topshiriq" element={<Navigate to="/dinamika?t=kunlik" replace />} />
          <Route path="/aloqa-operatorlari" element={<Navigate to="/dinamika?t=operator" replace />} />
          <Route path="/yoqotishlar" element={<Navigate to="/yoqotishlar/jadval" replace />} />
          <Route path="/yoqotishlar/jadval" element={<Guard perm="loss.view"><Loss section="jadval" /></Guard>} />
          <Route path="/yoqotishlar/dashboard" element={<Guard perm="loss.analysis"><Loss section="dashboard" /></Guard>} />
          <Route path="/yoqotishlar/sozlamalar" element={<Guard any={['loss.add', 'loss.history', 'loss.settings']}><Loss section="sozlamalar" /></Guard>} />
          <Route path="/aktlar/jadval" element={<Guard perm="akt.view"><Akt section="jadval" /></Guard>} />
          <Route path="/aktlar/dashboard" element={<Guard perm="akt.analysis"><Akt section="dashboard" /></Guard>} />
          <Route path="/aktlar/sozlamalar" element={<Guard any={['akt.upload', 'akt.settings']}><Akt section="sozlamalar" /></Guard>} />
          <Route path="/zayavkalar" element={<Navigate to="/zayavkalar/svod" replace />} />
          <Route path="/zayavkalar/svod" element={<Guard perm="zv.view"><Zayavka section="svod" /></Guard>} />
          <Route path="/zayavkalar/royxat" element={<Guard perm="zv.view"><Zayavka section="royxat" /></Guard>} />
          <Route path="/zayavkalar/sim" element={<Guard perm="zv.view"><Zayavka section="sim" /></Guard>} />
          <Route path="/zayavkalar/ombor" element={<Guard perm="zv.stock"><Zayavka section="ombor" /></Guard>} />
          <Route path="/zayavkalar/qidiruv" element={<Navigate to="/zayavkalar/sim?t=qidiruv" replace />} />
          <Route path="/zayavkalar/cas" element={<Navigate to="/zayavkalar/sim?t=cas" replace />} />
          <Route path="/zayavkalar/statistika" element={<Navigate to="/zayavkalar/svod?t=statistika" replace />} />
          <Route path="/zayavkalar/sozlamalar" element={<Navigate to="/loyiha-sozlamalari?t=zayavka" replace />} />
          <Route path="/tumanlar" element={<Navigate to="/loyiha-sozlamalari?t=tumanlar" replace />} />
          <Route path="/xarita" element={<Guard perm="map.view"><MapPage /></Guard>} />
          <Route path="/dinamika-ag" element={<Guard any={['nation.view', 'republic.view', 'ag.view', 'agq.view']}><DinamikaAg section="jadval" /></Guard>} />
          <Route path="/malumot-yuklash" element={<Guard any={['nation.upload', 'republic.upload', 'ag.upload', 'agq.upload']}><DinamikaAg section="yuklash" /></Guard>} />
          <Route path="/respublika-dinamikasi" element={<OldRedirect tab="r-dinamika" />} />
          <Route path="/respublika" element={<OldRedirect tab="dinamika" />} />
          <Route path="/ag" element={<OldRedirect tab="ag-old" />} />
          <Route path="/tizim-sozlamalari" element={<Guard any={['system.view', 'backup.manage', 'audit.view']}><Settings section="tizim" /></Guard>} />
          <Route path="/loyiha-sozlamalari" element={<Guard any={['districts.manage', 'terms.manage', 'zv.settings']}><Settings section="loyiha" /></Guard>} />
          <Route path="/sozlamalar" element={<SettingsRedirect />} />
          <Route path="/brigadalar" element={<Navigate to="/dinamika?t=ub" replace />} />
          <Route path="/yuklash" element={<Navigate to="/malumot-yuklash?t=r-ag" replace />} />
          <Route path="/xodimlar" element={<Guard perm="users.manage"><Users /></Guard>} />
          <Route path="/xodimlar/:id" element={<Guard perm="users.manage"><UserDetail /></Guard>} />
          <Route path="/arizalar" element={<Guard perm="users.apply"><Applications /></Guard>} />
          <Route path="/bot" element={<Guard perm="telegram.bot"><BotUsers /></Guard>} />
          <Route path="/royxat" element={<Navigate to="/" replace />} />
          <Route path="/qurilmalar" element={<Navigate to="/tizim-sozlamalari?t=qurilmalar" replace />} />
          <Route path="/jurnal" element={<Navigate to="/tizim-sozlamalari?t=jurnal" replace />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Suspense>
    </Layout>
  )
}
