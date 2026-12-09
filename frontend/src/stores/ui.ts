import { defineStore } from 'pinia'

export type ToastType = 'info' | 'success' | 'warning' | 'error'

export interface Toast {
  id: number
  text: string
  type: ToastType
}

export interface DetailTarget {
  code: string
  name: string
}

let toastSeq = 0

export const useUiStore = defineStore('ui', {
  state: () => ({
    toasts: [] as Toast[],
    detail: null as DetailTarget | null,
    searchOpen: false,
    sidebarCollapsed: false,
    refreshTick: 0,
  }),
  actions: {
    notify(text: string, type: ToastType = 'info', ttl = 3200) {
      const id = ++toastSeq
      this.toasts.push({ id, text, type })
      if (ttl > 0) {
        window.setTimeout(() => this.dismiss(id), ttl)
      }
    },
    dismiss(id: number) {
      this.toasts = this.toasts.filter((t) => t.id !== id)
    },
    openDetail(code: string, name: string) {
      this.detail = { code, name }
    },
    closeDetail() {
      this.detail = null
    },
    openSearch() {
      this.searchOpen = true
    },
    closeSearch() {
      this.searchOpen = false
    },
    requestRefresh() {
      this.refreshTick += 1
    },
    toggleSidebar() {
      this.sidebarCollapsed = !this.sidebarCollapsed
    },
  },
})
