import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { apiList } from '../lib/api'
import { useAuth } from '../lib/auth'
import type { Section } from '../lib/types'

export function Shop() {
  const nav = useNavigate()
  const { logout } = useAuth()
  const { data, isLoading, error } = useQuery({
    queryKey: ['sections'],
    queryFn: () => apiList<Section>('/api/catalogue/sections/'),
  })

  return (
    <div className="shop">
      <header className="shop-header">
        <div className="brand-line">
          <strong>Eco-Shop</strong>
          <span>Makkaraparamba Agricultural Office</span>
        </div>
        <button className="btn btn-sm btn-ghost" onClick={logout}>
          Sign out
        </button>
      </header>

      <main className="shop-body">
        <p className="shop-title">Fresh from local farmers</p>
        {isLoading && <p className="empty-state">Loading…</p>}
        {error && <p className="empty-state">Could not load. Pull to refresh or try again.</p>}
        {(data ?? []).map((s) => (
          <button
            key={s.id}
            className="section-card"
            onClick={() => nav(`/section/${s.slug}`)}
            style={{ width: '100%', textAlign: 'left', background: 'var(--color-surface)' }}
          >
            <div>
              <strong>{s.name_en}</strong>
              <div className="ml">{s.name_ml}</div>
            </div>
            <span className="chev">›</span>
          </button>
        ))}
        {data && data.length === 0 && (
          <p className="empty-state">No sections yet. Please check back soon.</p>
        )}
      </main>
    </div>
  )
}
