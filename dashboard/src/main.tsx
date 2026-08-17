import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './styles/global.css'
import { App } from './App.tsx'
import { ErrorBoundary } from './components/ErrorBoundary.tsx'

// PWA links, base-aware (BASE_URL is '/' in dev, '/static/' in the built app).
const base = import.meta.env.BASE_URL
function addHead(tag: string, attrs: Record<string, string>) {
  const el = document.createElement(tag)
  Object.entries(attrs).forEach(([k, v]) => el.setAttribute(k, v))
  document.head.appendChild(el)
}
addHead('link', { rel: 'manifest', href: `${base}manifest.webmanifest` })
addHead('link', { rel: 'apple-touch-icon', href: `${base}apple-touch-icon.png` })

// The service worker is served from the site root (see backend URL conf) so its
// scope covers the whole app, which the /static/-based assets cannot provide.
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').catch(() => {})
  })
}

// Capture Chrome/Android's install prompt as early as possible (it can fire
// before the UI mounts) so the "Install app" button can trigger it later.
window.addEventListener('beforeinstallprompt', (e) => {
  e.preventDefault()
  ;(window as unknown as { deferredInstall?: Event }).deferredInstall = e
  window.dispatchEvent(new Event('installavailable'))
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ErrorBoundary>
      <App />
    </ErrorBoundary>
  </StrictMode>,
)
