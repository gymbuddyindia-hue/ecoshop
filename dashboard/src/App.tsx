import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { ConfirmProvider } from './components/Confirm'
import { AuthProvider, useAuth } from './lib/auth'
import { Welcome } from './Welcome'
import { CustomerApp } from './customer/CustomerApp'
import { FarmerApp } from './farmer/FarmerApp'
import { Layout } from './components/Layout'
import { Orders } from './pages/Orders'
import { Approvals } from './pages/Approvals'
import { Listings } from './pages/Listings'
import { PhotoChecks } from './pages/PhotoChecks'
import { Inventory } from './pages/Inventory'
import { Catalogue } from './pages/Catalogue'
import { Farmers } from './pages/Farmers'
import { Controllers } from './pages/Controllers'
import { Customers } from './pages/Customers'
import { DeliveryAreas } from './pages/DeliveryAreas'
import { DistanceBands } from './pages/DistanceBands'
import { Reports } from './pages/Reports'

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } },
})

function DashboardRoutes() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/orders" element={<Orders />} />
        <Route path="/approvals" element={<Approvals />} />
        <Route path="/listings" element={<Listings />} />
        <Route path="/photo-checks" element={<PhotoChecks />} />
        <Route path="/inventory" element={<Inventory />} />
        <Route path="/catalogue" element={<Catalogue />} />
        <Route path="/farmers" element={<Farmers />} />
        <Route path="/controllers" element={<Controllers />} />
        <Route path="/customers" element={<Customers />} />
        <Route path="/delivery-areas" element={<DeliveryAreas />} />
        <Route path="/distance-charges" element={<DistanceBands />} />
        <Route path="/reports" element={<Reports />} />
      </Route>
      <Route path="*" element={<Navigate to="/listings" replace />} />
    </Routes>
  )
}

/** One web app, routed by role after login — the same shape as the phone app. */
function Root() {
  const { user, loading } = useAuth()
  if (loading) return <div className="page-state">Loading…</div>
  if (!user) return <Welcome />
  if (user.role === 'customer') return <CustomerApp />
  if (user.role === 'farmer') return <FarmerApp />
  return <DashboardRoutes />
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <ConfirmProvider>
          <BrowserRouter>
            <Root />
          </BrowserRouter>
        </ConfirmProvider>
      </AuthProvider>
    </QueryClientProvider>
  )
}
