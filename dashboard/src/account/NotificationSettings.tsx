import { useNotificationPreferences } from '../lib/notifications'

/**
 * The farmer's notification switch, in the settings screen where they would
 * look for it. Turning it off stops new notifications being raised for them at
 * all, so it is a real off, not a hidden badge.
 */
export function NotificationSettings() {
  const { preferences, isLoading, update } = useNotificationPreferences()
  const on = preferences?.order_placed ?? true

  return (
    <section className="account-card">
      <h3>Notifications</h3>

      <label className="switch-row">
        <input
          type="checkbox"
          checked={on}
          disabled={isLoading || update.isPending}
          onChange={(e) => update.mutate({ order_placed: e.target.checked })}
        />
        <span>
          <strong>Tell me when an order is placed</strong>
          <span className="muted small">
            You will see a count on the Orders tab when someone buys your produce.
          </span>
        </span>
      </label>

      {update.isError && (
        <p className="error-text">Could not save that. Please try again.</p>
      )}
    </section>
  )
}
