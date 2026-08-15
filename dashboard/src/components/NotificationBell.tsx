import { useEffect, useRef, useState } from 'react'
import {
  useNewNotificationFlash,
  useNotificationActions,
  useNotificationPreferences,
  useNotifications,
  useUnreadCount,
} from '../lib/notifications'
import type { AppNotification } from '../lib/types'
import './notification-bell.css'

interface NotificationBellProps {
  /** Where tapping a notification about an order should go. */
  orderHref: string
  onOpenOrder: (href: string) => void
  /**
   * Show the on/off switch inside the panel. The dashboard has no settings
   * screen, so that is the only place a controller can reach it; the apps have
   * an Account screen and put it there instead.
   */
  showPreference?: boolean
}

export function NotificationBell({
  orderHref,
  onOpenOrder,
  showPreference = false,
}: NotificationBellProps) {
  const [open, setOpen] = useState(false)
  const wrapRef = useRef<HTMLDivElement>(null)

  const { data: count } = useUnreadCount()
  const unread = count?.unread ?? 0
  const { data: notifications } = useNotifications(open)
  const { markRead, markAllRead } = useNotificationActions()

  // Clicking anywhere else closes the panel, as a dropdown is expected to.
  useEffect(() => {
    if (!open) return
    function onDocClick(e: MouseEvent) {
      if (!wrapRef.current?.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', onDocClick)
    return () => document.removeEventListener('mousedown', onDocClick)
  }, [open])

  function openNotification(n: AppNotification) {
    if (!n.is_read) markRead.mutate(n.id)
    setOpen(false)
    // An approval request is not about one order (most are about a pincode, a
    // farmer or a charge), so it opens the queue where they all read alike.
    if (n.kind === 'approval_requested') onOpenOrder('/approvals')
    else if (n.order !== null) onOpenOrder(orderHref)
  }

  return (
    <div className="bell-wrap" ref={wrapRef}>
      <button
        className="bell-btn"
        onClick={() => setOpen((v) => !v)}
        aria-label={unread > 0 ? `Notifications, ${unread} unread` : 'Notifications'}
        aria-expanded={open}
      >
        <span aria-hidden>🔔</span>
        {unread > 0 && <span className="bell-badge">{unread > 9 ? '9+' : unread}</span>}
      </button>

      {open && (
        <div className="bell-panel" role="dialog" aria-label="Notifications">
          <div className="bell-head">
            <strong>Notifications</strong>
            {unread > 0 && (
              <button
                className="btn btn-ghost btn-sm"
                onClick={() => markAllRead.mutate()}
                disabled={markAllRead.isPending}
              >
                Mark all read
              </button>
            )}
          </div>

          <div className="bell-list">
            {(notifications ?? []).length === 0 && (
              <p className="bell-empty">Nothing yet. New orders will appear here.</p>
            )}
            {(notifications ?? []).map((n) => (
              <button
                key={n.id}
                className={`bell-item${n.is_read ? '' : ' is-unread'}`}
                onClick={() => openNotification(n)}
              >
                <span className="bell-item-title">{n.title}</span>
                <span className="bell-item-body">{n.body}</span>
                <span className="bell-item-time">{timeAgo(n.created_at)}</span>
              </button>
            ))}
          </div>

          {showPreference && <PreferenceSwitch />}
        </div>
      )}
    </div>
  )
}

function PreferenceSwitch() {
  const { preferences, isLoading, update } = useNotificationPreferences()
  const on = preferences?.order_placed ?? true

  return (
    <label className="bell-pref">
      <input
        type="checkbox"
        checked={on}
        disabled={isLoading || update.isPending}
        onChange={(e) => update.mutate({ order_placed: e.target.checked })}
      />
      <span>Tell me when an order is placed</span>
    </label>
  )
}

/** A banner for a notification that arrived while the screen was open. */
export function NewOrderFlash() {
  const { data: count } = useUnreadCount()
  const flash = useNewNotificationFlash(count?.unread)
  if (!flash) return null
  return (
    <div className="new-flash" role="status">
      A new order has just come in.
    </div>
  )
}

function timeAgo(iso: string): string {
  const seconds = Math.round((Date.now() - new Date(iso).getTime()) / 1000)
  if (seconds < 60) return 'just now'
  const minutes = Math.round(seconds / 60)
  if (minutes < 60) return `${minutes} min ago`
  const hours = Math.round(minutes / 60)
  if (hours < 24) return `${hours} hr ago`
  return new Date(iso).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })
}
