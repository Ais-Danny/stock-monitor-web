import type {
  AdminUser,
  AppConfig,
  AuthUser,
  Emotion,
  KlineBar,
  KlinePeriod,
  MinutePoint,
  Quote,
  QuotesResponse,
  RankingRow,
  SearchResult,
  ThsSyncResult,
  Trade,
  TrendPoint,
  WatchlistImportResult,
  ZtSnapshot,
} from './types'

const BASE = import.meta.env.VITE_API_BASE ?? ''

export class ApiError extends Error {
  status: number
  code?: string
  detail?: unknown

  constructor(message: string, status: number, code?: string, detail?: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.detail = detail
  }
}

let unauthorizedHandler: (() => void) | null = null
let passwordChangeHandler: (() => void) | null = null
let redirecting = false

export function setUnauthorizedHandler(handler: () => void) {
  unauthorizedHandler = handler
}

export function setPasswordChangeHandler(handler: () => void) {
  passwordChangeHandler = handler
}

interface RequestOptions extends RequestInit {
  query?: Record<string, string | number | boolean | undefined>
  timeoutMs?: number
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { query, timeoutMs = 25000, headers, ...init } = options
  const params = new URLSearchParams()
  if (query) {
    for (const [key, value] of Object.entries(query)) {
      if (value !== undefined && value !== '') params.set(key, String(value))
    }
  }
  const qs = params.toString()
  const url = `${BASE}${path}${qs ? `?${qs}` : ''}`

  const controller = new AbortController()
  const timer = window.setTimeout(() => controller.abort(), timeoutMs)
  try {
    const res = await fetch(url, {
      ...init,
      credentials: 'include',
      signal: controller.signal,
      headers: {
        Accept: 'application/json',
        'X-Requested-With': 'fetch',
        ...(init.body ? { 'Content-Type': 'application/json' } : {}),
        ...headers,
      },
    })
    if (!res.ok) {
      let detail: unknown = `HTTP ${res.status}`
      try {
        const body = await res.json()
        if (body?.detail !== undefined) detail = body.detail
      } catch {
        // ignore
      }
      const detailObj =
        detail && typeof detail === 'object' ? (detail as Record<string, unknown>) : null
      const code =
        typeof detailObj?.code === 'string'
          ? String(detailObj.code)
          : detail === 'password_change_required'
            ? 'password_change_required'
            : undefined
      const message =
        typeof detail === 'string'
          ? detail
          : typeof detailObj?.message === 'string'
            ? String(detailObj.message)
            : `请求失败（HTTP ${res.status}）`
      const error = new ApiError(message, res.status, code, detail)

      const isAuthPath =
        path === '/api/auth/login' || path === '/api/auth/me'
      if (res.status === 401 && !isAuthPath && !redirecting) {
        redirecting = true
        unauthorizedHandler?.()
        window.setTimeout(() => {
          redirecting = false
        }, 1200)
      }
      if (res.status === 403 && code === 'password_change_required') {
        passwordChangeHandler?.()
      }
      throw error
    }
    return (await res.json()) as T
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new Error('请求超时')
    }
    throw err
  } finally {
    window.clearTimeout(timer)
  }
}

