import { useAuth } from './lib/auth'
import './customer/customer.css'

/** Farmers use the Android app for their tools today. A web version of the
 *  farmer flows (listings, photos, deliveries) is the next phase. */
export function FarmerNotice() {
  const { user, logout } = useAuth()
  return (
    <div className="welcome">
      <div className="welcome-mark">🧑‍🌾</div>
      <h1>Hello{user?.name ? `, ${user.name}` : ''}</h1>
      <p className="sub">Farmer tools</p>
      <div className="notice" style={{ textAlign: 'center' }}>
        Farmer features (listing produce, adding photos, deliveries, the department UPI QR) are in
        the Eco-Shop Android app. A web version is coming soon. Please use the app for now, or ask
        the office for help.
      </div>
      <button
        className="btn btn-ghost"
        style={{ width: '100%', justifyContent: 'center' }}
        onClick={logout}
      >
        Sign out
      </button>
    </div>
  )
}
