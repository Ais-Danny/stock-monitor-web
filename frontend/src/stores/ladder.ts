import { defineStore } from 'pinia'
import * as api from '@/api/client'
import type { Emotion, TrendPoint, ZtSnapshot } from '@/api/types'

export const useLadderStore = defineStore('ladder', {
  state: () => ({
    snapshot: null as ZtSnapshot | null,
    loading: false,
    loadingForce: false,
    pendingForce: false,
    error: '',
    loadedAt: 0,
    emotion: null as Emotion | null,
    emotionLoading: false,
    pendingEmotionDate: null as string | null,
    prevSnapshot: null as ZtSnapshot | null,
    prevLoading: false,
    historyDates: [] as string[],
    historyMap: {} as Record<string, ZtSnapshot>,
    trend: [] as TrendPoint[],
    trendLoading: false,
  }),
  actions: {
    async loadSnapshot(force = false) {
      // 普通加载进行中时点「强制重新拉取」不能被静默丢弃：排队尾随执行。
      // （2026-12-14 梯队停在上一交易日时，强制拉取是唯一绕法。）
      if (this.loading || this.loadingForce) {
        if (force && !this.loadingForce) this.pendingForce = true
        return
      }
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
        if (this.pendingForce) {
          this.pendingForce = false
          void this.loadSnapshot(true)
        }
      }
    },
    async loadEmotion(date = '') {
      // 日期变化时不能因上一轮未完成就丢弃，否则情绪数据停在旧日期。
      if (this.emotionLoading) {
        this.pendingEmotionDate = date
        return
      }
      this.emotionLoading = true
      try {
        const res = await api.fetchZtEmotion(date)
        this.emotion = res.emotion
      } catch {
        this.emotion = null
      } finally {
        this.emotionLoading = false
        if (this.pendingEmotionDate !== null && this.pendingEmotionDate !== date) {
          const next = this.pendingEmotionDate
          this.pendingEmotionDate = null
          void this.loadEmotion(next)
        } else {
          this.pendingEmotionDate = null
        }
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
