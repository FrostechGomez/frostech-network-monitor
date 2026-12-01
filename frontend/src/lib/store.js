import { reactive } from 'vue'
import { api } from './api'

export const store = reactive({ overview: null, error: null, loading: false, meta: null })

export async function refreshOverview() {
  store.loading = true
  try {
    store.overview = await api('/overview')
    store.error = null
  } catch (e) {
    store.error = e
  } finally {
    store.loading = false
  }
}

export async function loadMeta() {
  if (!store.meta) store.meta = await api('/meta')
  return store.meta
}

export async function requestScan() {
  const r = await api('/scans', { method: 'POST' })
  setTimeout(refreshOverview, 4000)
  setTimeout(refreshOverview, 12000)
  return r
}
