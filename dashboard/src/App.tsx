import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { AuthProvider, useAuth } from './lib/auth'
import { Layout } from './components/Layout'
import { Login } from './pages/Login'
import { Listings } from './pages/Listings'
import { PhotoChecks } from './pages/PhotoChecks'
import { Inventory } from './pages/Inventory'
import { Catalogue } from './pages/Catalogue'
import { Farmers } from './pages/Farmers'
import { Customers } from './pages/Customers'
import { DeliveryAreas } from './pages/DeliveryAreas'
import { Reports } from './pages/Reports'

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } },
})

function Protected() {
  const { user, loading } = useAuth()
  if (loading) return <div className="page-state">Loading…</div>
  if (!user) return <Navigate to="/login" replace />
  // Only controllers use the dashboard.
  if (user.role !== 'primary' && user.role !== 'secondary') {
    return <div className="page-state error">This dashboard is for controllers only.</div>
  }
  return <Layout />
}

function LoginRoute() {
  const { user } = useAuth()
  if (user) return <Navigate to="/listings" replace />
  return <Login />
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginRoute />} />
            <Route element={<Protected />}>
              <Route path="/listings" element={<Listings />} />
              <Route path="/photo-checks" element={<PhotoChecks />} />
              <Route path="/inventory" element={<Inventory />} />
              <Route path="/catalogue" element={<Catalogue />} />
              <Route path="/farmers" element={<Farmers />} />
              <Route path="/customers" element={<Customers />} />
              <Route path="/delivery-areas" element={<DeliveryAreas />} />
              <Route path="/reports" element={<Reports />} />
            </Route>
            <Route path="*" element={<Navigate to="/listings" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  )
}
