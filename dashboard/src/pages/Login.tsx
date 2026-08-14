import { useState, type FormEvent } from 'react'
import { useAuth } from '../lib/auth'
import { Credit } from '../lib/Credit'
import './login.css'

export function Login() {
  const { login } = useAuth()
  const [phone, setPhone] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      await login(phone.trim(), password)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not sign in.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="login-screen">
      <div className="login-art" aria-hidden>
        <img
          className="login-mark"
          src={`${import.meta.env.BASE_URL}logo.png`}
          alt="Makkaraparamba Eco Shop"
          width={120}
          height={120}
        />
        <h2>Eco-Shop</h2>
        <p>Makkaraparamba Agricultural Office</p>
        <p>Department of Agriculture</p>
      </div>

      <div className="login-panel">
        <form className="login-form" onSubmit={onSubmit}>
          <h1>Controller sign in</h1>
          <p className="muted">Use your registered mobile number and password.</p>

          <label className="field">
            <span>Mobile number</span>
            <input
              className="input"
              inputMode="numeric"
              autoComplete="username"
              placeholder="9000000001"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              required
            />
          </label>

          <label className="field">
            <span>Password</span>
            <input
              className="input"
              type="password"
              autoComplete="current-password"
              placeholder="••••••"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </label>

          {error && <div className="login-error">{error}</div>}

          <button className="btn btn-primary login-submit" disabled={busy}>
            {busy ? 'Signing in…' : 'Sign in'}
          </button>
        </form>
        <Credit />
      </div>
    </div>
  )
}
