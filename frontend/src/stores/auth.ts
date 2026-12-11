import { defineStore } from 'pinia'
import * as api from '@/api/client'
import type { AuthUser } from '@/api/types'

let bootstrapPromise: Promise<void> | null = null

export const useAuthStore = defineStore('auth', {
  state: () => ({
    user: null as AuthUser | null,
    initialized: false,
    loading: false,
    mustChangeOverride: false,
  }),
  getters: {
    isAuthenticated: (state) => state.user !== null,
    isAdmin: (state) => !!state.user?.is_admin,
    mustChangePassword: (state) =>
      !!state.user?.must_change_password || state.mustChangeOverride,
  },
  actions: {
    async bootstrap(force = false) {
      if (this.initialized && !force) return
      if (bootstrapPromise) return bootstrapPromise
      this.loading = true
      bootstrapPromise = (async () => {
        try {
          const res = await api.fetchMe()
          this.user = res.user
        } catch {
          this.user = null
        } finally {
          this.initialized = true
          this.loading = false
          bootstrapPromise = null
        }
      })()
      return bootstrapPromise
    },
    async login(username: string, password: string): Promise<AuthUser> {
      const res = await api.login(username, password)
      this.user = res.user
      this.initialized = true
      this.mustChangeOverride = false
      return res.user
    },
    async logout() {
      try {
        await api.logout()
      } finally {
        this.clear()
      }
    },
    async changePassword(currentPassword: string, newPassword: string) {
      const res = await api.changePassword(currentPassword, newPassword)
      this.user = res.user
      this.mustChangeOverride = false
      return res.user
    },
    requirePasswordChange() {
      this.mustChangeOverride = true
    },
    clear() {
      this.user = null
      this.initialized = true
      this.mustChangeOverride = false
    },
  },
})
