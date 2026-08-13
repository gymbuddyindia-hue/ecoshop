import { useState } from 'react'
import { useAuth } from '../lib/auth'
import { Modal } from './Modal'

interface SignOutButtonProps {
  /** Extra classes for the trigger, so each screen keeps its own sizing. */
  className?: string
  label?: string
}

/**
 * Sign out, behind a confirmation.
 *
 * Signing out is one tap next to buttons people use all day, and the way back
 * in is a password many of them will have written down somewhere else. Losing a
 * session by accident in the middle of a delivery round is a real cost, so the
 * action asks first. The native app already confirms before signing out; this
 * brings the web app in line.
 */
export function SignOutButton({ className = 'btn btn-sm btn-ghost', label = 'Sign out' }: SignOutButtonProps) {
  const { user, logout } = useAuth()
  const [asking, setAsking] = useState(false)

  return (
    <>
      <button className={className} onClick={() => setAsking(true)}>
        {label}
      </button>

      {asking && (
        <Modal title="Sign out of Eco-Shop?" onClose={() => setAsking(false)}>
          <p className="muted">
            You are signed in as <strong>{user?.name || user?.phone}</strong>. To use Eco-Shop
            again you will need your mobile number and password.
          </p>
          <div className="modal-actions">
            <button className="btn btn-ghost" onClick={() => setAsking(false)} autoFocus>
              Stay signed in
            </button>
            <button className="btn btn-danger" onClick={logout}>
              Yes, sign out
            </button>
          </div>
        </Modal>
      )}
    </>
  )
}
