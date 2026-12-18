import { useEffect, useMemo, useState } from 'react'

// Header bezaklari (v21): fasl kalendar bo'yicha avtomatik (qish / bahor / yoz / kuz). Bayramlar — Yangi yil (1-yanvar),
// Navro'z (21-mart), Mustaqillik (1-sentyabr) — 15 kun oldin boshlanadi va bayramdan keyin 2 kun davom etadi.
// Sadmin «Tizim sozlamalari → Bezaklar»da o'chirsa — odatiy header. Oldindan ko'rish faqat shu brauzer oynasida (sessionStorage).
export const THEMES = {
  qish: { label: 'Qish', sub: 'qor yog\'adi' },
  bahor: { label: 'Bahor', sub: 'yashil barglar va gullar' },
  yoz: { label: 'Yoz', sub: 'quyoshli kun' },
  kuz: { label: 'Kuz', sub: 'sarg\'aygan barglar' },
  yangiyil: { label: 'Yangi yil', sub: '17-dekabr — 3-yanvar' },
  navruz: { label: "Navro'z", sub: '6-mart — 23-mart' },
  mustaqillik: { label: 'Mustaqillik kuni', sub: '17-avgust — 3-sentyabr' },
}
const HOLIDAYS = [
  { k: 'yangiyil', m: 1, d: 1 },
  { k: 'navruz', m: 3, d: 21 },
  { k: 'mustaqillik', m: 9, d: 1 },
]
const BEFORE = 15, AFTER = 2
const PREVIEW_KEY = 'askue_season_preview'

export function themeFor(now = new Date()) {
  const day = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  for (const h of HOLIDAYS) {
    for (const y of [day.getFullYear() - 1, day.getFullYear(), day.getFullYear() + 1]) {
      const at = new Date(y, h.m - 1, h.d)
      const diff = Math.round((day - at) / 86400000)
      if (diff >= -BEFORE && diff <= AFTER) return h.k
    }
  }
  const m = day.getMonth() + 1
  return m === 12 || m <= 2 ? 'qish' : m <= 5 ? 'bahor' : m <= 8 ? 'yoz' : 'kuz'
}

export const getPreview = () => { try { return sessionStorage.getItem(PREVIEW_KEY) || '' } catch { return '' } }
export function setPreview(k) {
  try { if (k) sessionStorage.setItem(PREVIEW_KEY, k); else sessionStorage.removeItem(PREVIEW_KEY) } catch { /* yo'q */ }
  window.dispatchEvent(new Event('askue-season'))
}

// Joriy bezak: null — o'chirilgan (odatiy header)
export function useSeason(on) {
  const sig = () => getPreview() + '|' + themeFor()      // faqat bezak o'zgarganda qayta chiziladi
  const [stamp, setStamp] = useState(sig)
  useEffect(() => {
    // Sana o'zgarishi bilan fasl/bayram sahifani yangilamasdan almashadi: aniq yarim tunda (taymer), har 10 daqiqada
    // va oyna/varaq qayta ochilganda (kompyuter uyqudan chiqqanda taymerlar kechikishi mumkin) qayta tekshiriladi.
    const f = () => setStamp(sig())
    let mid = 0
    const arm = () => {
      clearTimeout(mid)
      const n = new Date(), next = new Date(n.getFullYear(), n.getMonth(), n.getDate() + 1, 0, 0, 5)
      mid = setTimeout(() => { f(); arm() }, Math.min(next - n, 2147000000))
    }
    const wake = () => { if (document.visibilityState !== 'hidden') { f(); arm() } }
    arm()
    window.addEventListener('askue-season', f)
    window.addEventListener('focus', wake)
    document.addEventListener('visibilitychange', wake)
    const t = setInterval(f, 10 * 60 * 1000)
    return () => { window.removeEventListener('askue-season', f); window.removeEventListener('focus', wake); document.removeEventListener('visibilitychange', wake); clearInterval(t); clearTimeout(mid) }
  }, [])
  return useMemo(() => {
    const pv = getPreview()
    if (pv && THEMES[pv]) return pv
    return on ? themeFor() : null
  }, [on, stamp])
}

// --- shakllar ---
const Leaf = ({ c }) => (
  <svg viewBox="0 0 24 24" width="100%" height="100%" aria-hidden="true"><path d="M5 19C5 10 11 4 21 3c-1 10-7 16-16 16z" fill={c} /><path d="M5 19L15 9" stroke="rgba(0,0,0,.22)" strokeWidth="1.2" fill="none" /></svg>)
