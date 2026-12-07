import { defineStore } from 'pinia'
import { authApi } from '@/api/auth'
import { tokenStorage } from '@/api/http'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    accessToken: tokenStorage.getAccess(),
    refreshToken: tokenStorage.getRefresh(),
    user: null,
  }),
  getters: {
    isAuthenticated: (state) => Boolean(state.accessToken),
  },
  actions: {
    async login(username, password) {
      const data = await authApi.login(username, password)
      this.accessToken = data.access
      this.refreshToken = data.refresh
      tokenStorage.setTokens(data.access, data.refresh)
      await this.fetchMe()
    },
    async fetchMe() {
      if (!this.accessToken) return null
      this.user = await authApi.getMe()
      return this.user
    },
    logout() {
      this.accessToken = ''
      this.refreshToken = ''
      this.user = null
      tokenStorage.clear()
    },
  },
})
