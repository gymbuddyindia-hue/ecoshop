/**
 * Minimal API client for the EcoShop backend.
 *
 * Holds the JWT access/refresh tokens, attaches the bearer token, and transparently
 * refreshes once on a 401 before failing. Same-origin in dev via the Vite proxy.
 */

const ACCESS_KEY = 'ecoshop_access'
const REFRESH_KEY = 'ecoshop_refresh'

export class ApiError extends Error {
  status: number
  data: unknown
  constructor(status: number, data: unknown, message: string) {
    super(message)
    this.status = status
    this.data = data
  }
}

export const tokenStore = {
  get access(): string | null {
    return localStorage.getItem(ACCESS_KEY)
  },
  get refresh(): string | null {
    return localStorage.getItem(REFRESH_KEY)
  },
  set(access: string, refresh?: string): void {
    localStorage.setItem(ACCESS_KEY, access)
    if (refresh) localStorage.setItem(REFRESH_KEY, refresh)
  },
  clear(): void {
    localStorage.removeItem(ACCESS_KEY)
    localStorage.removeItem(REFRESH_KEY)
  },
}

function messageFromBody(status: number, body: unknown): string {
  if (body && typeof body === 'object') {
    const obj = body as Record<string, unknown>
    if (typeof obj.detail === 'string') return obj.detail
    const first = Object.values(obj)[0]
    if (Array.isArray(first) && typeof first[0] === 'string') return first[0]
    if (typeof first === 'string') return first
  }
  return `Request failed (${status})`
}

/**
 * The refresh in progress, if there is one.
 *
 * Refresh tokens rotate: using one blacklists it server-side. A page that fires
 * several queries at once (every dashboard page does) gets several 401s the
 * moment the access token expires, and without this they would each post the
 * same refresh token. The first would succeed and invalidate it; the rest would
 * fail, and the office would watch half the page turn into "Could not load"
 * every few minutes. So the first caller does the work and the others wait on
 * the same promise.
 */
let refreshInFlight: Promise<boolean> | null = null

async function doRefresh(): Promise<boolean> {
  const refresh = tokenStore.refresh
  if (!refresh) return false
  try {
    const res = await fetch('/api/auth/token/refresh/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh }),
    })
    if (!res.ok) return false
    // Rotation again: the reply carries a NEW refresh token and the old one is
    // already dead, so the replacement must be stored.
    const data = (await res.json()) as { access: string; refresh?: string }
    tokenStore.set(data.access, data.refresh)
    return true
  } catch {
    // Offline or the server is asleep. Not a reason to sign anyone out: the
    // tokens are still good and the next attempt can succeed.
    return false
  }
}

function refreshAccess(): Promise<boolean> {
  if (!refreshInFlight) {
    refreshInFlight = doRefresh().finally(() => {
      refreshInFlight = null
    })
  }
  return refreshInFlight
}

interface RequestOptions {
  method?: string
  body?: unknown
  retry?: boolean
}

export async function api<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, retry = true } = options
  const headers: Record<string, string> = {}
  const access = tokenStore.access
  if (access) headers.Authorization = `Bearer ${access}`
  if (body !== undefined) headers['Content-Type'] = 'application/json'

  const res = await fetch(path, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })

  if (res.status === 401 && retry && (await refreshAccess())) {
    return api<T>(path, { ...options, retry: false })
  }

  if (res.status === 204) return undefined as T

  const text = await res.text()
  const data = text ? JSON.parse(text) : null
  if (!res.ok) {
    throw new ApiError(res.status, data, messageFromBody(res.status, data))
  }
  return data as T
}

/** Multipart upload (e.g. a listing photo). Lets the browser set the multipart
 *  Content-Type/boundary; refreshes the token once on a 401. */
export async function apiUpload<T>(path: string, form: FormData, retry = true): Promise<T> {
  const headers: Record<string, string> = {}
  const access = tokenStore.access
  if (access) headers.Authorization = `Bearer ${access}`

  const res = await fetch(path, { method: 'POST', headers, body: form })
  if (res.status === 401 && retry && (await refreshAccess())) {
    return apiUpload<T>(path, form, false)
  }
  const text = await res.text()
  const data = text ? JSON.parse(text) : null
  if (!res.ok) throw new ApiError(res.status, data, messageFromBody(res.status, data))
  return data as T
}

/**
 * Download a file from an authenticated endpoint and save it.
 *
 * A plain link cannot be used: the token lives in a header, not a cookie, so
 * the browser would ask for the file signed out and be turned away. Fetching
 * it and handing the browser a blob is the way round that.
 *
 * Refreshes once on a 401 like every other call, because an export is exactly
 * the sort of thing somebody clicks after leaving the page open all morning.
 *
 * Throws ApiError if the server refuses, so the caller can say so rather than
 * silently saving a file full of the error message.
 */
export async function downloadFile(
  path: string,
  filename: string,
  retry = true,
): Promise<void> {
  const access = tokenStore.access
  const res = await fetch(path, {
    headers: access ? { Authorization: `Bearer ${access}` } : {},
  })

  if (res.status === 401 && retry && (await refreshAccess())) {
    return downloadFile(path, filename, false)
  }
  if (!res.ok) {
    const text = await res.text().catch(() => '')
    let body: unknown = null
    try {
      body = text ? JSON.parse(text) : null
    } catch {
      body = null
    }
    throw new ApiError(res.status, body, messageFromBody(res.status, body))
  }

  const blob = await res.blob()
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  // Freed on the next tick: revoking it while the click is still being handled
  // cancels the download in some browsers.
  setTimeout(() => URL.revokeObjectURL(url), 0)
}

/** DRF paginated list envelope. */
export interface Page<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

/**
 * Fetch a paginated list endpoint and return its results. Standard list
 * endpoints are paginated server-side (100/page, ?page_size= up to 500);
 * dashboard tables comfortably fit in one page at panchayat scale.
 */
export async function apiList<T>(path: string): Promise<T[]> {
  const sep = path.includes('?') ? '&' : '?'
  const page = await api<Page<T>>(`${path}${sep}page_size=500`)
  return page.results
}

/** Customer self-registration (mobile + password), then they log in normally. */
export async function signup(phone: string, name: string, password: string): Promise<void> {
  const res = await fetch('/api/auth/signup/', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ phone, name, password }),
  })
  if (!res.ok) {
    const data = await res.json().catch(() => null)
    throw new ApiError(res.status, data, messageFromBody(res.status, data))
  }
}

/**
 * Sign in.
 *
 * `sharedDevice` tells the server this handset is borrowed, which shortens the
 * session from a month to a few hours. Phones get passed around here, and the
 * long session that keeps a farmer from being locked out is the same one that
 * would leave them signed in on a neighbour's phone.
 */
export async function login(
  phone: string,
  password: string,
  sharedDevice = false,
): Promise<void> {
  const res = await fetch('/api/auth/token/', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ phone, password, shared_device: sharedDevice }),
  })
  if (!res.ok) {
    const data = await res.json().catch(() => null)
    throw new ApiError(res.status, data, 'Wrong mobile number or password.')
  }
  const data = (await res.json()) as { access: string; refresh: string }
  tokenStore.set(data.access, data.refresh)
}
