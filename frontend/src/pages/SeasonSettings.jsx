import { useState } from 'react'
import { Sparkles, Eye, RotateCcw } from 'lucide-react'
import { api } from '../api'
import { useAuth } from '../auth'
import { useToast } from '../ui'
import SeasonFx, { THEMES, getPreview, setPreview, themeFor } from '../Season'

// Tizim sozlamalari → «Bezaklar» (faqat sadmin): header'dagi fasl va bayram bezaklarini yoqish/o'chirish va oldindan ko'rish.
export default function SeasonSettings() {
  const { boot, reload } = useAuth()
  const toast = useToast()
  const on = boot?.season_fx !== false
  const [busy, setBusy] = useState(false)
  const [pv, setPv] = useState(getPreview())
  const now = themeFor()
  const toggle = async (v) => {
    setBusy(true)
    try { await api.put('/meta/season', { on: v }); await reload(); toast(v ? 'Bezaklar yoqildi — barcha foydalanuvchilarda ko\'rinadi' : "Bezaklar o'chirildi — odatiy header") }
    catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  const pick = (k) => { const n = pv === k ? '' : k; setPreview(n); setPv(n) }
  return (
    <div className="card pad">
      <div className="fx-row">
        <div>
          <h3 className="ttl" style={{ margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}><Sparkles size={18} />Header bezaklari</h3>
          <p className="sub" style={{ margin: '4px 0 0' }}>Fasl kalendar bo'yicha o'zi almashadi. Yangi yil, Navro'z va Mustaqillik kuni bezagi bayramdan 15 kun oldin boshlanadi va 2 kun keyin tugaydi.</p>
        </div>
        <label className="switch"><input type="checkbox" checked={on} disabled={busy} onChange={(e) => toggle(e.target.checked)} /><i /><span>{on ? 'Yoqilgan (barcha foydalanuvchilarda)' : "O'chirilgan (odatiy header)"}</span></label>
      </div>
      <div className="fx-row" style={{ marginTop: 14 }}>
        <span className="fx-now"><Eye size={15} />Hozir: <b>{THEMES[now].label}</b>{pv && <> · oldindan ko'rilmoqda: <b>{THEMES[pv].label}</b></>}</span>
        {pv && <button type="button" className="btn ghost sm" onClick={() => pick('')}><RotateCcw size={15} />Oldindan ko'rishni tugatish</button>}
      </div>
      <div className="fx-grid">
        {Object.entries(THEMES).map(([k, t]) => (
          <button key={k} type="button" className={`fx-card ${pv === k ? 'on' : ''}`} aria-pressed={pv === k} onClick={() => pick(k)}
            title="Bosing — header shu ko'rinishda (faqat sizda, shu brauzer oynasida) ko'rinadi">
            <span className={`fx-prev s-${k}`}><SeasonFx theme={k} /></span>
            <b>{t.label}{k === now ? ' · hozir' : ''}</b><small>{t.sub}</small>
          </button>))}
      </div>
    </div>)
}
