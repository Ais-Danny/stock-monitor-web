import { defineStore } from 'pinia'
import * as api from '@/api/client'
import type { Quote } from '@/api/types'
import { useConfigStore } from './config'

const HISTORY_CAP = 120
const INDICES = ['sh000001', 'sz399001', 'sz399006', 'sh000688']

function sameLevels(a: Quote['bids'], b: Quote['bids']): boolean {
  if (a.length !== b.length) return false
  for (let i = 0; i < a.length; i += 1) {
    if (
      a[i]?.price !== b[i]?.price ||
      a[i]?.volume !== b[i]?.volume ||
      a[i]?.amount !== b[i]?.amount
    ) {
      return false
    }
  }
  return true
}

let demandPollScheduled = false
let demandPollTimer: number | undefined
let scheduledForce = false
let quoteEpoch = 0

function scheduleDemandPoll(store: { poll: (force?: boolean) => Promise<void> }, force = false) {
  scheduledForce = scheduledForce || force
  if (demandPollScheduled) return
  demandPollScheduled = true
  demandPollTimer = window.setTimeout(() => {
    demandPollScheduled = false
    demandPollTimer = undefined
    const wantForce = scheduledForce
    scheduledForce = false
    void store.poll(wantForce)
  }, 0)
}

function cancelDemandPoll() {
  if (demandPollTimer !== undefined) {
    window.clearTimeout(demandPollTimer)
    demandPollTimer = undefined
  }
  demandPollScheduled = false
  scheduledForce = false
}

/**
 * 服务端行情缓存客户端：
 * - 仍按 owner 注册 UI 需求；自选与指数由服务端自动返回，这里只把“额外代码”
 *   （梯队/详情）带给后端登记临时需求；
 * - 轮询只读服务端缓存，不再驱动上游抓取；
 * - 按 quote_time 去重 sparkline，避免读缓存频率高于上游刷新频率时产生重复点。
 */
export const useQuotesStore = defineStore('quotes', {
  state: () => ({
    demand: {} as Record<string, string[]>,
    map: {} as Record<string, Quote>,
    history: {} as Record<string, number[]>,
    lastQuoteTime: {} as Record<string, string>,
    lastUpdated: 0,
    lastTs: 0,
    stale: false,
    polling: false,
    pendingPoll: false,
    pendingForce: false,
    error: '',
  }),
  getters: {
    allDemandCodes(state): string[] {
      const set = new Set<string>()
      for (const codes of Object.values(state.demand)) {
        for (const code of codes) set.add(code)
      }
      return [...set]
    },
    quoteOf: (state) => (code: string): Quote | null => state.map[code] ?? null,
    historyOf: (state) => (code: string): number[] => state.history[code] ?? [],
  },
  actions: {
    setDemand(owner: string, codes: string[]) {
      const unique = [...new Set(codes.filter(Boolean))]
      if (unique.length) this.demand[owner] = unique
      else delete this.demand[owner]
      scheduleDemandPoll(this)
    },
    clearDemand(owner: string) {
      delete this.demand[owner]
    },
    requestPoll(force = false) {
      scheduleDemandPoll(this, force)
    },
    reset() {
      quoteEpoch += 1
      cancelDemandPoll()
      this.demand = {}
      this.map = {}
      this.history = {}
      this.lastQuoteTime = {}
      this.lastUpdated = 0
      this.lastTs = 0
      this.stale = false
      this.polling = false
      this.pendingPoll = false
      this.pendingForce = false
      this.error = ''
    },
    merge(quotes: Quote[]) {
      for (const quote of quotes) {
        const key = quote.prefixed
        const stamp = quote.quote_time || ''
        const prev = this.map[key]
        // 同一快照且价格相关字段未变时保留旧对象，避免无谓的响应式更新与重渲染
        if (
          prev &&
          prev.quote_time === quote.quote_time &&
          prev.now === quote.now &&
          prev.change === quote.change &&
          prev.change_percent === quote.change_percent &&
          prev.volume === quote.volume &&
          prev.amount === quote.amount &&
          prev.turnover_rate === quote.turnover_rate &&
          prev.volume_ratio === quote.volume_ratio &&
          prev.pct_to_limit_up === quote.pct_to_limit_up &&
          prev.is_limit_up === quote.is_limit_up &&
          prev.is_limit_down === quote.is_limit_down &&
          prev.high === quote.high &&
          prev.low === quote.low &&
          prev.avg_price === quote.avg_price &&
          prev.amplitude === quote.amplitude &&
          prev.bid1 === quote.bid1 &&
          prev.bid1_volume === quote.bid1_volume &&
          prev.seal_amount === quote.seal_amount &&
          sameLevels(prev.bids, quote.bids) &&
          sameLevels(prev.asks, quote.asks)
        ) {
          continue
        }
        this.map[key] = quote
        if (stamp && this.lastQuoteTime[key] === stamp) continue
        if (stamp) this.lastQuoteTime[key] = stamp
        const series = this.history[key] ?? (this.history[key] = [])
        series.push(quote.now)
        if (series.length > HISTORY_CAP) {
          const excess = series.length - HISTORY_CAP
          series.copyWithin(0, excess)
          series.length = HISTORY_CAP
        }
      }
    },
    async poll(force = false) {
      if (this.polling) {
        this.pendingPoll = true
        this.pendingForce = this.pendingForce || force
        return
      }
      const epoch = quoteEpoch
      const config = useConfigStore()
      const excluded = new Set([...config.stockList, ...INDICES])
      const extra = this.allDemandCodes.filter((code) => !excluded.has(code))
      this.polling = true
      try {
        const res = await api.fetchQuotes(extra, force)
        if (epoch !== quoteEpoch) return
        this.merge(res.quotes)
        this.lastUpdated = res.ts * 1000
        this.lastTs = res.ts
        this.stale = !!res.stale
        this.error = ''
      } catch (e) {
        if (epoch === quoteEpoch) {
          this.error = e instanceof Error ? e.message : '行情请求失败'
        }
      } finally {
        this.polling = false
        // reset()（登出/切用户）后不再尾随轮询，避免对已登出会话发请求
        if (this.pendingPoll && epoch === quoteEpoch) {
          const nextForce = this.pendingForce
          this.pendingPoll = false
          this.pendingForce = false
          void this.poll(nextForce)
        } else {
          this.pendingPoll = false
          this.pendingForce = false
        }
      }
    },
  },
})
