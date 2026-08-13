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

/**
 * The "install Eco-Shop" panel on the sign-in screen.
 *
 * Permanent and not dismissible: installing to the home screen is how the
 * department wants people to use this, and most will arrive at the sign-in
 * screen many times before they get round to it. It shows for everyone, new or
 * returning, and always offers a way forward:
 *
 * - Chrome and other browsers that offer installation: a one-tap Install button.
 * - iPhone: Safari has no install API, so it tells them where the button is.
 * - Anything else, including Chrome before it has decided to offer the prompt:
 *   the same instruction in browser-menu terms.
 *
 * The one case it hides is when the app is already installed and running
 * standalone, where telling someone to install it would be a bug, not a nudge.
 */
export function InstallHint() {
  const [available, setAvailable] = useState(
    () => !!(window as unknown as { deferredInstall?: InstallEvent }).deferredInstall,
  )

  useEffect(() => {
    const onAvail = () => setAvailable(true)
    window.addEventListener('installavailable', onAvail)
    return () => window.removeEventListener('installavailable', onAvail)
  }, [])

  if (isStandalone()) return null

  async function install() {
    const e = (window as unknown as { deferredInstall?: InstallEvent }).deferredInstall
    if (!e) return
    e.prompt()
    await e.userChoice
    ;(window as unknown as { deferredInstall?: InstallEvent }).deferredInstall = undefined
    // The browser now decides what happens. If they accepted, the next launch is
    // standalone and this panel stops appearing on its own.
    setAvailable(false)
  }

  return (
    <div className="install-hint">
      <span className="ih-text">
        <strong>📲 Install Eco-Shop on your phone</strong>
        <span className="ih-sub">It opens like an app, and you stay signed in.</span>
      </span>

      {available ? (
        <button className="btn btn-sm btn-primary" onClick={install}>
          Install
        </button>
      ) : (
        <span className="ih-how">
          {isIos() ? (
            <>
              Tap <strong>Share</strong>, then <strong>Add to Home Screen</strong>.
            </>
          ) : (
            <>
              Open your browser menu, then <strong>Install app</strong> or{' '}
              <strong>Add to Home screen</strong>.
            </>
          )}
        </span>
      )}
    </div>
  )
}
