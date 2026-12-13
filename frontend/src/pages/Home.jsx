import { InstallBanner } from './InstallApp'

// Bosh sahifa: hozircha barcha foydalanuvchilar uchun bo'sh (dashboardlar keyinchalik qo'shiladi).
// Ilovani o'rnatish taklifi (PWA) shu yerda, bir marta ko'rsatiladi.
export default function Home() {
  return <div className="home-blank"><InstallBanner /></div>
}
