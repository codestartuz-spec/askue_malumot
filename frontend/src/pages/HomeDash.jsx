import React from 'react'
import { api, qs } from '../api'
import { buildSlides } from './homeSlides'

// Bosh sahifa dashboardi (v21): R-Dinamika (viloyatlar) va Qashqadaryo Dinamika (tumanlar) PDF'lari bo'yicha
// 7 jadval va 72 ko'rsatkich. Tizimga kirgan har bir foydalanuvchi ko'radi (GET /api/rdash/home).
// Bloklar ekranga kirganda paydo bo'ladi (IntersectionObserver), raqamlar sanaladi, grafiklar chiziladi;
// grafik nuqtalari ustiga sichqoncha borganda shu sanadagi qiymatlar chiqadi.
// v21d: pastki o'ng burchakda to'liq ekran tugmasi (monitorga qo'yish uchun, F tugmasi ham) va «PDF slaydlar» yuklab olish.

const IC = {
  radio: 'M4.9 19.1C1 15.2 1 8.8 4.9 4.9M7.8 16.2c-2.3-2.3-2.3-6.1 0-8.5M16.2 7.8c2.3 2.3 2.3 6.1 0 8.5M19.1 4.9C23 8.8 23 15.1 19.1 19M10 12a2 2 0 1 0 4 0a2 2 0 1 0-4 0',
  wifi: 'M2 2l20 20M8.5 16.5a5 5 0 0 1 7 0M5 13a10 10 0 0 1 5.2-2.7M19 13a10 10 0 0 0-2.2-1.4M2 8.8a15 15 0 0 1 4.2-2.6M22 8.8a15 15 0 0 0-11.3-3.8M12 20h.01',
  plug: 'M19 5l3-3M2 22l3-3M6.3 20.3a2.4 2.4 0 0 0 3.4 0L12 18l-6-6-2.3 2.3a2.4 2.4 0 0 0 0 3.4zM7.5 13.5L10 11M10.5 16.5L13 14M12 6l6 6 2.3-2.3a2.4 2.4 0 0 0 0-3.4l-2.6-2.6a2.4 2.4 0 0 0-3.4 0z',
  scale: 'M16 16l3-8 3 8c-.9.7-1.9 1-3 1s-2.1-.3-3-1zM2 16l3-8 3 8c-.9.7-1.9 1-3 1s-2.1-.3-3-1zM7 21h10M12 3v18M3 7h2c2 0 5-1 7-2 2 1 5 2 7 2h2',
  gauge: 'M12 14l4-4M3.3 19a10 10 0 1 1 17.3 0',
  warn: 'M10.3 3.9L1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0zM12 9v4M12 17h.01',
  bill: 'M4 2v20l2-1 2 1 2-1 2 1 2-1 2 1 2-1 2 1V2l-2 1-2-1-2 1-2-1-2 1-2-1-2 1zM16 8h-6a2 2 0 1 0 0 4h4a2 2 0 1 1 0 4H8M12 17.5v-11',
  globe: 'M12 2a10 10 0 1 0 0 20a10 10 0 1 0 0-20M2 12h20M12 2a15 15 0 0 1 0 20M12 2a15 15 0 0 0 0 20',
  pin: 'M12 22s7-6.2 7-12a7 7 0 1 0-14 0c0 5.8 7 12 7 12zM12 7a3 3 0 1 0 0 6a3 3 0 1 0 0-6',
  file: 'M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6M8 13h8M8 17h5',
  cpu: 'M9 2v2M15 2v2M9 20v2M15 20v2M2 9h2M2 15h2M20 9h2M20 15h2M6 4h12a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2zM9 9h6v6H9z',
  db: 'M4 5c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zM4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3',
  chart: 'M3 3v18h18M7 16l4-5 4 3 5-7'
};
const TABS = {
  r: { l: 'R-Dinamika', sub: "Respublika · viloyatlar kesimida", ic: IC.globe, jami: 'Respublika (jami)', cmp: 'Respublika', unit: 'HETK', unitTitle: 'HETK', mine: 4, regLabel: 'HETK', src: 'R-Dynamic PDF',
    heatTitle: 'HETK lar issiqlik xaritasi', heatNote: '★ — Qashqadaryo HETK' },
  q: { l: 'Qashqadaryo Dinamika', sub: "Qashqadaryo · tumanlar kesimida", ic: IC.pin, jami: 'Qashqadaryo (jami)', cmp: 'Qashqadaryo jami', unit: 'tuman', unitTitle: 'Tuman', mine: -1, regLabel: 'Tuman', src: 'Dinamika PDF',
    heatTitle: 'Tumanlar issiqlik xaritasi', heatNote: 'Qashqadaryo viloyati tumanlari' }
};
const SEC = [
  { n: 1, no: 1, short: 'Konsentratorlar', t: 'Konsentratorlar holati', c: '#60a5fa', ic: IC.radio, sub: "Dasturdagi va CAS ga yuklangan TP lar, online/offline holati va obxod olish darajasi",
    L: ['Dasturda mavjud TP', 'CAS ga yuklangan', 'Online', 'Offline', '3 kundan ortiq offline', 'Obxod 0%', 'Obxod 1–30%', 'Obxod 30–50%', 'Obxod 50–80%', 'Obxod 80–100%', "Iste'molchi biriktirilmagan"],
    dir: [0, 1, 1, -1, -1, -1, -1, -1, -1, 1, -1], P: [], sel: 2,
    key: { l: 'Online konsentratorlar', cnt: (r) => r[2], f: (r) => r[2] / (r[2] + r[3]) * 100, ring: (v) => v, dir: 1, d: 2 },
    vis: [{ k: 'bars', title: 'Dastur → CAS → Online', it: [0, 1, 2], c: ['#3b82f6', '#60a5fa', '#34d399'], base: 0 },
      { k: 'stack', title: 'Obxod olish darajasi (online TP)', it: [5, 6, 7, 8, 9], c: ['#f43f5e', '#fb923c', '#fbbf24', '#38bdf8', '#34d399'] }] },
  { n: 2, no: 2, short: 'Aloqadan chiqib ketgan', t: 'Aloqadan chiqib ketgan hisoblagichlar', c: '#f87171', ic: IC.wifi, sub: "Aloqadan chiqib ketganlar: iste'molchi turi, muddati va Billingdagi otkl. status",
    L: ['Aloqaga chiqqan', 'Aloqadan chiqib ketgan — jami', 'Aloqadan chiqib ketganlar, %', 'Aholi', 'Ulgurji', 'Balans', '7–30 kun', '1–3 oy', '3 oydan ortiq', 'Billingda otkl. status'],
    dir: [1, -1, -1, -1, -1, -1, -1, -1, -1, -1], P: [2], sel: 1,
    key: { l: 'Aloqadan chiqib ketgan hisoblagichlar', cnt: (r) => r[1], f: (r) => r[2], ring: (v) => 100 - v * 10, dir: -1 },
    vis: [{ k: 'donut', title: "Iste'molchi turi bo'yicha", it: [3, 4, 5], c: ['#38bdf8', '#a78bfa', '#2dd4bf'] },
      { k: 'stack', title: "Aloqasiz qolish muddati", it: [6, 7, 8], c: ['#fbbf24', '#fb923c', '#f43f5e'] }] },
  { n: 3, no: 3, short: 'Tarmoqdan uzilgan', t: 'Tarmoqdan uzilgan hisoblagichlar', c: '#fbbf24', ic: IC.plug, sub: "Uzilganlik muddati va to'g'ridan-to'g'ri ulanish (peremichka)",
    L: ['Aloqaga chiqqan', 'Tarmoqdan uzilgan — jami', 'Tarmoqdan uzilganlar, %', '4–7 kun', '7–30 kun', '30 kundan ortiq', 'Peremichka'],
    dir: [1, -1, -1, -1, -1, -1, -1], P: [2], sel: 1,
    key: { l: 'Tarmoqdan uzilgan hisoblagichlar', cnt: (r) => r[1], f: (r) => r[2], ring: (v) => 100 - v * 10, dir: -1 },
    vis: [{ k: 'stack', title: 'Uzilganlik muddati', it: [3, 4, 5], c: ['#fde047', '#fb923c', '#f43f5e'] },
      { k: 'bars', title: 'Uzilganlar va peremichka', it: [1, 5, 6], c: ['#fbbf24', '#f43f5e', '#a78bfa'] }] },
  { n: 4, no: 4, short: 'Balans va yuklama', t: 'Balans hisoblagichlar va TP yuklamasi', c: '#a78bfa', ic: IC.scale, sub: 'Balans hisoblagichlar obxodi, muammoli transformatorlar turlari va yuklama',
    L: ['Loyiha doirasida', 'CAS ga yuklangan', 'Bir marta obxod olgan', 'Umuman obxod olmagan', '3 kundan ortiq obxodsiz', 'Muammoli transformatorlar', 'Quvvati kiritilmagan', "TT noto'g'ri / nominal xato", 'Sxema xato yoki cos=0', 'Balans aloqaga chiqmagan', 'TP yuklamasi 0%', 'TP yuklamasi 150%'],
    dir: [0, 1, 1, -1, -1, -1, -1, -1, -1, -1, -1, -1], P: [], sel: 5,
    key: { l: 'Muammoli transformatorlar', cnt: (r) => r[5], f: (r) => r[5] / r[1] * 100, ring: (v) => 100 - v * 10, dir: -1 },
    vis: [{ k: 'bars', title: 'Loyiha → CAS → obxod olgan', it: [0, 1, 2], c: ['#7c3aed', '#a78bfa', '#34d399'], base: 0 },
      { k: 'bars', title: 'Muammo turlari va yuklama', it: [6, 7, 8, 9, 10, 11], c: ['#38bdf8', '#fbbf24', '#f43f5e', '#a78bfa', '#94a3b8', '#e879f9'] }] },
  { n: 6, no: 5, short: '48 soat obxod', t: '48 soat ichida obxod bergan hisoblagichlar', c: '#34d399', ic: IC.gauge, sub: "Jami va iste'molchi turlari bo'yicha 48 soatlik obxod",
    L: ['Jami hisoblagichlar', 'Obxod olgan', 'Jami: obxod ulushi', 'Aholi — jami', 'Aholi — obxod olgan', 'Aholi: ulush', 'Ulgurji — jami', 'Ulgurji — obxod olgan', 'Ulgurji: ulush', 'Balans — jami', 'Balans — obxod olgan', 'Balans: ulush'],
    dir: [0, 1, 1, 0, 1, 1, 0, 1, 1, 0, 1, 1], P: [2, 5, 8, 11], sel: 2,
    key: { l: '48 soatda obxod', cnt: (r) => r[1], f: (r) => r[2], ring: (v) => v, dir: 1 },
    vis: [{ k: 'gauge', title: "Obxod ulushi: iste'molchi turi bo'yicha", it: [2, 5, 8, 11], ln: ['Jami', 'Aholi', 'Ulgurji', 'Balans'], tot: [0, 3, 6, 9], c: ['#60a5fa', '#34d399', '#fbbf24', '#a78bfa'] },
      { k: 'stack', title: 'Obxod olmaganlar tarkibi', diff: [[3, 4], [6, 7], [9, 10]], ln: ['Aholi', 'Ulgurji', 'Balans'], c: ['#38bdf8', '#fbbf24', '#a78bfa'] }] },
  { n: 7, no: 6, short: 'Balans tafovuti', t: "Balans va iste'molchi hisoblagichlari tafovuti", c: '#f472b6', ic: IC.warn, sub: "Balans hisoblagich o'rnatilgan TP larda tafovut guruhlari",
    L: ['Dasturdagi TP', 'Shundan rezervda', "Balans hisoblagichli TP", 'Manfiy tafovut', 'Tafovut 0%', 'Tafovut 1–10%', 'Tafovut 10–20%', 'Tafovut 20–50%', 'Tafovut 50–100%'],
    dir: [0, 0, 1, -1, -1, 1, 1, -1, -1], P: [], sel: 3,
    key: { l: "Tafovut me'yorda (1–20%)", cnt: (r) => r[5] + r[6], f: (r) => (r[5] + r[6]) / r[2] * 100, ring: (v) => v * 2, dir: 1 },
    vis: [{ k: 'cols', title: "Tafovut guruhlari (TP soni)", it: [3, 4, 5, 6, 7, 8], ln: ['Manfiy', '0%', '1–10%', '10–20%', '20–50%', '50–100%'], c: ['#a78bfa', '#94a3b8', '#34d399', '#38bdf8', '#fbbf24', '#f43f5e'] },
      { k: 'bars', title: "TP lar qamrovi", it: [0, 2], c: ['#f472b6', '#34d399'], base: 0 }] },
  { n: 8, no: 7, short: 'Billing va CAS', t: 'Billing va CAS dasturlaridagi tafovutlar', c: '#22d3ee', ic: IC.bill, sub: 'Billing va CAS orasidagi mos kelmasliklar va dublikatlar',
    L: ['Billing bilan almashmaydigan', 'Hisob raqami mos emas', "Iste'molchi turi mos emas", "CAS da mavjud emas", "ASKUE ga mos emas", 'Shundan aholi', 'Shundan ulgurji', 'Dublikat hisoblagichlar', "CAS da bor, Billingda yo'q", 'Shundan 3 kunda obxod', 'Shundan 30 kunda obxod'],
    dir: [-1, -1, -1, -1, -1, -1, -1, -1, -1, 1, 1], P: [], sel: 0,
    key: { l: 'Billing bilan almashmaydigan', cnt: (r) => r[0], f: (r, A) => r[0] / A[6][0] * 100, ring: (v) => 100 - v * 100, dir: -1, d: 2 },
    vis: [{ k: 'bars', title: 'Mos kelmasliklar', it: [0, 1, 2, 3, 7, 8], c: ['#f43f5e', '#fbbf24', '#38bdf8', '#a78bfa', '#94a3b8', '#22d3ee'] },
      { k: 'donut', title: "ASKUE ga mos bo'lmaganlar", it: [5, 6], c: ['#38bdf8', '#fbbf24'] }] }
];
const PERS = [{ id: 'd7', l: '7 kun', D: 7, st: 1, lab: '7 kunda' }, { id: 'd30', l: '30 kun', D: 30, st: 1, lab: '30 kunda' }, { id: 'm12', l: '12 oy', D: 12, st: 30, lab: '12 oyda' }];
const MON = ['Yan', 'Fev', 'Mar', 'Apr', 'May', 'Iyn', 'Iyl', 'Avg', 'Sen', 'Okt', 'Noy', 'Dek'];
const BLOCKS = ['hero', 'rings', 'alerts', 'heat', 'flow'].concat(SEC.map((q) => 't' + q.n));
const nf = (v) => (isFinite(v) ? Math.round(v).toLocaleString('ru-RU').replace(/\u00a0/g, ' ') : '—');
const fin = (a) => a.filter((x) => isFinite(x));
const minF = (a) => { const f = fin(a); return f.length ? Math.min(...f) : 0; };
const maxF = (a) => { const f = fin(a); return f.length ? Math.max(...f) : 0; };
const dmy = (iso) => (iso ? iso.slice(0, 10).split('-').reverse().join('.') : '—');
const calm = () => typeof window !== 'undefined' && !!window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const KIND = { r: 'nation', q: 'republic' };
const pf = (v, d) => (isFinite(v) ? v.toFixed(d == null ? 1 : d) + '%' : '—');
const short = (s) => s.replace(' shahar ETK', ' sh.').replace(' HETK', '');
const GOOD = '#34d399', BAD = '#fb7185', NEU = '#94a3b8';
const dcol = (d, dir) => (!dir || !isFinite(d) || Math.abs(d) < 1e-9 ? NEU : d * dir > 0 ? GOOD : BAD);
const dash = (pct, r) => { const C = 2 * Math.PI * (r || 42); const p = Math.max(0, Math.min(100, pct)); return (C * p / 100).toFixed(1) + ' ' + C.toFixed(1); };
const fsEl = () => document.fullscreenElement || document.webkitFullscreenElement || null;
const fsExit = () => { const f = document.exitFullscreen || document.webkitExitFullscreen; try { const r = f && f.call(document); if (r && r.catch) r.catch(() => {}); } catch { /* */ } };
const FS_OK = () => typeof document !== 'undefined' && !!(document.fullscreenEnabled || document.webkitFullscreenEnabled);
const IC_MAX = 'M8 3H5a2 2 0 0 0-2 2v3M21 8V5a2 2 0 0 0-2-2h-3M16 21h3a2 2 0 0 0 2-2v-3M3 16v3a2 2 0 0 0 2 2h3';
const IC_MIN = 'M8 3v3a2 2 0 0 1-2 2H3M21 8h-3a2 2 0 0 1-2-2V3M16 21v-3a2 2 0 0 1 2-2h3M3 16h3a2 2 0 0 1 2 2v3';
const IC_PDF = 'M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6M12 18v-6M9 15l3 3 3-3';
const sgn = (d, txt) => (!isFinite(d) ? '' : (d >= 0 ? '▲ +' : '▼ ') + txt);

