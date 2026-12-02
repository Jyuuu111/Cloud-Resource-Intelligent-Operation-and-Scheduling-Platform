import { defineStore } from 'pinia'
import { getCurrentUser, logoutAccount } from '@/api/adminAccount'
import { hasAnyPermission, hasPermission, hasRole } from '@/utils/permission'
import {resetPlatform} from '@/services/platform'

const ONE_HOUR = 3600 * 1000

export const useAuthStore = defineStore('auth', {
  state: () => ({
    currentUser: null,
    loaded: false
  }),
  getters: {
    isLoggedIn: () => localStorage.getItem('isLoggedIn') === 'true',
    loginExpired: () => {
      const loginTime = Number(localStorage.getItem('loginTime') || 0)
      return Boolean(loginTime && Date.now() - loginTime > ONE_HOUR)
    },
    isAdmin: state => Boolean(state.currentUser?.permissions?.includes('admin:access'))
  },
  actions: {
    clearSession() {
      resetPlatform()
      localStorage.removeItem('isLoggedIn')
      localStorage.removeItem('loginTime')
      localStorage.removeItem('token')
      localStorage.removeItem('username')
      localStorage.removeItem('serviceName')
      this.currentUser = null
      this.loaded = false
    },
    async ensureCurrentUser(force=false) {
      if (!this.isLoggedIn || this.loginExpired) {
        this.clearSession()
        return null
      }
      if (!force && this.currentUser && this.loaded) return this.currentUser

      try {
        const res = await getCurrentUser()
        this.currentUser = res?.data || null
        this.loaded = true
        if (this.currentUser?.username) {
          localStorage.setItem('username', this.currentUser.username)
          localStorage.setItem('serviceName', this.currentUser.name || this.currentUser.username)
        }
        return this.currentUser
      } catch (error) {
        this.currentUser = null
        this.loaded = false
        return null
      }
    },
    can(permission) {
      return hasPermission(this.currentUser, permission)
    },
    canAny(permissions) {
      return hasAnyPermission(this.currentUser, permissions)
    },
    hasRole(role) {
      return hasRole(this.currentUser, role)
    },
    async logout() {
      try {
        await logoutAccount()
      } finally {
        this.clearSession()
      }
    }
  }
})