// ── 认证 ──
export const login = (username: string, password: string) =>
  request<{ user: AuthUser }>('/api/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  })

export const logout = () => request<{ ok: boolean }>('/api/auth/logout', { method: 'POST' })

export const fetchMe = () => request<{ user: AuthUser }>('/api/auth/me')

export const changePassword = (currentPassword: string, newPassword: string) =>
  request<{ user: AuthUser }>('/api/auth/change-password', {
    method: 'POST',
    body: JSON.stringify({
      current_password: currentPassword,
      new_password: newPassword,
    }),
  })

// ── 管理员用户管理 ──
export const listUsers = () => request<{ users: AdminUser[] }>('/api/admin/users')

export const createUser = (payload: {
  username: string
  password: string
  display_name?: string
  is_admin?: boolean
  force_change?: boolean
}) =>
  request<{ user: AdminUser }>('/api/admin/users', {
    method: 'POST',
    body: JSON.stringify(payload),
  })

export const updateUser = (
  id: number,
  payload: { display_name?: string; is_admin?: boolean; is_active?: boolean },
) =>
  request<{ user: AdminUser }>(`/api/admin/users/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })

export const resetPassword = (id: number, password: string) =>
  request<{ user: AdminUser }>(`/api/admin/users/${id}/reset-password`, {
    method: 'POST',
    body: JSON.stringify({ password }),
  })

// ── 自选配置 ──
export const getConfig = () => request<AppConfig>('/api/config')

export const updateConfig = (
  patch: Partial<Pick<AppConfig, 'refresh_interval_ms' | 'sort'> & { stock_list: string[] }>,
) =>
  request<AppConfig>('/api/config', { method: 'PUT', body: JSON.stringify(patch) })

export const addStock = (code: string) =>
  request<{ added: boolean; config: AppConfig; message?: string }>('/api/config/add', {
    method: 'POST',
    body: JSON.stringify({ code }),
  })

export const removeStock = (code: string) =>
  request<{ removed: boolean; config: AppConfig }>('/api/config/remove', {
    method: 'POST',
    body: JSON.stringify({ code }),
  })

export const reorderStocks = (codes: string[]) =>
  request<AppConfig>('/api/config/reorder', {
    method: 'POST',
    body: JSON.stringify({ codes }),
  })

export const syncThsWatchlist = (payload: { username?: string; password?: string }) =>
  request<ThsSyncResult>('/api/config/import/ths', {
    method: 'POST',
    body: JSON.stringify(payload),
    timeoutMs: 45000,
  })

export const importWatchlist = (codes: string[], mode: 'append' | 'replace') =>
  request<WatchlistImportResult>('/api/config/import', {
    method: 'POST',
    body: JSON.stringify({ codes, mode }),
  })

// ── 行情 ──
export const fetchQuotes = (extraCodes: string[] = [], force = false) =>
  request<QuotesResponse>('/api/quotes', {
    query: {
      codes: extraCodes.join(','),
      force: force ? 1 : undefined,
    },
  })

export const fetchIndices = () => request<QuotesResponse>('/api/indices')

// ── 搜索 ──
export const searchStocks = (q: string) =>
  request<{ results: SearchResult[] }>('/api/search', { query: { q } })

// ── 连板梯队 ──
export const fetchZtSnapshot = (force = false) =>
  request<{ snapshot: ZtSnapshot | null; error?: string; forced_ignored?: boolean }>(
    '/api/zt/snapshot',
    {
      query: { force: force ? 1 : 0 },
      timeoutMs: 90000,
    },
  )

export const fetchZtEmotion = (date = '') =>
  request<{ emotion: Emotion | null }>('/api/zt/emotion', {
    query: { date },
    timeoutMs: 60000,
  })

export const fetchZtPrevious = (date: string) =>
  request<{ snapshot: ZtSnapshot | null }>('/api/zt/previous', {
    query: { date },
    timeoutMs: 60000,
  })

export const fetchHistoryDates = () =>
  request<{ dates: string[] }>('/api/zt/history/dates')

export const fetchHistorySnapshot = (qdate: string) =>
  request<{ snapshot: ZtSnapshot }>(`/api/zt/history/${qdate}`, { timeoutMs: 60000 })

export const fetchTrend = () => request<{ trend: TrendPoint[] }>('/api/zt/trend')

// ── 个股图表 ──
export const fetchMinute = (code: string) =>
  request<{ code: string; points: MinutePoint[] }>('/api/minute', { query: { code } })

export const fetchKline = (code: string, period: KlinePeriod, limit = 240) =>
  request<{ code: string; period: KlinePeriod; bars: KlineBar[] }>('/api/kline', {
    query: { code, period, limit },
  })

export const fetchTrades = (code: string, limit = 10) =>
  request<{ code: string; trades: Trade[] | null; ok: boolean }>('/api/trades', {
    query: { code, limit },
  })

// ── 市场异动 ──
export const fetchRanking = (limit = 60) =>
  request<{ rows: RankingRow[] }>('/api/ranking', { query: { limit } })

export type { AdminUser, AuthUser, Quote, QuotesResponse }
