import { useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'
import { FileBarChart2, MapPinned, UploadCloud } from 'lucide-react'
import { useAuth } from '../auth'
import { Spinner } from '../ui'
import { dmy, num } from '../fmt'
import { SortMark, sortAttrs, sortRows, useColSort } from '../kit'
import { SendModal } from './Republic'
import { PdfEmpty, PdfFilters, isBlocked, usePdfDyn } from './pdfDyn'
import { PdfUpload } from './Upload'

const G9 = 9
const BAR = { 4: 'ag-b4', 7: 'ag-b7', 8: 'ag-b7' }                      // foizli chiziqcha: guruh → rang sinfi
const VAL_T = ['ag-grn', 'ag-grn', 'ag-grn', 'ag-grn', 'ag-red', 'ag-dkr', 'ag-dkr', 'ag-red', 'ag-red', 'ag-red']
const VAL_D = ['', '', '', '', 'ag-red', 'ag-big', 'ag-big', 'ag-red', 'ag-red', '']

const Dl = ({ cur, base, g, nob }) => {
  if (nob?.includes(g)) return <span className="agd" title="Oldingi sanada bu ustun yo'q — solishtirib bo'lmaydi">—</span>
  const dv = (cur[`c${g}`] || 0) - (base[`c${g}`] || 0)
  if (!dv) return null
  return <span className={`agd ${dv > 0 ? 'up' : 'dn'}`}><b>{dv > 0 ? '↑' : '↓'}</b>{dv > 0 ? num(dv) : `-${num(Math.abs(dv))}`}</span>
}

function AgTable({ d }) {
  const sort = useColSort()
  const rows = useMemo(() => sortRows(d.rows, sort.s, (r) => (sort.s.k === 'name' ? r.name : r.cur[`c${sort.s.k.slice(1)}`] || 0)), [d, sort.s])
  const S = (k) => sortAttrs(sort, k)
  const M = (k) => <SortMark sort={sort} k={k} />
  const bill = d.bill ?? (d.cur.c9 !== undefined && (d.cur.c9 > 0 || d.rows.some((r) => r.cur.c9 > 0)))   // «Billingda откл.Status» ustuni (Respublika va Qashqadaryo AG)
  const billD = bill && !!d.bill_d                                     // Billing ↑↓ — faqat kunlik rejimda (PDF'da o'zgarish yo'q)
  const mx = useMemo(() => Object.fromEntries(Object.keys(BAR).map((g) => [g, Math.max(0, ...d.rows.map((r) => r.cur[`c${g}`] || 0))])), [d])
  return (
    <table className="ag-table">
      <thead>
        <tr>
          <th rowSpan={3} className="agh ag-nm" {...S('name')}>Hudud{M('name')}</th>
          <th colSpan={8} rowSpan={2} className="agh ag-big">CAS dasturidagi hodisalar</th>
          <th colSpan={6} className="agh ag-red ag-s">Aloqadan chiqib ketgan hisoblagichlar</th>
          <th colSpan={2} rowSpan={3} className="agh ag-red ag-m" {...S('g7')}>Kirish va chiqish simlari tutashtirilgan <i className="ag-sky">(перемичка)</i>{M('g7')}</th>
          <th colSpan={2} rowSpan={3} className="agh ag-red ag-m" {...S('g8')}>Aloqaga chiqmagan hisoblagichlar{M('g8')}</th>
          {bill && <th colSpan={billD ? 2 : 1} rowSpan={3} className="agh ag-red ag-m" {...S('g9')}>Billingda откл.Status{M('g9')}</th>}
        </tr>
        <tr>
          <th colSpan={2} rowSpan={2} className="agh ag-s" {...S('g4')}>Jami Soni{M('g4')}</th>
          <th colSpan={4} className="agh ag-pk ag-it ag-s">shundan</th>
        </tr>
        <tr>
          <th colSpan={2} className="agh ag-xs" {...S('g0')}>Kirish va chiqish <b className="ag-rd">quvvati</b> orasidagi nomutanosiblik{M('g0')}</th>
          <th colSpan={2} className="agh ag-s" {...S('g1')}>Hisoblagich qutisi ochilgan{M('g1')}</th>
          <th colSpan={2} className="agh ag-s" {...S('g2')}>Klemmasi ochilgan{M('g2')}</th>
          <th colSpan={2} className="agh ag-s" {...S('g3')}>Kuchlanishsiz tok oqib o'tayotgan{M('g3')}</th>
          <th colSpan={2} className="agh ag-pk ag-it ag-s" {...S('g5')}>1-3 oy{M('g5')}</th>
          <th colSpan={2} className="agh ag-pk ag-it ag-s" {...S('g6')}>3 oydan ortiq{M('g6')}</th>
        </tr>
      </thead>
      <tbody>
        <tr className="ag-total">
          <td className="ag-name">Jami</td>
          {Array.from({ length: G9 }, (_, g) => [
            <td key={`v${g}`} className={`ag-v ${VAL_T[g]}`}>{d.cur[`c${g}`] ? num(d.cur[`c${g}`]) : '-'}</td>,
            <td key={`d${g}`} className="ag-dl"><Dl cur={d.cur} base={d.base} g={g} /></td>])}
          {bill && <td className="ag-v ag-red">{d.cur.c9 ? num(d.cur.c9) : '-'}</td>}
          {billD && <td className="ag-dl"><Dl cur={d.cur} base={d.base} g={9} nob={d.nob} /></td>}
        </tr>
        {rows.map((r) => (
          <tr key={r.id}>
            <td className="ag-name">{r.name}</td>
            {Array.from({ length: G9 }, (_, g) => {
              const v = r.cur[`c${g}`] || 0
              const p = BAR[g] && mx[g] > 0 ? Math.max((v / mx[g]) * 100, 1) : 0
              return [
                <td key={`v${g}`} className={`ag-v ${VAL_D[g]} ${BAR[g] && v ? BAR[g] : ''}`} style={p ? { '--p': p } : undefined}><span>{v ? num(v) : ''}</span></td>,
                <td key={`d${g}`} className="ag-dl"><Dl cur={r.cur} base={r.base} g={g} /></td>]
            })}
            {bill && <td className="ag-v ag-red"><span>{r.cur.c9 ? num(r.cur.c9) : ''}</span></td>}
            {billD && <td className="ag-dl"><Dl cur={r.cur} base={r.base} g={9} nob={d.nob} /></td>}
          </tr>))}
      </tbody>
    </table>
  )
}

/** Bitta AG jadvali (Respublika yoki Qashqadaryo): filtr paneli + jadval + Telegram. */
export function AgView({ tabBar, base, perm, fileLabel, scope, hint, upTo }) {
  const { boot } = useAuth()
  const st = usePdfDyn(base, fileLabel)
  const { data, mode } = st
  return (
    <div className="dyn rep ag">
      {tabBar}
      <div className="card head-card">
        <div className="titles">
          <h2 className="ttl">{data?.title || ''}</h2>
          <div className="ag-mal">Ma'lumot</div>
        </div>
        <PdfFilters st={st} region={data?.region || scope || boot?.region_name || ''} perm={perm} firstLabel="Boshidan" origHint={hint} />
      </div>
      {!data && !st.err ? <Spinner /> : isBlocked(st) ? <PdfEmpty st={st} perm={perm} tab={perm} uploadTo={upTo} icon={FileBarChart2} /> : (
        <div className="card tcard">
          <div className="ag-farq">Farq: <b>{dmy(data.from)} - {dmy(data.to)}</b></div>
          <div className="tbl-scroll"><AgTable d={data} /></div>
          <div className="note">{data.a ? <>Kunlik farq (↑↓): oxirgi ikki yuklangan PDF — <b>{dmy(data.a)}</b> bilan <b>{dmy(data.b)}</b> o'rtasidagi o'zgarish.</> : <>Farq (↑↓): boshlang'ich sana <b>{dmy(data.start)}</b> dan <b>{dmy(data.b)}</b> gacha (AG PDF'i bo'yicha). Oxirgi ikki PDF'ni solishtirish uchun «Kunlik» ni tanlang.</>}</div>
        </div>)}
      {st.send && data && <SendModal a={data.a} b={data.b} mode={mode} base={base} title="AG dinamikasini Telegram'ga yuborish" origHint={hint} onClose={() => st.setSend(false)} />}
    </div>
  )
}

export const UPLOADS = {
  ag: { label: 'Respublika AG', icon: FileBarChart2, perm: 'ag.upload', sub: "Respublika markazi tayyorlagan AG PDF'ini (barcha HETK, «Farq: 20.02.2023 - …», «Billingda откл.Status» ustuni bilan) yuklang." },
  agq: { label: 'Qashqadaryo AG', icon: MapPinned, perm: 'agq.upload', sub: "Qashqadaryo HETK AG PDF'ini (tumanlar kesimida, «Billingda откл.Status» ustuni bilan) yuklang." },
}

/** R-AG: bitta bo'lim — Respublika AG, Qashqadaryo AG jadvallari va ikkita ma'lumot yuklash qismi. */
export default function Ag() {
  const { can } = useAuth()
  const [sp, setSp] = useSearchParams()
  const ups = Object.keys(UPLOADS).filter((k) => can(UPLOADS[k].perm))
  const all = [
    can('ag.view') && { k: 'ag', label: 'Respublika AG', icon: FileBarChart2 },
    can('agq.view') && { k: 'agq', label: 'Qashqadaryo AG', icon: MapPinned },
    ups.length > 0 && { k: 'yuklash', label: "Ma'lumot yuklash", icon: UploadCloud },
  ].filter(Boolean)
  const t = (all.find((x) => x.k === sp.get('t')) || all[0] || {}).k
  const tabBar = (
    <div className="tabs" role="tablist">
      {all.map((x) => <button key={x.k} role="tab" aria-selected={x.k === t} className={`tab ${x.k === t ? 'on' : ''}`} onClick={() => setSp(x.k === 'ag' ? {} : { t: x.k }, { replace: true })}><x.icon size={18} /><span>{x.label}</span></button>)}
      <i className="tab-glow" style={{ '--i': Math.max(0, all.findIndex((x) => x.k === t)), '--n': all.length }} />
    </div>)
  if (!t) return <div className="card pad denied">Bu bo'limga kirish uchun ruxsat berilmagan.</div>
  if (t === 'yuklash') {
    const u = ups.includes(sp.get('u')) ? sp.get('u') : ups[0]
    return (
      <div className="dyn rep upl">
        {tabBar}
        {ups.length > 1 && (
          <div className="seg ag-useg" role="tablist" aria-label="Yuklash turi">
            {ups.map((k) => { const I = UPLOADS[k].icon; return <button key={k} role="tab" aria-selected={u === k} className={u === k ? 'on' : ''} onClick={() => setSp({ t: 'yuklash', u: k }, { replace: true })}><I size={15} />{UPLOADS[k].label}</button> })}
          </div>)}
        <div className="card head-card"><div className="titles"><h2 className="ttl">{UPLOADS[u].label} — ma'lumot yuklash</h2><p className="sub">{UPLOADS[u].sub}</p></div></div>
        <PdfUpload key={u} kind={u} />
      </div>)
  }
  return t === 'ag'
    ? <AgView key="ag" tabBar={tabBar} base="/ag" perm="ag" fileLabel="AG_dinamikasi" hint="AG markazi yuborgan asl PDF fayl" upTo="?t=yuklash&u=ag" />
    : <AgView key="agq" tabBar={tabBar} base="/agq" perm="agq" fileLabel="AG_Qashqadaryo" scope="Qashqadaryo HETK" hint="Qashqadaryo AG asl PDF fayli" upTo="?t=yuklash&u=agq" />
}
