// Bosh sahifa dashboardi -> PDF slaydlar (v21d). Brauzerning o'zida: har blok rasmga olinadi (html-to-image),
// 16:9 slayd ustiga sarlavha bilan joylanadi va jsPDF bitta PDF qilib yig'adi. Kutubxonalar faqat tugma bosilganda yuklanadi.
const W = 1920, H = 1080, PAD = 56, TOP = 150, BOT = 64

function bg(ctx) {
  ctx.fillStyle = '#07071f'; ctx.fillRect(0, 0, W, H)
  const glow = (x, y, r, c) => { const g = ctx.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, c); g.addColorStop(1, 'rgba(7,7,31,0)'); ctx.fillStyle = g; ctx.fillRect(0, 0, W, H) }
  glow(W * 0.1, -40, 900, 'rgba(59,130,246,.26)'); glow(W * 0.95, 110, 950, 'rgba(139,92,246,.28)'); glow(W * 0.5, H + 60, 820, 'rgba(236,72,153,.11)')
  ctx.strokeStyle = 'rgba(165,180,252,.045)'; ctx.lineWidth = 1
  for (let x = 0; x <= W; x += 44) { ctx.beginPath(); ctx.moveTo(x + 0.5, 0); ctx.lineTo(x + 0.5, H); ctx.stroke() }
  for (let y = 0; y <= H; y += 44) { ctx.beginPath(); ctx.moveTo(0, y + 0.5); ctx.lineTo(W, y + 0.5); ctx.stroke() }
}

function fit(ctx, s, max) { if (ctx.measureText(s).width <= max) return s; while (s.length > 1 && ctx.measureText(s + '…').width > max) s = s.slice(0, -1); return s + '…' }

function frame(ctx, f, title, sub, no, n, stamp) {
  bg(ctx)
  ctx.textBaseline = 'alphabetic'
  ctx.fillStyle = '#ffffff'; ctx.font = `700 40px ${f.num}`; ctx.fillText(fit(ctx, title, W - 2 * PAD - 360), PAD, 78)
  ctx.fillStyle = '#a9b0e8'; ctx.font = `500 21px ${f.txt}`; ctx.fillText(fit(ctx, sub, W - 2 * PAD - 360), PAD, 114)
  ctx.textAlign = 'right'
  ctx.fillStyle = '#c7d2fe'; ctx.font = `700 30px ${f.num}`; ctx.fillText(`${no} / ${n}`, W - PAD, 78)
  ctx.fillStyle = '#8d94cf'; ctx.font = `500 19px ${f.txt}`; ctx.fillText(stamp, W - PAD, 114)
  ctx.textAlign = 'left'
  const g = ctx.createLinearGradient(PAD, 0, W - PAD, 0)
  g.addColorStop(0, 'rgba(96,165,250,.9)'); g.addColorStop(0.5, 'rgba(167,139,250,.9)'); g.addColorStop(1, 'rgba(244,114,182,.25)')
  ctx.fillStyle = g; ctx.fillRect(PAD, 132, W - 2 * PAD, 2)
  ctx.fillStyle = '#6f76b3'; ctx.font = `500 17px ${f.txt}`; ctx.fillText('HET AJ Qashqadaryo · ASKUE ma\'lumot', PAD, H - 26)
}

