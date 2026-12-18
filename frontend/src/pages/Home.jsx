import { lazy, Suspense } from 'react'
import { InstallBanner } from './InstallApp'

const HomeDash = lazy(() => import('./HomeDash'))

// Bosh sahifa: ilovani o'rnatish taklifi (PWA, bir marta) va dinamika dashboardi — barcha foydalanuvchilar uchun.
export default function Home() {
  return (
    <div className="home-dash">
      <InstallBanner />
      <Suspense fallback={<div className="hd-root hd-empty"><div className="hd-load"><span className="hd-spin" />Dashboard yuklanmoqda…</div></div>}>
        <HomeDash />
      </Suspense>
    </div>)
}
