import { useState, type FormEvent } from 'react'
import { useAuth } from './lib/auth'
import { signup as apiSignup, ApiError } from './lib/api'
import { InstallHint } from './customer/InstallHint'
import { Credit } from './lib/Credit'
import { PasswordInput } from './components/PasswordInput'
import './customer/customer.css'

export function Welcome() {
  const { login } = useAuth()
  const [mode, setMode] = useState<'login' | 'signup'>('login')
  const [phone, setPhone] = useState('')
  const [name, setName] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  // Phones get borrowed here. Saying so shortens the session to a few hours,
  // so a forgotten sign-out stops mattering by the evening.
  const [sharedDevice, setSharedDevice] = useState(false)

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      if (mode === 'signup') {
        await apiSignup(phone.trim(), name.trim(), password)
      }
      await login(phone.trim(), password, sharedDevice)
      // On success the app re-routes by role automatically.
    } catch (err) {
      setError(err instanceof ApiError ? err.message : mode === 'signup' ? 'Could not create the account.' : 'Could not sign in.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="welcome">
      <img
        className="welcome-mark"
        src={`${import.meta.env.BASE_URL}logo.png`}
        alt="Makkaraparamba Eco Shop, Department of Agriculture Development and Farmers' Welfare"
        width={96}
        height={96}
      />
      <h1>Eco-Shop</h1>
      <p className="sub">C/o Makkaraparamba Agricultural Office</p>

      <form onSubmit={onSubmit}>
        <label className="field">
          <span>Mobile number</span>
          <input
            className="input"
            inputMode="numeric"
            autoComplete="username"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            required
          />
        </label>

        {mode === 'signup' && (
          <label className="field">
            <span>Your name</span>
            <input className="input" value={name} onChange={(e) => setName(e.target.value)} />
          </label>
        )}

        <label className="field">
          <span>Password</span>
          <PasswordInput
            value={password}
            onChange={setPassword}
            autoComplete={mode === 'signup' ? 'new-password' : 'current-password'}
            required
          />
        </label>

        <label className="shared-device">
          <input
            type="checkbox"
            checked={sharedDevice}
            onChange={(e) => setSharedDevice(e.target.checked)}
          />
          <span>
            This phone is not mine
            <span className="shared-device-hint">
              {sharedDevice
                ? 'You will be signed out after a few hours. Use Sign out when you finish.'
                : 'Tick this on a borrowed phone. Otherwise you stay signed in for a month.'}
            </span>
          </span>
        </label>

        {error && <p className="error-text">{error}</p>}

        <button
          className="btn btn-primary"
          style={{ width: '100%', justifyContent: 'center', padding: '0.85rem' }}
          disabled={busy || !phone || !password}
        >
          {busy ? 'Please wait…' : mode === 'signup' ? 'Create account' : 'Sign in'}
        </button>
      </form>

      <div className="switch">
        {mode === 'login' ? (
          <>
            New customer?{' '}
            <button onClick={() => { setMode('signup'); setError('') }}>Create an account</button>
          </>
        ) : (
          <>
            Already have an account?{' '}
            <button onClick={() => { setMode('login'); setError('') }}>Sign in</button>
          </>
        )}
      </div>

      <InstallHint />
      <Credit />
    </div>
  )
}
