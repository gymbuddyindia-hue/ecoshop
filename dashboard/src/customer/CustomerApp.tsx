import { Navigate, NavLink, Route, Routes } from 'react-router-dom'
import { CartProvider, useCart } from './cart'
import { Shop } from './Shop'
import { Section } from './Section'
import { Product } from './Product'
import { Cart } from './CartPage'
import { Checkout } from './Checkout'
import { Orders } from './Orders'
import { Account } from '../account/Account'
import './customer.css'

function TabBar() {
  const { count } = useCart()
  const cls = ({ isActive }: { isActive: boolean }) => (isActive ? 'active' : '')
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
      <NavLink to="/orders" className={cls}>
        <span className="tab-ico">📦</span>
        Orders
      </NavLink>
      <NavLink to="/account" className={cls}>
        <span className="tab-ico">👤</span>
        Account
      </NavLink>
    </nav>
  )
}

export function CustomerApp() {
  return (
    <CartProvider>
      <Routes>
        <Route path="/shop" element={<Shop />} />
        <Route path="/section/:slug" element={<Section />} />
        <Route path="/product/:id" element={<Product />} />
        <Route path="/cart" element={<Cart />} />
        <Route path="/checkout" element={<Checkout />} />
        <Route path="/orders" element={<Orders />} />
        <Route path="/account" element={<Account />} />
        <Route path="*" element={<Navigate to="/shop" replace />} />
      </Routes>
      <TabBar />
    </CartProvider>
  )
}
