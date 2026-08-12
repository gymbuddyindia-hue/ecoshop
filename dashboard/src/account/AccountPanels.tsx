import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { api, ApiError, tokenStore } from '../lib/api'
import { useAuth } from '../lib/auth'
import { PasswordInput } from '../components/PasswordInput'
import type { User } from '../lib/types'

/**
 * The two account panels every signed-in person gets, customer or farmer:
 * their details, and changing their own password.
 */

export function ProfilePanel() {
  const { user, refreshUser } = useAuth()
  const [name, setName] = useState(user?.name ?? '')
  const [saved, setSaved] = useState(false)

  const save = useMutation({
    mutationFn: () =>
      api<User>('/api/auth/me/', { method: 'PATCH', body: { name: name.trim() } }),
    onSuccess: async () => {
      await refreshUser()
      setSaved(true)
      window.setTimeout(() => setSaved(false), 2500)
    },
  })
  const errorMsg = save.error instanceof ApiError ? save.error.message : ''
  const unchanged = name.trim() === (user?.name ?? '')

  return (
    <section className="account-card">
      <h3>Your details</h3>

      <label className="field">
        <span>Your name</span>
        <input
          className="input"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="The name deliveries are made to"
        />
      </label>

      <label className="field">
        <span>Mobile number</span>
        <input className="input" value={user?.phone ?? ''} readOnly disabled />
      </label>
      <p className="muted small">
        Your mobile number is how you sign in, so it cannot be changed here. Ask the agricultural
        office if it needs to change.
      </p>

      {errorMsg && <p className="error-text">{errorMsg}</p>}
      {saved && <p className="notice">Your details have been saved.</p>}

      <button
        className="btn btn-primary"
        onClick={() => save.mutate()}
        disabled={save.isPending || unchanged}
      >
        {save.isPending ? 'Saving…' : 'Save details'}
      </button>
    </section>
  )
}

export function PasswordPanel() {
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirm, setConfirm] = useState('')
  const [done, setDone] = useState(false)
  const [mismatch, setMismatch] = useState('')

  const change = useMutation({
    mutationFn: () =>
      api<{ access: string; refresh: string }>('/api/auth/me/change-password/', {
        method: 'POST',
        body: { current_password: current, new_password: next },
      }),
    onSuccess: (tokens) => {
      // The server signs every device out and hands this one a fresh pair, so
      // store it or the next request would fail with the revoked token.
      tokenStore.set(tokens.access, tokens.refresh)
      setCurrent('')
      setNext('')
      setConfirm('')
      setDone(true)
    },
  })
  const errorMsg = change.error instanceof ApiError ? change.error.message : ''

  function submit() {
    setDone(false)
    if (next !== confirm) {
      setMismatch('The two new passwords do not match.')
      return
    }
    setMismatch('')
    change.mutate()
  }

  return (
    <section className="account-card">
      <h3>Change password</h3>

      <label className="field">
        <span>Current password</span>
        <PasswordInput value={current} onChange={setCurrent} autoComplete="current-password" />
      </label>

      <label className="field">
        <span>New password</span>
        <PasswordInput value={next} onChange={setNext} autoComplete="new-password" />
      </label>

      <label className="field">
        <span>New password again</span>
        <PasswordInput value={confirm} onChange={setConfirm} autoComplete="new-password" />
      </label>

      {mismatch && <p className="error-text">{mismatch}</p>}
      {errorMsg && <p className="error-text">{errorMsg}</p>}
      {done && (
        <p className="notice">
          Your password has been changed. Any other phone or computer signed in to this account has
          been signed out.
        </p>
      )}

      <button
        className="btn btn-primary"
        onClick={submit}
        disabled={change.isPending || !current || !next || !confirm}
      >
        {change.isPending ? 'Saving…' : 'Change password'}
      </button>
    </section>
  )
}
