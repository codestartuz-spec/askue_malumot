import { Radio, WifiOff, Gauge } from 'lucide-react'
import RDash from './RDash'

// CAS Dinamika → Dashboard: har kuni yuklangan CAS ma'lumotlari (snapshotlar) bo'yicha.
// Ustun indekslari backend/app/services/cdash.py dagi PAGES bilan bir xil.
const SECT = [
  { n: 1, title: 'Konsentratorlar holati', short: 'Konsentratorlar', icon: Radio, c: '#1d6fff', sub: "Online / offline, obxod olish darajasi va iste'molchi biriktirilmaganlar",
    dir: [0, 1, 1, -1, -1, -1, -1, -1, 0, 1, -1],
    line: { title: 'Online va 80–100% obxod ulushi', unit: '%', series: [
      { name: 'Online ulushi', s: { ratio: [2, 1] }, color: '#16a34a' }, { name: '80–100% obxod ulushi', s: { ratio: [9, 1] }, color: '#1d6fff' }] },
    donuts: [
      { title: 'Konsentratorlar holati', sub: 'konsentrator', items: [{ name: 'Online', i: 2, color: '#16a34a' }, { name: 'Offline (3 kungacha)', diff: [3, 4], color: '#f59e0b' },
        { name: '3 kundan ortiq offline', i: 4, color: '#b91c1c' }] },
      { title: 'Obxod olish darajasi', sub: 'konsentrator', items: [
        { name: '0%', i: 5, color: '#b91c1c' }, { name: '1–30%', i: 6, color: '#f97316' }, { name: '30–50%', i: 7, color: '#f59e0b' },
        { name: '50–80%', i: 8, color: '#0ea5e9' }, { name: '80–100%', i: 9, color: '#16a34a' }] }],
    rank: 3 },
  { n: 2, title: 'Aloqadan chiqib ketgan hisoblagichlar', short: 'Aloqadan chiqib ketgan', icon: WifiOff, c: '#dc2626', sub: "Aloqaga chiqmay qolgan hisoblagichlar: iste'molchi turi va muddati",
    dir: [0, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1], pct: { 2: 'Chiqib ketganlar ulushi' },
    line: { title: 'Aloqadan chiqib ketgan hisoblagichlar', series: [
      { name: 'Chiqib ketgan (jami)', s: { i: 1 }, color: '#dc2626' }, { name: '3 oydan ortiq', s: { i: 9 }, color: '#7f1d1d' },
      { name: 'Umuman aloqaga chiqmagan', s: { i: 10 }, color: '#334155' }] },
    donuts: [
      { title: "Muddati bo'yicha", sub: 'hisoblagich', items: [{ name: '2–7 kun', i: 6, color: '#fbbf24' }, { name: '7–30 kun', i: 7, color: '#f97316' },
        { name: '1–3 oy', i: 8, color: '#dc2626' }, { name: '3 oydan ortiq', i: 9, color: '#7f1d1d' }] },
      { title: "Iste'molchi turi", sub: 'hisoblagich', items: [{ name: 'Aholi', i: 3, color: '#0ea5e9' }, { name: 'Ulgurji', i: 4, color: '#6366f1' }, { name: 'Balans', i: 5, color: '#14b8a6' }] }],
    rank: 1 },
  { n: 3, title: '48 soat ichida obxod bergan hisoblagichlar', short: '48 soat obxod', icon: Gauge, c: '#16a34a', sub: "Jami va iste'molchi turlari bo'yicha 48 soatlik obxod",
    dir: [0, 1, 1, 0, 1, 1, 0, 1, 1, 0, 1, 1], pct: { 2: 'Jami: obxod ulushi', 5: 'Aholi: obxod ulushi', 8: 'Ulgurji: obxod ulushi', 11: 'Balans: obxod ulushi' },
    line: { title: '48 soatda obxod ulushi', unit: '%', series: [
      { name: 'Jami', s: { i: 2, pct: true }, color: '#1d6fff' }, { name: 'Aholi', s: { i: 5, pct: true }, color: '#16a34a' },
      { name: 'Ulgurji', s: { i: 8, pct: true }, color: '#f59e0b' }, { name: 'Balans', s: { i: 11, pct: true }, color: '#7c3aed' }] },
    donuts: [{ title: 'Obxod olmaganlar: turi', sub: 'hisoblagich', items: [
      { name: 'Aholi', diff: [3, 4], color: '#0ea5e9' }, { name: 'Ulgurji', diff: [6, 7], color: '#f59e0b' }, { name: 'Balans', diff: [9, 10], color: '#7c3aed' }] }],
    rank: 2 },
]
const RINGS = [
  { l: 'Online konsentratorlar', n: 1, s: { ratio: [2, 1] }, sub: 'CAS ga yuklanganlardan', c: '#22c55e' },
  { l: '48 soatda obxod', n: 3, s: { i: 2, pct: true }, sub: 'jami hisoblagichlardan', c: '#38bdf8' },
  { l: 'Obxod 80–100%', n: 1, s: { ratio: [9, 1] }, sub: 'konsentratorlar ulushi', c: '#a78bfa' },
]
const PULSE = [
  { l: 'Offline konsentratorlar', n: 1, s: { i: 3 }, tone: 'p-blue' },
  { l: '3 kundan ortiq offline', n: 1, s: { i: 4 }, tone: 'p-violet' },
  { l: 'Aloqadan chiqib ketgan', n: 2, s: { i: 1 }, tone: 'p-red' },
  { l: '3 oydan ortiq aloqasiz', n: 2, s: { i: 9 }, tone: 'p-pink' },
  { l: 'Umuman aloqaga chiqmagan', n: 2, s: { i: 10 }, tone: 'p-amber' },
  { l: '48 soatda obxod olmagan', n: 3, s: { diff: [0, 1] }, tone: 'p-teal' },
]
const HEAT = [
  { l: 'Online', n: 1, s: { ratio: [2, 1] }, unit: '%', dir: 1 },
  { l: 'Offline', n: 1, s: { i: 3 }, dir: -1 },
  { l: 'Obxod 80–100%', n: 1, s: { ratio: [9, 1] }, unit: '%', dir: 1 },
  { l: 'Chiqib ketgan', n: 2, s: { i: 2, pct: true }, unit: '%', dir: -1 },
  { l: '3 oydan ortiq', n: 2, s: { i: 9 }, dir: -1 },
  { l: 'Peremichka', n: 2, s: { i: 11 }, dir: -1 },
  { l: '48 soat obxod', n: 3, s: { i: 2, pct: true }, unit: '%', dir: 1 },
]
export const CAS_SPEC = { sect: SECT, rings: RINGS, pulse: PULSE, heat: HEAT, only: true,
  empty: "Hali CAS ma'lumoti yuklanmagan. Fayllar «CAS dinamika» → «Ma'lumot yuklash» tabidan yuklanadi." }

export default function CasDash() {
  return <RDash url="/cdash" spec={CAS_SPEC} region0="Jami" jami="Viloyat" unit="Tumanlar" title="CAS dinamika" />
}
