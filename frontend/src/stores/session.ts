import { defineStore } from 'pinia'
import type { AuthUser } from '@/api/types'
import { useConfigStore } from './config'
import { useLadderStore } from './ladder'
import { useQuotesStore } from './quotes'
import { useUiStore } from './ui'

/**
 * 用户切换编排：统一重置所有用户相关 store，避免 A 用户数据串到 B 用户。
 */
export const useSessionStore = defineStore('session', {
  state: () => ({
    activeUserId: null as number | null,
  }),
  actions: {
    resetStores() {
      useQuotesStore().reset()
      useConfigStore().reset()
      useLadderStore().$reset()
      const ui = useUiStore()
      ui.closeDetail()
      ui.closeSearch()
    },
    async activate(user: AuthUser) {
      if (this.activeUserId === user.id) return
      this.activeUserId = user.id
      this.resetStores()
      const config = useConfigStore()
      await config.load(true)
      void useQuotesStore().requestPoll()
    },
    clear() {
      this.activeUserId = null
      this.resetStores()
    },
  },
})
