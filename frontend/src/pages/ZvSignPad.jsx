import { useCallback, useEffect, useRef, useState } from 'react'
import { Eraser, FileText, Signature, Undo2, Phone, UserRound, CalendarCheck } from 'lucide-react'
import { api, openFile } from '../api'
import { useAuth } from '../auth'
import { Modal, useToast } from '../ui'

// Fakturani ekranda imzolash: sichqoncha, barmoq yoki stilus bilan chiziladi. Imzo fakturaning ikki joyiga qo'yiladi —
// «Oldim: ____» va pastki matn oxiridagi «...zimmamga olaman. ____». F.I.Sh. va telefon — imzolayotgan login profilidan.
const INK = '#0b2a8a'

export default function SignPad({ req, onClose, onDone }) {
  const toast = useToast()
  const { user } = useAuth()
  const cv = useRef(null)
  const strokes = useRef([])
  const cur = useRef(null)
  const [n, setN] = useState(0)
  const [busy, setBusy] = useState(false)

  const redraw = useCallback(() => {
    const c = cv.current
    if (!c) return
    const g = c.getContext('2d')
    const k = c.width / c.clientWidth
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
        g.lineWidth = Math.max(2.4, Math.min(4.4, 4.6 - Math.hypot(b.x - a.x, b.y - a.y) / 9))   // tez chizilsa ingichkaroq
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
  const down = (e) => {
    e.preventDefault()
    cv.current.setPointerCapture(e.pointerId)
    cur.current = [pt(e)]
    strokes.current.push(cur.current)
    redraw()
  }
  const move = (e) => {
    if (!cur.current) return
    e.preventDefault()
    cur.current.push(pt(e))
    redraw()
  }
  const up = () => { if (cur.current) { cur.current = null; setN(strokes.current.length) } }
  const clear = () => { strokes.current = []; setN(0); redraw() }
  const undo = () => { strokes.current.pop(); setN(strokes.current.length); redraw() }
  const ink = strokes.current.reduce((a, s) => a + s.length, 0)

  const save = async () => {
    // faqat chizilgan qism (shaffof fon) — server chetlarini qirqadi
    const c = cv.current
    setBusy(true)
    try {
      await api.post(`/zayavka/requests/${req.id}/sign`, { image: c.toDataURL('image/png') })
      toast(`Faktura №${req.faktura_no} imzolandi — zayavka yakunlandi`)
      onDone()
      openFile(`/zayavka/requests/${req.id}/faktura`).catch(() => {})
    } catch (e) { toast(e.message, 'err'); setBusy(false) }
  }
  const today = new Date().toLocaleDateString('ru-RU')
  return (
    <Modal wide title={`Fakturani imzolash — faktura №${req.faktura_no}`} icon={Signature} onClose={onClose}
      footer={<>
        <button className="btn ghost" onClick={() => openFile(`/zayavka/requests/${req.id}/faktura`).catch((e) => toast(e.message, 'err'))}><FileText size={16} />Fakturani ko'rish</button>
        <span className="grow" />
        <button className="btn ghost" onClick={onClose}>Bekor qilish</button>
        <button className="btn primary" disabled={busy || ink < 8} onClick={save}><Signature size={16} />{busy ? 'Imzolanmoqda…' : 'Imzolash'}</button></>}>
      <div className="zv-sp-info">
        <span><UserRound size={14} />{user?.full_name || user?.username}</span>
        <span><Phone size={14} />{user?.phone || <i className="mut">telefon profilda yo'q</i>}</span>
        <span><CalendarCheck size={14} />{today}</span>
        <span className="mut">{req.district} · {req.qty} ta SIM</span>
      </div>
      <div className="zv-sp">
        <canvas ref={cv} className="zv-sp-cv" onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up} onPointerLeave={up} />
        <div className="zv-sp-line" />
        {!n && <div className="zv-sp-ph"><Signature size={30} />Shu yerga imzo qo'ying</div>}
        <div className="zv-sp-tools">
          <button type="button" className="btn ghost sm" disabled={!n} onClick={undo}><Undo2 size={14} />Orqaga</button>
          <button type="button" className="btn ghost sm" disabled={!n} onClick={clear}><Eraser size={14} />Tozalash</button>
        </div>
      </div>
      <small className="hint">Imzo fakturaning <b>«Oldim: ____»</b> va pastki matn oxiridagi <b>«...zimmamga olaman. ____»</b> joylariga qo'yiladi.
        «Oldim» sanasi — bugungi kun; F.I.Sh. va telefon — profilingizdan. Imzolangach faktura qulflanadi (qayta imzolash faqat sadmin imzoni bekor qilgandan keyin).</small>
    </Modal>)
}