const Maple = ({ c }) => (
  <svg viewBox="0 0 24 24" width="100%" height="100%" aria-hidden="true"><path d="M12 2l1.6 4.2 3-1.6-.9 4 4.3-.8-2.5 3.4 3.5 1.8-4.6 1 1 3.6-3.9-2.2-.5 4.6h-1l-.5-4.6-3.9 2.2 1-3.6-4.6-1 3.5-1.8-2.5-3.4 4.3.8-.9-4 3 1.6z" fill={c} /></svg>)
const Flower = ({ c, k = '#fde047' }) => (
  <svg viewBox="0 0 24 24" width="100%" height="100%" aria-hidden="true">{[0, 72, 144, 216, 288].map((a) => <ellipse key={a} cx="12" cy="6.5" rx="3.6" ry="5" fill={c} transform={`rotate(${a} 12 12)`} />)}<circle cx="12" cy="12" r="2.8" fill={k} /></svg>)
const Tulip = ({ c }) => (
  <svg viewBox="0 0 24 32" width="100%" height="100%" aria-hidden="true"><path d="M12 30V15" stroke="#16a34a" strokeWidth="2" /><path d="M12 22c-4-1-6-4-6-7 3 0 5 2 6 4" fill="#22c55e" /><path d="M6 6l3 3 3-5 3 5 3-3v6a6 6 0 0 1-12 0z" fill={c} /></svg>)
const Flake = () => (
  <svg viewBox="0 0 24 24" width="100%" height="100%" aria-hidden="true"><g stroke="currentColor" strokeWidth="1.6" strokeLinecap="round">{[0, 60, 120].map((a) => <g key={a} transform={`rotate(${a} 12 12)`}><path d="M12 2v20" /><path d="M9 5l3 2 3-2M9 19l3-2 3 2" fill="none" /></g>)}</g></svg>)
const Star = ({ c }) => (
  <svg viewBox="0 0 24 24" width="100%" height="100%" aria-hidden="true"><path d="M12 1l2.6 7.4L22 9l-6 4.6 2.2 7.4L12 16.8 5.8 21 8 13.6 2 9l7.4-.6z" fill={c} /></svg>)

// Deterministik «tasodif» — har renderda joylashuv sakramasin
const rnd = (i, k) => { const x = Math.sin(i * 127.1 + k * 311.7) * 43758.5453; return x - Math.floor(x) }

