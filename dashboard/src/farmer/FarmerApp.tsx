import { Navigate, NavLink, Route, Routes } from 'react-router-dom'
import { MyListings } from './MyListings'
import { NewListing } from './NewListing'
import { ListingDetail } from './ListingDetail'
import { FarmerOrders } from './FarmerOrders'
import '../customer/customer.css'

function TabBar() {
  const cls = ({ isActive }: { isActive: boolean }) => (isActive ? 'active' : '')
  return (
    <nav className="tabbar">
      <NavLink to="/my-listings" className={cls}>
        <span className="tab-ico">🧺</span>
        Listings
      </NavLink>
      <NavLink to="/my-orders" className={cls}>
        <span className="tab-ico">📦</span>
        Orders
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
        <Route path="*" element={<Navigate to="/my-listings" replace />} />
      </Routes>
      <TabBar />
    </>
  )
}
