import { defineStore } from 'pinia'
import * as api from '@/api/client'
import type { Quote } from '@/api/types'
import { useConfigStore } from './config'

const HISTORY_CAP = 120
const INDICES = ['sh000001', 'sz399001', 'sz399006', 'sh000688']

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
        this.map[quote.prefixed] = quote
        const key = quote.prefixed
        const stamp = quote.quote_time || ''
        if (stamp && this.lastQuoteTime[key] === stamp) continue
        if (stamp) this.lastQuoteTime[key] = stamp
        const series = this.history[key] ?? (this.history[key] = [])
        series.push(quote.now)
        if (series.length > HISTORY_CAP) series.splice(0, series.length - HISTORY_CAP)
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
      const extra = this.allDemandCodes.filter(
        (code) => !config.stockList.includes(code) && !INDICES.includes(code),
      )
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
        if (this.pendingPoll) {
          const nextForce = this.pendingForce
          this.pendingPoll = false
          this.pendingForce = false
          void this.poll(nextForce)
        }
      }
    },
  },
})
