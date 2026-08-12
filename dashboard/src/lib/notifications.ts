/**
 * Notification state shared by the dashboard and the farmer app.
 *
 * Delivery is by polling, not push: the app asks for the unread count on a
 * timer and whenever the window regains focus. That works on every phone and
 * browser the department's people actually use, with no permission prompt and
 * no keys to manage. The cost is that a notification is seen when the app is
 * open, not while it is closed. See NOTIFICATIONS.md for what real background
 * push would add.
 */

import { useEffect, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, apiList } from './api'
import type { AppNotification, NotificationPreferences } from './types'

/** Slow enough to be invisible on a free server, quick enough for a counter. */
const POLL_MS = 30_000

export function useUnreadCount() {
  return useQuery({
    queryKey: ['notifications', 'unread'],
    queryFn: () => api<{ unread: number }>('/api/notifications/unread-count/'),
    refetchInterval: POLL_MS,
    // Keep counting while the tab sits in the background. The office leaves the
    // dashboard open behind other windows all day, and a badge that only wakes
    // up when they happen to click the tab would tell them nothing they could
    // not already see by opening Orders.
    refetchIntervalInBackground: true,
    // And be current the instant they do come back to it.
    refetchOnWindowFocus: true,
  })
}

export function useNotifications(enabled: boolean) {
  return useQuery({
    queryKey: ['notifications', 'list'],
    queryFn: () => apiList<AppNotification>('/api/notifications/'),
    enabled,
  })
}

export function useNotificationActions() {
  const qc = useQueryClient()
  const refresh = () => qc.invalidateQueries({ queryKey: ['notifications'] })

  const markRead = useMutation({
    mutationFn: (id: number) => api(`/api/notifications/${id}/read/`, { method: 'POST' }),
    onSuccess: refresh,
  })

  const markAllRead = useMutation({
    mutationFn: () => api('/api/notifications/read-all/', { method: 'POST' }),
    onSuccess: refresh,
  })

  return { markRead, markAllRead }
}

export function useNotificationPreferences() {
  const qc = useQueryClient()

  const query = useQuery({
    queryKey: ['notification-preferences'],
    queryFn: () => api<NotificationPreferences>('/api/notifications/preferences/'),
  })

  const update = useMutation({
    mutationFn: (patch: Partial<NotificationPreferences>) =>
      api<NotificationPreferences>('/api/notifications/preferences/', {
        method: 'PATCH',
        body: patch,
      }),
    onSuccess: (updated) => {
      qc.setQueryData(['notification-preferences'], updated)
      // Turning them back on should not wait for the next poll to show anything.
      qc.invalidateQueries({ queryKey: ['notifications'] })
    },
  })

  return { preferences: query.data, isLoading: query.isLoading, update }
}

/**
 * True for a few seconds after the unread count goes up, so a screen can show a
 * banner without the user having to be looking at the bell.
 *
 * Only a rise counts. Reading notifications lowers the count, and that must not
 * announce anything.
 */
export function useNewNotificationFlash(unread: number | undefined): boolean {
  const [flash, setFlash] = useState(false)
  const previous = useRef<number | undefined>(undefined)

  useEffect(() => {
    if (unread === undefined) return
    const before = previous.current
    previous.current = unread
    // The first reading is the starting point, not an arrival.
    if (before === undefined || unread <= before) return
    setFlash(true)
    const timer = window.setTimeout(() => setFlash(false), 6000)
    return () => window.clearTimeout(timer)
  }, [unread])

  return flash
}
