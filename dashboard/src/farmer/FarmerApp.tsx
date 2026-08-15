import { Navigate, NavLink, Route, Routes } from 'react-router-dom'
import { MyListings } from './MyListings'
import { NewListing } from './NewListing'
import { ListingDetail } from './ListingDetail'
import { FarmerOrders } from './FarmerOrders'
import { Account } from '../account/Account'
import { CartProvider, useCart } from '../customer/cart'
import { Shop } from '../customer/Shop'
import { Section } from '../customer/Section'
import { Product } from '../customer/Product'
import { Cart } from '../customer/CartPage'
import { Checkout } from '../customer/Checkout'
import { Orders as Purchases } from '../customer/Orders'
import { useUnreadCount } from '../lib/notifications'
import '../customer/customer.css'

/**
 * A farmer both sells and buys, so this carries two worlds at once.
 *
 * The buying half reuses the customer screens exactly rather than copying them,
 * so there is one shop to maintain and no chance of the two drifting apart.
 *
 * Five tabs is the most a phone bottom bar can hold legibly, which is why the
 * two order lists share the Orders tab and link across to each other. They are
 * never merged into one list: produce a farmer must pick and hand over is not
 * the same thing as produce they bought, and a single "Orders" screen holding
 * both is the surest way to make someone deliver their own shopping.
 */
function TabBar() {
  const cls = ({ isActive }: { isActive: boolean }) => (isActive ? 'active' : '')
  const { count } = useCart()
  // Unread notifications are all about orders to deliver, so the count belongs
  // on that tab: a farmer sees there is work before opening anything.
  const { data } = useUnreadCount()
  const unread = data?.unread ?? 0

  return (
    <nav className="tabbar">
      <NavLink to="/shop" className={cls}>
        <span className="tab-ico">🛍️</span>
        Shop
      </NavLink>
      <NavLink to="/cart" className={cls}>
        <span className="tab-ico">
          🛒{count > 0 && <span className="badge">{count}</span>}
        </span>
        Cart
      </NavLink>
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
    <CartProvider>
      <Routes>
        {/* Selling */}
        <Route path="/my-listings" element={<MyListings />} />
        <Route path="/new-listing" element={<NewListing />} />
        <Route path="/listing/:id" element={<ListingDetail />} />
        <Route path="/my-orders" element={<FarmerOrders />} />

        {/* Buying, on the same screens a customer uses */}
        <Route path="/shop" element={<Shop />} />
        <Route path="/section/:slug" element={<Section />} />
        <Route path="/product/:id" element={<Product />} />
        <Route path="/cart" element={<Cart />} />
        <Route path="/checkout" element={<Checkout />} />
        <Route path="/orders" element={<Purchases />} />

        <Route path="/account" element={<Account />} />
        {/* Selling is the job a farmer opened the app to do, so it opens there. */}
        <Route path="*" element={<Navigate to="/my-listings" replace />} />
      </Routes>
      <TabBar />
    </CartProvider>
  )
}
