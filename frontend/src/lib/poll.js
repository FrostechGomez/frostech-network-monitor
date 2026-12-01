import { onMounted, onBeforeUnmount } from 'vue'

/** Run fn now and every `ms` while the tab is visible. */
export function usePoll(fn, ms = 15000) {
  let timer = null
  const tick = () => { if (document.visibilityState === 'visible') fn() }
  const onVis = () => { if (document.visibilityState === 'visible') fn() }
  onMounted(() => {
    fn()
    timer = setInterval(tick, ms)
    document.addEventListener('visibilitychange', onVis)
  })
  onBeforeUnmount(() => {
    clearInterval(timer)
    document.removeEventListener('visibilitychange', onVis)
  })
}
