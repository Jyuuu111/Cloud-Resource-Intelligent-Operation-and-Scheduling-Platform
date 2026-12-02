import { onMounted, ref, shallowRef } from 'vue'

/**
 * useAsyncData —— 页面数据加载的统一姿势
 * 把 loading / error / reload 收敛到一处，组件里不再各写一套 try/catch。
 */
export function useAsyncData(fetcher, { immediate = true, initial = null } = {}) {
  const data = shallowRef(initial)
  const loading = ref(false)
  const error = ref('')

  async function load(...args) {
    loading.value = true
    error.value = ''
    try {
      data.value = await fetcher(...args)
      return data.value
    } catch (err) {
      error.value = err?.message || '数据加载失败'
      throw err
    } finally {
      loading.value = false
    }
  }

  if (immediate) load().catch(() => {})

  onMounted(() => {
    if (!immediate) load().catch(() => {})
  })

  return { data, loading, error, load }
}
