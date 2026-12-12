/* HET AJ Qashqadaryo (ASKUE ma'lumot) — service worker.
   Qoidalar: /api/* hech qachon keshlanmaydi (ma'lumot doim jonli); sahifalar — avval tarmoq, internet bo'lmasa offline.html;
   /assets/* (nomida xesh bor, o'zgarmaydi) — keshdan; boshqa statik fayllar — keshdan beriladi va fonda yangilanadi.
   VERSION o'zgarsa (yangi sw.js) eski keshlar o'chiriladi. */
const VERSION = 'v1'
const STATIC = `askue-static-${VERSION}`
const ASSETS = `askue-assets-${VERSION}`
const PRECACHE = ['/offline.html', '/icons/icon-192.png', '/icons/icon-512.png', '/mark.svg', '/logo-dark.svg']
const MAX_ASSETS = 160

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(STATIC).then((c) => c.addAll(PRECACHE)).then(() => self.skipWaiting()))
})

self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys()
    .then((keys) => Promise.all(keys.filter((k) => k.startsWith('askue-') && ![STATIC, ASSETS].includes(k)).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()))
})

self.addEventListener('message', (e) => { if (e.data === 'skip-waiting') self.skipWaiting() })

async function trim(name, max) {
  const c = await caches.open(name)
  const keys = await c.keys()
  for (let i = 0; i < keys.length - max; i++) await c.delete(keys[i])
}

self.addEventListener('fetch', (e) => {
  const req = e.request
  if (req.method !== 'GET') return
  const url = new URL(req.url)
  if (url.origin !== self.location.origin) return                 // xarita plitkalari va boshqa saytlar — brauzerning o'zi
  if (url.pathname.startsWith('/api/')) return                     // ma'lumotlar: faqat tarmoq, keshsiz

  if (req.mode === 'navigate') {                                   // sahifa: avval tarmoq
    e.respondWith(fetch(req)
      .then((res) => (res.status >= 500 ? caches.match('/offline.html').then((o) => o || res) : res))   // server o'chiq (502/530)
      .catch(() => caches.match('/offline.html')))
    return
  }
  if (url.pathname.startsWith('/assets/')) {                       // xeshli build fayllari: keshdan
    e.respondWith(caches.match(req).then((hit) => hit || fetch(req).then((res) => {
      if (res.ok) { const copy = res.clone(); caches.open(ASSETS).then((c) => c.put(req, copy)).then(() => trim(ASSETS, MAX_ASSETS)) }
      return res
    })))
    return
  }
  if (/\.(png|svg|ico|webmanifest|woff2?|ttf)$/.test(url.pathname)) { // ikonka, logo, shriftlar: keshdan + fonda yangilash
    e.respondWith(caches.open(STATIC).then((c) => c.match(req).then((hit) => {
      const net = fetch(req).then((res) => { if (res.ok) c.put(req, res.clone()); return res }).catch(() => hit)
      return hit || net
    })))
  }
})