function cover(ctx, f, m, list) {
  bg(ctx)
  const g = ctx.createLinearGradient(PAD, 0, PAD + 900, 0); g.addColorStop(0, '#60a5fa'); g.addColorStop(1, '#c084fc')
  ctx.fillStyle = g; ctx.fillRect(PAD + 4, 250, 120, 6)
  ctx.fillStyle = '#a5b4fc'; ctx.font = `700 26px ${f.txt}`; ctx.fillText('HET AJ QASHQADARYO · ASKUE MA\'LUMOT', PAD + 4, 220)
  ctx.fillStyle = '#ffffff'; ctx.font = `800 88px ${f.num}`; ctx.fillText(fit(ctx, m.title, 1100), PAD, 360)
  ctx.fillStyle = '#c7d2fe'; ctx.font = `600 36px ${f.txt}`; ctx.fillText(fit(ctx, m.sub, 1100), PAD, 426)
  const rows = [['Hudud', m.region], ['Davr', m.period], ['Oxirgi yuklash', m.last], ['Tayyorlandi', m.made]]
  rows.forEach(([k, v], i) => {
    const y = 540 + i * 70
    ctx.fillStyle = '#8d94cf'; ctx.font = `500 24px ${f.txt}`; ctx.fillText(k, PAD + 4, y)
    ctx.fillStyle = '#ffffff'; ctx.font = `700 30px ${f.num}`; ctx.fillText(fit(ctx, v, 760), PAD + 260, y)
  })
  // mundarija
  const x = 1240, w = W - PAD - x
  ctx.fillStyle = 'rgba(18,16,56,.72)'; ctx.strokeStyle = 'rgba(129,140,248,.3)'; ctx.lineWidth = 2
  const y0 = 170, hh = 760
  ctx.beginPath(); if (ctx.roundRect) ctx.roundRect(x, y0, w, hh, 26); else ctx.rect(x, y0, w, hh); ctx.fill(); ctx.stroke()
  ctx.fillStyle = '#a5b4fc'; ctx.font = `700 22px ${f.txt}`; ctx.fillText('SLAYDLAR', x + 34, y0 + 54)
  const step = Math.min(58, (hh - 100) / Math.max(1, list.length))
  list.forEach((t, i) => {
    const y = y0 + 106 + i * step
    ctx.fillStyle = '#818cf8'; ctx.font = `700 22px ${f.num}`; ctx.fillText(String(i + 2).padStart(2, '0'), x + 34, y)
    ctx.fillStyle = '#e4e7ff'; ctx.font = `500 23px ${f.txt}`; ctx.fillText(fit(ctx, t, w - 120), x + 86, y)
  })
}

const jpg = (cv) => cv.toDataURL('image/jpeg', 0.9)

// slides: [{ title, els: [HTMLElement], wide }] (wide — jadval bo'limlari kengroq maketda olinadi, wrap[data-wide]), meta: { title, sub, region, period, last, made, stamp }
export async function buildSlides(slides, meta, onStep, wrap) {
  const [{ toCanvas }, { jsPDF }] = await Promise.all([import('html-to-image'), import('jspdf')])
  const cs = getComputedStyle(slides[0].els[0])
  const f = { txt: cs.fontFamily || 'system-ui, sans-serif', num: (cs.getPropertyValue('--hd-num') || '').trim() || cs.fontFamily || 'sans-serif' }
  const cv = document.createElement('canvas'); cv.width = W; cv.height = H
  const ctx = cv.getContext('2d')
  const pdf = new jsPDF({ orientation: 'landscape', unit: 'pt', format: [W / 2, H / 2], compress: true })
  const n = slides.length + 1
  cover(ctx, f, meta, slides.map((s) => s.title))
  pdf.addImage(jpg(cv), 'JPEG', 0, 0, W / 2, H / 2, undefined, 'FAST')
  onStep && onStep(1, n)
  for (let i = 0; i < slides.length; i++) {
    const s = slides[i], els = s.els.filter(Boolean)
    if (wrap && !!s.wide !== (wrap.dataset.wide === '1')) {
      if (s.wide) wrap.dataset.wide = '1'; else delete wrap.dataset.wide
      await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))
    }
    const gap = 18, bw = Math.max(...els.map((e) => e.offsetWidth)), bh = els.reduce((a, e) => a + e.offsetHeight, 0) + gap * (els.length - 1)
    const boxW = W - 2 * PAD, boxH = H - TOP - BOT
    const k = Math.min(boxW / bw, boxH / bh)
    const pr = Math.min(3, Math.max(1, k))
    frame(ctx, f, s.title, meta.sub + ' · ' + meta.region + ' · ' + meta.period, i + 2, n, meta.stamp)
    let y = TOP + (boxH - bh * k) / 2
    for (const el of els) {
      const img = await toCanvas(el, { pixelRatio: pr, skipFonts: true, cacheBust: false,
        filter: (node) => !(node.classList && (node.classList.contains('hd-fs') || node.classList.contains('hd-tip'))) })
      const w = el.offsetWidth * k, h = el.offsetHeight * k
      ctx.drawImage(img, (W - w) / 2, y, w, h)
      y += h + gap * k
    }
    pdf.addPage([W / 2, H / 2], 'landscape')
    pdf.addImage(jpg(cv), 'JPEG', 0, 0, W / 2, H / 2, undefined, 'FAST')
    onStep && onStep(i + 2, n)
    await new Promise((r) => setTimeout(r, 0))
  }
  if (wrap) delete wrap.dataset.wide
  return pdf
}