function particles(theme) {
  const P = []
  const add = (n, f) => { for (let i = 0; i < n; i++) P.push(f(i, P.length)) }
  const fall = (cls, i, j, el, size = [10, 18], dur = [7, 13]) => ({
    key: cls + i, cls, el,
    st: { '--x': `${(rnd(j, 1) * 100).toFixed(1)}%`, '--s': `${(size[0] + rnd(j, 2) * (size[1] - size[0])).toFixed(0)}px`,
      '--d': `${(dur[0] + rnd(j, 3) * (dur[1] - dur[0])).toFixed(1)}s`, '--dl': `${(-rnd(j, 4) * dur[1]).toFixed(1)}s`,
      '--sw': `${(rnd(j, 5) * 40 - 20).toFixed(0)}px`, '--r': `${(rnd(j, 6) * 720 - 360).toFixed(0)}deg`, '--o': (0.55 + rnd(j, 7) * 0.45).toFixed(2) } })
  const SNOW = ['#93c5fd', '#bfdbfe', '#60a5fa', '#a5b4fc']
  const AUT = ['#f59e0b', '#ea580c', '#facc15', '#b45309', '#dc2626']
  const SPR = ['#4ade80', '#22c55e', '#86efac', '#16a34a']
  const PET = ['#f9a8d4', '#fbcfe8', '#f472b6', '#fde68a']
  const FLAG = ['#0099b5', '#1eb53a', '#ffffff', '#ce1126']
  if (theme === 'qish' || theme === 'yangiyil') {
    add(theme === 'qish' ? 26 : 18, (i, j) => (rnd(j, 9) < 0.45
      ? fall('sfx-fall sfx-flake', i, j, <span style={{ color: SNOW[i % 4] }}><Flake /></span>, [10, 18], [8, 15])
      : fall('sfx-fall sfx-snow', i, j, null, [4, 8], [6, 12])))
  }
  if (theme === 'kuz') add(18, (i, j) => fall('sfx-fall sfx-leaf', i, j, i % 3 ? <Maple c={AUT[i % 5]} /> : <Leaf c={AUT[(i + 2) % 5]} />, [14, 24], [8, 14]))
  if (theme === 'bahor') {
    add(10, (i, j) => fall('sfx-fall sfx-leaf', i, j, <Leaf c={SPR[i % 4]} />, [12, 20], [9, 15]))
    add(12, (i, j) => fall('sfx-fall sfx-petal', i, j, i % 3 ? null : <Flower c={PET[i % 4]} />, [8, 16], [8, 14]))
    add(9, (i, j) => ({ key: 'gr' + i, cls: 'sfx-grass', el: null, st: { '--x': `${(i * 11 + rnd(j, 1) * 6).toFixed(1)}%`, '--s': `${(16 + rnd(j, 2) * 14).toFixed(0)}px`, '--d': `${(3 + rnd(j, 3) * 2).toFixed(1)}s`, '--dl': `${(-rnd(j, 4) * 3).toFixed(1)}s` } }))
  }
  if (theme === 'navruz') {
    add(9, (i, j) => ({ key: 'tu' + i, cls: 'sfx-tulip', el: <Tulip c={['#ef4444', '#f97316', '#ec4899', '#facc15'][i % 4]} />, st: { '--x': `${(4 + i * 11.5 + rnd(j, 1) * 4).toFixed(1)}%`, '--s': `${(18 + rnd(j, 2) * 10).toFixed(0)}px`, '--d': `${(3 + rnd(j, 3) * 2).toFixed(1)}s`, '--dl': `${(-rnd(j, 4) * 3).toFixed(1)}s` } }))
    add(14, (i, j) => fall('sfx-fall sfx-petal', i, j, i % 2 ? <Flower c={PET[i % 4]} /> : <Leaf c={SPR[i % 4]} />, [10, 16], [9, 15]))
  }
  if (theme === 'yoz') {
    P.push({ key: 'sun', cls: 'sfx-sun', el: <><i className="sfx-rays" /><i className="sfx-core" /></>, st: {} })
    add(12, (i, j) => ({ key: 'sp' + i, cls: 'sfx-spark', el: null, st: { '--x': `${(rnd(j, 1) * 100).toFixed(1)}%`, '--y': `${(15 + rnd(j, 2) * 70).toFixed(0)}%`, '--s': `${(4 + rnd(j, 3) * 6).toFixed(0)}px`, '--d': `${(2.5 + rnd(j, 4) * 3).toFixed(1)}s`, '--dl': `${(-rnd(j, 5) * 4).toFixed(1)}s` } }))
  }
  if (theme === 'yangiyil') {
    add(22, (i) => ({ key: 'bulb' + i, cls: 'sfx-bulb', el: null, st: { '--x': `${(2 + i * 4.55).toFixed(2)}%`, '--c': ['#ef4444', '#facc15', '#22c55e', '#3b82f6', '#ec4899'][i % 5], '--dl': `${((i % 5) * 0.3).toFixed(1)}s` } }))
    add(7, (i, j) => ({ key: 'st' + i, cls: 'sfx-twinkle', el: <Star c={i % 2 ? '#facc15' : '#fde68a'} />, st: { '--x': `${(8 + i * 13 + rnd(j, 1) * 5).toFixed(1)}%`, '--y': `${(10 + rnd(j, 2) * 40).toFixed(0)}%`, '--s': `${(9 + rnd(j, 3) * 7).toFixed(0)}px`, '--d': `${(1.6 + rnd(j, 4) * 1.6).toFixed(1)}s`, '--dl': `${(-rnd(j, 5) * 2).toFixed(1)}s` } }))
  }
  if (theme === 'mustaqillik') {
    add(5, (i, j) => ({ key: 'fw' + i, cls: 'sfx-fw', el: <>{Array.from({ length: 12 }, (_, k) => <i key={k} style={{ '--a': `${k * 30}deg`, background: FLAG[(k + i) % 4] === '#ffffff' ? '#facc15' : FLAG[(k + i) % 4] }} />)}</>, st: { '--x': `${(10 + i * 19 + rnd(j, 1) * 6).toFixed(1)}%`, '--y': `${(25 + rnd(j, 2) * 35).toFixed(0)}%`, '--d': `${(2.4 + rnd(j, 3) * 1.4).toFixed(1)}s`, '--dl': `${(-rnd(j, 4) * 3).toFixed(1)}s` } }))
    add(16, (i, j) => fall('sfx-fall sfx-confetti', i, j, null, [6, 10], [6, 11]))
  }
  if (theme === 'mustaqillik') P.forEach((p, k) => { if (p.cls.includes('sfx-confetti')) p.st['--c'] = FLAG[k % 4] === '#ffffff' ? '#e2e8f0' : FLAG[k % 4] })
  return P
}

export default function SeasonFx({ theme }) {
  const items = useMemo(() => (theme ? particles(theme) : []), [theme])
  if (!theme) return null
  return (
    <div className={`sfx sfx-${theme}`} aria-hidden="true">
      {items.map((p) => <span key={p.key} className={p.cls} style={p.st}>{p.el}</span>)}
    </div>)
}
