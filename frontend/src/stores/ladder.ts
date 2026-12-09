import { defineStore } from 'pinia'
import * as api from '@/api/client'
import type { Emotion, TrendPoint, ZtSnapshot } from '@/api/types'

export const useLadderStore = defineStore('ladder', {
  state: () => ({
    snapshot: null as ZtSnapshot | null,
    loading: false,
    loadingForce: false,
    error: '',
    loadedAt: 0,
    emotion: null as Emotion | null,
    emotionLoading: false,
    prevSnapshot: null as ZtSnapshot | null,
    prevLoading: false,
    historyDates: [] as string[],
    historyMap: {} as Record<string, ZtSnapshot>,
    trend: [] as TrendPoint[],
    trendLoading: false,
  }),
  actions: {
    async loadSnapshot(force = false) {
      if (this.loading || this.loadingForce) return
      if (force) this.loadingForce = true
      else this.loading = true
      this.error = ''
      try {
        const res = await api.fetchZtSnapshot(force)
        if (res.snapshot) {
          this.snapshot = res.snapshot
          this.loadedAt = Date.now()
          void this.loadEmotion(res.snapshot.qdate)
        } else {
          this.error = res.error || '未获取到涨停数据'
        }
      } catch (e) {
        this.error = e instanceof Error ? e.message : '连板梯队加载失败'
      } finally {
        this.loading = false
        this.loadingForce = false
      }
    },
    async loadEmotion(date = '') {
      if (this.emotionLoading) return
      this.emotionLoading = true
      try {
        const res = await api.fetchZtEmotion(date)
        this.emotion = res.emotion
      } catch {
        this.emotion = null
      } finally {
        this.emotionLoading = false
      }
    },
    async loadPrevious(date: string) {
      if (this.prevLoading) return
      this.prevLoading = true
      try {
        const res = await api.fetchZtPrevious(date)
        this.prevSnapshot = res.snapshot
      } catch {
        this.prevSnapshot = null
      } finally {
        this.prevLoading = false
      }
    },
    async loadHistoryDates() {
      const res = await api.fetchHistoryDates()
      this.historyDates = res.dates
    },
    async loadHistory(qdate: string): Promise<ZtSnapshot | null> {
      if (this.historyMap[qdate]) return this.historyMap[qdate]
      const res = await api.fetchHistorySnapshot(qdate)
      this.historyMap[qdate] = res.snapshot
      return res.snapshot
    },
    async loadTrend() {
      if (this.trendLoading) return
      this.trendLoading = true
      try {
        const res = await api.fetchTrend()
        this.trend = res.trend
      } finally {
        this.trendLoading = false
      }
    },
  },
})