export default class HomeDash extends React.Component {
  constructor(props) { super(props); this.state = { hov: null, tab: 'q', want: { r: '', q: '' }, per: 'd7', sel: {}, armed: false, seen: {}, tp: {}, data: { r: null, q: null }, busy: false, err: '', fs: false, pdf: null, p5: null }; this.cache = {}; this.starts = {}; this.seq = 0; }
  componentDidMount() {
    this.mq = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : null;
    this.onMq = () => this.setup();
    if (this.mq && this.mq.addEventListener) this.mq.addEventListener('change', this.onMq);
    this.setup();
    this.load('q');
    api.get('/rdash/p5').then((p5) => { if (!this.dead) this.setState({ p5 }); }).catch(() => {});   // v22b: umuman aloqaga chiqmagan (PDF 5-bet)
    this.onFs = () => { const on = !!fsEl(); this.setState({ fs: on }); if (!on && this.wrap) this.wrap.scrollTop = 0; };
    document.addEventListener('fullscreenchange', this.onFs); document.addEventListener('webkitfullscreenchange', this.onFs);
    this.onKey = (e) => {
      if (e.ctrlKey || e.metaKey || e.altKey || (e.key !== 'f' && e.key !== 'F')) return;
      const t = e.target, tag = t && t.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || (t && t.isContentEditable)) return;
      e.preventDefault(); this.toggleFs();
    };
    document.addEventListener('keydown', this.onKey);
  }
  componentWillUnmount() { this.dead = true; document.removeEventListener('fullscreenchange', this.onFs); document.removeEventListener('webkitfullscreenchange', this.onFs); document.removeEventListener('keydown', this.onKey); if (fsEl() && fsEl() === this.wrap) fsExit(); cancelAnimationFrame(this.raf); if (this.io) this.io.disconnect(); if (this.mq && this.mq.removeEventListener) this.mq.removeEventListener('change', this.onMq); }
  setup() {
    cancelAnimationFrame(this.raf); if (this.io) this.io.disconnect(); this.starts = {};
    const still = (this.mq && this.mq.matches) || typeof IntersectionObserver === 'undefined';
    if (still) { this.setState({ armed: false, seen: {}, tp: {} }); return; }
    this.io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) this.reveal(e.target.getAttribute('data-rv')); }), { threshold: 0.06, rootMargin: '0px 0px -6% 0px' });
    this.pend = {}; this.setState({ armed: true, seen: {}, tp: {} }, () => setTimeout(() => this.observe(), 30));
  }
  observe() { if (!this.io) return; this.io.disconnect(); document.querySelectorAll('.hd-root [data-rv]').forEach((el) => this.io.observe(el)); }
  reveal(id) { if (!id || this.state.seen[id] || (this.pend && this.pend[id])) return; this.pend = Object.assign({}, this.pend, { [id]: true }); this.setState((st) => ({ seen: Object.assign({}, st.seen, { [id]: true }) }), () => { delete this.pend[id]; }); this.start([id]); }
  start(ids) {
    const now = performance.now(); ids.forEach((id) => { this.starts[id] = now; });
    cancelAnimationFrame(this.raf);
    const tick = (t) => {
      const upd = {}; let live = false;
      Object.keys(this.starts).forEach((id) => { const p = Math.min(1, (t - this.starts[id]) / 1300); upd[id] = 1 - Math.pow(1 - p, 3); if (p < 1) live = true; else delete this.starts[id]; });
      this.setState((st) => ({ tp: Object.assign({}, st.tp, upd) })); if (live) this.raf = requestAnimationFrame(tick);
    };
    this.raf = requestAnimationFrame(tick);
  }
  replay() { if (!this.state.armed) return; this.start(Object.keys(this.state.seen)); }
  T(id) { return this.state.armed ? (this.state.seen[id] ? (this.state.tp[id] == null ? 0 : this.state.tp[id]) : 0) : 1; }
  rvCls(id) { return this.state.armed && !this.state.seen[id] ? 'hd-rv wait' : 'hd-rv'; }
  load(tb) {
    const st = this.state, id = ++this.seq;
    this.setState({ busy: true, err: '' });
    api.get(`/rdash/home${qs({ kind: KIND[tb], per: st.per, region: st.want[tb] || '' })}`).then((d) => {
      if (this.dead || id !== this.seq) return;
      this.cache = {};
      this.setState((s) => ({ data: Object.assign({}, s.data, { [tb]: d }), busy: false, hov: null }), () => { setTimeout(() => this.observe(), 30); this.replay(); });
    }).catch((e) => { if (!this.dead && id === this.seq) this.setState({ busy: false, err: e.message || 'Xatolik' }); });
  }
  // Hudud qatori: tanlangan hudud (vaqt qatori), jami (vaqt qatori) yoki boshqa hudud (faqat oxirgi sana — reyting)
  row(tb, reg, n, s) {
    const k = tb + reg + '|' + n + '|' + s;
    if (this.cache[k]) return this.cache[k];
    const d = this.state.data[tb], sec = SEC.find((q) => q.n === n), K = sec.L.length, D = d.points.length;
    const cell = (v, p, c) => { const x = v && v[c] != null ? v[c] : p && p[c] != null ? p[c] : null; return x == null ? NaN : +x; };
    let v = null, p = null;
    const pick = (pages) => { const pg = pages && pages[n]; if (pg) { v = pg.v[D - 1 - s]; p = pg.p[D - 1 - s]; } };
    if (reg === this.curReg) pick(d.reg);
    else if (reg < 0) pick(d.jam);
    else { const nm = this.NM[reg]; const r = ((d.rank || {})[n] || []).find((x) => x.name === nm); if (r && !s) { v = r.v; p = r.p; } }
    const r = []; for (let c = 0; c < K; c++) r.push(cell(v, p, c));
    this.cache[k] = r; return r;
  }
  all(tb, reg, s) { const A = {}; SEC.forEach((q) => { A[q.n] = this.row(tb, reg, q.n, s); }); return A; }
  keyv(q, A) { return q.key.f(A[q.n], A); }
  label(s, P) {
    const pts = this.state.data[this.state.tab].points, q = pts[pts.length - 1 - s];
    if (!q) return '';
    if (P.st === 30) { const [y, m] = q.date.split('-'); return MON[+m - 1] + " '" + y.slice(2); }
    return q.label;
  }
  path(vals, w, h, pad, lo, hi) {
    const n = vals.length, sp = hi - lo || 1;
    const pts = vals.map((v, i) => [pad + (w - 2 * pad) * (n === 1 ? 1 : i / (n - 1)), h - pad - (h - 2 * pad) * (((isFinite(v) ? v : lo) - lo) / sp)]);
    const line = pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join(' ');
    return { line, pts, area: line + ' L' + pts[n - 1][0].toFixed(1) + ' ' + h + ' L' + pts[0][0].toFixed(1) + ' ' + h + ' Z', last: pts[n - 1] };
  }
  dots(pts, max) { const step = Math.max(1, Math.ceil(pts.length / (max || 12))); return pts.filter((p, i) => i % step === 0 || i === pts.length - 1).map((p) => ({ x: p[0].toFixed(1), y: p[1].toFixed(1) })); }
  renderVals() {
    const st = this.state, tb = st.tab, TB = TABS[tb], DS = st.data[tb], NM = DS.regions.slice(1), NR = NM.length;
    const reg = DS.region === 'Jami' ? -1 : NM.indexOf(DS.region), P = PERS.find((p) => p.id === DS.per) || PERS[0], D = DS.points.length;
    this.NM = NM; this.curReg = reg;
    const MINE = tb === 'r' ? NM.findIndex((x) => /qashqadaryo/i.test(x)) : -1;
    const A0 = this.all(tb, reg, 0), A1 = this.all(tb, reg, D - 1), J0 = this.all(tb, -1, 0);
    const RA = NM.map((_, i) => this.all(tb, i, 0));
    const hist = (n, c, r) => { const out = []; for (let s = D - 1; s >= 0; s--) out.push(this.row(tb, r, n, s)[c]); return out; };
    const rankOf = (vals, i, dir) => { const v = vals[i]; return 1 + vals.filter((x) => (dir > 0 ? x > v : x < v)).length; };
    const regionName = reg < 0 ? TB.jami : NM[reg];
    const lbl = (k) => this.label(D - 1 - Math.round(k * (D - 1) / 3), P);

    const th = this.T('hero');
    const g0 = A0[6][2], g1 = A1[6][2], gAll = RA.map((A) => A[6][2]);
    const grade = g0 >= 95 ? ["A'lo", GOOD] : g0 >= 90 ? ['Yaxshi', '#7dd3fc'] : g0 >= 85 ? ["O'rtacha", '#fbbf24'] : ['Past', BAD];
    const hero = { cls: this.rvCls('hero'), score: pf(g0 * th), dash: dash(g0 * th, 40), grade: grade[0], gc: grade[1], cnt: nf(A0[6][1] * th) + ' / ' + nf(A0[6][0]),
      delta: sgn(g0 - g1, Math.abs(g0 - g1).toFixed(1) + '% · ' + P.lab), dc: dcol(g0 - g1, 1),
      rank: reg < 0 ? NR + ' ta ' + TB.unit + ' bo\'yicha jami' : NR + ' ta ' + TB.unit + ' ichida ' + rankOf(gAll, reg, 1) + '-o\'rin' };
    const L4 = [[], [], [], []];
    for (let s = D - 1; s >= 0; s--) { const r6 = this.row(tb, reg, 6, s); L4[0].push(r6[2]); L4[1].push(r6[5]); L4[2].push(r6[8]); L4[3].push(r6[11]); }
    const own = (vals, top, bot) => { const mn = minF(vals), mx = maxF(vals), sp = mx - mn || 1; return this.path(vals.map((v) => (v - mn) / sp), 600, 220, 20, -bot, 1 + top); };
    const PL = [own(L4[0], 0.25, 0.25), own(L4[1], 0.1, 0.55), own(L4[2], 0.55, 0.1), own(L4[3], 0.4, 0.4)], lastv = (v) => pf(v[v.length - 1]);
    const HC = ['#22d3ee', '#34d399', '#fbbf24', '#a78bfa'], HN = ['Jami', 'Aholi', 'Ulgurji', 'Balans'];
    const hv = this.hover('hero', 220, P, D, HN.map((n, k) => ({ n, c: HC[k], vals: L4[k], pts: PL[k].pts, fmt: (x) => pf(x), dfmt: (x) => (x >= 0 ? '+' : '') + x.toFixed(2) + '%', dir: 1 })));
    const hc = { hv, area: PL[0].area, l1: PL[0].line, l2: PL[1].line, l3: PL[2].line, l4: PL[3].line, pts: [].concat.apply([], PL.map((pp, k) => this.dots(pp.pts, 12).map((d) => Object.assign(d, { c: HC[k] })))), dcls: st.armed && !st.seen.hero ? '' : 'hd-draw', x0: lbl(0), x1: lbl(1), x2: lbl(2), x3: lbl(3), v1: lastv(L4[0]), v2: lastv(L4[1]), v3: lastv(L4[2]), v4: lastv(L4[3]) };
    const hd = (l, c, n, col, isP, dir) => { const v = A0[n][col], v1 = A1[n][col], dd = v - v1, hv = hist(n, col, reg).slice(-8); const mx = maxF(hv), mn = minF(hv);
      const nb = hv.length, mv = this.mini('hd' + n + '_' + col, nb, P, hv.map((x, i) => (i + 0.5) / nb * 100), () => [{ n: short(regionName), c, vals: hv, fmt: (x) => (isP ? pf(x) : nf(x)), dfmt: (x) => (x >= 0 ? '+' : '') + (isP ? x.toFixed(2) + '%' : nf(x)), dir }]);
      return { l, c, mv, v: isP ? pf(v * th) : nf(v * th), d: sgn(dd, (isP ? Math.abs(dd).toFixed(1) + '%' : nf(Math.abs(dd))) + ' · ' + P.lab), dc: dcol(dd, dir),
        bars: hv.map((x, i) => ({ enter: mv.zones[i].enter, op: mv.act < 0 || mv.act === i ? 1 : 0.4, sh: mv.act === i ? '0 0 12px ' + c : 'none', h: ((mx - mn ? 25 + 75 * (x - mn) / (mx - mn) : 60) * th).toFixed(0) + '%' })) }; };
    const heads = [hd('Jami hisoblagichlar', '#60a5fa', 6, 0, false, 0), hd('48 soatda obxod olgan', '#22d3ee', 6, 1, false, 1), hd('Online konsentratorlar', '#34d399', 1, 2, false, 1), hd('Aloqadan chiqib ketgan', '#f87171', 2, 1, false, -1)];
    // v22b: «Umuman aloqaga chiqmagan» (Dinamika PDF 5-beti) — faqat Qashqadaryo tabida, keng karta; sanalar 5-betli PDF'lar bo'yicha
    const P5 = tb === 'q' && st.p5 && st.p5.cur ? st.p5 : null;
    if (P5) {
      const rn = reg < 0 ? '' : NM[reg], pts = (P5.hist || []).map((h) => ({ d: h.d, v: rn ? (h.t || {})[rn] : h.nc })).filter((x) => x.v != null).slice(-12);
      if (pts.length) {
        const vals = pts.map((x) => x.v), mx = maxF(vals), mn = minF(vals), nb = vals.length, cur = vals[nb - 1], dd = nb > 1 ? cur - vals[nb - 2] : NaN;
        const mv = this.mini('hdp5', nb, P, vals.map((x, i) => (i + 0.5) / nb * 100), () => [{ n: short(regionName), c: '#f472b6', vals, fmt: nf, dfmt: (x) => (x >= 0 ? '+' : '') + nf(x), dir: -1 }]);
        if (mv.on) mv.date = dmy(pts[mv.act].d);
        const tot = P5.cur.chiqmagan || 0, share = rn ? (tot ? (cur / tot * 100).toFixed(2).replace('.', ',') + '% viloyatdan' : '') : (P5.cur.pct || '') + ' jami hisoblagichdan';
        heads.push({ l: 'Umuman aloqaga chiqmagan · ' + share, c: '#f472b6', mv, wide: true, v: nf(cur * th),
          d: sgn(dd, nf(Math.abs(dd)) + ' · ' + (nb > 1 ? dmy(pts[nb - 2].d).slice(0, 5) + ' ga nisbatan' : '')), dc: dcol(dd, -1),
          bars: vals.map((x, i) => ({ enter: mv.zones[i].enter, op: mv.act < 0 || mv.act === i ? 1 : 0.4, sh: mv.act === i ? '0 0 12px #f472b6' : 'none', h: ((mx - mn ? 25 + 75 * (x - mn) / (mx - mn) : 60) * th).toFixed(0) + '%' })) });
      }
    }

    const tr = this.T('rings');
    const rings = SEC.map((q) => { const v = this.keyv(q, A0), v1 = this.keyv(q, A1), dd = v - v1;
      return { n: q.n, c: q.c, l: q.key.l, cnt: nf(q.key.cnt(A0[q.n]) * tr) + ' ta', v: pf(v * tr, q.key.d), dash: dash(q.key.ring(v) * tr), d: sgn(dd, Math.abs(dd).toFixed(q.key.d || 1) + '%'), dc: dcol(dd, q.key.dir) }; });

    const moves = [];
    SEC.forEach((q) => q.L.forEach((l, c) => { const dir = q.dir[c]; if (!dir) return; const a = A0[q.n][c], b = A1[q.n][c]; const isP = q.P.includes(c);
      const rel = isP ? (a - b) / 10 : (a - b) / Math.max(Math.abs(b), 20); if (!isFinite(rel) || Math.abs(a - b) < (isP ? 0.05 : 3)) return;
      moves.push({ n: q.n, l, t: q.short + ' · ' + (isP ? pf(a) : nf(a)), sc: rel * dir, d: isP ? ((a - b >= 0 ? '+' : '') + (a - b).toFixed(1) + '%') : ((a - b >= 0 ? '+' : '') + (rel * 100).toFixed(1) + '%') }); }));
    moves.sort((x, y) => x.sc - y.sc);
    const worse = moves.filter((m) => m.sc < 0).slice(0, 4), better = moves.filter((m) => m.sc > 0).slice(-4).reverse();

    const HK = SEC.map((q) => ({ f: (A) => this.keyv(q, A), dir: q.key.dir, d: q.key.d }));
    const cols = HK.map((h) => RA.map((A) => h.f(A)));
    const heat = NM.map((nm, i) => {
      const o = { name: short(nm), no: 0, star: i === MINE ? '★' : '', fw: i === reg ? 800 : 500, bg: i === reg ? 'rgba(139,92,246,.3)' : 'transparent', pick: () => this.pickRegionName(nm) };
      HK.forEach((h, k) => { const rk = rankOf(cols[k], i, h.dir); const hue = Math.round(150 - (rk - 1) / (NR - 1) * 150);
        o['c' + (k + 1)] = { v: pf(cols[k][i], h.d), bg: isFinite(cols[k][i]) ? 'hsla(' + hue + ',72%,45%,' + (i === reg ? 0.8 : 0.42) + ')' : 'rgba(148,163,184,.16)' }; });
      o.ix = isFinite(cols[4][i]) ? cols[4][i] : -1e9; return o; }).sort((a, b) => b.ix - a.ix).map((o, k) => Object.assign(o, { no: k + 1 }));

    const secs = SEC.map((q) => {
      const id = 't' + q.n, t = this.T(id), fv = (v, isP, d) => (isP ? pf(v * t, d) : nf(v * t));
      const r0 = A0[q.n], r1 = A1[q.n], j0 = J0[q.n], sel = st.sel[q.n] == null ? q.sel : st.sel[q.n];
      const kv = this.keyv(q, A0), kv1 = this.keyv(q, A1), kd = kv - kv1;
      const key = { l: q.key.l, cnt: nf(q.key.cnt(r0) * t) + ' ta', v: pf(kv * t, q.key.d), dash: dash(q.key.ring(kv) * t), d: sgn(kd, Math.abs(kd).toFixed(q.key.d || 1) + '%'), dc: dcol(kd, q.key.dir),
        rank: reg < 0 ? '' : '· ' + rankOf(RA.map((A) => this.keyv(q, A)), reg, q.key.dir) + '/' + NR };
      const tiles = q.L.map((l, c) => {
        const isP = q.P.includes(c), a = r0[c], b = r1[c], dd = a - b, hv = hist(q.n, c, reg);
        let lo = minF(hv), hi = maxF(hv); if (hi - lo < 1e-9) { lo -= 1; hi += 1; }
        const p = this.path(hv, 100, 26, 2, lo, hi), on = sel === c, col = dcol(dd, q.dir[c]);
        const sub = reg < 0 ? '' : isP ? TB.cmp + ': ' + pf(j0[c]) : TB.cmp + 'dagi ulushi: ' + pf(j0[c] ? a / j0[c] * 100 : 0);
        const fm = (x) => (isP ? pf(x) : nf(x)), dfm = (x) => (x >= 0 ? '+' : '') + (isP ? x.toFixed(2) + '%' : nf(x));
        const mv0 = this.mini(id + '_' + c, hv.length, P, p.pts.map((pt) => pt[0]), () => { const sr = [{ n: short(regionName), c: col === NEU ? q.c : col, vals: hv, fmt: fm, dfmt: dfm, dir: q.dir[c] }];
          if (reg >= 0 && isP) sr.push({ n: TB.cmp, c: '#e2e8f0', vals: hist(q.n, c, -1), fmt: fm, dfmt: dfm, dir: q.dir[c] }); return sr; });
        if (mv0.on) mv0.top = (p.pts[mv0.act][1] / 26 * 100).toFixed(1) + '%';
        const mv = mv0;
        const nT = q.L.length, rem = nT % 3, sp6 = rem === 1 && c === nT - 1 ? 6 : rem === 2 && c >= nT - 2 ? 3 : 2;
        return { sp6, l, v: fv(a, isP), d: !isFinite(dd) ? '' : Math.abs(dd) < 1e-9 ? '0' : sgn(dd, isP ? Math.abs(dd).toFixed(1) + '%' : nf(Math.abs(dd))), dc: col, sp: p.line, area: p.area, sc: col === NEU ? q.c : col,
          mv, sub, on: on ? 'true' : 'false', cls: (on ? 'hd-tile on' : 'hd-tile') + ' s' + sp6, pick: () => this.pickTile(q.n, c) };
      });
      const isP = q.P.includes(sel), hv = hist(q.n, sel, reg), cv = reg >= 0 && isP ? hist(q.n, sel, -1) : null;
      const pool2 = cv ? hv.concat(cv) : hv;
      let lo = minF(pool2), hi = maxF(pool2); const padv = (hi - lo) * 0.15 || Math.abs(hi) * 0.05 || 1; lo -= padv; hi += padv;
      const pm = this.path(hv, 600, 190, 20, lo, hi), pc = cv ? this.path(cv, 600, 190, 20, lo, hi) : null;
      const f = (x) => (isP ? pf(x) : nf(x));
      const dfm = (x) => (x >= 0 ? '+' : '') + (isP ? x.toFixed(2) + '%' : nf(x));
      const ser = [{ n: short(regionName), c: q.c, vals: hv, pts: pm.pts, fmt: f, dfmt: dfm, dir: q.dir[sel] }];
      if (pc) ser.push({ n: TB.cmp, c: '#e2e8f0', vals: cv, pts: pc.pts, fmt: f, dfmt: dfm, dir: q.dir[sel] });
      const ch = { hv: this.hover(id, 190, P, D, ser), l: q.L[sel], line: pm.line, area: pm.area, cmp: pc ? pc.line : 'M0 0', pts: this.dots(pm.pts, 12).map((d) => Object.assign(d, { c: q.c })), dcls: st.armed && !st.seen[id] ? '' : 'hd-draw',
        x0: lbl(0), x1: lbl(1), x2: lbl(2), x3: lbl(3), min: f(minF(hv)), max: f(maxF(hv)), last: f(hv[hv.length - 1]),
        legend: (pc ? '━ ' + short(regionName) + '   ┅ ' + TB.cmp : regionName) + ' · kartochkani bosing — grafik almashadi' };
      const vis = q.vis.map((v) => {
        let items;
        const z = (x) => (isFinite(x) ? x : 0);
        if (v.diff) items = v.diff.map((pr, i) => ({ l: v.ln[i], raw: Math.max(0, z(r0[pr[0]] - r0[pr[1]])), c: v.c[i] }));
        else items = v.it.map((c, i) => ({ l: v.ln ? v.ln[i] : q.L[c], raw: z(r0[c]), c: v.c[i], tot: v.tot ? r0[v.tot[i]] : 0 }));
        const sum = items.reduce((a, x) => a + x.raw, 0) || 1, mx = maxF(items.map((x) => x.raw)) || 1;
        let acc = 0; const stops = [];
        items.forEach((x) => {
          const share = x.raw / sum * 100;
          if (v.k === 'gauge') { x.p = pf(x.raw * t); x.v = nf(x.tot) + ' ta'; x.dash = (125.66 * Math.min(100, x.raw) / 100 * t).toFixed(1) + ' 251.3'; }
          else { x.v = nf(x.raw * t); x.p = v.k === 'bars' ? (v.base != null ? pf(x.raw / (items[0].raw || 1) * 100) : '') : pf(share); }
          x.w = (v.k === 'stack' ? (x.raw > 0 ? Math.max(share, 0.8) : 0) : x.raw / mx * 100) * t + '%';
          stops.push(x.c + ' ' + (acc * t).toFixed(2) + '% ' + ((acc + share) * t).toFixed(2) + '%'); acc += share;
        });
        return { title: v.title, items, isBars: v.k === 'bars', isStack: v.k === 'stack', isDonut: v.k === 'donut', isGauge: v.k === 'gauge', isCols: v.k === 'cols',
          total: nf(sum * t), grad: 'conic-gradient(' + stops.join(', ') + ', rgba(99,102,241,.15) ' + (100 * t).toFixed(2) + '% 100%)' };
      });
      return { n: q.n, no: q.no, short: q.short, t: q.t, c: q.c, cbg: q.c + '26', ic: q.ic, sub: q.sub, cnt: q.L.length, cls: this.rvCls(id), key, tiles, ch, vis };
    });

    const tf = this.T('flow');
    const flow = [
      { l: TB.src, sub: 'Har kuni yuklanadi · 7 sahifa', ic: IC.file, c: '#60a5fa', glow: 'rgba(96,165,250,.18)', arrow: true },
      { l: 'Tahlil', sub: "PDF dan 7 jadval va 72 ko'rsatkich ajratiladi", ic: IC.cpu, c: '#a78bfa', glow: 'rgba(167,139,250,.18)', arrow: true },
      { l: "Ma'lumotlar bazasi", sub: nf(DS.uploaded * tf) + ' kunlik tarix saqlanadi', ic: IC.db, c: '#f472b6', glow: 'rgba(244,114,182,.16)', arrow: true },
      { l: 'Dashboard', sub: NR + ' ta ' + TB.unit + ' · jonli ko\'rinish', ic: IC.chart, c: '#34d399', glow: 'rgba(52,211,153,.16)', arrow: false }];
    const fstats = [{ l: 'Oxirgi yuklash', v: dmy(DS.last_date) }, { l: 'Yuklangan kunlar', v: nf(DS.uploaded * tf) }, { l: 'Jadvallar / ko\'rsatkichlar', v: '7 / 72' }, { l: 'Hududlar', v: NR + ' ta ' + TB.unit }];

    return {
      tabs: ['q', 'r'].map((k) => ({ l: TABS[k].l, sub: TABS[k].sub, ic: TABS[k].ic, sel: k === tb ? 'true' : 'false', cls: k === tb ? 'hd-tab on' : 'hd-tab', pick: () => this.pickTab(k) })),
      region: st.want[tb] || 'Jami', regionName, lastUp: dmy(DS.last_date), onJump: (e) => this.onJump(e), perLabel: P.lab, regLabel: TB.regLabel, unitTitle: TB.unitTitle, heatTitle: TB.heatTitle, heatNote: TB.heatNote,
      regionOpts: [{ v: 'Jami', l: TB.jami }].concat(NM.map((nm, i) => ({ v: nm, l: nm + (i === MINE ? ' ★' : '') }))),
      onRegion: (e) => this.pickRegionName(e.target.value),
      pers: PERS.map((p) => ({ l: p.l, cls: p.id === st.per ? 'hd-btn on' : 'hd-btn', pick: () => { if (p.id !== st.per) this.setState({ per: p.id }, () => this.load(tb)); } })),
      hero, hc, heads, rings, ringsCls: this.rvCls('rings'), worse, better, alertsCls: this.rvCls('alerts'), heat, heatCls: this.rvCls('heat'), secs, flow, fstats, flowCls: this.rvCls('flow')
    };
  }
  toggleFs() {
    if (!this.wrap || !FS_OK()) return;
    if (fsEl()) { fsExit(); return; }
    const el = this.wrap, go = el.requestFullscreen || el.webkitRequestFullscreen;
    try { const r = go.call(el); if (r && r.catch) r.catch(() => {}); } catch { /* brauzer ruxsat bermadi */ }
  }
  async exportPdf() {
    if (this.state.pdf || !this.wrap) return;
    const st = this.state, TB = TABS[st.tab], d = st.data[st.tab], P = PERS.find((p) => p.id === st.per) || PERS[0];
    const was = st.armed;
    cancelAnimationFrame(this.raf); this.starts = {};
    await new Promise((r) => this.setState({ pdf: { i: 0, n: 0 }, hov: null, armed: false }, r));        // barcha bloklar to'liq ko'rinsin
    await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 400))));
    const ids = [];
    try {
      const root = this.wrap.querySelector('.hd-root'), q = (id) => root.querySelector(`[data-rv="${id}"]`), lab = (el, x) => (el && el.getAttribute('aria-label')) || x;
      root.querySelectorAll('[data-rv]').forEach((el) => ids.push(el.getAttribute('data-rv')));
      const secs = Array.from(root.querySelectorAll('[data-rv^="t"]')).map((el) => ({ title: (el.querySelector('span') && /-jadval/.test(el.querySelector('span').textContent) ? el.querySelector('span').textContent.split('·')[0].trim() + ' · ' : '') + lab(el, ''), els: [el], wide: true }));
      const slides = [
        { title: 'Umumiy holat', els: [q('hero')] },
        { title: "Asosiy ko'rsatkichlar va o'zgarishlar", els: [q('rings'), q('alerts')] },
        { title: TB.heatTitle, els: [q('heat')] },
        ...secs,
        { title: "Ma'lumot oqimi", els: [q('flow')] },
      ].filter((s) => s.els.some(Boolean));
      const now = new Date(), two = (x) => String(x).padStart(2, '0');
      const made = `${two(now.getDate())}.${two(now.getMonth() + 1)}.${now.getFullYear()} ${two(now.getHours())}:${two(now.getMinutes())}`;
      const region = st.want[st.tab] || TB.jami;
      const meta = { title: 'Dinamika dashboardi', sub: TB.l, region, period: P.l, last: dmy(d && d.last_date), made, stamp: 'Ma\'lumot: ' + dmy(d && d.last_date) };
      const pdf = await buildSlides(slides, meta, (i, n) => { if (!this.dead) this.setState({ pdf: { i, n } }); }, this.wrap);
      const name = `Dashboard_${TB.l}_${region}_${(d && d.last_date ? d.last_date.slice(0, 10) : now.toISOString().slice(0, 10))}.pdf`.replace(/[\\/:*?"<>|()\s]+/g, '_').replace(/_+/g, '_');
      pdf.save(name);
      api.post('/audit/download', { name, path: '/' }).catch(() => {});
    } catch (e) {
      if (!this.dead) this.setState({ err: "PDF tayyorlab bo'lmadi: " + ((e && e.message) || 'xatolik') });
    } finally {
      if (this.wrap) delete this.wrap.dataset.wide;
      if (!this.dead) {
        const seen = {}, tp = {}; ids.forEach((id) => { seen[id] = true; tp[id] = 1; });
        this.setState((s) => ({ pdf: null, armed: was, seen: was ? Object.assign({}, s.seen, seen) : s.seen, tp: was ? Object.assign({}, s.tp, tp) : s.tp }), () => setTimeout(() => this.observe(), 30));
      }
    }
  }
  pickTab(k) {
    if (k === this.state.tab) return;
    this.setState({ tab: k, sel: {}, hov: null }, () => {
      const d = this.state.data[k];
      if (!d || d.per !== this.state.per) this.load(k);
      this.setup();
    });
  }
  pickRegionName(nm) {
    const tb = this.state.tab, want = Object.assign({}, this.state.want); want[tb] = nm === 'Jami' ? '' : nm;
    this.setState({ want }, () => this.load(tb));
  }
  onJump(e) {
    const a = e.target.closest && e.target.closest('a[href^="#hd-t"]');
    if (!a) return;
    e.preventDefault();
    const el = document.getElementById(a.getAttribute('href').slice(1));
    if (el) el.scrollIntoView({ behavior: calm() ? 'auto' : 'smooth', block: 'start' });
  }
  mini(id, n, P, xs, get) {
    const h = this.state.hov, w = n > 1 ? 100 / (n - 1) : 100;
    const zones = xs.map((x, i) => ({ x: Math.max(0, x - w / 2).toFixed(2) + '%', w: (Math.min(100, x + w / 2) - Math.max(0, x - w / 2)).toFixed(2) + '%', i,
      enter: () => { const c = this.state.hov; if (!c || c.id !== id || c.i !== i) this.setState({ hov: { id, i } }); } }));
    const out = { zones, on: false, act: -1, leave: () => { if (this.state.hov && this.state.hov.id === id) this.setState({ hov: null }); } };
    if (!h || h.id !== id || h.i >= n) return out;
    const i = h.i, x = xs[i], ser = get();
    out.on = true; out.act = i; out.left = x.toFixed(2) + '%'; out.tx = x < 25 ? 'translateX(-6px)' : x > 75 ? 'translateX(calc(-100% + 6px))' : 'translateX(-50%)';
    out.date = this.label(n - 1 - i, P);
    out.rows = ser.map((sr) => { const dv = i > 0 ? sr.vals[i] - sr.vals[i - 1] : 0;
      return { n: sr.n, c: sr.c, v: sr.fmt(sr.vals[i]), d: i > 0 && isFinite(dv) ? sr.dfmt(dv) : '', dc: dcol(dv, sr.dir) }; });
    return out;
  }
  hover(id, H, P, D, ser) {
    const h = this.state.hov, xs = ser[0].pts.map((p) => p[0]), n = xs.length, w = n > 1 ? (xs[n - 1] - xs[0]) / (n - 1) : 560;
    const zones = xs.map((x, i) => ({ x: (x - w / 2).toFixed(1), w: w.toFixed(1), enter: () => { const c = this.state.hov; if (!c || c.id !== id || c.i !== i) this.setState({ hov: { id, i } }); } }));
    const out = { zones, on: false, leave: () => { if (this.state.hov) this.setState({ hov: null }); } };
    if (!h || h.id !== id || h.i >= n) return out;
    const i = h.i, x = xs[i], pc = x / 600 * 100;
    out.on = true; out.gl = 'M' + x.toFixed(1) + ' 0 V' + H;
    out.left = pc.toFixed(2) + '%'; out.tx = pc < 22 ? 'translateX(8px)' : pc > 78 ? 'translateX(calc(-100% - 8px))' : 'translateX(-50%)';
    out.date = this.label(D - 1 - i, P);
    out.dots = ser.map((sr) => ({ x: sr.pts[i][0].toFixed(1), y: sr.pts[i][1].toFixed(1), c: sr.c }));
    out.rows = ser.map((sr) => { const dv = i > 0 ? sr.vals[i] - sr.vals[i - 1] : 0;
      return { n: sr.n, c: sr.c, v: sr.fmt(sr.vals[i]), d: i > 0 && isFinite(dv) ? sr.dfmt(dv) : '', dc: dcol(dv, sr.dir) }; });
    return out;
  }
  pickTile(n, c) { const sel = Object.assign({}, this.state.sel); sel[n] = c; this.setState({ sel }); }

  render() {
    const st = this.state, d = st.data[st.tab];
    if (!d || d.empty) {
      return (
        <div className="hd-root hd-empty">
          {!d && !st.err ? <div className="hd-load"><span className="hd-spin" />Dashboard yuklanmoqda…</div>
            : <div className="hd-load">{st.err || "Hali dinamika PDF'i yuklanmagan — dashboard ma'lumot yuklangach paydo bo'ladi."}
              {d && d.empty && <div className="hd-etabs">{['q', 'r'].map((k) => <button key={k} type="button" className={k === st.tab ? 'hd-btn on' : 'hd-btn'} onClick={() => this.pickTab(k)}>{TABS[k].l}</button>)}</div>}</div>}
        </div>)
    }
    const v = this.renderVals()
    return (
      <div ref={(el) => { this.wrap = el; }} className={'hd-wrap' + (st.busy ? ' busy' : '') + (st.fs ? ' fs' : '') + (st.pdf ? ' pdfing' : '')}>
        {FS_OK() && <button type="button" className={st.fs ? 'hd-fs on' : 'hd-fs'} onClick={() => this.toggleFs()} aria-label={st.fs ? "To'liq ekrandan chiqish" : "To'liq ekran"} data-tip={st.fs ? 'Kichiklashtirish (Esc)' : "To'liq ekran (F)"}>
          <svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d={st.fs ? IC_MIN : IC_MAX} /></svg>
        </button>}
        {st.pdf && <div className="hd-pdfov" role="status" aria-live="polite"><div><span className="hd-spin" /><b>PDF slaydlar tayyorlanmoqda…</b>
          <span>{st.pdf.n ? `${st.pdf.i} / ${st.pdf.n} slayd` : 'Tayyorlanmoqda'}</span>
          <i><em style={{ width: (st.pdf.n ? Math.round(st.pdf.i / st.pdf.n * 100) : 4) + '%' }} /></i></div></div>}
        <div className="hd-root" onClick={v.onJump} style={{ position: "relative", background: "radial-gradient(900px 520px at 10% -5%, rgba(59,130,246,.28), transparent 60%), radial-gradient(900px 600px at 95% 10%, rgba(139,92,246,.30), transparent 60%), radial-gradient(800px 500px at 50% 100%, rgba(236,72,153,.12), transparent 60%), #07071f", color: "#eef0ff", fontFamily: "inherit", overflow: "clip", borderRadius: "24px" }}>
          <div aria-hidden="true" style={{ position: "absolute", inset: "0", backgroundImage: "linear-gradient(rgba(165,180,252,.045) 1px, transparent 1px), linear-gradient(90deg, rgba(165,180,252,.045) 1px, transparent 1px)", backgroundSize: "44px 44px", pointerEvents: "none" }}>
          </div>
          <div style={{ position: "relative", maxWidth: "1680px", margin: "0 auto", padding: "16px 20px 26px", boxSizing: "border-box", display: "flex", flexDirection: "column", gap: "18px" }}>
            <header className="hd-bar" style={{ position: "sticky", top: "calc(var(--rd-top, 70px) + 8px)", zIndex: "20", display: "flex", flexDirection: "column", gap: "12px", padding: "12px 14px", borderRadius: "20px", background: "rgba(12,11,40,.86)", backdropFilter: "blur(14px)", border: "1px solid rgba(129,140,248,.25)", boxShadow: "0 18px 50px rgba(0,0,0,.45)" }}>
              <div role="tablist" aria-label="Dashboard turi" style={{ display: "flex", flexWrap: "wrap", gap: "10px" }}>
                {(v.tabs || []).map((b, b_i) => (<React.Fragment key={b_i}>
                  <button type="button" role="tab" className={b.cls} aria-selected={b.sel} onClick={b.pick}>
                    <span style={{ width: "40px", height: "40px", borderRadius: "12px", display: "grid", placeItems: "center", background: "rgba(255,255,255,.08)", flex: "none" }}>
                      <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <path d={b.ic} />
                      </svg>
                    </span>
                    <span style={{ display: "flex", flexDirection: "column", minWidth: "0" }}>
                      <b style={{ font: "700 17px var(--hd-num)" }}>
                        {b.l}
                      </b>
                      <span style={{ fontSize: "12px", opacity: ".8" }}>
                        {b.sub}
                      </span>
                    </span>
                  </button>
                </React.Fragment>))}
              </div>
              <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: "10px 14px" }}>
                <div style={{ display: "inline-flex", alignItems: "center", gap: "8px", padding: "6px 12px", borderRadius: "30px", background: "rgba(16,185,129,.12)", border: "1px solid rgba(52,211,153,.35)", fontSize: "12px", fontWeight: "700", color: "#6ee7b7" }}>
                  <span className="hd-live" style={{ width: "8px", height: "8px", borderRadius: "50%", background: "#34d399" }}>
                  </span>
                  {"Oxirgi yuklash: "}{v.lastUp}{" "}
                </div>
                <label style={{ display: "inline-flex", alignItems: "center", gap: "8px", fontSize: "13px", fontWeight: "600", color: "#a9b0e8" }}>
                  {v.regLabel}{" "}
                  <select value={v.region} onChange={v.onRegion} style={{ minHeight: "40px", borderRadius: "11px", border: "1px solid rgba(129,140,248,.4)", background: "rgba(30,27,75,.8)", color: "#fff", font: "700 13px inherit", padding: "0 10px", maxWidth: "240px" }}>
                    {(v.regionOpts || []).map((o, o_i) => (<React.Fragment key={o_i}>
                      <option value={o.v}>
                        {o.l}
                      </option>
                    </React.Fragment>))}
                  </select>
                </label>
                <div role="group" aria-label="Davr" style={{ display: "inline-flex", gap: "6px" }}>
                  {(v.pers || []).map((p, p_i) => (<React.Fragment key={p_i}>
                    <button type="button" className={p.cls} onClick={p.pick}>
                      {p.l}
                    </button>
                  </React.Fragment>))}
                </div>
                <button type="button" className="hd-btn hd-pdfb" onClick={() => this.exportPdf()} disabled={!!st.pdf} title="Dashboardni PDF slaydlar ko'rinishida yuklab olish">
                  <svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round"><path d={IC_PDF} /></svg>
                  {"PDF slaydlar"}
                </button>
                {st.err && <span className="hd-err" role="alert">{st.err}</span>}
                <nav aria-label="Bo'limlar" style={{ display: "flex", gap: "6px", overflowX: "auto", scrollbarWidth: "none", flex: "1 1 420px", minWidth: "0" }}>
                  {(v.secs || []).map((s, s_i) => (<React.Fragment key={s_i}>
                    <a href={`#hd-t${s.n}`} style={{ flex: "none", display: "inline-flex", alignItems: "center", gap: "7px", minHeight: "36px", padding: "0 11px 0 5px", borderRadius: "30px", background: "rgba(30,27,75,.6)", border: "1px solid rgba(129,140,248,.22)", color: "#dfe2ff", fontSize: "12.5px", fontWeight: "600", textDecoration: "none" }}>
                      <span style={{ width: "24px", height: "24px", borderRadius: "50%", display: "grid", placeItems: "center", background: s.c, color: "#0b0b2a", fontSize: "11px", fontWeight: "800", boxShadow: `0 0 10px ${s.c}` }}>
                        {s.no}
                      </span>
                      {s.short}
                    </a>
                  </React.Fragment>))}
                </nav>
              </div>
            </header>
            <section data-rv="hero" className={`hd-hero ${v.hero.cls}`} aria-label="Umumiy holat" style={{ position: "relative", overflow: "hidden", borderRadius: "24px", padding: "22px", background: "linear-gradient(135deg, rgba(37,40,120,.55), rgba(29,20,80,.55) 55%, rgba(60,20,90,.45))", border: "1px solid rgba(165,180,252,.28)", boxShadow: "0 30px 80px rgba(20,10,60,.5), inset 0 1px 0 rgba(255,255,255,.08)", display: "flex", flexWrap: "wrap", gap: "20px" }}>
              <div aria-hidden="true" className="hd-flow" style={{ position: "absolute", left: "0", right: "0", bottom: "0", height: "3px" }}>
              </div>
              <div className="hd-hring" style={{ flex: "1 1 300px", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: "10px", minWidth: "0" }}>
                <span style={{ fontSize: "12px", letterSpacing: ".1em", textTransform: "uppercase", color: "#a9b0e8", fontWeight: "700" }}>
                  {"48 soat ichida obxod"}
                </span>
                <div className="hd-float" style={{ position: "relative", width: "200px", height: "200px" }}>
                  <svg role="img" aria-label="48 soat ichida obxod ulushi" width="200" height="200" viewBox="0 0 100 100">
                    <defs>
                      <linearGradient id="hg" x1="0" y1="0" x2="1" y2="1">
                        <stop offset="0" stopColor="#22d3ee" />
                        <stop offset=".5" stopColor="#818cf8" />
                        <stop offset="1" stopColor="#f472b6" />
                      </linearGradient>
                    </defs>
                    <circle cx="50" cy="50" r="46" fill="none" stroke="rgba(165,180,252,.12)" strokeWidth="1" strokeDasharray="2 3" />
                    <circle cx="50" cy="50" r="40" fill="none" stroke="rgba(99,102,241,.18)" strokeWidth="8" />
                    <circle className="hd-glow" cx="50" cy="50" r="40" fill="none" stroke="url(#hg)" strokeWidth="9" strokeLinecap="round" strokeDasharray={v.hero.dash} transform="rotate(-90 50 50)" opacity=".35" style={{ filter: "blur(4px)" }} />
                    <circle cx="50" cy="50" r="40" fill="none" stroke="url(#hg)" strokeWidth="8" strokeLinecap="round" strokeDasharray={v.hero.dash} transform="rotate(-90 50 50)" />
                  </svg>
                  <div style={{ position: "absolute", inset: "0", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center" }}>
                    <span style={{ font: "700 40px/1 var(--hd-num)", color: "#fff", textShadow: "0 0 24px rgba(167,139,250,.7)" }}>
                      {v.hero.score}
                    </span>
                    <span style={{ fontSize: "12.5px", fontWeight: "700", color: v.hero.gc, marginTop: "4px" }}>
                      {v.hero.grade}
                    </span>
                  </div>
                </div>
                <span style={{ font: "600 18px/1.2 var(--hd-num)", color: "#fff", textAlign: "center" }}>
                  {v.regionName}
                </span>
                <span style={{ fontSize: "13px", color: "#c7cbff" }}>
                  {"Obxod olgan: "}
                  <b style={{ color: "#fff" }}>
                    {v.hero.cnt}
                  </b>
                </span>
                <span style={{ fontSize: "12.5px", fontWeight: "700", color: v.hero.dc }}>
                  {v.hero.delta}
                </span>
                <span style={{ fontSize: "12px", color: "#a9b0e8" }}>
                  {v.hero.rank}
                </span>
              </div>
              <div className="hd-hchart" style={{ flex: "2 1 480px", minWidth: "0", padding: "16px", borderRadius: "18px", background: "rgba(10,10,40,.45)", border: "1px solid rgba(129,140,248,.18)" }}>
                <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: "8px", alignItems: "baseline" }}>
                  <div>
                    <h2 style={{ margin: "0", font: "600 17px var(--hd-num)", color: "#fff" }}>
                      {"48 soat obxod dinamikasi"}
                    </h2>
                    <span style={{ fontSize: "11.5px", color: "#8f96d0" }}>
                      {"iste'molchi turlari bo'yicha · har bir chiziq o'z shkalasida · "}{v.perLabel}
                    </span>
                  </div>
                  <div style={{ display: "flex", flexWrap: "wrap", gap: "6px 14px", fontSize: "12px", color: "#c7cbff" }}>
                    <span style={{ display: "inline-flex", alignItems: "center", gap: "6px" }}>
                      <span style={{ width: "14px", height: "3px", borderRadius: "2px", background: "#22d3ee", boxShadow: "0 0 8px #22d3ee" }}>
                      </span>
                      {"Jami "}
                      <b style={{ color: "#fff" }}>
                        {v.hc.v1}
                      </b>
                    </span>
                    <span style={{ display: "inline-flex", alignItems: "center", gap: "6px" }}>
                      <span style={{ width: "14px", height: "3px", borderRadius: "2px", background: "#34d399", boxShadow: "0 0 8px #34d399" }}>
                      </span>
                      {"Aholi "}
                      <b style={{ color: "#fff" }}>
                        {v.hc.v2}
                      </b>
                    </span>
                    <span style={{ display: "inline-flex", alignItems: "center", gap: "6px" }}>
                      <span style={{ width: "14px", height: "3px", borderRadius: "2px", background: "#fbbf24", boxShadow: "0 0 8px #fbbf24" }}>
                      </span>
                      {"Ulgurji "}
                      <b style={{ color: "#fff" }}>
                        {v.hc.v3}
                      </b>
                    </span>
                    <span style={{ display: "inline-flex", alignItems: "center", gap: "6px" }}>
                      <span style={{ width: "14px", height: "3px", borderRadius: "2px", background: "#a78bfa", boxShadow: "0 0 8px #a78bfa" }}>
                      </span>
                      {"Balans "}
                      <b style={{ color: "#fff" }}>
                        {v.hc.v4}
                      </b>
                    </span>
                  </div>
                </div>
                <div style={{ position: "relative" }} onMouseLeave={v.hc.hv.leave}>
                  <svg role="img" aria-label="Asosiy ko'rsatkichlar grafigi" viewBox="0 0 600 220" preserveAspectRatio="none" style={{ width: "100%", height: "220px", marginTop: "10px", overflow: "visible" }}>
                    <defs>
                      <linearGradient id="ha" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0" stopColor="#22d3ee" stopOpacity=".4" />
                        <stop offset="1" stopColor="#22d3ee" stopOpacity="0" />
                      </linearGradient>
                    </defs>
                    <path d="M0 20H600M0 65H600M0 110H600M0 155H600M0 200H600" stroke="rgba(129,140,248,.12)" strokeWidth="1" fill="none" />
                    <path d={v.hc.area} fill="url(#ha)" />
                    <path className={v.hc.dcls} pathLength="1" d={v.hc.l1} fill="none" stroke="#22d3ee" strokeWidth="3.5" strokeLinejoin="round" style={{ filter: "drop-shadow(0 0 6px #22d3ee)" }} />
                    <path className={v.hc.dcls} pathLength="1" d={v.hc.l2} fill="none" stroke="#34d399" strokeWidth="2.5" strokeLinejoin="round" style={{ filter: "drop-shadow(0 0 6px #34d399)" }} />
                    <path className={v.hc.dcls} pathLength="1" d={v.hc.l3} fill="none" stroke="#fbbf24" strokeWidth="2.5" strokeLinejoin="round" style={{ filter: "drop-shadow(0 0 6px #fbbf24)" }} />
                    <path className={v.hc.dcls} pathLength="1" d={v.hc.l4} fill="none" stroke="#a78bfa" strokeWidth="2.5" strokeLinejoin="round" style={{ filter: "drop-shadow(0 0 6px #a78bfa)" }} />
                    {(v.hc.pts || []).map((q, q_i) => (<React.Fragment key={q_i}>
                      <circle cx={q.x} cy={q.y} r="3" fill="#0e0c2e" stroke={q.c} strokeWidth="2" />
                    </React.Fragment>))}
                    {v.hc.hv.on && (<>
                      <path d={v.hc.hv.gl} stroke="rgba(226,232,255,.45)" strokeWidth="1.5" strokeDasharray="4 4" fill="none" />
                      {(v.hc.hv.dots || []).map((hd, hd_i) => (<React.Fragment key={hd_i}>
                        <circle cx={hd.x} cy={hd.y} r="6" fill={hd.c} stroke="#fff" strokeWidth="2.5" style={{ filter: `drop-shadow(0 0 8px ${hd.c})` }} />
                      </React.Fragment>))}
                    </>)}
                    {(v.hc.hv.zones || []).map((z, z_i) => (<React.Fragment key={z_i}>
                      <rect x={z.x} y="0" width={z.w} height="220" fill="transparent" style={{ pointerEvents: "all", cursor: "crosshair" }} onMouseEnter={z.enter} />
                    </React.Fragment>))}
                  </svg>
                  {v.hc.hv.on && (<>
                    <div role="status" style={{ position: "absolute", top: "6px", left: v.hc.hv.left, transform: v.hc.hv.tx, zIndex: "5", minWidth: "180px", padding: "10px 12px", borderRadius: "14px", background: "rgba(14,12,46,.92)", backdropFilter: "blur(10px)", border: "1px solid rgba(167,139,250,.5)", boxShadow: "0 14px 40px rgba(0,0,0,.5), 0 0 24px rgba(139,92,246,.35)", pointerEvents: "none" }}>
                      <div style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "12px", fontWeight: "700", color: "#c4b5fd", marginBottom: "6px" }}>
                        <svg aria-hidden="true" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="#c4b5fd" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                          <path d="M8 2v4M16 2v4M3 10h18M5 4h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z" />
                        </svg>
                        {v.hc.hv.date}
                      </div>
                      {(v.hc.hv.rows || []).map((tr, tr_i) => (<React.Fragment key={tr_i}>
                        <div style={{ display: "flex", alignItems: "center", gap: "8px", fontSize: "12.5px", padding: "2px 0" }}>
                          <span style={{ width: "9px", height: "9px", borderRadius: "50%", background: tr.c, boxShadow: `0 0 8px ${tr.c}`, flex: "none" }}>
                          </span>
                          <span style={{ color: "#c7cbff", flex: "1", whiteSpace: "nowrap" }}>
                            {tr.n}
                          </span>
                          <b style={{ color: "#fff", whiteSpace: "nowrap" }}>
                            {tr.v}
                          </b>
                          <span style={{ fontSize: "11px", fontWeight: "700", color: tr.dc, whiteSpace: "nowrap", minWidth: "48px", textAlign: "right" }}>
                            {tr.d}
                          </span>
                        </div>
                      </React.Fragment>))}
                    </div>
                  </>)}
                </div>
                <div style={{ display: "flex", justifyContent: "space-between", fontSize: "11px", color: "#8f96d0", marginTop: "4px" }}>
                  <span>
                    {v.hc.x0}
                  </span>
                  <span>
                    {v.hc.x1}
                  </span>
                  <span>
                    {v.hc.x2}
                  </span>
                  <span>
                    {v.hc.x3}
                  </span>
                </div>
              </div>
              <div className="hd-heads" style={{ flex: "1 1 280px", display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: "12px", alignContent: "center" }}>
                {(v.heads || []).map((h, h_i) => (<React.Fragment key={h_i}>
                  <div className={h.wide ? 'hd-head hd-wide' : 'hd-head'} style={{ padding: "14px", borderRadius: "16px", background: "rgba(255,255,255,.05)", border: "1px solid rgba(165,180,252,.18)", boxShadow: "inset 0 1px 0 rgba(255,255,255,.06)" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                      <span className="hd-hl" style={{ fontSize: "12px", color: "#a9b0e8", fontWeight: "600" }}>
                        {h.l}
                      </span>
                      <span style={{ width: "8px", height: "8px", borderRadius: "50%", background: h.c, boxShadow: `0 0 10px ${h.c}` }}>
                      </span>
                    </div>
                    <span style={{ display: "block", font: "700 26px/1.15 var(--hd-num)", color: "#fff", marginTop: "6px" }}>
                      {h.v}
                    </span>
                    <div style={{ position: "relative", display: "flex", alignItems: "flex-end", gap: "3px", height: "30px", marginTop: "8px" }} onMouseLeave={h.mv.leave}>
                      {(h.bars || []).map((k, k_i) => (<React.Fragment key={k_i}>
                        <span onMouseEnter={k.enter} style={{ flex: "1", height: "100%", display: "flex", alignItems: "flex-end", cursor: "crosshair" }}>
                          <span style={{ display: "block", width: "100%", borderRadius: "3px 3px 1px 1px", height: k.h, opacity: k.op, background: `linear-gradient(180deg, ${h.c}, rgba(99,102,241,.25))`, boxShadow: k.sh, transition: "opacity .15s" }}>
                          </span>
                        </span>
                      </React.Fragment>))}
                      {h.mv.on && (<>
                        <span role="status" style={{ position: "absolute", bottom: "calc(100% + 6px)", left: h.mv.left, transform: h.mv.tx, zIndex: "6", display: "block", minWidth: "150px", padding: "8px 10px", borderRadius: "12px", background: "rgba(14,12,46,.94)", backdropFilter: "blur(10px)", border: "1px solid rgba(167,139,250,.5)", boxShadow: "0 12px 32px rgba(0,0,0,.5), 0 0 20px rgba(139,92,246,.35)", pointerEvents: "none", textAlign: "left", whiteSpace: "nowrap" }}>
                          <span style={{ display: "flex", alignItems: "center", gap: "5px", fontSize: "11.5px", fontWeight: "700", color: "#c4b5fd", marginBottom: "4px" }}>
                            <svg aria-hidden="true" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="#c4b5fd" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                              <path d="M8 2v4M16 2v4M3 10h18M5 4h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z" />
                            </svg>
                            {h.mv.date}
                          </span>
                          {(h.mv.rows || []).map((mr, mr_i) => (<React.Fragment key={mr_i}>
                            <span style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "12px", lineHeight: "1.6" }}>
                              <span style={{ width: "8px", height: "8px", borderRadius: "50%", flex: "none", background: mr.c, boxShadow: `0 0 8px ${mr.c}` }}>
                              </span>
                              <span style={{ color: "#a9b0e8", flex: "1" }}>
                                {mr.n}
                              </span>
                              <b style={{ font: "700 13px var(--hd-num)", color: "#fff", marginLeft: "8px" }}>
                                {mr.v}
                              </b>
                              <span style={{ fontSize: "11px", fontWeight: "700", color: mr.dc, marginLeft: "6px" }}>
                                {mr.d}
                              </span>
                            </span>
                          </React.Fragment>))}
                        </span>
                      </>)}
                    </div>
                    <span style={{ display: "block", fontSize: "11.5px", fontWeight: "700", marginTop: "6px", color: h.dc }}>
                      {h.d}
                    </span>
                  </div>
                </React.Fragment>))}
              </div>
            </section>
            <section data-rv="rings" className={v.ringsCls} aria-label="Jadvallar bo'yicha asosiy ko'rsatkichlar" style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(118px, 1fr))", gap: "10px" }}>
              {(v.rings || []).map((r, r_i) => (<React.Fragment key={r_i}>
                <a href={`#hd-t${r.n}`} style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: "6px", padding: "14px 8px", borderRadius: "18px", background: "rgba(24,22,68,.55)", border: "1px solid rgba(129,140,248,.18)", textDecoration: "none", color: "#eef0ff", boxShadow: "inset 0 1px 0 rgba(255,255,255,.05)" }}>
                  <div style={{ position: "relative", width: "84px", height: "84px" }}>
                    <svg aria-hidden="true" width="84" height="84" viewBox="0 0 100 100">
                      <circle cx="50" cy="50" r="42" fill="none" stroke="rgba(99,102,241,.18)" strokeWidth="9" />
                      <circle cx="50" cy="50" r="42" fill="none" stroke={r.c} strokeWidth="9" strokeLinecap="round" strokeDasharray={r.dash} transform="rotate(-90 50 50)" style={{ filter: `drop-shadow(0 0 5px ${r.c})` }} />
                    </svg>
                    <span style={{ position: "absolute", inset: "0", display: "grid", placeItems: "center", font: "700 16px var(--hd-num)", color: "#fff" }}>
                      {r.v}
                    </span>
                  </div>
                  <span style={{ fontSize: "12px", fontWeight: "600", textAlign: "center", lineHeight: "1.3", color: "#dfe2ff" }}>
                    {r.l}
                  </span>
                  <span style={{ font: "700 14px var(--hd-num)", color: "#fff" }}>
                    {r.cnt}
                  </span>
                  <span style={{ fontSize: "11px", fontWeight: "700", color: r.dc }}>
                    {r.d}
                  </span>
                </a>
              </React.Fragment>))}
            </section>
            <section data-rv="alerts" className={v.alertsCls} aria-label="O'zgarishlar" style={{ display: "flex", flexWrap: "wrap", gap: "14px" }}>
              <div style={{ flex: "1 1 520px", padding: "16px", borderRadius: "20px", background: "rgba(40,14,48,.45)", border: "1px solid rgba(251,113,133,.25)" }}>
                <h2 style={{ margin: "0 0 10px", display: "flex", alignItems: "center", gap: "8px", font: "600 15px var(--hd-num)", color: "#fecdd3" }}>
                  <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#fb7185" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M22 17l-8.5-8.5-5 5L2 7M16 17h6v-6" />
                  </svg>
                  {"Yomonlashgan ko'rsatkichlar · "}{v.perLabel}
                </h2>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(230px, 1fr))", gap: "8px" }}>
                  {(v.worse || []).map((a, a_i) => (<React.Fragment key={a_i}>
                    <a href={`#hd-t${a.n}`} style={{ display: "flex", justifyContent: "space-between", gap: "10px", alignItems: "center", padding: "10px 12px", borderRadius: "12px", background: "rgba(251,113,133,.08)", border: "1px solid rgba(251,113,133,.22)", color: "#ffe4e6", textDecoration: "none", fontSize: "12.5px" }}>
                      <span style={{ minWidth: "0" }}>
                        <b style={{ display: "block", color: "#fff", fontWeight: "600" }}>
                          {a.l}
                        </b>
                        <span style={{ color: "#fda4af" }}>
                          {a.t}
                        </span>
                      </span>
                      <b style={{ color: "#fb7185", whiteSpace: "nowrap" }}>
                        {a.d}
                      </b>
                    </a>
                  </React.Fragment>))}
                </div>
              </div>
              <div style={{ flex: "1 1 520px", padding: "16px", borderRadius: "20px", background: "rgba(10,40,48,.45)", border: "1px solid rgba(52,211,153,.25)" }}>
                <h2 style={{ margin: "0 0 10px", display: "flex", alignItems: "center", gap: "8px", font: "600 15px var(--hd-num)", color: "#bbf7d0" }}>
                  <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#34d399" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M22 7l-8.5 8.5-5-5L2 17M16 7h6v6" />
                  </svg>
                  {"Yaxshilangan ko'rsatkichlar · "}{v.perLabel}
                </h2>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(230px, 1fr))", gap: "8px" }}>
                  {(v.better || []).map((a, a_i) => (<React.Fragment key={a_i}>
                    <a href={`#hd-t${a.n}`} style={{ display: "flex", justifyContent: "space-between", gap: "10px", alignItems: "center", padding: "10px 12px", borderRadius: "12px", background: "rgba(52,211,153,.08)", border: "1px solid rgba(52,211,153,.22)", color: "#dcfce7", textDecoration: "none", fontSize: "12.5px" }}>
                      <span style={{ minWidth: "0" }}>
                        <b style={{ display: "block", color: "#fff", fontWeight: "600" }}>
                          {a.l}
                        </b>
                        <span style={{ color: "#86efac" }}>
                          {a.t}
                        </span>
                      </span>
                      <b style={{ color: "#34d399", whiteSpace: "nowrap" }}>
                        {a.d}
                      </b>
                    </a>
                  </React.Fragment>))}
                </div>
              </div>
            </section>
            <section data-rv="heat" className={v.heatCls} aria-label="Issiqlik xaritasi" style={{ padding: "18px", borderRadius: "22px", background: "rgba(18,16,56,.6)", border: "1px solid rgba(129,140,248,.2)" }}>
              <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "end", gap: "8px", marginBottom: "12px" }}>
                <div>
                  <h2 style={{ margin: "0", font: "600 18px var(--hd-num)", color: "#fff" }}>
                    {v.heatTitle}
                  </h2>
                  <p style={{ margin: "4px 0 0", fontSize: "12.5px", color: "#a9b0e8" }}>
                    {"Har bir jadvalning asosiy ko'rsatkichi · yashil — eng yaxshi, qizil — eng past · nomini bossangiz butun dashboard shu hududga o'tadi"}
                  </p>
                </div>
                <span style={{ fontSize: "12px", color: "#a9b0e8" }}>
                  {v.heatNote}
                </span>
              </div>
              <div style={{ overflowX: "auto", borderRadius: "14px", border: "1px solid rgba(129,140,248,.16)" }}>
                <table className="hd-heat" style={{ minWidth: "980px" }}>
                  <thead>
                    <tr>
                      <th scope="col" style={{ width: "20%", textAlign: "left", paddingLeft: "14px" }}>
                        {v.unitTitle}
                      </th>
                      <th scope="col" style={{ width: "12%" }}>
                        {"Online konsentratorlar"}
                      </th>
                      <th scope="col" style={{ width: "12%" }}>
                        {"Aloqadan chiqib ketgan"}
                      </th>
                      <th scope="col" style={{ width: "12%" }}>
                        {"Tarmoqdan uzilgan"}
                      </th>
                      <th scope="col" style={{ width: "11%" }}>
                        {"Muammoli TP"}
                      </th>
                      <th scope="col" style={{ width: "11%" }}>
                        {"48 soat obxod"}
                      </th>
                      <th scope="col" style={{ width: "11%" }}>
                        {"Tafovut me'yorda"}
                      </th>
                      <th scope="col" style={{ width: "11%" }}>
                        {"Billing tafovut"}
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {(v.heat || []).map((r, r_i) => (<React.Fragment key={r_i}>
                      <tr>
                        <th scope="row" style={{ textAlign: "left", background: r.bg }}>
                          <button type="button" className="hd-rbtn" onClick={r.pick}>
                            <span style={{ width: "22px", color: "#8f96d0", fontSize: "12px" }}>
                              {r.no}
                            </span>
                            <span style={{ fontWeight: r.fw, color: "#fff" }}>
                              {r.name}
                            </span>
                            <span style={{ color: "#fbbf24" }}>
                              {r.star}
                            </span>
                          </button>
                        </th>
                        <td>
                          <div style={{ margin: "4px", padding: "8px 4px", borderRadius: "9px", textAlign: "center", background: r.c1.bg }}>
                            {r.c1.v}
                          </div>
                        </td>
                        <td>
                          <div style={{ margin: "4px", padding: "8px 4px", borderRadius: "9px", textAlign: "center", background: r.c2.bg }}>
                            {r.c2.v}
                          </div>
                        </td>
                        <td>
                          <div style={{ margin: "4px", padding: "8px 4px", borderRadius: "9px", textAlign: "center", background: r.c3.bg }}>
                            {r.c3.v}
                          </div>
                        </td>
                        <td>
                          <div style={{ margin: "4px", padding: "8px 4px", borderRadius: "9px", textAlign: "center", background: r.c4.bg }}>
                            {r.c4.v}
                          </div>
                        </td>
                        <td>
                          <div style={{ margin: "4px", padding: "8px 4px", borderRadius: "9px", textAlign: "center", fontWeight: "700", background: r.c5.bg }}>
                            {r.c5.v}
                          </div>
                        </td>
                        <td>
                          <div style={{ margin: "4px", padding: "8px 4px", borderRadius: "9px", textAlign: "center", background: r.c6.bg }}>
                            {r.c6.v}
                          </div>
                        </td>
                        <td>
                          <div style={{ margin: "4px", padding: "8px 4px", borderRadius: "9px", textAlign: "center", background: r.c7.bg }}>
                            {r.c7.v}
                          </div>
                        </td>
                      </tr>
                    </React.Fragment>))}
                  </tbody>
                </table>
              </div>
            </section>
            {(v.secs || []).map((s, s_i) => (<React.Fragment key={s_i}>
              <section id={`hd-t${s.n}`} data-rv={`t${s.n}`} className={s.cls} aria-label={s.t} style={{ scrollMarginTop: "250px", position: "relative", overflow: "hidden", padding: "18px", borderRadius: "22px", background: "rgba(18,16,56,.6)", border: "1px solid rgba(129,140,248,.2)", boxShadow: "inset 0 1px 0 rgba(255,255,255,.05)", display: "flex", flexDirection: "column", gap: "16px" }}>
                <div aria-hidden="true" style={{ position: "absolute", left: "0", right: "0", top: "0", height: "3px", background: `linear-gradient(90deg, transparent, ${s.c}, transparent)`, boxShadow: `0 0 16px ${s.c}` }}>
                </div>
                <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: "12px 16px" }}>
                  <div style={{ width: "48px", height: "48px", borderRadius: "14px", display: "grid", placeItems: "center", background: s.cbg, border: `1px solid ${s.c}`, boxShadow: `0 0 18px ${s.cbg}`, flex: "none" }}>
                    <svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke={s.c} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                      <path d={s.ic} />
                    </svg>
                  </div>
                  <div style={{ flex: "1 1 320px", minWidth: "0" }}>
                    <span style={{ fontSize: "11.5px", fontWeight: "700", letterSpacing: ".08em", textTransform: "uppercase", color: s.c }}>
                      {s.no}{"-jadval · "}{s.cnt}{" ta ko'rsatkich"}
                    </span>
                    <h2 style={{ margin: "2px 0 0", font: "600 20px/1.2 var(--hd-num)", color: "#fff" }}>
                      {s.t}
                    </h2>
                    <p style={{ margin: "3px 0 0", fontSize: "12.5px", color: "#a9b0e8" }}>
                      {s.sub}
                    </p>
                  </div>
                  <div style={{ display: "flex", alignItems: "center", gap: "12px", padding: "10px 14px", borderRadius: "16px", background: "rgba(30,27,75,.6)", border: "1px solid rgba(129,140,248,.25)" }}>
                    <svg aria-hidden="true" width="54" height="54" viewBox="0 0 100 100">
                      <circle cx="50" cy="50" r="42" fill="none" stroke="rgba(99,102,241,.2)" strokeWidth="10" />
                      <circle cx="50" cy="50" r="42" fill="none" stroke={s.c} strokeWidth="10" strokeLinecap="round" strokeDasharray={s.key.dash} transform="rotate(-90 50 50)" style={{ filter: `drop-shadow(0 0 4px ${s.c})` }} />
                    </svg>
                    <div>
                      <span style={{ display: "block", fontSize: "12px", color: "#a9b0e8" }}>
                        {s.key.l}
                      </span>
                      <span style={{ display: "block", font: "700 22px/1.1 var(--hd-num)", color: "#fff" }}>
                        {s.key.v}{" "}
                        <span style={{ fontSize: "14px", color: "#c7cbff" }}>
                          {"· "}{s.key.cnt}
                        </span>
                      </span>
                      <span style={{ display: "block", fontSize: "12px", fontWeight: "700", color: s.key.dc }}>
                        {s.key.d}{" "}
                        <span style={{ color: "#8f96d0", fontWeight: "600" }}>
                          {s.key.rank}
                        </span>
                      </span>
                    </div>
                  </div>
                </div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: "16px", alignItems: "stretch" }}>
                  <div style={{ flex: "1 1 420px", minWidth: "0", display: "flex", flexDirection: "column", gap: "14px" }}>
                    {(s.vis || []).map((v, v_i) => (<React.Fragment key={v_i}>
                      <div style={{ padding: "14px", borderRadius: "16px", background: "rgba(10,10,40,.45)", border: "1px solid rgba(129,140,248,.16)" }}>
                        <h3 style={{ margin: "0 0 12px", fontSize: "13px", fontWeight: "700", color: "#dfe2ff" }}>
                          {v.title}
                        </h3>
                        {v.isBars && (<>
                          <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
                            {(v.items || []).map((it, it_i) => (<React.Fragment key={it_i}>
                              <div>
                                <div style={{ display: "flex", justifyContent: "space-between", gap: "8px", fontSize: "12.5px" }}>
                                  <span style={{ color: "#c7cbff" }}>
                                    {it.l}
                                  </span>
                                  <span style={{ color: "#fff", fontWeight: "700" }}>
                                    {it.v}{" "}
                                    <span style={{ color: "#8f96d0", fontWeight: "600" }}>
                                      {it.p}
                                    </span>
                                  </span>
                                </div>
                                <div style={{ height: "10px", borderRadius: "6px", background: "rgba(99,102,241,.15)", marginTop: "5px", overflow: "hidden" }}>
                                  <div style={{ height: "100%", borderRadius: "6px", width: it.w, background: `linear-gradient(90deg, rgba(99,102,241,.6), ${it.c})`, boxShadow: `0 0 12px ${it.c}` }}>
                                  </div>
                                </div>
                              </div>
                            </React.Fragment>))}
                          </div>
                        </>)}
                        {v.isStack && (<>
                          <div style={{ display: "flex", height: "22px", borderRadius: "8px", overflow: "hidden", background: "rgba(99,102,241,.15)", gap: "2px" }}>
                            {(v.items || []).map((it, it_i) => (<React.Fragment key={it_i}>
                              <div style={{ height: "100%", width: it.w, background: it.c, boxShadow: `0 0 10px ${it.c}` }}>
                              </div>
                            </React.Fragment>))}
                          </div>
                          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(175px, 1fr))", gap: "8px 14px", marginTop: "12px" }}>
                            {(v.items || []).map((it, it_i) => (<React.Fragment key={it_i}>
                              <div style={{ display: "flex", alignItems: "center", gap: "8px", fontSize: "12.5px" }}>
                                <span style={{ width: "10px", height: "10px", borderRadius: "3px", background: it.c, flex: "none" }}>
                                </span>
                                <span style={{ color: "#c7cbff", flex: "1" }}>
                                  {it.l}
                                </span>
                                <b style={{ color: "#fff" }}>
                                  {it.v}
                                </b>
                                <span style={{ color: "#8f96d0" }}>
                                  {it.p}
                                </span>
                              </div>
                            </React.Fragment>))}
                          </div>
                        </>)}
                        {v.isDonut && (<>
                          <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: "18px" }}>
                            <div style={{ position: "relative", width: "136px", height: "136px", borderRadius: "50%", background: v.grad, flex: "none", boxShadow: "0 0 30px rgba(139,92,246,.35)" }}>
                              <div style={{ position: "absolute", inset: "22px", borderRadius: "50%", background: "#120f3a", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center" }}>
                                <b style={{ font: "700 18px var(--hd-num)", color: "#fff" }}>
                                  {v.total}
                                </b>
                                <span style={{ fontSize: "11px", color: "#a9b0e8" }}>
                                  {"jami"}
                                </span>
                              </div>
                            </div>
                            <div style={{ flex: "1 1 160px", display: "flex", flexDirection: "column", gap: "8px" }}>
                              {(v.items || []).map((it, it_i) => (<React.Fragment key={it_i}>
                                <div style={{ display: "flex", alignItems: "center", gap: "8px", fontSize: "12.5px" }}>
                                  <span style={{ width: "10px", height: "10px", borderRadius: "50%", background: it.c, flex: "none", boxShadow: `0 0 8px ${it.c}` }}>
                                  </span>
                                  <span style={{ color: "#c7cbff", flex: "1" }}>
                                    {it.l}
                                  </span>
                                  <b style={{ color: "#fff" }}>
                                    {it.v}
                                  </b>
                                  <span style={{ color: "#8f96d0", width: "48px", textAlign: "right" }}>
                                    {it.p}
                                  </span>
                                </div>
                              </React.Fragment>))}
                            </div>
                          </div>
                        </>)}
                        {v.isGauge && (<>
                          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(92px, 1fr))", gap: "8px" }}>
                            {(v.items || []).map((it, it_i) => (<React.Fragment key={it_i}>
                              <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: "4px" }}>
                                <div style={{ position: "relative", width: "96px", height: "56px", overflow: "hidden" }}>
                                  <svg aria-hidden="true" width="96" height="96" viewBox="0 0 100 100">
                                    <circle cx="50" cy="50" r="40" fill="none" stroke="rgba(99,102,241,.18)" strokeWidth="10" strokeDasharray="125.7 251.3" transform="rotate(180 50 50)" />
                                    <circle cx="50" cy="50" r="40" fill="none" stroke={it.c} strokeWidth="10" strokeLinecap="round" strokeDasharray={it.dash} transform="rotate(180 50 50)" style={{ filter: `drop-shadow(0 0 4px ${it.c})` }} />
                                  </svg>
                                  <b style={{ position: "absolute", left: "0", right: "0", bottom: "0", textAlign: "center", font: "700 17px var(--hd-num)", color: "#fff" }}>
                                    {it.p}
                                  </b>
                                </div>
                                <span style={{ fontSize: "12px", color: "#c7cbff", fontWeight: "600" }}>
                                  {it.l}
                                </span>
                                <span style={{ fontSize: "11px", color: "#8f96d0" }}>
                                  {it.v}
                                </span>
                              </div>
                            </React.Fragment>))}
                          </div>
                        </>)}
                        {v.isCols && (<>
                          <div style={{ display: "flex", alignItems: "flex-end", gap: "10px", height: "150px", paddingTop: "18px" }}>
                            {(v.items || []).map((it, it_i) => (<React.Fragment key={it_i}>
                              <div style={{ flex: "1", height: "100%", display: "flex", flexDirection: "column", justifyContent: "flex-end", alignItems: "center", gap: "4px" }}>
                                <span style={{ fontSize: "11px", color: "#fff", fontWeight: "700" }}>
                                  {it.v}
                                </span>
                                <div style={{ width: "100%", maxWidth: "46px", borderRadius: "8px 8px 3px 3px", height: it.w, background: `linear-gradient(180deg, ${it.c}, rgba(99,102,241,.12))`, boxShadow: `0 0 14px ${it.c}` }}>
                                </div>
                              </div>
                            </React.Fragment>))}
                          </div>
                          <div style={{ display: "flex", gap: "10px", marginTop: "6px" }}>
                            {(v.items || []).map((it, it_i) => (<React.Fragment key={it_i}>
                              <span style={{ flex: "1", textAlign: "center", fontSize: "11px", color: "#a9b0e8" }}>
                                {it.l}
                              </span>
                            </React.Fragment>))}
                          </div>
                        </>)}
                      </div>
                    </React.Fragment>))}
                    <div style={{ flex: "1 1 auto", display: "flex", flexDirection: "column", padding: "14px", borderRadius: "16px", background: "rgba(10,10,40,.45)", border: "1px solid rgba(129,140,248,.16)" }}>
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", gap: "10px", flexWrap: "wrap" }}>
                        <h3 style={{ margin: "0", fontSize: "13px", fontWeight: "700", color: "#dfe2ff" }}>
                          {"Dinamika: "}{s.ch.l}
                        </h3>
                        <span style={{ fontSize: "11.5px", color: "#a9b0e8" }}>
                          {s.ch.legend}
                        </span>
                      </div>
                      <div style={{ position: "relative", flex: "1 1 190px", display: "flex", flexDirection: "column" }} onMouseLeave={s.ch.hv.leave}>
                        <svg role="img" aria-label="Dinamika grafigi" viewBox="0 0 600 190" preserveAspectRatio="none" style={{ width: "100%", flex: "1 1 190px", minHeight: "190px", height: "auto", marginTop: "8px", overflow: "visible" }}>
                          <defs>
                            <linearGradient id={`ag${s.n}`} x1="0" y1="0" x2="0" y2="1">
                              <stop offset="0" stopColor={s.c} stopOpacity=".4" />
                              <stop offset="1" stopColor={s.c} stopOpacity="0" />
                            </linearGradient>
                          </defs>
                          <path d="M0 20H600M0 70H600M0 120H600M0 170H600" stroke="rgba(129,140,248,.12)" strokeWidth="1" fill="none" />
                          <path d={s.ch.area} fill={`url(#ag${s.n})`} />
                          <path d={s.ch.cmp} fill="none" stroke="#e2e8f0" strokeWidth="2" strokeDasharray="6 5" opacity=".7" />
                          <path className={s.ch.dcls} pathLength="1" d={s.ch.line} fill="none" stroke={s.c} strokeWidth="3" strokeLinejoin="round" strokeLinecap="round" style={{ filter: `drop-shadow(0 0 6px ${s.c})` }} />
                          {(s.ch.pts || []).map((q, q_i) => (<React.Fragment key={q_i}>
                            <circle cx={q.x} cy={q.y} r="3" fill="#0e0c2e" stroke={q.c} strokeWidth="2" />
                          </React.Fragment>))}
                          {s.ch.hv.on && (<>
                            <path d={s.ch.hv.gl} stroke="rgba(226,232,255,.45)" strokeWidth="1.5" strokeDasharray="4 4" fill="none" />
                            {(s.ch.hv.dots || []).map((hd, hd_i) => (<React.Fragment key={hd_i}>
                              <circle cx={hd.x} cy={hd.y} r="6" fill={hd.c} stroke="#fff" strokeWidth="2.5" style={{ filter: `drop-shadow(0 0 8px ${hd.c})` }} />
                            </React.Fragment>))}
                          </>)}
                          {(s.ch.hv.zones || []).map((z, z_i) => (<React.Fragment key={z_i}>
                            <rect x={z.x} y="0" width={z.w} height="190" fill="transparent" style={{ pointerEvents: "all", cursor: "crosshair" }} onMouseEnter={z.enter} />
                          </React.Fragment>))}
                        </svg>
                        {s.ch.hv.on && (<>
                          <div role="status" style={{ position: "absolute", top: "6px", left: s.ch.hv.left, transform: s.ch.hv.tx, zIndex: "5", minWidth: "180px", padding: "10px 12px", borderRadius: "14px", background: "rgba(14,12,46,.92)", backdropFilter: "blur(10px)", border: "1px solid rgba(167,139,250,.5)", boxShadow: "0 14px 40px rgba(0,0,0,.5), 0 0 24px rgba(139,92,246,.35)", pointerEvents: "none" }}>
                            <div style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "12px", fontWeight: "700", color: "#c4b5fd", marginBottom: "6px" }}>
                              <svg aria-hidden="true" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="#c4b5fd" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                                <path d="M8 2v4M16 2v4M3 10h18M5 4h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z" />
                              </svg>
                              {s.ch.hv.date}
                            </div>
                            {(s.ch.hv.rows || []).map((tr, tr_i) => (<React.Fragment key={tr_i}>
                              <div style={{ display: "flex", alignItems: "center", gap: "8px", fontSize: "12.5px", padding: "2px 0" }}>
                                <span style={{ width: "9px", height: "9px", borderRadius: "50%", background: tr.c, boxShadow: `0 0 8px ${tr.c}`, flex: "none" }}>
                                </span>
                                <span style={{ color: "#c7cbff", flex: "1", whiteSpace: "nowrap" }}>
                                  {tr.n}
                                </span>
                                <b style={{ color: "#fff", whiteSpace: "nowrap" }}>
                                  {tr.v}
                                </b>
                                <span style={{ fontSize: "11px", fontWeight: "700", color: tr.dc, whiteSpace: "nowrap", minWidth: "48px", textAlign: "right" }}>
                                  {tr.d}
                                </span>
                              </div>
                            </React.Fragment>))}
                          </div>
                        </>)}
                      </div>
                      <div style={{ display: "flex", justifyContent: "space-between", fontSize: "11px", color: "#8f96d0", marginTop: "4px" }}>
                        <span>
                          {s.ch.x0}
                        </span>
                        <span>
                          {s.ch.x1}
                        </span>
                        <span>
                          {s.ch.x2}
                        </span>
                        <span>
                          {s.ch.x3}
                        </span>
                      </div>
                      <div style={{ display: "flex", gap: "16px", flexWrap: "wrap", fontSize: "12px", color: "#c7cbff", marginTop: "8px" }}>
                        <span>
                          {"Min: "}
                          <b style={{ color: "#fff" }}>
                            {s.ch.min}
                          </b>
                        </span>
                        <span>
                          {"Maks: "}
                          <b style={{ color: "#fff" }}>
                            {s.ch.max}
                          </b>
                        </span>
                        <span>
                          {"Oxirgi: "}
                          <b style={{ color: "#fff" }}>
                            {s.ch.last}
                          </b>
                        </span>
                      </div>
                    </div>
                  </div>
                  <div className="hd-tg" style={{ flex: "2 1 560px", minWidth: "0" }}>
                    {(s.tiles || []).map((t, t_i) => (<React.Fragment key={t_i}>
                      <button type="button" className={t.cls} onClick={t.pick} aria-pressed={t.on}>
                        <span style={{ fontSize: "12px", color: "#a9b0e8", fontWeight: "600", lineHeight: "1.3", minHeight: "31px" }}>
                          {t.l}
                        </span>
                        <span style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", gap: "6px" }}>
                          <b style={{ font: "700 22px/1.1 var(--hd-num)", color: "#fff", whiteSpace: "nowrap" }}>
                            {t.v}
                          </b>
                          <span style={{ fontSize: "11.5px", fontWeight: "700", color: t.dc, whiteSpace: "nowrap" }}>
                            {t.d}
                          </span>
                        </span>
                        <span style={{ position: "relative", display: "flex", flex: "1 1 26px", minHeight: "26px" }} onMouseLeave={t.mv.leave}>
                          <svg aria-hidden="true" viewBox="0 0 100 26" preserveAspectRatio="none" style={{ width: "100%", height: "100%", minHeight: "26px" }}>
                            <path d={t.area} fill={t.sc} opacity=".18" />
                            <path d={t.sp} fill="none" stroke={t.sc} strokeWidth="1.8" strokeLinejoin="round" />
                          </svg>
                          {t.mv.on && (<>
                            <span style={{ position: "absolute", top: "0", bottom: "0", left: t.mv.left, borderLeft: "1px dashed rgba(226,232,255,.5)", pointerEvents: "none" }}>
                            </span>
                            <span style={{ position: "absolute", left: t.mv.left, top: t.mv.top, width: "9px", height: "9px", margin: "-4.5px 0 0 -4.5px", borderRadius: "50%", background: t.sc, border: "2px solid #fff", boxShadow: `0 0 8px ${t.sc}`, pointerEvents: "none" }}>
                            </span>
                          </>)}
                          {(t.mv.zones || []).map((z, z_i) => (<React.Fragment key={z_i}>
                            <span onMouseEnter={z.enter} style={{ position: "absolute", top: "-4px", bottom: "-4px", left: z.x, width: z.w, cursor: "crosshair" }}>
                            </span>
                          </React.Fragment>))}
                          {t.mv.on && (<>
                            <span role="status" style={{ position: "absolute", bottom: "calc(100% + 6px)", left: t.mv.left, transform: t.mv.tx, zIndex: "6", display: "block", minWidth: "150px", padding: "8px 10px", borderRadius: "12px", background: "rgba(14,12,46,.94)", backdropFilter: "blur(10px)", border: "1px solid rgba(167,139,250,.5)", boxShadow: "0 12px 32px rgba(0,0,0,.5), 0 0 20px rgba(139,92,246,.35)", pointerEvents: "none", textAlign: "left", whiteSpace: "nowrap" }}>
                              <span style={{ display: "flex", alignItems: "center", gap: "5px", fontSize: "11.5px", fontWeight: "700", color: "#c4b5fd", marginBottom: "4px" }}>
                                <svg aria-hidden="true" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="#c4b5fd" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                                  <path d="M8 2v4M16 2v4M3 10h18M5 4h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z" />
                                </svg>
                                {t.mv.date}
                              </span>
                              {(t.mv.rows || []).map((mr, mr_i) => (<React.Fragment key={mr_i}>
                                <span style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "12px", lineHeight: "1.6" }}>
                                  <span style={{ width: "8px", height: "8px", borderRadius: "50%", flex: "none", background: mr.c, boxShadow: `0 0 8px ${mr.c}` }}>
                                  </span>
                                  <span style={{ color: "#a9b0e8", flex: "1" }}>
                                    {mr.n}
                                  </span>
                                  <b style={{ font: "700 13px var(--hd-num)", color: "#fff", marginLeft: "8px" }}>
                                    {mr.v}
                                  </b>
                                  <span style={{ fontSize: "11px", fontWeight: "700", color: mr.dc, marginLeft: "6px" }}>
                                    {mr.d}
                                  </span>
                                </span>
                              </React.Fragment>))}
                            </span>
                          </>)}
                        </span>
                        <span style={{ fontSize: "11px", color: "#8f96d0", minHeight: "14px" }}>
                          {t.sub}
                        </span>
                      </button>
                    </React.Fragment>))}
                  </div>
                </div>
              </section>
            </React.Fragment>))}
            <section data-rv="flow" className={v.flowCls} aria-label="Ma'lumot oqimi" style={{ position: "relative", overflow: "hidden", padding: "20px", borderRadius: "22px", background: "linear-gradient(135deg, rgba(30,27,90,.55), rgba(20,14,60,.6))", border: "1px solid rgba(165,180,252,.25)" }}>
              <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "baseline", gap: "8px", marginBottom: "18px" }}>
                <h2 style={{ margin: "0", font: "600 18px var(--hd-num)", color: "#fff" }}>
                  {"Ma'lumot oqimi"}
                </h2>
                <span style={{ fontSize: "12.5px", color: "#a9b0e8" }}>
                  {"PDF yuklangandan dashboardgacha bo'lgan yo'l"}
                </span>
              </div>
              <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: "0" }}>
                {(v.flow || []).map((f, f_i) => (<React.Fragment key={f_i}>
                  <div style={{ flex: "1 1 200px", display: "flex", alignItems: "center", minWidth: "0" }}>
                    <div style={{ flex: "1 1 auto", minWidth: "150px", padding: "14px", borderRadius: "16px", background: "rgba(12,11,40,.7)", border: `1px solid ${f.c}`, boxShadow: `0 0 22px ${f.glow}, inset 0 0 18px ${f.glow}` }}>
                      <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                        <span style={{ width: "38px", height: "38px", borderRadius: "11px", display: "grid", placeItems: "center", background: f.glow, flex: "none" }}>
                          <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke={f.c} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                            <path d={f.ic} />
                          </svg>
                        </span>
                        <b style={{ font: "600 15px var(--hd-num)", color: "#fff" }}>
                          {f.l}
                        </b>
                      </div>
                      <span style={{ display: "block", fontSize: "12px", color: "#c7cbff", marginTop: "8px", lineHeight: "1.4" }}>
                        {f.sub}
                      </span>
                    </div>
                    {f.arrow && (<>
                      <div aria-hidden="true" style={{ position: "relative", flex: "0 0 52px", height: "4px", borderRadius: "2px", background: `linear-gradient(90deg, ${f.c}, rgba(167,139,250,.4))`, overflow: "visible" }}>
                        <span className="hd-dot">
                        </span>
                      </div>
                    </>)}
                  </div>
                </React.Fragment>))}
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: "10px", marginTop: "18px" }}>
                {(v.fstats || []).map((k, k_i) => (<React.Fragment key={k_i}>
                  <div style={{ padding: "12px 14px", borderRadius: "14px", background: "rgba(255,255,255,.04)", border: "1px solid rgba(165,180,252,.16)" }}>
                    <span style={{ display: "block", fontSize: "12px", color: "#a9b0e8" }}>
                      {k.l}
                    </span>
                    <b style={{ display: "block", font: "700 20px var(--hd-num)", color: "#fff", marginTop: "4px" }}>
                      {k.v}
                    </b>
                  </div>
                </React.Fragment>))}
              </div>
            </section>
          </div>
        </div>
      </div>)
  }
}
