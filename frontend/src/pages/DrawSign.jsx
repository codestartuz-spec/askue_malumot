import { useCallback, useEffect, useRef, useState } from 'react'
import { Eraser, PenLine, Save, Signature, Undo2 } from 'lucide-react'
import { Modal } from '../ui'

// Imzoni ekranda qo'lda chizish (sichqoncha, barmoq yoki stilus). Natija — shaffof fonli PNG (server chetlarini qirqadi).
const INK = '#0b2a8a'

export default function DrawSignModal({ title = 'Imzoni chizish', onClose, onSave }) {
  const cv = useRef(null)
  const strokes = useRef([])
  const cur = useRef(null)
  const [n, setN] = useState(0)
  const [busy, setBusy] = useState(false)

  const redraw = useCallback(() => {
    const c = cv.current
    if (!c) return
    const g = c.getContext('2d')
    const k = c.width / (c.clientWidth || 1)
    g.setTransform(1, 0, 0, 1, 0, 0)
    g.clearRect(0, 0, c.width, c.height)
    g.scale(k, k)
    g.lineCap = 'round'
    g.lineJoin = 'round'
    g.strokeStyle = INK
    for (const s of strokes.current) {
      if (!s.length) continue
      g.beginPath()
      g.moveTo(s[0].x, s[0].y)
      if (s.length === 1) { g.lineWidth = 3.6; g.lineTo(s[0].x + 0.1, s[0].y + 0.1) }
      for (let i = 1; i < s.length; i++) {
        const a = s[i - 1], b = s[i]
        g.lineWidth = Math.max(2.4, Math.min(4.4, 4.6 - Math.hypot(b.x - a.x, b.y - a.y) / 9))
        g.quadraticCurveTo(a.x, a.y, (a.x + b.x) / 2, (a.y + b.y) / 2)
      }
      g.stroke()
    }
  }, [])

  useEffect(() => {
    const c = cv.current
    const fit = () => {
      const r = window.devicePixelRatio || 1
      c.width = Math.round(c.clientWidth * r)
      c.height = Math.round(c.clientHeight * r)
      redraw()
    }
    fit()
    window.addEventListener('resize', fit)
    return () => window.removeEventListener('resize', fit)
  }, [redraw])

  const pt = (e) => { const r = cv.current.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top } }
  const down = (e) => { e.preventDefault(); cv.current.setPointerCapture(e.pointerId); cur.current = [pt(e)]; strokes.current.push(cur.current); redraw() }
  const move = (e) => { if (!cur.current) return; e.preventDefault(); cur.current.push(pt(e)); redraw() }
  const up = () => { if (cur.current) { cur.current = null; setN(strokes.current.length) } }
  const clear = () => { strokes.current = []; setN(0); redraw() }
  const undo = () => { strokes.current.pop(); setN(strokes.current.length); redraw() }
  const ink = strokes.current.reduce((a, s) => a + s.length, 0)

  const save = () => {
    setBusy(true)
    cv.current.toBlob(async (blob) => {
      try { await onSave(blob) } finally { setBusy(false) }
    }, 'image/png')
  }
  return (
    <Modal wide title={title} icon={PenLine} onClose={onClose}
      footer={<><span className="grow" />
        <button className="btn ghost" onClick={onClose}>Bekor qilish</button>
        <button className="btn primary" disabled={busy || ink < 8} onClick={save}><Save size={16} />{busy ? 'Saqlanmoqda…' : 'Saqlash'}</button></>}>
      <div className="zv-sp">
        <canvas ref={cv} className="zv-sp-cv" onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up} onPointerLeave={up} />
        <div className="zv-sp-line" />
        {!n && <div className="zv-sp-ph"><Signature size={30} />Shu yerga imzo qo'ying</div>}
        <div className="zv-sp-tools">
          <button type="button" className="btn ghost sm" disabled={!n} onClick={undo}><Undo2 size={14} />Orqaga</button>
          <button type="button" className="btn ghost sm" disabled={!n} onClick={clear}><Eraser size={14} />Tozalash</button>
        </div>
      </div>
      <small className="hint">Imzoni sichqoncha, barmoq yoki stilus bilan chizing. Fon shaffof bo'lib saqlanadi va hisob varaq fakturaga avtomatik qo'yiladi.</small>
    </Modal>)
}
