import { useEffect, useState } from 'react'

interface InstallEvent extends Event {
  prompt: () => void
  userChoice: Promise<{ outcome: string }>
}

function isIos(): boolean {
  return /iphone|ipad|ipod/i.test(navigator.userAgent)
}
function isStandalone(): boolean {
  return (
    window.matchMedia('(display-mode: standalone)').matches ||
    (navigator as unknown as { standalone?: boolean }).standalone === true
  )
}

/** A small, dismissible "install the app" prompt.
 *  - Android / Chrome / desktop: a one-tap Install button (uses the captured
 *    beforeinstallprompt event).
 *  - iOS Safari: brief Add-to-Home-Screen instructions (iOS has no prompt API).
 *  Hidden once installed (standalone) or dismissed. */
export function InstallHint() {
  const [available, setAvailable] = useState(
    () => !!(window as unknown as { deferredInstall?: InstallEvent }).deferredInstall,
  )
  const [dismissed, setDismissed] = useState(
    () => sessionStorage.getItem('ecoshop_install_dismissed') === '1',
  )

  useEffect(() => {
    const onAvail = () => setAvailable(true)
    window.addEventListener('installavailable', onAvail)
    return () => window.removeEventListener('installavailable', onAvail)
  }, [])

  if (dismissed || isStandalone()) return null
  // Show if Chrome offered an install, or on iOS Safari (manual instructions).
  if (!available && !isIos()) return null

  function dismiss() {
    sessionStorage.setItem('ecoshop_install_dismissed', '1')
    setDismissed(true)
  }
  async function install() {
    const e = (window as unknown as { deferredInstall?: InstallEvent }).deferredInstall
    if (!e) return
    e.prompt()
    await e.userChoice
    ;(window as unknown as { deferredInstall?: InstallEvent }).deferredInstall = undefined
    dismiss()
  }

  return (
    <div className="install-hint">
      <span className="ih-text">📲 Install Eco-Shop for a faster, app-like experience.</span>
      {available ? (
        <button className="btn btn-sm btn-primary" onClick={install}>
          Install
        </button>
      ) : (
        <span className="ih-ios">
          Tap Share, then <strong>Add to Home Screen</strong>
        </span>
      )}
      <button className="ih-close" onClick={dismiss} aria-label="Dismiss">
        ×
      </button>
    </div>
  )
}
