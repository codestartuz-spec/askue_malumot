// Ilova (PWA) sifatida o'rnatish: service worker, o'rnatish taklifi (bir marta, qurilma bo'yicha) va ilova rejimini aniqlash.
import { useEffect, useState } from 'react'

const K_DISMISS = 'askue_pwa_dismissed'      // ✕ bosilgan — taklif shu qurilmada boshqa chiqmaydi
const K_INSTALLED = 'askue_pwa_installed'    // shu qurilmada o'rnatilgan
let deferred = null                          // Chrome/Edge/Android: beforeinstallprompt hodisasi
const subs = new Set()
const emit = () => subs.forEach((f) => f())
const get = (k) => { try { return !!localStorage.getItem(k) } catch { return false } }
const put = (k) => { try { localStorage.setItem(k, new Date().toISOString()) } catch { /* xususiy rejim */ } }

const ua = typeof navigator !== 'undefined' ? navigator.userAgent : ''
export const isIOS = /iphone|ipad|ipod/i.test(ua) || (typeof navigator !== 'undefined' && navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)
export const isMacSafari = !isIOS && /Macintosh/.test(ua) && /Safari/.test(ua) && !/Chrome|Chromium|CriOS|Edg|OPR|Firefox|FxiOS/.test(ua)
export const isStandalone = () => ['standalone', 'fullscreen', 'minimal-ui', 'window-controls-overlay']
  .some((m) => window.matchMedia(`(display-mode: ${m})`).matches) || window.navigator.standalone === true

export function initPwa() {
  window.addEventListener('beforeinstallprompt', (e) => { e.preventDefault(); deferred = e; emit() })
  window.addEventListener('appinstalled', () => { deferred = null; put(K_INSTALLED); emit() })
  if (isStandalone()) put(K_INSTALLED)
  window.matchMedia('(display-mode: standalone)').addEventListener?.('change', emit)
  if ('serviceWorker' in navigator && import.meta.env.PROD) {
    window.addEventListener('load', () => { navigator.serviceWorker.register('/sw.js').catch(() => {}) })
  }
}

export function usePwa() {
  const [, tick] = useState(0)
  useEffect(() => { const f = () => tick((x) => x + 1); subs.add(f); return () => { subs.delete(f) } }, [])
  const standalone = isStandalone()
  return {
    standalone,
    canPrompt: !!deferred,                       // brauzer o'rnatish oynasini ko'rsata oladi
    manual: isIOS || isMacSafari,                // Safari: faqat qo'lda (yo'riqnoma)
    ios: isIOS,
    // bosh sahifadagi taklif: ilova ichida emas, o'rnatilmagan, ✕ bosilmagan va o'rnatish mumkin bo'lsa
    offer: !standalone && !get(K_DISMISS) && !get(K_INSTALLED) && (!!deferred || isIOS || isMacSafari),
  }
}

export async function promptInstall() {
  if (!deferred) return 'none'
  const e = deferred
  deferred = null
  e.prompt()
  const r = await e.userChoice.catch(() => ({ outcome: 'dismissed' }))
  if (r.outcome === 'accepted') put(K_INSTALLED)
  emit()
  return r.outcome
}

export function dismissOffer() { put(K_DISMISS); emit() }
