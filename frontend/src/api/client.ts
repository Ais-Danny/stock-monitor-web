import type {
  AppConfig,
  Emotion,
  KlineBar,
  KlinePeriod,
  MinutePoint,
  Quote,
  RankingRow,
  SearchResult,
  SortKey,
  Trade,
  TrendPoint,
  ZtSnapshot,
} from './types'

const BASE = import.meta.env.VITE_API_BASE ?? ''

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
      signal: controller.signal,
      headers: {
        Accept: 'application/json',
        ...(init.body ? { 'Content-Type': 'application/json' } : {}),
        ...headers,
      },
    })
    if (!res.ok) {
      let detail = `HTTP ${res.status}`
      try {
        const body = await res.json()
        if (body?.detail) detail = String(body.detail)
      } catch {
        // ignore
      }
      throw new Error(detail)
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

// ── 配置 / 自选 ──
export const getConfig = () => request<AppConfig>('/api/config')

export const updateConfig = (patch: Partial<Pick<AppConfig, 'refresh_interval_ms' | 'sort'> & { stock_list: string[] }>) =>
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

// ── 行情 ──
export const fetchQuotes = (codes: string[]) =>
  request<{ quotes: Quote[]; ts: number }>('/api/quotes', {
    query: { codes: codes.join(',') },
  })

export const fetchIndices = () =>
  request<{ quotes: Quote[]; ts: number }>('/api/indices')

// ── 搜索 ──
export const searchStocks = (q: string) =>
  request<{ results: SearchResult[] }>('/api/search', { query: { q } })

// ── 连板梯队 ──
export const fetchZtSnapshot = (force = false) =>
  request<{ snapshot: ZtSnapshot | null; error?: string }>('/api/zt/snapshot', {
    query: { force: force ? 1 : 0 },
    timeoutMs: 90000,
  })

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

export type { SortKey }
