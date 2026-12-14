import { useEffect, useState } from 'react'
import { Bot, Megaphone, Plus, PlugZap, Unplug, KeyRound, BookOpen, RefreshCw, ShieldAlert, Globe, Save } from 'lucide-react'
import { api } from '../api'
import { useAuth } from '../auth'
import { ChatTable, Confirm, Spinner, useToast } from '../ui'
import TgBotLink from '../TgBot'

// Telegram bot (token, sayt manzili) va kanal/guruhlar — «Xabar yuborish» bo'limidagi «Bot va guruh sozlamalari» tabi
export default function BotSettings() {
  const { user, can, reload } = useAuth()
  const toast = useToast()
  const [d, setD] = useState(null)
  const [token, setToken] = useState('')
  const [chat, setChat] = useState('')
  const [site, setSite] = useState('')
  const [busy, setBusy] = useState('')
  const [ask, setAsk] = useState(null)       // tasdiqlash oynasi: { title, text, ok, run }
  const load = () => api.get('/telegram').then((r) => { setD(r); setSite((s) => s || r.site_url || '') }).catch((e) => toast(e.message, 'err'))
  useEffect(() => { load(); const t = setInterval(load, 15000); return () => clearInterval(t) }, [])

  const run = async (name, fn, ok) => {
    setBusy(name)
    try { const r = await fn(); if (ok) toast(typeof ok === 'function' ? ok(r) : ok); await load(); reload(); return r }
    catch (e) { toast(e.message, 'err') } finally { setBusy('') }
  }
  const saveToken = () => run('token', () => api.put('/telegram/token', { token }), (r) => `Bot ulandi: @${r.bot_username}`).then(() => setToken(''))
  const saveSite = () => run('site', async () => { const r = await api.put('/telegram/site', { url: site }); setSite(r.site_url); return r }, 'Sayt manzili saqlandi')
  const addChat = () => run('chat', async () => { const r = await api.post('/telegram/chats', { chat }); setChat(''); if (r.warning) toast(r.warning, 'err'); return r }, (r) => `Qo'shildi: ${r.title}`)
  const delChat = (c) => setAsk({ title: 'Kanalni olib tashlash', text: `«${c.title}» ro'yxatdan olib tashlansinmi?`, ok: 'Olib tashlash', run: () => run('del' + c.id, () => api.del(`/telegram/chats/${c.id}`), "O'chirildi") })

  if (!d) return <Spinner />
  return (<>
        <div className="set-halves">
          <section className="card pad set-card">
            <h3><Bot size={20} />Telegram bot <span className="grow" /><TgBotLink label="Botga o'tish" /></h3>
            <div className={`bot-state ${d.configured ? 'ok' : 'off'}`}>
              {d.configured ? <><PlugZap size={20} /><div><b>@{d.bot_username}</b><small>{d.bot_name} • token: {d.token}</small></div></> : <><Unplug size={20} /><div><b>Bot ulanmagan</b><small>Token kiritib ulang</small></div></>}
              {d.configured && <span className={`tag ${d.poll_alive ? 'green' : 'amber'}`}>{d.poll_alive ? 'Bot javob bermoqda' : 'Worker kutilmoqda'}</span>}
            </div>
            {user.is_super ? (
              <>
                <label className="field"><span><KeyRound size={14} />Bot tokeni (@BotFather beradi)</span>
                  <input value={token} onChange={(e) => setToken(e.target.value)} placeholder="123456789:AA..." autoComplete="off" /></label>
                <div className="row-btns">
                  <button className="btn primary" disabled={!token.trim() || busy === 'token'} onClick={saveToken}><PlugZap size={16} />{d.configured ? 'Tokenni almashtirish' : 'Ulash'}</button>
                  {d.configured && <button className="btn ghost" onClick={() => setAsk({ title: 'Botni uzish', text: 'Bot uzilsinmi? Hisobot yuborish va parolni tiklash to\'xtaydi.', ok: 'Uzish', run: () => run('un', () => api.del('/telegram/token'), 'Bot uzildi') })}><Unplug size={16} />Uzish</button>}
                </div>
              </>) : <p className="hint">Tokenni faqat sadmin o'zgartira oladi.</p>}
            <div className="bot-site">
              <label className="field"><span><Globe size={14} />Sayt manzili (bot tugmalari uchun)</span>
                <div className="bot-site-row"><input value={site} onChange={(e) => setSite(e.target.value)} placeholder={d.site_default} disabled={!can('settings.manage')} />
                  {can('settings.manage') && <button className="btn" disabled={busy === 'site' || site.trim().replace(/\/$/, '') === d.site_url} onClick={saveSite}><Save size={15} />Saqlash</button>}</div>
                <small className="hint">Botdagi «🌐 Tizimga kirish» va «📝 Ro'yxatdan o'tish» tugmalari shu manzilni ochadi. Faqat https://.</small></label>
            </div>
            <div className="howto grow-fill"><BookOpen size={16} /><div>
              <b>Qanday ulanadi?</b>
              <ol>
                <li>Telegram'da <b>@BotFather</b> orqali bot yarating va tokenni shu yerga kiriting.</li>
                <li>Botni kerakli <b>kanal yoki guruhga admin</b> qilib qo'shing (kanalda «Xabar yuborish» huquqi bilan).</li>
                <li>Bot qo'shilgach kanal/guruh o'ng tomondagi ro'yxatda o'zi paydo bo'ladi. Paydo bo'lmasa, chat ID yoki <code>@nom</code> orqali qo'lda qo'shing.</li>
                <li>Xodimlar botda <b>/start</b> va «📱 Raqamni ulashish»ni bosadi — raqami profilidagi telefonga mos kelsa, hisobi botga o'zi bog'lanadi va parolni bot orqali tiklay oladi.</li>
              </ol></div></div>
          </section>

          <section className="card pad set-card">
            <h3><Megaphone size={20} />Kanal va guruhlar <span className="grow" /><button className="icon-btn" title="Yangilash" onClick={() => api.post('/telegram/chats/refresh').then(() => { load(); toast("A'zolar soni yangilandi") }).catch((e) => toast(e.message, 'err'))}><RefreshCw size={16} /></button></h3>
            {d.chats.length === 0 ? <div className="empty sm grow-fill"><Megaphone size={32} /><div>Hali kanal yoki guruh yo'q</div><small>Botni kanalga admin qilib qo'shing — u shu yerda paydo bo'ladi</small></div> : (
              <ChatTable full chats={d.chats} canDel={can('settings.manage')} onDel={delChat} />)}
            {d.configured && can('settings.manage') && (
              <div className="add-chat">
                <input value={chat} onChange={(e) => setChat(e.target.value)} placeholder="@kanal_nomi yoki -100123456789" onKeyDown={(e) => e.key === 'Enter' && chat.trim() && addChat()} />
                <button className="btn primary" disabled={!chat.trim() || busy === 'chat'} onClick={addChat}><Plus size={16} />Qo'shish</button>
              </div>)}
            {!d.configured && <p className="hint warn-hint"><ShieldAlert size={14} /> Avval botni ulang.</p>}
          </section>
        </div>
      {ask && <Confirm title={ask.title} ok={ask.ok} danger onOk={() => { const r = ask.run; setAsk(null); r() }} onCancel={() => setAsk(null)}>{ask.text}</Confirm>}
  </>)
}
