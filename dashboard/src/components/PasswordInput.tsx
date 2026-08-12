import { useState } from 'react'
import './password-input.css'

interface PasswordInputProps {
  value: string
  onChange: (value: string) => void
  /** 'current-password' when signing in, 'new-password' when setting one. */
  autoComplete?: string
  placeholder?: string
  required?: boolean
  autoFocus?: boolean
}

/**
 * Password box with a show/hide eye, matching what the native app already does.
 *
 * Typing a password blind on a phone keyboard is the most common reason a login
 * fails for someone who knows their password perfectly well, so being able to
 * check what was typed is worth more here than the shoulder-surfing risk. It
 * starts hidden and every press flips it back.
 */
export function PasswordInput({
  value,
  onChange,
  autoComplete = 'current-password',
  placeholder,
  required,
  autoFocus,
}: PasswordInputProps) {
  const [visible, setVisible] = useState(false)

  return (
    <div className="password-wrap">
      <input
        className="input password-input"
        type={visible ? 'text' : 'password'}
        autoComplete={autoComplete}
        placeholder={placeholder}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        required={required}
        autoFocus={autoFocus}
      />
      <button
        type="button"
        className="password-eye"
        onClick={() => setVisible((v) => !v)}
        aria-label={visible ? 'Hide password' : 'Show password'}
        aria-pressed={visible}
        // Keeps the toggle out of the tab order between the field and the submit
        // button, so keyboard users are not interrupted by it.
        tabIndex={-1}
      >
        {visible ? '🙈' : '👁️'}
      </button>
    </div>
  )
}
