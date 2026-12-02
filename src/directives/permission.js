import { useAuthStore } from '@/stores/auth'
import { hasAnyPermission, hasPermission } from '@/utils/permission'

export default {
  mounted(el, binding) {
    const authStore = useAuthStore()
    const value = binding.value
    const allowed = Array.isArray(value)
      ? hasAnyPermission(authStore.currentUser, value)
      : hasPermission(authStore.currentUser, value)

    if (!allowed && el.parentNode) {
      el.parentNode.removeChild(el)
    }
  }
}
