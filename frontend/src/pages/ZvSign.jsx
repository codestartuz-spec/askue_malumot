import { useCallback, useEffect, useRef, useState } from 'react'
import { PenLine, Signature, Trash2, Upload } from 'lucide-react'
import { api, getToken } from '../api'
import { useToast } from '../ui'
import DrawSignModal from './DrawSign'

// Imzo rasmi (Zayavkalar — hisob varaq faktura uchun). path: /zayavka/sign/me | /zayavka/sign/user/<id> | /zayavka/settings/head-sign
// Oq fon server tomonida avtomatik shaffof qilinadi va chetlari qirqiladi.
export default function SignBox({ path, title = 'Imzo rasmi', hint, onChange }) {
  const toast = useToast()
  const [url, setUrl] = useState('')
  const [has, setHas] = useState(null)
  const [busy, setBusy] = useState(false)
  const [draw, setDraw] = useState(false)
  const ref = useRef(null)
  const load = useCallback(async () => {
    try {
      const res = await fetch(`/api${path}`, { headers: { Authorization: `Bearer ${getToken()}` } })
      if (!res.ok) { setHas(false); setUrl(''); return }
      const b = await res.blob()
      setUrl((old) => { if (old) URL.revokeObjectURL(old); return URL.createObjectURL(b) })
      setHas(true)
    } catch { setHas(false) }
  }, [path])
  useEffect(() => { load() }, [load])
  useEffect(() => () => { if (url) URL.revokeObjectURL(url) }, [url])
  const pick = async (f, drawn = false) => {
    if (!f) return
    if (f.size > 2 * 1048576) { toast('Rasm 2 MB dan oshmasin', 'err'); return }
    const fd = new FormData()
    fd.append('file', f, drawn ? 'imzo.png' : f.name)
    setBusy(true)
    try {
      const xhrPut = await new Promise((resolve, reject) => {          // PUT (uploadForm faqat POST qiladi)
        const x = new XMLHttpRequest()
        x.open('PUT', `/api${path}`)
        x.setRequestHeader('Authorization', `Bearer ${getToken()}`)
        x.onload = () => { let j = {}; try { j = JSON.parse(x.responseText) } catch { /* */ } x.status < 300 ? resolve(j) : reject(new Error(j.detail || `Xatolik (${x.status})`)) }
        x.onerror = () => reject(new Error("Serverga ulanib bo'lmadi"))
        x.send(fd)
      })
      toast('Imzo saqlandi'); setDraw(false); await load(); onChange?.(xhrPut)
    } catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  const del = async () => {
    setBusy(true)
    try { const r = await api.del(path); toast("Imzo o'chirildi"); await load(); onChange?.(r) } catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  return (
    <div className="zv-sign">
      <div className="zv-sign-h"><PenLine size={15} /><b>{title}</b>{has === false && <span className="zv-sign-no">yuklanmagan</span>}</div>
      <div className="zv-sign-box">{has ? <img src={url} alt="Imzo" /> : <span className="mut">Imzo rasmi yo'q</span>}</div>
      <div className="zv-sign-a">
        <button type="button" className="btn ghost sm" disabled={busy} onClick={() => ref.current?.click()}><Upload size={14} />{has ? 'Almashtirish' : 'Yuklash'}</button>
        <button type="button" className="btn ghost sm" disabled={busy} onClick={() => setDraw(true)}><Signature size={14} />Chizish</button>
        {has && <button type="button" className="btn ghost sm" disabled={busy} onClick={del}><Trash2 size={14} />O'chirish</button>}
        <input ref={ref} type="file" accept="image/png,image/jpeg" hidden onChange={(e) => { pick(e.target.files[0]); e.target.value = '' }} />
      </div>
      <small className="hint">{hint || "Oq qog'ozdagi imzoning PNG (yoki JPG) rasmi, 2 MB gacha. Oq fon avtomatik olib tashlanadi."} Yoki «Chizish» tugmasi bilan imzoni ekranda qo'lda chizing.</small>
      {draw && <DrawSignModal title={title} onClose={() => setDraw(false)} onSave={(blob) => pick(blob, true)} />}
    </div>)
}
