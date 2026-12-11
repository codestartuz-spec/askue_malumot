import { useEffect, useMemo, useState } from 'react'
import { PackagePlus, Send, Undo2, PackageCheck, ShieldAlert, Warehouse, Hourglass, ClipboardList, CalendarRange, Database, TrendingUp, TrendingDown } from 'lucide-react'
import { api, qs } from '../api'
import { Empty, Spinner, useToast } from '../ui'
import { f0 } from '../kit'
import { Donut, GroupBars, HBars, LineChart, Spark } from '../charts'

// Zayavkalar → Statistika: oylar kesimida kirim / chiqim dashboardi (oxirgi 6, 12 yoki 24 oy).
const MON = ['Yan', 'Fev', 'Mar', 'Apr', 'May', 'Iyun', 'Iyul', 'Avg', 'Sen', 'Okt', 'Noy', 'Dek']
const ml = (ym) => { const [y, m] = ym.split('-'); return `${MON[+m - 1]} ${y.slice(2)}` }
const OPC = { ucell: '#7c3aed', beeline: '#eab308', uzmobile: '#0ea5e9', mobiuz: '#dc2626' }
const VOPS = ['ucell', 'beeline', 'uzmobile', 'mobiuz']
const z = (v) => (v ? f0(v) : '')
const C = { kirim: '#1d6fff', berilgan: '#6366f1', qaytarilgan: '#14b8a6', ornatilgan: '#16a34a', buzilgan: '#dc2626', bloklangan: '#334155',
  zayavka: '#f59e0b', stock: '#1d6fff', issued: '#f97316', installed: '#16a34a' }

function Kpi({ icon: Icon, tone, label, value, sub, spark, color, delay = 0 }) {
  return (
    <div className={`zs-kpi ${tone}`} style={{ animationDelay: `${delay}ms` }}>
      <i className="zs-ic"><Icon size={20} /></i>
      <div className="zs-kb"><small>{label}</small><b>{f0(value)}</b>{sub && <em>{sub}</em>}</div>
      {spark && <div className="zs-sp"><Spark values={spark} color={color} /></div>}
    </div>)
}

