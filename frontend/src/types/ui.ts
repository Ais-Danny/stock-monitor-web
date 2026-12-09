import type { Quote, LimitUpStock } from '@/api/types'

export type TagTone = 'gold' | 'orange' | 'blue' | 'muted' | 'up' | 'down' | 'purple'

export interface RowTag {
  text: string
  tone: TagTone
}

export interface WatchRow {
  prefixed: string
  code: string
  name: string
  quote: Quote | null
  tag?: RowTag
}

export type WatchSortKey =
  | 'default'
  | 'price'
  | 'pct'
  | 'change'
  | 'turnover'
  | 'volr'
  | 'dist'
  | 'amount'

export interface LadderEvent {
  open_at: string
  reseals: number
  opened: boolean
}

/** 梯队单行的实时渲染数据（快照 + 行情 + 事件合成） */
export interface LadderLiveRow {
  stock: LimitUpStock
  price: number
  pct: number
  turnover: number
  opened: boolean
  seal: number | null
  ratio: number
  state: string
  stateTone: TagTone | ''
  sealTone: TagTone | ''
}
