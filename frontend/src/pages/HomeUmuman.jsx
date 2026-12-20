import { useEffect, useMemo, useState } from 'react'
import { api } from '../api'
import { dmy, num } from '../fmt'

// v22: Bosh sahifa → Qashqadaryo Dinamika: «Umuman aloqaga chiqmagan hisoblagichlar» (Dinamika PDF 5-beti).
// Faqat Qashqadaryo ma'lumoti (keyinchalik boshqa viloyatlar qo'shilishi mumkin). Hamma ko'radi: GET /api/rdash/p5.
const pctS = (a, b) => (b > 0 ? `${((a / b) * 100).toFixed(2).replace('.', ',')}%` : '')

function Trend({ hist, region }) {
  const [hov, setHov] = useState(null)
  const pts = hist.map((h) => ({ d: h.d, v: region ? (h.t || {})[region] : h.nc })).filter((p) => p.v != null)
  if (pts.length < 2) return <div className="hu-tip">Grafik uchun kamida ikki sana kerak (hozircha {pts.length} ta PDF 5-beti).</div>
  const W = 340, H = 150, L = 8, R = 8, T = 12, B = 22
  const vs = pts.map((p) => p.v), mn = Math.min(...vs), mx = Math.max(...vs), span = mx - mn || 1
  const x = (i) => L + ((W - L - R) * i) / (pts.length - 1)
  const y = (v) => T + (H - T - B) * (1 - (v - mn) / span)
  const line = pts.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(p.v).toFixed(1)}`).join('')
  const area = `${line}L${x(pts.length - 1).toFixed(1)},${H - B}L${x(0).toFixed(1)},${H - B}Z`
  const h = hov === null ? pts.length - 1 : hov
  const zw = (W - L - R) / (pts.length - 1)
  return (<>
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Kunlik o'zgarish" onMouseLeave={() => setHov(null)}>
      <defs><linearGradient id="huG" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#f472b6" stopOpacity=".45" /><stop offset="1" stopColor="#f472b6" stopOpacity="0" /></linearGradient></defs>
      <path d={area} className="hu-ta" /><path d={line} className="hu-tl" />
      {pts.map((p, i) => <rect key={p.d} x={x(i) - zw / 2} y={T} width={zw} height={H - T - B} className="hu-zone" onMouseEnter={() => setHov(i)} />)}
      <circle cx={x(h)} cy={y(pts[h].v)} r="4.5" className="hu-dot" />
      <text x={L} y={H - 6} className="hu-ax">{dmy(pts[0].d).slice(0, 5)}</text>
      <text x={W - R} y={H - 6} className="hu-ax" textAnchor="end">{dmy(pts[pts.length - 1].d).slice(0, 5)}</text>
    </svg>
    <div className="hu-tip">{dmy(pts[h].d)}: <b>{num(pts[h].v)}</b> ta</div>
  </>)
}

export default function HomeUmuman({ region = '' }) {
  const [d, setD] = useState(null)
  const [show, setShow] = useState(false)
  useEffect(() => { api.get('/rdash/p5').then(setD).catch(() => setD(null)) }, [])
  useEffect(() => { const t = setTimeout(() => setShow(true), 60); return () => clearTimeout(t) }, [d])
  const cur = d?.cur
  const rows = useMemo(() => (cur ? [...cur.tumans].sort((a, b) => (b.nc || 0) - (a.nc || 0)) : []), [cur])
  if (!cur) return null
  const hist = d.hist || []
  const prev = hist.length > 1 ? hist[hist.length - 2] : null
  const tu = region ? cur.tumans.find((t) => t.name === region) : null
  const big = tu ? tu.nc : cur.chiqmagan
  const pv = prev ? (region ? (prev.t || {})[region] : prev.nc) : null
  const dv = pv == null ? null : big - pv
  const max = Math.max(1, ...rows.map((t) => t.nc || 0))
  return (
    <section id="hd-umuman" className="hu-sec" aria-label="Umuman aloqaga chiqmagan hisoblagichlar">
      <div className="hu-head">
        <span className="hu-ic"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M2 2l20 20M8.5 16.5a5 5 0 0 1 7 0M5 13a10 10 0 0 1 5.2-2.7M19 13a10 10 0 0 0-2.2-1.4M2 8.8a15 15 0 0 1 4.2-2.6M22 8.8a15 15 0 0 0-11.3-3.8M12 20h.01" /></svg></span>
        <div><h2>Umuman aloqaga chiqmagan hisoblagichlar</h2><p>{tu ? `${region} · ` : ''}Qashqadaryo HETK · Dinamika PDF 5-beti</p></div>
        <span className="hu-date">{dmy(d.b)} holatiga</span>
      </div>
      <div className="hu-grid">
        <div className="hu-big">
          <span>{tu ? region : 'Qashqadaryo (jami)'}</span>
          <b>{num(big)}</b>
          <div className="hu-pct">{tu ? <>viloyatdagi ulushi <em>{pctS(big, cur.chiqmagan)}</em></> : <>jami hisoblagichlarning <em>{cur.pct}</em></>}</div>
          {dv != null && <span className={`hu-d ${dv > 0 ? 'up' : dv < 0 ? 'down' : 'eq'}`}>{dv > 0 ? '↑' : dv < 0 ? '↓' : '='} {num(Math.abs(dv))} <small>({dmy(prev.d).slice(0, 5)} ga nisbatan)</small></span>}
          <div className="hu-mini">
            <div><small>Jami hisoblagichlar</small><b>{num(cur.total)}</b></div>
            <div><small>Aloqaga chiqqan</small><b>{num(cur.chiqqan)}</b></div>
          </div>
        </div>
        <div className="hu-bars">
          <h3>Tumanlar kesimida (kamayish tartibida)</h3>
          {rows.map((t) => (
            <div key={t.name} className={`hu-row ${t.name === region ? 'me' : ''}`}>
              <span title={t.name}>{t.name}</span><i><em style={{ width: show ? `${((t.nc || 0) / max) * 100}%` : 0 }} /></i><b>{num(t.nc)}</b></div>))}
        </div>
        <div className="hu-trend">
          <h3>Sanalar bo'yicha {tu ? `(${region})` : '(viloyat jami)'}</h3>
          <Trend hist={hist} region={tu ? region : ''} />
        </div>
      </div>
    </section>)
}
