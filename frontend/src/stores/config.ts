import { defineStore } from 'pinia'
import * as api from '@/api/client'
import type { AppConfig, SortKey, WatchlistImportResult } from '@/api/types'

export const useConfigStore = defineStore('config', {
  state: () => ({
    stockList: [] as string[],
    intervalMs: 2000,
    sort: 'default' as SortKey,
    loaded: false,
    loading: false,
    error: '',
  }),
  actions: {
    reset() {
      this.stockList = []
      this.intervalMs = 2000
      this.sort = 'default'
      this.loaded = false
      this.loading = false
      this.error = ''
    },
    apply(cfg: AppConfig) {
      this.stockList = [...cfg.stock_list]
      this.intervalMs = cfg.refresh_interval_ms
      this.sort = (cfg.sort as SortKey) || 'default'
      this.loaded = true
    },
    async load(force = false) {
      if (this.loaded && !force) return
      if (this.loading) return
      this.loading = true
      try {
        this.apply(await api.getConfig())
        this.error = ''
      } catch (e) {
        this.error = e instanceof Error ? e.message : '配置加载失败'
        throw e
      } finally {
        this.loading = false
      }
    },
    async add(code: string): Promise<boolean> {
      const res = await api.addStock(code)
      this.apply(res.config)
      return res.added
    },
    async remove(code: string) {
      const res = await api.removeStock(code)
      this.apply(res.config)
    },
    async reorder(codes: string[]) {
      const previous = [...this.stockList]
      this.stockList = [...codes]
      try {
        this.apply(await api.reorderStocks(codes))
      } catch (e) {
        this.stockList = previous
        throw e
      }
    },
    async importCodes(
      codes: string[],
      mode: 'append' | 'replace',
    ): Promise<WatchlistImportResult> {
      const res = await api.importWatchlist(codes, mode)
      this.apply(res.config)
      return res
    },
    async setInterval(ms: number) {
      this.intervalMs = ms
      this.apply(await api.updateConfig({ refresh_interval_ms: ms }))
    },
    async setSort(sort: SortKey) {
      this.sort = sort
      this.apply(await api.updateConfig({ sort }))
    },
  },
})
