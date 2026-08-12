import { Navigate, NavLink, Route, Routes } from 'react-router-dom'
import { MyListings } from './MyListings'
import { NewListing } from './NewListing'
import { ListingDetail } from './ListingDetail'
import { FarmerOrders } from './FarmerOrders'
import { Account } from '../account/Account'
import { useUnreadCount } from '../lib/notifications'
import '../customer/customer.css'

function TabBar() {
  const cls = ({ isActive }: { isActive: boolean }) => (isActive ? 'active' : '')
  // Unread notifications are all about orders, so the count belongs on that tab:
  // a farmer sees there is something new before opening anything.
  const { data } = useUnreadCount()
  const unread = data?.unread ?? 0
  return (
    <nav className="tabbar">
      <NavLink to="/my-listings" className={cls}>
        <span className="tab-ico">🧺</span>
        Listings
      </NavLink>
      <NavLink to="/my-orders" className={cls}>
        <span className="tab-ico">
          📦{unread > 0 && <span className="badge">{unread > 9 ? '9+' : unread}</span>}
        </span>
        Orders
      </NavLink>
      <NavLink to="/account" className={cls}>
        <span className="tab-ico">👤</span>
        Account
      </NavLink>
    </nav>
  )
}

export function FarmerApp() {
  return (
    <>
      <Routes>
        <Route path="/my-listings" element={<MyListings />} />
        <Route path="/new-listing" element={<NewListing />} />
        <Route path="/listing/:id" element={<ListingDetail />} />
        <Route path="/my-orders" element={<FarmerOrders />} />
        <Route path="/account" element={<Account />} />
        <Route path="*" element={<Navigate to="/my-listings" replace />} />
      </Routes>
      <TabBar />
    </>
  )
}
