// 与后端 JSON 一一对应的类型定义

export interface BookLevel {
  price: number
  volume: number // 股
  amount: number // 元
}

export interface Quote {
  prefixed: string
  code: string
  name: string
  now: number
  prev_close: number
  open: number
  high: number
  low: number
  change: number
  change_percent: number
  volume: number
  amount: number
  turnover_rate: number
  amplitude: number
  float_mv: number
  total_mv: number
  volume_ratio: number
  avg_price: number
  limit_up: number
  limit_down: number
  bid1: number
  bid1_volume: number
  seal_amount: number
  is_limit_up: boolean
  is_limit_down: boolean
  pct_to_limit_up: number
  quote_time: string
  bids: BookLevel[]
  asks: BookLevel[]
}

export interface LimitUpStock {
  code: string
  plain_code: string
  name: string
  price: number
  change_pct: number
  boards: number
  stat_days: number
  stat_ct: number
  first_seal: string
  last_seal: string
  break_times: number
  seal_fund: number
  amount: number
  turnover: number
  float_mv: number
  amplitude: number
  industry: string
  is_broken: boolean
  board_label: string
}

export interface SealBucket {
  label: string
  count: number
}

export interface ZtStats {
  up: number
  broken: number
  total: number
  consecutive: number
  first_board: number
  highest: number
  broken_rate: number
  seal_total: number
  seal_buckets: SealBucket[]
}

export interface IndustryStat {
  industry: string
  up: number
  consecutive: number
  seal_fund: number
}

export interface ZtSnapshot {
  qdate: string
  qdate_display: string
  fetched_for: string
  fetched_at: string
  limit_up: LimitUpStock[]
  broken: LimitUpStock[]
  stats: ZtStats
  industries: IndustryStat[]
}

export interface Emotion {
  qdate: string
  prev_qdate: string
  prev_qdate_display?: string
  prev_total: number
  hit: number
  promo_rate: number | null
}

export interface TrendPoint {
  qdate: string
  qdate_display: string
  up: number
  broken: number
  rate: number
  highest: number
  promo: number | null
  promo_hit: number
  promo_total: number
}

export interface KlineBar {
  time: string
  open: number
  high: number
  low: number
  close: number
  volume: number
}

export interface MinutePoint {
  time: string
  price: number
  volume: number
}

export interface Trade {
  time: string
  price: number
  volume: number
  amount: number
  side: 'B' | 'S' | 'M'
}

export interface RankingRow {
  code: string
  plain_code: string
  name: string
  price: number
  pct: number
  speed: number
  volume: number
  amount: number
}

export interface SearchResult {
  code: string
  name: string
  jys: string
  prefixed: string
  market: string
}

export interface AppConfig {
  model: string
  refresh_interval_ms: number
  sort: string
  stock_list: string[]
}

export interface AuthUser {
  id: number
  username: string
  display_name: string
  is_admin: boolean
  is_active: boolean
  must_change_password: boolean
}

export interface AdminUser extends AuthUser {
  watchlist_count: number
  created_at: string
  last_login_at: string | null
}

export interface QuotesResponse {
  quotes: Quote[]
  ts: number
  age_ms?: number
  stale?: boolean
  missing?: string[]
}

export interface ThsSyncResult {
  codes: string[]
  count: number
  skipped: number
  cached: boolean
}

export interface WatchlistImportResult {
  config: AppConfig
  mode: 'append' | 'replace'
  imported: number
  skipped: number
  invalid: number
  total: number
}

export type SortKey = 'default' | 'pct_desc' | 'volr_desc' | 'dist_asc'
export type KlinePeriod = 'day' | 'min1' | 'min5'
