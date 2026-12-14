import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { ArrowLeft, Ban, History, CheckCircle2, Clock, Crown, IdCard, MapPinned, Phone, ScrollText, Search, Send, Settings2, ShieldCheck, Trash2, UserCheck, X, CalendarClock } from 'lucide-react'
import { api, qs } from '../api'
import { useAuth } from '../auth'
import { Empty, Pager, Spinner, useDebounced, useToast } from '../ui'
import { dt } from '../fmt'
import { DeleteModal, GuestTerm, UserForm, hue, initials, isTuman } from './Users'
import { DevCell, KindChips, KindTag, label } from './Audit'
import SignBox from './ZvSign'
import { PermLog } from './Positions'

const TABS = [{ k: 'umumiy', t: "Umumiy ma'lumot", icon: IdCard }, { k: 'sozlamalar', t: 'Sozlamalar', icon: Settings2 }, { k: 'jurnal', t: 'Harakatlar jurnali', icon: ScrollText }, { k: 'ruxsat', t: 'Ruxsatlar jurnali', icon: History }]

function Overview({ u, catalog, roles, dnames }) {
  const groups = useMemo(() => {
    const g = {}
    catalog.forEach((p) => { if (u.perms.includes(p.code)) (g[p.group] ||= []).push(p) })
    return g
  }, [u, catalog])
  return (
    <div className="ud-grid">
      <div className="card pad ud-box">
        <h4><IdCard size={16} />Aloqa va kirish</h4>
        <dl className="ud-dl">
          <dt><IdCard size={14} />Tabel raqami</dt><dd>{u.tabel || <em className="mut">kiritilmagan</em>}</dd>
          <dt><Phone size={14} />Telefon</dt><dd>{u.phone || <em className="mut">kiritilmagan</em>}</dd>
          <dt><Send size={14} />Telegram chat ID</dt><dd>{u.chat_id ? <span className="mono">{u.chat_id}</span> : <em className="mut">ulanmagan</em>}</dd>
          <dt><Clock size={14} />Oxirgi kirish</dt><dd>{u.last_login ? dt(u.last_login) : <em className="mut">hali kirmagan</em>}</dd>
          <dt><ShieldCheck size={14} />Lavozim</dt><dd>{u.is_super ? 'Sadmin' : u.role === 'admin' ? roles.admin?.title : u.position_name || roles[u.role]?.title || u.role}</dd>
        </dl>
      </div>
      <div className="card pad ud-box">
        <h4><MapPinned size={16} />Tumanlar</h4>
        {u.is_super || !isTuman(u.role) ? <p className="mut">Cheklov yo'q — barcha tumanlar.</p>
          : u.district_mode === 'all' ? <p><b>Barcha tumanlar</b></p>
          : u.districts.length === 0 ? <p className="mut">Tuman biriktirilmagan — hech narsa ko'rinmaydi.</p>
          : <div className="tags">{u.districts.map((id) => <span key={id} className="tag green">{dnames[id] || `#${id}`}</span>)}</div>}
      </div>
      <div className="card pad ud-box ud-wide">
        <h4><ShieldCheck size={16} />Ruxsatlar <span className="perm-count">{u.is_super ? 'barchasi' : `${u.perms.length} ta`}</span></h4>
        {u.is_super ? <p className="mut">Sadmin cheklanmagan.</p> : u.perms.length === 0 ? <p className="mut">Ruxsat berilmagan — faqat bosh sahifa.</p>
          : Object.entries(groups).map(([g, ps]) => (
            <div key={g} className="ucg"><span className="ucg-t">{g}</span><div className="tags">{ps.map((p) => <span key={p.code} className="tag" title={p.desc}>{p.name}</span>)}</div></div>))}
        {!u.is_super && u.role !== 'admin' && <small className="hint">Ruxsatlar «{u.position_name || roles[u.role]?.title}» lavozimidan keladi{u.perm_add.length + u.perm_del.length > 0 ? ' va alohida istisno qo\'shilgan' : ''}.</small>}
        {!u.is_super && (u.perm_add.length > 0 || u.perm_del.length > 0) && <div className="ud-ex">
          {u.perm_add.length > 0 && <div className="ucg"><span className="ucg-t">+ Alohida qo'shilgan</span><div className="tags">{u.perm_add.map((c) => <span key={c} className="tag green">{catalog.find((p) => p.code === c)?.name || c}</span>)}</div></div>}
          {u.perm_del.length > 0 && <div className="ucg"><span className="ucg-t">− Alohida olib tashlangan</span><div className="tags">{u.perm_del.map((c) => <span key={c} className="tag red">{catalog.find((p) => p.code === c)?.name || c}</span>)}</div></div>}</div>}
      </div>
    </div>
  )
}

function Journal({ uid }) {
  const toast = useToast()
  const [f, setF] = useState({ q: '', action: '', date_from: '', date_to: '', kind: '' })
  const [page, setPage] = useState(1)
  const [d, setD] = useState(null)
  const q = useDebounced(f.q)
  const key = JSON.stringify({ ...f, q })
  useEffect(() => { setPage(1) }, [key])
  useEffect(() => {
    let alive = true
    api.get(`/users/${uid}/audit${qs({ page, size: 30, ...f, q })}`).then((r) => alive && setD(r)).catch((e) => toast(e.message, 'err'))
    return () => { alive = false }
  }, [uid, page, key])  
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const dirty = Object.values(f).some(Boolean)
  return (
    <>
      <KindChips value={f.kind} onChange={(k) => setF({ ...f, kind: k })} counts={d?.counts} />
      <div className="card aud-filters">
        <label className="aud-search"><Search size={16} /><input value={f.q} onChange={set('q')} placeholder="Qidirish: tafsilot, IP, amal…" /></label>
        <select value={f.action} onChange={set('action')} aria-label="Amal"><option value="">Barcha amallar</option>{(d?.actions || []).map((a) => <option key={a} value={a}>{label(a)}</option>)}</select>
        <input type="date" value={f.date_from} onChange={set('date_from')} aria-label="Sanadan" />
        <input type="date" value={f.date_to} onChange={set('date_to')} aria-label="Sanagacha" />
        {dirty && <button className="btn ghost" onClick={() => setF({ q: '', action: '', date_from: '', date_to: '', kind: '' })}><X size={15} />Tozalash</button>}
      </div>
      <div className="card tcard">
        {!d ? <Spinner /> : d.items.length === 0 ? <Empty icon={ScrollText}>{dirty ? 'Filtrga mos yozuv topilmadi' : "Bu xodim hali hech qanday amal bajarmagan"}</Empty> : (
          <div className="tbl-scroll"><table className="list">
            <thead><tr><th>Vaqt</th><th>Amal</th><th>Tafsilot</th><th>IP manzil</th><th>Qurilma</th></tr></thead>
            <tbody>{d.items.map((r) => <tr key={r.id}><td className="mut nowrap">{dt(r.created_at)}</td><td><KindTag r={r} /></td><td className="wrap">{r.detail}</td><td className="mono nowrap">{r.ip || '—'}</td><td><DevCell r={r} /></td></tr>)}</tbody>
          </table></div>)}
        {d && <div className="pager-wrap"><span className="mut">Jami: {d.total.toLocaleString('uz')}</span><Pager page={page} size={30} total={d.total} onPage={setPage} /></div>}
      </div>
    </>
  )
}

export default function UserDetail() {
  const { id } = useParams()
  const nav = useNavigate()
  const toast = useToast()
  const { boot, user: me } = useAuth()
  const [sp, setSp] = useSearchParams()
  const [u, setU] = useState(null)
  const [dnames, setDnames] = useState({})
  const [del, setDel] = useState(false)
  const t = TABS.some((x) => x.k === sp.get('t')) ? sp.get('t') : 'umumiy'
  const load = () => api.get(`/users/${id}`).then(setU).catch((e) => { toast(e.message, 'err'); nav('/xodimlar') })
  useEffect(() => { load() }, [id])  
  useEffect(() => { api.get('/districts').then((r) => setDnames(Object.fromEntries(r.items.map((d) => [d.id, d.name])))).catch(() => {}) }, [])
  const toggle = async () => { try { await api.patch(`/users/${u.id}`, { is_active: !u.is_active }); toast(u.is_active ? 'Bloklandi' : 'Faollashtirildi'); load() } catch (e) { toast(e.message, 'err') } }
  if (!u) return <Spinner />
  const roles = boot.roles || {}
  return (
    <div className="usr ud">
      <div className="card head-card ud-head">
        <button className="btn ghost sm" onClick={() => nav(u.is_super || u.role === 'admin' ? '/xodimlar' : u.role === 'rahbar' ? '/xodimlar?tab=rah' : u.role === 'bolim' ? '/xodimlar?tab=bol' : u.role === 'mehmon' ? '/xodimlar?tab=meh' : '/xodimlar?tab=tum')}><ArrowLeft size={16} />Xodimlar</button>
        <div className="uc-av lg" style={{ '--h': hue(u.username) }}>{initials(u)}</div>
        <div className="titles"><h2 className="ttl">{u.full_name || u.username}</h2>
          <p className="sub">{u.is_super && <Crown size={13} className="crown" />}@{u.username} · {u.is_super ? 'Sadmin' : u.role === 'admin' ? roles.admin?.title : u.position_name || roles[u.role]?.title || u.role}</p></div>
        {u.is_active ? <span className="tag green"><CheckCircle2 size={13} />Faol</span> : <span className="tag red"><Ban size={13} />Bloklangan</span>}
        {u.role === 'mehmon' && <GuestTerm u={u} />}
        <div className="spacer" />
        {u.role === 'mehmon' && me.is_super && <button className="btn ghost" onClick={() => setSp({ t: 'sozlamalar' }, { replace: true })}><CalendarClock size={16} />Muddatni uzaytirish</button>}
        {!u.is_super && u.id !== me.id && <>
          <button className="btn ghost" onClick={toggle}>{u.is_active ? <><Ban size={16} />Bloklash</> : <><UserCheck size={16} />Faollashtirish</>}</button>
          <button className="btn ghost del" onClick={() => setDel(true)}><Trash2 size={16} />O'chirish</button></>}
      </div>
      <div className="tabs" role="tablist">
        {TABS.map((x) => <button key={x.k} role="tab" aria-selected={x.k === t} className={`tab ${x.k === t ? 'on' : ''}`} onClick={() => setSp(x.k === 'umumiy' ? {} : { t: x.k }, { replace: true })}><x.icon size={18} /><span>{x.t}</span></button>)}
        <i className="tab-glow" style={{ '--i': TABS.findIndex((x) => x.k === t), '--n': TABS.length }} />
      </div>
      {t === 'umumiy' && <Overview u={u} catalog={boot.perms} roles={roles} dnames={dnames} />}
      {t === 'umumiy' && me.is_super && <div className="card pad ud-sign">
        <SignBox path={`/zayavka/sign/user/${u.id}`} title="Imzo (Zayavkalar — hisob varaq faktura uchun)"
          hint="SIM beruvchi xodim uchun majburiy: imzosiz SIM bera olmaydi va fakturani ocha olmaydi. PNG/JPG, 2 MB gacha — oq fon avtomatik olib tashlanadi." /></div>}
      {t === 'sozlamalar' && <div className="card pad"><UserForm u={u} catalog={boot.perms} presets={boot.presets || []} roles={roles} onSaved={load} /></div>}
      {t === 'jurnal' && <Journal uid={u.id} />}
      {t === 'ruxsat' && <PermLog url={`/users/${u.id}/permlog`} full={false} title="Xodimning ruxsatlar jurnali" />}
      {del && <DeleteModal u={u} onClose={() => setDel(false)} onDone={() => nav('/xodimlar')} />}
    </div>
  )
}
