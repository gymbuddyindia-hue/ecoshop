import { useAuth } from '../lib/auth'
import { SignOutButton } from '../components/SignOutButton'
import { ProfilePanel, PasswordPanel } from './AccountPanels'
import { AddressBook } from './AddressBook'
import { NotificationSettings } from './NotificationSettings'
import './account.css'

/**
 * The account screen for both apps. Customers also manage their delivery
 * addresses here; farmers have no use for an address book, since deliveries go
 * from them to the customer.
 */
export function Account() {
  const { user } = useAuth()
  const isCustomer = user?.role === 'customer'
  // Only sellers are notified today, so a customer would be given a switch that
  // controls nothing.
  const isFarmer = user?.role === 'farmer'

  return (
    <div className="shop">
      <header className="shop-header">
        <div className="brand-line">
          <strong>Account</strong>
          <span>{user?.name || user?.phone}</span>
        </div>
      </header>

      <main className="shop-body">
        <ProfilePanel />
        {isCustomer && <AddressBook />}
        {isFarmer && <NotificationSettings />}
        <PasswordPanel />

        <section className="account-card">
          <h3>Sign out</h3>
          <p className="muted small">
            You will need your mobile number and password to sign back in.
          </p>
          <SignOutButton className="btn btn-ghost" />
        </section>
      </main>
    </div>
  )
}
