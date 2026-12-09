import { defineStore } from 'pinia'
import * as api from '@/api/client'
import type { Quote } from '@/api/types'

const BATCH = 180
const HISTORY_CAP = 120

let demandPollScheduled = false

function scheduleDemandPoll(store: { poll: () => Promise<void> }) {
  if (demandPollScheduled) return
  demandPollScheduled = true
  window.setTimeout(() => {
    demandPollScheduled = false
    void store.poll()
  }, 0)
}

/**
 * 全局行情总线（Web 版 QuoteHub）：
 * 各视图按 owner 注册自己需要的代码，App 里只有一个轮询在跑；
 * 每轮把需求合并去重后批量请求一次，再统一写入 map。
 * 这样自选、梯队、详情同时打开时不会对腾讯重复发请求。
 */
export const useQuotesStore = defineStore('quotes', {
  state: () => ({
    demand: {} as Record<string, string[]>,
    map: {} as Record<string, Quote>,
    history: {} as Record<string, number[]>,
    lastUpdated: 0,
    polling: false,
    pendingPoll: false,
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
      // 订阅变化立即唤醒一轮（合并同一 tick 内的多次注册）
      scheduleDemandPoll(this)
    },
    clearDemand(owner: string) {
      delete this.demand[owner]
    },
    merge(quotes: Quote[]) {
      for (const quote of quotes) {
        this.map[quote.prefixed] = quote
        const series = this.history[quote.prefixed] ?? (this.history[quote.prefixed] = [])
        series.push(quote.now)
        if (series.length > HISTORY_CAP) series.splice(0, series.length - HISTORY_CAP)
      }
      this.lastUpdated = Date.now()
    },
    async poll() {
      if (this.polling) {
        // 需求列表可能在请求途中变化（例如配置刚加载完），标记补跑一轮
        this.pendingPoll = true
        return
      }
      const codes = this.allDemandCodes
      if (!codes.length) return
      this.polling = true
      try {
        let ts = this.lastUpdated
        for (let i = 0; i < codes.length; i += BATCH) {
          const batch = codes.slice(i, i + BATCH)
          const res = await api.fetchQuotes(batch)
          ts = res.ts * 1000
          for (const quote of res.quotes) {
            this.map[quote.prefixed] = quote
            const key = quote.prefixed
            const series = this.history[key] ?? (this.history[key] = [])
            series.push(quote.now)
            if (series.length > HISTORY_CAP) series.splice(0, series.length - HISTORY_CAP)
          }
        }
        this.lastUpdated = ts
        this.error = ''
      } catch (e) {
        this.error = e instanceof Error ? e.message : '行情请求失败'
      } finally {
        this.polling = false
        if (this.pendingPoll) {
          this.pendingPoll = false
          void this.poll()
        }
      }
    },
  },
})