export default function ZvStats({ meta }) {
  const toast = useToast()
  const [flt, setFlt] = useState({ months: 12, oper: '', district_id: '' })
  const [d, setD] = useState(null)
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    setBusy(true)
    api.get(`/zayavka/stats${qs(flt)}`).then(setD).catch((e) => toast(e.message, 'err')).finally(() => setBusy(false))
  }, [flt, toast])
  const labels = useMemo(() => (d ? d.months.map(ml) : []), [d])
  if (!d) return busy ? <Spinner /> : <div className="card pad"><Empty icon={Database}>Ma'lumot yo'q</Empty></div>
  const S = d.series, T = d.totals
  const lastM = (a) => a[a.length - 1] || 0
  const trend = (a) => { const x = lastM(a), y = a[a.length - 2] || 0; return x === y ? null : x > y ? 'up' : 'down' }
  const tr = (a) => { const t = trend(a); return t ? <span className={`zs-tr ${t}`}>{t === 'up' ? <TrendingUp size={13} /> : <TrendingDown size={13} />}joriy oy: {f0(lastM(a))}</span> : <span className="zs-tr">joriy oy: {f0(lastM(a))}</span> }
  const flow = [...(d.show_stock ? [{ name: 'Omborga kirim', color: C.kirim, values: S.kirim }] : []),
    { name: 'Tumanlarga berilgan', color: C.berilgan, values: S.berilgan }, { name: 'Omborga qaytarilgan', color: C.qaytarilgan, values: S.qaytarilgan }]
  const inst = [{ name: "O'rnatilgan", color: C.ornatilgan, values: S.ornatilgan }, { name: 'Zayavka (so\'ralgan)', color: C.zayavka, values: S.zayavka },
    { name: "Buzilgan / yo'qolgan", color: C.buzilgan, values: S.buzilgan }]
  const bal = Object.keys(d.balance).map((k) => ({ name: d.bal_names[k], color: C[k], values: d.balance[k] }))
  const opItems = VOPS.map((o) => ({ name: meta.opers[o], value: d.by_oper[o]?.berilgan || 0, color: OPC[o] }))
  const opInst = VOPS.map((o) => ({ name: meta.opers[o], value: d.by_oper[o]?.ornatilgan || 0, color: OPC[o] }))
  const dist = d.by_district.map((x) => ({ name: x.name, value: x.berilgan, sub: ` · o'rn. ${f0(x.ornatilgan)}` }))
  const net = (S.kirim || []).map((v, i) => v + (S.qaytarilgan[i] || 0) - (S.berilgan[i] || 0))
  return (
    <div className="zs">
      <div className="home-bar akt-bar zv-bar zs-bar">
        <CalendarRange size={16} />
        <label>Davr:<select value={flt.months} onChange={(e) => setFlt({ ...flt, months: +e.target.value })}>
          <option value={6}>Oxirgi 6 oy</option><option value={12}>Oxirgi 12 oy</option><option value={24}>Oxirgi 24 oy</option></select></label>
        <label>Operator:<select value={flt.oper} onChange={(e) => setFlt({ ...flt, oper: e.target.value })}>
          <option value="">Barchasi</option>{VOPS.map((o) => <option key={o} value={o}>{meta.opers[o]}</option>)}</select></label>
        {meta.districts.length > 1 && <label>Tuman:<select value={flt.district_id} onChange={(e) => setFlt({ ...flt, district_id: e.target.value })}>
          <option value="">Barcha tumanlar</option>{meta.districts.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select></label>}
        <span className="grow" />
        <div className="zs-op-chips">{VOPS.map((o) => (
          <button key={o} type="button" className={`zs-chip ${flt.oper === o ? 'on' : ''}`} style={{ '--c': OPC[o] }}
            onClick={() => setFlt({ ...flt, oper: flt.oper === o ? '' : o })}>{meta.opers[o]}</button>))}</div>
        {busy && <span className="zs-busy" />}
      </div>

      <div className="zs-kpis">
        {d.show_stock && <Kpi icon={PackagePlus} tone="blue" label="Omborga kirim" value={T.kirim} sub={tr(S.kirim)} spark={S.kirim} color={C.kirim} />}
        <Kpi icon={Send} tone="indigo" label="Tumanlarga berilgan" value={T.berilgan} sub={tr(S.berilgan)} spark={S.berilgan} color={C.berilgan} delay={60} />
        <Kpi icon={Undo2} tone="teal" label="Omborga qaytarilgan" value={T.qaytarilgan} sub={tr(S.qaytarilgan)} spark={S.qaytarilgan} color={C.qaytarilgan} delay={120} />
        <Kpi icon={PackageCheck} tone="green" label="O'rnatilgan" value={T.ornatilgan} sub={tr(S.ornatilgan)} spark={S.ornatilgan} color={C.ornatilgan} delay={180} />
        <Kpi icon={ShieldAlert} tone="red" label="Buzilgan / yo'qolgan" value={T.buzilgan} sub={T.bloklangan ? `bloklangan: ${f0(T.bloklangan)}` : tr(S.buzilgan)} spark={S.buzilgan} color={C.buzilgan} delay={240} />
        <Kpi icon={ClipboardList} tone="amber" label="Zayavka (so'ralgan SIM)" value={T.zayavka} sub={tr(S.zayavka)} spark={S.zayavka} color={C.zayavka} delay={300} />
        {d.show_stock && <Kpi icon={Warehouse} tone="dark" label="Ombor qoldig'i (hozir)" value={d.current.stock} sub={`o'rnatilmagan tumanda: ${f0(d.current.issued)}`} spark={d.balance.stock} color={C.stock} delay={360} />}
        {!d.show_stock && <Kpi icon={Hourglass} tone="dark" label="Tumanda o'rnatilmagan (hozir)" value={d.current.issued} sub={`o'rnatilgan: ${f0(d.current.installed)}`} spark={d.balance.issued} color={C.issued} delay={360} />}
      </div>

      <div className="zs-grid">
        <section className="card zs-card zs-wide">
          <h3 className="zs-h"><i className="zs-hi blue"><Warehouse size={16} /></i>Kirim va chiqim — oylar bo'yicha
            {d.show_stock && <span className="zs-note">Sof o'zgarish (kirim + qaytarilgan − berilgan), oxirgi oy: <b className={lastM(net) < 0 ? 'neg' : 'pos'}>{lastM(net) > 0 ? '+' : ''}{f0(lastM(net))}</b></span>}</h3>
          <GroupBars labels={labels} series={flow} height={300} width={1250} />
        </section>
        <section className="card zs-card">
          <h3 className="zs-h"><i className="zs-hi green"><PackageCheck size={16} /></i>O'rnatish va zayavkalar</h3>
          <LineChart labels={labels} series={inst} zero height={230} />
        </section>
        <section className="card zs-card">
          <h3 className="zs-h"><i className="zs-hi amber"><Hourglass size={16} /></i>Qoldiqlar (har oy oxiriga)</h3>
          <LineChart labels={labels} series={bal} zero height={230} />
        </section>
        <section className="card zs-card">
          <h3 className="zs-h"><i className="zs-hi indigo"><Send size={16} /></i>Operatorlar: berilgan</h3>
          <Donut items={opItems} sub="berilgan" />
        </section>
        <section className="card zs-card">
          <h3 className="zs-h"><i className="zs-hi green"><PackageCheck size={16} /></i>Operatorlar: o'rnatilgan</h3>
          <Donut items={opInst} sub="o'rnatilgan" />
        </section>
        <section className="card zs-card zs-wide">
          <h3 className="zs-h"><i className="zs-hi blue"><Send size={16} /></i>Tumanlar: berilgan SIMlar (davr ichida)</h3>
          <HBars items={dist} color={C.berilgan} limit={20} />
        </section>
        <section className="card zs-card zs-wide">
          <h3 className="zs-h"><i className="zs-hi dark"><CalendarRange size={16} /></i>Oylar jadvali</h3>
          <div className="tbl-scroll"><table className="loss-tbl akt-tbl zs-tbl">
            <thead><tr><th className="l">Oy</th>{d.show_stock && <th>Kirim</th>}<th>Berilgan</th><th>Qaytarilgan</th><th>O'rnatilgan</th><th>Buzilgan / yo'qolgan</th>
              <th>Bloklangan</th><th>Zayavka</th>{d.show_stock && <th>Ombor qoldig'i</th>}<th>Tumanda o'rnatilmagan</th></tr></thead>
            <tbody>{d.months.map((m, i) => (
              <tr key={m}><td className="l"><b>{ml(m)}</b></td>{d.show_stock && <td>{z(S.kirim[i])}</td>}<td>{z(S.berilgan[i])}</td>
                <td>{z(S.qaytarilgan[i])}</td><td>{z(S.ornatilgan[i])}</td><td>{z(S.buzilgan[i])}</td><td>{z(S.bloklangan[i])}</td>
                <td>{z(S.zayavka[i])}</td>{d.show_stock && <td>{f0(d.balance.stock[i])}</td>}<td>{f0(d.balance.issued[i])}</td></tr>)).reverse()}
              <tr className="tot"><td className="l">Jami</td>{d.show_stock && <td>{f0(T.kirim)}</td>}<td>{f0(T.berilgan)}</td><td>{f0(T.qaytarilgan)}</td>
                <td>{f0(T.ornatilgan)}</td><td>{f0(T.buzilgan)}</td><td>{f0(T.bloklangan)}</td><td>{f0(T.zayavka)}</td>{d.show_stock && <td />}<td /></tr>
            </tbody></table></div>
        </section>
      </div>
    </div>)
}
