import { useEffect, useRef } from 'react'

// ASKUE mavzusidagi 3D animatsion fon (kunduzi): tepaliklar, sovutish minoralari, shamol generatorlari,
// perspektivada cho'zilgan yuqori kuchlanish liniyalari, simlar bo'ylab tok impulslari va jonli qiymatlar.
// Pastda elektromontyor: sichqoncha tomon yuradi, sichqoncha tepasida bo'lsa — asbobni ko'tarib o'lchaydi.
// Props: hud — jonli ko'rsatkichlar paneli (kirish sahifasi); calm — ichki sahifalar uchun yumshatilgan.
const SP = 250, N = 16, GY = 160, TY = -270, FAR = N * SP
const ARMS = [[0.70, 98], [0.86, 66]], INS = 26
const LINE = '25,70,170', GLOW = '255,150,40'
const HILL = ['#b7cdee', '#a3bde6', '#8fb0de'], OBJ = '#7e9fd2', HZ = '#fff3dc'
const clamp = (v, a, b) => Math.max(a, Math.min(b, v))
const rnd = (a, b) => a + Math.random() * (b - a)

export default function EnergyBackground({ hud = false, calm = false }) {
  const ref = useRef(null)
  useEffect(() => {
    const cv = ref.current
    const cx = cv.getContext('2d')
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    let W = 0, H = 0, FL = 520, hor = 0, camX = 0, T = 0, off = 0, raf = 0, last = 0
    let mx = 0, my = 0, tmx = 0, tmy = 0, pmx = 0, pmy = 0, inside = false, TWX = 640
    let TW = [-640, 640], steam = [], sparks = [], pulses = [], clouds = [], dust = []
    const ch = { x: 0, vx: 0, ph: 0, walk: 0, face: 1, raise: 0, gy: 0, s: 1 }
    const LIVE = { U: 110, I: 410, f: 50, P: 76, Q: 19, c: 0.97 }
    const TAGS = [() => LIVE.U.toFixed(1) + ' kV', () => LIVE.I.toFixed(0) + ' A', () => LIVE.f.toFixed(2) + ' Hz', () => LIVE.P.toFixed(1) + ' MVt', () => LIVE.Q.toFixed(1) + ' MVAr']
    const showHud = hud && window.innerWidth >= 900

    const near = (z) => clamp((z - 70) / 170, 0, 1)
    const fogA = (z) => clamp((1 - z / FAR) * 2.3, 0, 1)
    const P = (x, y, z) => { const k = FL / z; return [W / 2 + (x - camX) * k, hor + y * k, k] }
    const wirePts = (x, att) => { const [tt, hw] = ARMS[att >> 1], s = att & 1 ? 1 : -1; return { x: x + s * hw, y: GY + (TY - GY) * tt + INS } }

    const live = () => {
      LIVE.U = 110.4 + 0.35 * Math.sin(T * 0.9) + 0.12 * Math.sin(T * 2.3)
      LIVE.I = 410 + 22 * Math.sin(T * 0.6) + 6 * Math.sin(T * 1.9)
      LIVE.f = 50 + 0.025 * Math.sin(T * 0.7) + 0.01 * Math.sin(T * 3.1)
      LIVE.c = 0.97 + 0.008 * Math.sin(T * 0.4)
      const s = Math.sqrt(3) * LIVE.U * LIVE.I / 1000
      LIVE.P = s * LIVE.c; LIVE.Q = s * Math.sqrt(1 - LIVE.c * LIVE.c)
    }
    const seed = () => {
      clouds = Array.from({ length: 6 }, () => ({ x: Math.random(), y: 0.06 + Math.random() * 0.2, s: rnd(0.7, 1.4), v: rnd(0.004, 0.012) }))
      pulses = Array.from({ length: W < 700 ? 14 : 26 }, (_, i) => ({ row: i % 2, att: i % 4, ph: Math.random(), v: rnd(0.08, 0.16), tag: Math.random() < 0.38 ? i % TAGS.length : -1 }))
      steam = []; sparks = []
    }
    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5)
      W = window.innerWidth; H = window.innerHeight
      cv.width = W * dpr; cv.height = H * dpr; cv.style.width = W + 'px'; cv.style.height = H + 'px'
      cx.setTransform(dpr, 0, 0, dpr, 0, 0)
      FL = 520 * H / 570
      TWX = 640 * clamp((W / H) / 2.2, 0.42, 1.3); TW = [-TWX, TWX]
      if (!ch.x) ch.x = W / 2
      seed(); draw(0)
    }
    const glow = (x, y, r, rgb, a) => { const g = cx.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, `rgba(${rgb},${a})`); g.addColorStop(1, `rgba(${rgb},0)`); cx.fillStyle = g; cx.beginPath(); cx.arc(x, y, r, 0, 7); cx.fill() }
    const pill = (txt, x, y, font, bg, fg, pad) => {
      cx.font = font; const w = cx.measureText(txt).width + pad * 2, h = parseInt(font.match(/(\d+)px/)[1], 10) + pad * 1.2
      cx.fillStyle = bg; cx.beginPath(); cx.roundRect(x - w / 2, y - h / 2, w, h, h / 2); cx.fill()
      cx.fillStyle = fg; cx.textAlign = 'center'; cx.textBaseline = 'middle'; cx.fillText(txt, x, y + 0.5); cx.textAlign = 'left'; cx.textBaseline = 'alphabetic'
    }

    const sky = () => {
      const g = cx.createLinearGradient(0, 0, 0, hor + 10); g.addColorStop(0, '#6fb0ff'); g.addColorStop(0.6, '#b9dbff'); g.addColorStop(1, HZ)
      cx.fillStyle = g; cx.fillRect(0, 0, W, hor + 10)
      const sx = W * 0.2 - camX * 0.03, sy = hor * 0.34
      glow(sx, sy, Math.min(W, H) * 0.55, '255,236,190', 0.75); cx.fillStyle = 'rgba(255,250,230,.95)'; cx.beginPath(); cx.arc(sx, sy, 18, 0, 7); cx.fill()
      for (const c of clouds) {
        const x = c.x * W - camX * 0.05, y = c.y * hor * 1.5 + 8, s = c.s * H / 620
        for (const [dx, dy, r] of [[0, 0, 22], [26, -6, 28], [56, 0, 20], [28, 7, 24]]) {
          const g2 = cx.createRadialGradient(x + dx * s, y + dy * s, 0, x + dx * s, y + dy * s, r * s * 1.5)
          g2.addColorStop(0, 'rgba(255,255,255,.34)'); g2.addColorStop(1, 'rgba(255,255,255,0)')
          cx.fillStyle = g2; cx.beginPath(); cx.arc(x + dx * s, y + dy * s, r * s * 1.5, 0, 7); cx.fill()
        }
      }
    }
    const objects = (spd) => {
      const base = hor - 2, par = -camX * 0.05
      for (const [fx, sc] of [[0.2, 1], [0.29, 0.8]]) {
        const x = W * fx + par, w = 46 * sc * H / 500, h = 96 * sc * H / 500
        cx.fillStyle = OBJ; cx.beginPath(); cx.moveTo(x - w, base); cx.quadraticCurveTo(x - w * 0.5, base - h * 0.55, x - w * 0.62, base - h)
        cx.lineTo(x + w * 0.62, base - h); cx.quadraticCurveTo(x + w * 0.5, base - h * 0.55, x + w, base); cx.closePath(); cx.fill()
        if (Math.random() < 0.08 * spd) steam.push({ x: x + rnd(-w * 0.4, w * 0.4), y: base - h, r: rnd(6, 12), t: 0 })
        glow(x, base - h - 3, 8, '255,40,40', 0.3 + 0.5 * (0.5 + 0.5 * Math.sin(T * 3 + fx * 9)))
      }
      steam = steam.filter((s) => (s.t += 0.006 * spd) < 1)
      for (const s of steam) { cx.fillStyle = `rgba(255,255,255,${(1 - s.t) * 0.28})`; cx.beginPath(); cx.arc(s.x + s.t * 30, s.y - s.t * 90, s.r + s.t * 26, 0, 7); cx.fill() }
      for (const [fx, sc] of [[0.62, 1], [0.72, 0.8], [0.82, 0.65], [0.9, 0.5]]) {
        const x = W * fx + par * 1.4, h = 90 * sc * H / 500
        cx.strokeStyle = cx.fillStyle = '#6f8fc4'; cx.lineWidth = 3 * sc; cx.beginPath(); cx.moveTo(x, base); cx.lineTo(x, base - h); cx.stroke()
        const a0 = T * 1.3 * spd + fx * 5
        for (let i = 0; i < 3; i++) { const a = a0 + i * 2.094; cx.beginPath(); cx.moveTo(x, base - h); cx.lineTo(x + Math.cos(a) * h * 0.5, base - h + Math.sin(a) * h * 0.5); cx.lineWidth = 2.4 * sc; cx.stroke() }
        cx.fillStyle = '#e6edf9'; cx.beginPath(); cx.arc(x, base - h, 3.2 * sc, 0, 7); cx.fill()
      }
    }
    const hills = (spd) => {
      const layers = [{ h: 0.16, par: 0.03, s: 0.004, c: HILL[0] }, { h: 0.10, par: 0.07, s: 0.007, c: HILL[1] }, { h: 0.05, par: 0.13, s: 0.012, c: HILL[2] }]
      layers.forEach((L, li) => {
        cx.fillStyle = L.c; cx.beginPath(); cx.moveTo(0, hor)
        for (let x = 0; x <= W + 8; x += 8) {
          const xx = x + camX * L.par * 6
          cx.lineTo(x, hor - H * L.h * (0.55 + 0.45 * Math.sin(xx * L.s * 1.7 + li * 2) * Math.sin(xx * L.s * 0.6 + li) + 0.25 * Math.sin(xx * 0.021 + li)))
        }
        cx.lineTo(W, hor + 2); cx.closePath(); cx.fill()
        if (li === 1) objects(spd)
      })
    }
    const ground = (spd) => {
      const g = cx.createLinearGradient(0, hor, 0, H); g.addColorStop(0, HZ); g.addColorStop(0.012, '#dbe7f6'); g.addColorStop(1, '#c3d4ec')
      cx.fillStyle = g; cx.fillRect(0, hor, W, H - hor); cx.lineWidth = 1
      for (let i = -16; i <= 16; i++) { const a = P(i * 130, GY, 30), b = P(i * 130, GY, FAR); cx.strokeStyle = `rgba(${LINE},.12)`; cx.beginPath(); cx.moveTo(a[0], a[1]); cx.lineTo(b[0], b[1]); cx.stroke() }
      for (let z = SP - off; z < FAR; z += SP / 2) { const a = P(-2300, GY, z), b = P(2300, GY, z); cx.strokeStyle = `rgba(${LINE},${0.2 * (1 - z / FAR)})`; cx.beginPath(); cx.moveTo(a[0], a[1]); cx.lineTo(b[0], b[1]); cx.stroke() }
      for (const x of [-TWX, 0, TWX]) {
        const a = P(x, GY, 40), b = P(x, GY, FAR); cx.strokeStyle = `rgba(${GLOW},.22)`; cx.lineWidth = 3; cx.beginPath(); cx.moveTo(a[0], a[1]); cx.lineTo(b[0], b[1]); cx.stroke()
        for (let z = (T * 180 * spd) % 120; z < FAR; z += 120) { const p = P(x, GY, z + 40), q = P(x, GY, z + 75); cx.strokeStyle = `rgba(235,110,20,${0.85 * fogA(z)})`; cx.lineWidth = 2; cx.beginPath(); cx.moveTo(p[0], p[1]); cx.lineTo(q[0], q[1]); cx.stroke() }
      }
    }
    const tower = (x, z) => {
      const al = fogA(z) * near(z); if (al <= 0.01) return
      const b = P(x, GY, z), t = P(x, TY, z), k = b[2]
      cx.strokeStyle = `rgba(${LINE},${0.68 * al})`; cx.lineWidth = clamp(2.1 * k, 0.8, 3)
      const w0 = 42 * k, w1 = 7 * k
      const Ly = (i) => [b[0] - (w0 + (w1 - w0) * i), b[1] + (t[1] - b[1]) * i], Ry = (i) => [b[0] + (w0 + (w1 - w0) * i), b[1] + (t[1] - b[1]) * i]
      cx.beginPath(); let L = Ly(0), R = Ry(0); cx.moveTo(L[0], L[1]); L = Ly(1); cx.lineTo(L[0], L[1]); R = Ry(0); cx.moveTo(R[0], R[1]); R = Ry(1); cx.lineTo(R[0], R[1]); cx.stroke()
      cx.lineWidth = Math.max(0.6, 1.1 * k); cx.beginPath()
      for (let i = 0; i < 6; i++) { const a = i / 6, c = (i + 1) / 6, l0 = Ly(a), r0 = Ry(a), l1 = Ly(c), r1 = Ry(c); cx.moveTo(l0[0], l0[1]); cx.lineTo(r1[0], r1[1]); cx.moveTo(r0[0], r0[1]); cx.lineTo(l1[0], l1[1]); cx.moveTo(l1[0], l1[1]); cx.lineTo(r1[0], r1[1]) }
      cx.stroke()
      for (const [tt, hw] of ARMS) {
        const y = GY + (TY - GY) * tt, c = P(x, y, z)
        cx.lineWidth = Math.max(0.8, 1.8 * k); cx.strokeStyle = `rgba(${LINE},${0.75 * al})`; cx.beginPath(); cx.moveTo(c[0] - hw * k, c[1]); cx.lineTo(c[0] + hw * k, c[1]); cx.stroke()
        for (const s of [-1, 1]) {
          const ix = c[0] + s * hw * k, iy = c[1]
          cx.strokeStyle = `rgba(${LINE},${0.55 * al})`; cx.lineWidth = Math.max(0.8, 1.4 * k); cx.beginPath(); cx.moveTo(ix, iy); cx.lineTo(ix, iy + INS * k); cx.stroke()
          cx.fillStyle = `rgba(255,255,255,${0.95 * al})`; cx.strokeStyle = `rgba(${LINE},${0.7 * al})`; cx.lineWidth = 0.8; cx.beginPath(); cx.arc(ix, iy + INS * k * 0.5, Math.max(0.9, 2.3 * k), 0, 7); cx.fill(); cx.stroke()
        }
      }
      glow(t[0], t[1] - 2 * k, Math.min(5 * k + 2, 11), '255,50,50', al * (0.2 + 0.5 * (Math.sin(T * 3 + z * 0.01) > 0 ? 1 : 0)))
    }
    const wires = () => {
      for (const x of TW) for (let att = 0; att < 4; att++) {
        const w = wirePts(x, att)
        for (let z = SP - off - SP; z < FAR; z += SP) {
          const z0 = Math.max(z, 40), z1 = z + SP; if (z1 <= 40) continue
          const al = fogA(z0) * near(z0 + SP * 0.35); cx.beginPath()
          for (let i = 0; i <= 10; i++) { const u = i / 10, zz = z + SP * u; if (zz < 40) continue; const p = P(w.x, w.y + Math.sin(u * Math.PI) * 44, zz); cx.lineTo(p[0], p[1]) }
          cx.strokeStyle = `rgba(${LINE},${0.55 * al})`; cx.lineWidth = 1.25; cx.stroke()
        }
      }
      for (const x of TW) {
        cx.beginPath(); let st = false
        for (let z = SP - off - SP; z < FAR + SP; z += SP / 4) {
          if (z < 60) continue
          const u = (((z + off) % SP) + SP) % SP / SP, p = P(x, TY - 4 + Math.sin(u * Math.PI) * 16, z)
          if (st) cx.lineTo(p[0], p[1]); else cx.moveTo(p[0], p[1]); st = true
        }
        cx.strokeStyle = `rgba(${LINE},.3)`; cx.lineWidth = 0.9; cx.stroke()
      }
    }
    const pulsesDraw = (spd) => {
      for (const p of pulses) {
        p.ph = (p.ph + p.v * 0.01 * spd); if (p.ph > 1) p.ph -= 1
        const w = wirePts(TW[p.row], p.att)
        for (let tr = 0; tr < 9; tr++) {
          const ph = (p.ph - tr * 0.006 + 1) % 1, z = FAR * (1 - ph) + 42, u = (((z + off) % SP) + SP) % SP / SP
          const q = P(w.x, w.y + Math.sin(u * Math.PI) * 44, z), al = fogA(z) * near(z) * (1 - tr / 9)
          if (tr === 0) {
            glow(q[0], q[1], Math.min(20 * q[2] * 1.8 + 3, 20), p.att & 1 ? '255,80,60' : GLOW, 0.85 * al)
            cx.fillStyle = `rgba(255,255,255,${al})`; cx.strokeStyle = `rgba(255,120,30,${al})`; cx.lineWidth = 1; cx.beginPath(); cx.arc(q[0], q[1], Math.max(1.2, 2 * q[2]), 0, 7); cx.fill(); cx.stroke()
            if (p.tag >= 0 && q[2] > 0.6 && q[2] < 1.7 && al > 0.4) pill(TAGS[p.tag](), q[0] + 34 * q[2], q[1] - 12 * q[2], `600 ${Math.round(9 + q[2] * 4)}px ui-monospace,Consolas,monospace`, `rgba(255,255,255,${0.82 * al})`, `rgba(10,40,110,${al})`, 6)
          } else { cx.fillStyle = `rgba(${GLOW},${al * 0.55})`; cx.beginPath(); cx.arc(q[0], q[1], Math.max(0.6, 1.8 * q[2] * (1 - tr / 12)), 0, 7); cx.fill() }
        }
      }
      if (Math.random() < 0.05 * spd) {
        const z = (Math.floor(Math.random() * (N - 3)) + 2) * SP - off
        if (z > 120) { const w = wirePts(TW[Math.floor(Math.random() * 2)], Math.floor(Math.random() * 4)); sparks.push({ x: w.x, y: w.y - INS, z, t: 0 }) }
      }
      sparks = sparks.filter((s) => (s.t += 0.07 * spd) < 1)
      for (const s of sparks) {
        const q = P(s.x, s.y, s.z), a = fogA(s.z) * near(s.z) * (1 - s.t)
        glow(q[0], q[1], Math.min(26 * q[2] + 6, 30), '255,200,90', 0.9 * a)
        cx.strokeStyle = `rgba(255,140,20,${a})`; cx.lineWidth = 1.2; cx.beginPath(); cx.moveTo(q[0], q[1])
        for (let i = 0; i < 4; i++) cx.lineTo(q[0] + rnd(-14, 14) * q[2], q[1] + rnd(-12, 14) * q[2])
        cx.stroke()
      }
    }

    /* ---------- Elektromontyor ---------- */
    const updateMan = (dt, spd) => {
      const s = clamp(H / 370, 0.9, 2.2), sc = H / 570, gy = hor + GY * FL / 300, head = gy - 110 * s
      const tx = inside ? clamp(pmx, W * 0.08, W * 0.92) : W / 2 + Math.sin(T * 0.35) * W * 0.26
      const dx = tx - ch.x, maxV = 230 * sc * spd
      const vT = Math.abs(dx) > 16 ? clamp(dx * 2.4, -maxV, maxV) : 0
      ch.vx += (vT - ch.vx) * Math.min(1, dt * 7); ch.x += ch.vx * dt
      const moving = Math.abs(ch.vx) > 22; ch.walk += ((moving ? 1 : 0) - ch.walk) * Math.min(1, dt * 8)
      if (moving) ch.face = ch.vx > 0 ? 1 : -1
      ch.ph += Math.abs(ch.vx) * dt / (s * 8)
      const want = inside && !moving && pmy < head - 10 && Math.abs(pmx - ch.x) < W * 0.25
      ch.raise += ((want ? 1 : 0) - ch.raise) * Math.min(1, dt * 6)
      if (want && Math.abs(pmx - ch.x) > 24) ch.face = pmx > ch.x ? 1 : -1
      ch.gy = gy; ch.s = s
      if (moving && Math.random() < dt * 14) dust.push({ x: ch.x - ch.face * 8 * s, y: gy - 2, vx: -ch.face * rnd(10, 30), vy: -rnd(8, 20), t: 0, r: rnd(2, 4) * s / 1.5 })
    }
    const drawMan = () => {
      const s = ch.s, fx = ch.x, fy = ch.gy, d = ch.face, wk = ch.walk, ph = ch.ph, rs = ch.raise, br = Math.sin(T * 2.2) * 0.7 * (1 - wk)
      cx.fillStyle = 'rgba(20,40,90,.22)'; cx.beginPath(); cx.ellipse(fx, fy + 2 * s, 30 * s, 5.5 * s, 0, 0, 7); cx.fill()
      dust = dust.filter((p) => (p.t += 0.03) < 1)
      for (const p of dust) { p.x += p.vx * 0.03; p.y += p.vy * 0.03; cx.fillStyle = `rgba(120,140,175,${0.28 * (1 - p.t)})`; cx.beginPath(); cx.arc(p.x, p.y, p.r * (1 + p.t * 1.6), 0, 7); cx.fill() }
      cx.save(); cx.translate(fx, fy); cx.scale(d * s, s)
      const legs = [0, 1].map((i) => {
        const p = ph + i * Math.PI, th = Math.sin(p) * 0.62 * wk + (i ? -0.05 : 0.05) * (1 - wk), bd = 0.75 * Math.max(0, Math.cos(p)) * wk
        const kx = 24 * Math.sin(th), ky = 24 * Math.cos(th)
        return { kx, ky, fx: kx + 24 * Math.sin(th - bd), fy: ky + 24 * Math.cos(th - bd) }
      })
      const hipY = -Math.max(legs[0].fy, legs[1].fy) + br * 0.4, lean = 0.07 * wk, shx = Math.sin(lean) * 31, shy = hipY - 31
      const line = (x0, y0, x1, y1, w, c) => { cx.strokeStyle = c; cx.lineWidth = w; cx.lineCap = 'round'; cx.beginPath(); cx.moveTo(x0, y0); cx.lineTo(x1, y1); cx.stroke() }
      const leg = (i, c1, c2, boot) => {
        const L = legs[i]; line(0, hipY, L.kx, hipY + L.ky, 9, c1); line(L.kx, hipY + L.ky, L.fx, hipY + L.fy, 8, c2)
        cx.fillStyle = boot; cx.beginPath(); cx.roundRect(L.fx - 4, hipY + L.fy - 3, 13, 6, 3); cx.fill()
      }
      const armAng = (i) => -Math.sin(ph + i * Math.PI) * 0.55 * wk + 0.07 * (1 - wk)
      let hand = [0, 0], fAng = 0
      const arm = (i, c, raise) => {
        let th = armAng(i)
        if (raise > 0) { const tp = Math.atan2((pmx - fx) * d, pmy - (fy + shy * s)); th = th + (tp - th) * raise }
        const bend = raise > 0 ? 0.55 * (1 - raise) + 0.05 : 0.5 * Math.max(0, Math.cos(ph + i * Math.PI + Math.PI)) * wk + 0.12, tf = th + bend
        const ex = shx + 19 * Math.sin(th), ey = shy + 19 * Math.cos(th), hx = ex + 17 * Math.sin(tf), hy = ey + 17 * Math.cos(tf)
        line(shx, shy + 1, ex, ey, 8, c); line(ex, ey, hx, hy, 7, c)
        cx.fillStyle = '#f5b942'; cx.beginPath(); cx.arc(hx, hy, 4, 0, 7); cx.fill()
        if (i === 0) { hand = [hx, hy]; fAng = tf }
      }
      arm(1, '#244d90', 0); leg(1, '#1b2a4c', '#1b2a4c', '#14141c')
      cx.fillStyle = '#8a5a2b'; cx.beginPath(); cx.roundRect(shx - 15, shy + 7, 10, 22, 3); cx.fill(); cx.fillStyle = '#6d4620'; cx.fillRect(shx - 15, shy + 7, 10, 4)
      line(shx - 11, shy + 8, shx - 18, shy - 3, 2.2, '#8c96a8')
      cx.fillStyle = '#2d5fb0'; cx.beginPath(); cx.moveTo(shx - 8, shy); cx.lineTo(shx + 8, shy); cx.lineTo(6, hipY); cx.lineTo(-6, hipY); cx.closePath(); cx.fill()
      cx.fillStyle = '#ff7a1a'; cx.beginPath(); cx.moveTo(shx - 7.5, shy + 1); cx.lineTo(shx + 7.5, shy + 1); cx.lineTo(5.6, hipY - 1); cx.lineTo(-5.6, hipY - 1); cx.closePath(); cx.fill()
      cx.strokeStyle = 'rgba(255,255,255,.9)'; cx.lineWidth = 2; cx.beginPath()
      for (const u of [0.34, 0.64]) { const y = shy + (hipY - shy) * u, xl = shx + (-6 - shx) * u, xr = shx + (6 - shx) * u; cx.moveTo(xl - 1, y); cx.lineTo(xr + 1, y) }
      cx.stroke(); line(-6.5, hipY - 1, 6.5, hipY - 1, 3, '#3a2a14')
      leg(0, '#24345c', '#24345c', '#1a1a22'); arm(0, '#2d5fb0', rs)
      cx.save(); cx.translate(hand[0], hand[1]); cx.rotate(-fAng)
      cx.fillStyle = '#ffd23a'; cx.beginPath(); cx.roundRect(-5, 0, 10, 16, 2.5); cx.fill(); cx.fillStyle = '#1c2a44'; cx.fillRect(-3.4, 3, 6.8, 5)
      cx.fillStyle = `rgba(120,255,170,${0.6 + 0.4 * Math.sin(T * 8)})`; cx.fillRect(-2.6, 4, 5.2, 2.5)
      cx.strokeStyle = '#4b5568'; cx.lineWidth = 2.2; cx.lineCap = 'round'; cx.beginPath(); cx.moveTo(-3.5, 16); cx.lineTo(-5, 24); cx.moveTo(3.5, 16); cx.lineTo(5, 24); cx.stroke()
      cx.restore()
      cx.save(); cx.translate(shx + 1, shy - 3); cx.rotate(-rs * 0.38)
      line(0, 0, 0, -4, 6, '#e8b98f')
      const hx = 1, hy = -15
      cx.fillStyle = '#f0c29a'; cx.beginPath(); cx.arc(hx, hy, 8.5, 0, 7); cx.fill()
      cx.fillStyle = '#ffc21a'; cx.beginPath(); cx.arc(hx, hy - 1.5, 10.2, Math.PI, 2 * Math.PI); cx.closePath(); cx.fill()
      cx.fillStyle = '#e6a800'; cx.fillRect(hx - 4, hy - 11.5, 3, 4)
      cx.beginPath(); cx.roundRect(hx - 8, hy - 2.6, 22, 3.2, 1.6); cx.fillStyle = '#ffb300'; cx.fill()
      cx.fillStyle = '#1b2a44'; cx.beginPath(); cx.arc(hx + 4.6, hy + 1.2, 1.2, 0, 7); cx.fill()
      cx.strokeStyle = '#d9a47c'; cx.lineWidth = 1.4; cx.beginPath(); cx.moveTo(hx + 8, hy + 1); cx.lineTo(hx + 9.6, hy + 3.8); cx.lineTo(hx + 8, hy + 4.4); cx.stroke()
      cx.restore(); cx.restore()
      const ty = fy - 132 * s
      if (rs > 0.35) pill(`${LIVE.U.toFixed(1)} kV · ${LIVE.I.toFixed(0)} A · ${LIVE.f.toFixed(2)} Hz`, fx, ty, '700 12px ui-monospace,Consolas,monospace', `rgba(10,40,110,${0.9 * rs})`, `rgba(255,255,255,${rs})`, 8)
      else pill('Elektromontyor', fx, ty, '600 11px system-ui', 'rgba(255,255,255,.72)', '#2b4a85', 7)
    }

    const drawHud = () => {
      const pw = Math.min(W * 0.3, 256), x = W - pw - 16, y = 16
      const rows = [['Kuchlanish U', LIVE.U.toFixed(1) + ' kV', (LIVE.U - 108) / 4], ['Tok I', LIVE.I.toFixed(0) + ' A', (LIVE.I - 360) / 100], ['Chastota f', LIVE.f.toFixed(2) + ' Hz', (LIVE.f - 49.9) / 0.2],
        ['Faol quvvat P', LIVE.P.toFixed(1) + ' MVt', LIVE.P / 100], ['Reaktiv Q', LIVE.Q.toFixed(1) + ' MVAr', LIVE.Q / 40], ['cos φ', LIVE.c.toFixed(3), LIVE.c]]
      const rh = 22, sh = 62, ph0 = 26 + rows.length * rh + sh + 10
      cx.fillStyle = 'rgba(255,255,255,.93)'; cx.strokeStyle = 'rgba(40,90,180,.25)'; cx.lineWidth = 1; cx.beginPath(); cx.roundRect(x, y, pw, ph0, 12); cx.fill(); cx.stroke()
      cx.font = '700 10.5px system-ui'; cx.fillStyle = '#3a6a52'; cx.fillText("JONLI KO'RSATKICHLAR · 110 kV liniya", x + 12, y + 17)
      rows.forEach((r, i) => {
        const yy = y + 38 + i * rh
        cx.font = '12px system-ui'; cx.fillStyle = '#345'; cx.fillText(r[0], x + 12, yy)
        cx.font = '700 12.5px ui-monospace,Consolas,monospace'; cx.fillStyle = '#c2410c'; cx.textAlign = 'right'; cx.fillText(r[1], x + pw - 12, yy); cx.textAlign = 'left'
        cx.fillStyle = 'rgba(40,90,180,.14)'; cx.fillRect(x + 12, yy + 4, pw - 24, 2); cx.fillStyle = 'rgba(234,110,20,.85)'; cx.fillRect(x + 12, yy + 4, (pw - 24) * clamp(r[2], 0.05, 1), 2)
      })
      const sx = x + 12, sy = y + 26 + rows.length * rh + 4, sw = pw - 24
      cx.fillStyle = 'rgba(20,50,110,.06)'; cx.beginPath(); cx.roundRect(sx, sy, sw, sh, 8); cx.fill()
      cx.strokeStyle = 'rgba(40,90,180,.25)'; cx.beginPath(); cx.moveTo(sx, sy + sh / 2); cx.lineTo(sx + sw, sy + sh / 2); cx.stroke()
      for (const [c, o] of [['#e0a800', 0], ['#1f9d55', 2.094], ['#d63a3a', 4.188]]) {
        cx.strokeStyle = c; cx.lineWidth = 1.6; cx.beginPath()
        for (let i = 0; i <= sw; i += 2) { const yy = sy + sh / 2 - Math.sin(i / sw * Math.PI * 5 - T * 5 - o) * (sh / 2 - 8); if (i) cx.lineTo(sx + i, yy); else cx.moveTo(sx + i, yy) }
        cx.stroke()
      }
      cx.font = '600 9px system-ui'; cx.fillStyle = '#e0a800'; cx.fillText('A', sx + 5, sy + 11); cx.fillStyle = '#1f9d55'; cx.fillText('B', sx + 16, sy + 11); cx.fillStyle = '#d63a3a'; cx.fillText('C', sx + 27, sy + 11)
    }

    function draw(dt) {
      const spd = 1
      camX = mx * 180 + Math.sin(T * 0.35) * 30; hor = H * (0.40 + my * 0.08 + Math.sin(T * 0.5) * 0.006); off = (off + 2.2 * spd * (dt ? dt * 60 : 0)) % SP
      live(); cx.clearRect(0, 0, W, H); sky(); hills(spd); ground(spd); updateMan(dt, spd)
      wires()
      const zs = []; for (let z = SP - off; z < FAR; z += SP) zs.push(z)
      for (let i = zs.length - 1; i >= 0; i--) for (const x of TW) tower(x, zs[i])
      pulsesDraw(spd); drawMan()
      const g = cx.createRadialGradient(W / 2, H * 0.55, Math.min(W, H) * 0.4, W / 2, H * 0.55, Math.max(W, H) * 0.8)
      g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(1, 'rgba(20,50,110,.16)'); cx.fillStyle = g; cx.fillRect(0, 0, W, H)
      if (calm) { cx.fillStyle = 'rgba(243,246,252,.5)'; cx.fillRect(0, 0, W, H) }
      if (showHud) drawHud()
    }

    const loop = (t) => {
      raf = requestAnimationFrame(loop)
      const gap = calm ? 33 : 16
      if (t - last < gap) return
      const dt = Math.min(0.05, (t - last) / 1000); last = t
      T += dt; mx += (tmx - mx) * 0.05; my += (tmy - my) * 0.05; draw(dt)
    }
    const move = (e) => { pmx = e.clientX; pmy = e.clientY; tmx = pmx / W - 0.5; tmy = pmy / H - 0.5; inside = true }
    const leave = () => { inside = false; tmx = 0; tmy = 0 }
    resize()
    window.addEventListener('resize', resize)
    window.addEventListener('pointermove', move)
    document.documentElement.addEventListener('mouseleave', leave)
    const start = () => { if (!raf && !document.hidden && !reduce) { last = performance.now(); raf = requestAnimationFrame(loop) } }
    const stop = () => { cancelAnimationFrame(raf); raf = 0 }
    const vis = () => { stop(); start() }
    document.addEventListener('visibilitychange', vis)
    const pause = (e) => { if (e.target?.tagName === 'SELECT') stop() }
    const resume = (e) => { if (e.target?.tagName === 'SELECT') start() }
    document.addEventListener('focusin', pause); document.addEventListener('focusout', resume)
    start()
    return () => {
      stop(); window.removeEventListener('resize', resize); window.removeEventListener('pointermove', move)
      document.documentElement.removeEventListener('mouseleave', leave); document.removeEventListener('visibilitychange', vis)
      document.removeEventListener('focusin', pause); document.removeEventListener('focusout', resume)
    }
  }, [hud, calm])
  return <canvas ref={ref} className="energy-bg" aria-hidden="true" />
}
