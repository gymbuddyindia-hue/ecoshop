import './approval-notice.css'

/**
 * "That has been sent to the Primary Controller."
 *
 * Shown at the top of a page after a secondary controller pressed a guarded
 * button. The one thing it must get across is that nothing has changed yet: a
 * quiet success message here would leave someone believing an order was written
 * off when it was only asked about.
 */
export function ApprovalNotice({
  message,
  onDismiss,
}: {
  message: string
  onDismiss: () => void
}) {
  return (
    <div className="approval-notice" role="status">
      <span className="approval-notice-icon" aria-hidden>
        🛡️
      </span>
      <p>{message}</p>
      <button className="btn btn-ghost btn-sm" onClick={onDismiss}>
        Close
      </button>
    </div>
  )
}
