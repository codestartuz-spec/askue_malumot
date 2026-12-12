import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from './auth'
import Layout from './Layout'
import Login from './pages/Login'
import { PasswordGate, TermsGate } from './pages/Terms'
import EnergyBackground from './bg'
import { Spinner } from './ui'

const Dynamics = lazy(() => import('./pages/Dynamics'))
const MapPage = lazy(() => import('./pages/MapPage'))
const Republic = lazy(() => import('./pages/Republic'))
const Nation = lazy(() => import('./pages/Nation'))
const Ag = lazy(() => import('./pages/Ag'))
const Home = lazy(() => import('./pages/Home'))
const Messages = lazy(() => import('./pages/Messages'))
const Settings = lazy(() => import('./pages/Settings'))
const Brigades = lazy(() => import('./pages/Brigades'))
const Users = lazy(() => import('./pages/Users'))
const Daily = lazy(() => import('./pages/Daily'))
const Loss = lazy(() => import('./pages/Loss'))
const Akt = lazy(() => import('./pages/Akt'))
const Operators = lazy(() => import('./pages/Operators'))
const Zayavka = lazy(() => import('./pages/Zayavka'))
const UserDetail = lazy(() => import('./pages/UserDetail'))
const Applications = lazy(() => import('./pages/Applications'))
const BotUsers = lazy(() => import('./pages/BotUsers'))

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
          <Route path="/xabarlar" element={<Guard any={['telegram.message', 'telegram.journal']}><Messages /></Guard>} />
          <Route path="/dinamika" element={<Dynamics />} />
          <Route path="/konsentratorlar" element={<Navigate to="/dinamika?t=konsentrator" replace />} />
          <Route path="/aloqa" element={<Navigate to="/dinamika?t=aloqa" replace />} />
          <Route path="/obxod" element={<Navigate to="/dinamika?t=obxod" replace />} />
          <Route path="/kunlik-topshiriq" element={<Guard perm="daily.view"><Daily /></Guard>} />
          <Route path="/aloqa-operatorlari" element={<Guard any={['op.view', 'op.upload']}><Operators /></Guard>} />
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
          <Route path="/zayavkalar/qidiruv" element={<Guard perm="zv.view"><Zayavka section="qidiruv" /></Guard>} />
          <Route path="/zayavkalar/cas" element={<Guard perm="zv.view"><Zayavka section="cas" /></Guard>} />
          <Route path="/zayavkalar/statistika" element={<Guard perm="zv.view"><Zayavka section="statistika" /></Guard>} />
          <Route path="/zayavkalar/sozlamalar" element={<Guard perm="zv.settings"><Zayavka section="sozlamalar" /></Guard>} />
          <Route path="/tumanlar" element={<Navigate to="/sozlamalar?t=tumanlar" replace />} />
          <Route path="/xarita" element={<Guard perm="map.view"><MapPage /></Guard>} />
          <Route path="/respublika-dinamikasi" element={<Guard any={['nation.view', 'nation.upload']}><Nation /></Guard>} />
          <Route path="/respublika" element={<Guard any={['republic.view', 'republic.upload']}><Republic /></Guard>} />
          <Route path="/ag" element={<Guard any={['ag.view', 'ag.upload', 'agq.view', 'agq.upload']}><Ag /></Guard>} />
          <Route path="/sozlamalar" element={<Guard any={['settings.manage', 'system.view', 'backup.manage', 'districts.manage', 'audit.view', 'terms.manage']}><Settings /></Guard>} />
          <Route path="/brigadalar" element={<Guard perm="brigade.view"><Brigades /></Guard>} />
          <Route path="/yuklash" element={<Navigate to="/ag?t=yuklash" replace />} />
          <Route path="/xodimlar" element={<Guard perm="users.manage"><Users /></Guard>} />
          <Route path="/xodimlar/:id" element={<Guard perm="users.manage"><UserDetail /></Guard>} />
          <Route path="/arizalar" element={<Guard perm="users.apply"><Applications /></Guard>} />
          <Route path="/bot" element={<Guard perm="telegram.bot"><BotUsers /></Guard>} />
          <Route path="/royxat" element={<Navigate to="/" replace />} />
          <Route path="/qurilmalar" element={<Navigate to="/sozlamalar?t=qurilmalar" replace />} />
          <Route path="/jurnal" element={<Navigate to="/sozlamalar?t=jurnal" replace />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Suspense>
    </Layout>
  )
}
