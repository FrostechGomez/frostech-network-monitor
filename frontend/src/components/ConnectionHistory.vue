<template>
  <!-- When the device was on the network: one 24-hour bar per day and the latest stretches. -->
  <section class="panel" :aria-label="t('conn.title')">
    <div class="panel-h flex-wrap">
      <h2 class="panel-t">{{ t('conn.title') }}</h2>
      <div class="seg" role="tablist" :aria-label="t('conn.range')">
        <button v-for="d in [7, 30]" :key="d" class="seg-btn" role="tab" :aria-selected="days === d" @click="days = d">{{ t('conn.days', { n: d }) }}</button>
      </div>
    </div>
    <StateBlock v-if="!hist" kind="loading" :message="t('common.loading')" class="pb-4" />
    <div v-else class="px-5 pb-5 space-y-4">
      <p class="text-[13px] text-ink-2">
        <template v-if="current">{{ t('conn.online_since', { when: fmtRelative(current.started_at) }) }}</template>
        <template v-else-if="lastSeen">{{ t('conn.offline_since', { when: fmtRelative(lastSeen) }) }}</template>
        <template v-if="hist.count"> · {{ t('conn.share', { pct: share, n: hist.count }) }}</template>
      </p>
      <p v-if="!hist.count" class="text-[13px] text-ink-3">{{ t('conn.none') }}</p>
      <template v-else>
        <div class="space-y-1" role="img" :aria-label="t('conn.chart_label', { n: days })">
          <div class="grid grid-cols-[64px_1fr] gap-2 items-end text-[10.5px] text-ink-3 num" aria-hidden="true">
            <span></span>
            <div class="relative h-3">
              <span v-for="hr in [0, 6, 12, 18, 24]" :key="hr" class="absolute -translate-x-1/2" :style="{ left: (hr / 24 * 100) + '%' }">{{ hr }}</span>
            </div>
          </div>
          <div v-for="day in dayRows" :key="day.start" class="grid grid-cols-[64px_1fr] gap-2 items-center">
            <span class="text-[11.5px] text-ink-3 whitespace-nowrap">{{ day.label }}</span>
            <div class="relative h-3.5 rounded-[3px] bg-surface-3 overflow-hidden">
              <span v-for="(seg, i) in day.segs" :key="i" class="absolute inset-y-0 rounded-[2px] bg-accent"
                    :style="{ left: seg.left + '%', width: Math.max(seg.width, 0.4) + '%' }" />
            </div>
          </div>
        </div>
        <ul class="divide-y divide-[var(--border)] border-t border-line text-[13px]">
          <li v-for="(c, i) in recent" :key="i" class="py-2 flex flex-wrap items-baseline justify-between gap-x-4">
            <span class="text-ink-2">
              <PresenceDot v-if="c.open" presence="online" class="mr-1" />
              {{ fmtDate(c.started_at) }} → {{ c.open ? t('conn.now') : fmtTime(c.until, c.started_at) }}
            </span>
            <span class="num text-ink-3">{{ fmtDuration(c.seconds) }}</span>
          </li>
        </ul>
        <p class="hint">{{ t('conn.resolution') }}</p>
      </template>
    </div>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import StateBlock from './StateBlock.vue'
import PresenceDot from './PresenceDot.vue'
import { api } from '../lib/api'
import { i18n, t } from '../lib/i18n'
import { fmtDate, fmtRelative } from '../lib/format'

const props = defineProps({ deviceId: { type: Number, required: true }, lastSeen: { type: Number, default: null } })
const days = ref(7)
const hist = ref(null)

async function load() {
  try { hist.value = await api(`/devices/${props.deviceId}/connections`, { query: { days: days.value } }) } catch { hist.value = { count: 0, items: [] } }
}
watch([days, () => props.deviceId], load, { immediate: true })
defineExpose({ load })

const current = computed(() => hist.value?.items.find((c) => c.open))
const share = computed(() => {
  const span = (hist.value?.now || 0) - (hist.value?.since || 0)
  return span > 0 ? Math.min(100, Math.round(hist.value.online_seconds / span * 100)) : 0
})
const recent = computed(() => (hist.value?.items || []).slice(0, 8))

const locale = () => (i18n.locale === 'es' ? 'es-ES' : 'en-GB')
function fmtTime(ts, from) {
  const d = new Date(ts * 1000)
  const sameDay = new Date(from * 1000).toDateString() === d.toDateString()
  return sameDay ? d.toLocaleTimeString(locale(), { hour: '2-digit', minute: '2-digit' }) : fmtDate(ts)
}
function fmtDuration(s) {
  if (s < 60) return t('conn.lt_minute')
  const m = Math.round(s / 60), h = Math.floor(m / 60), d = Math.floor(h / 24)
  if (d) return t('conn.dur_dh', { d, h: h % 24 })
  if (h) return t('conn.dur_hm', { h, m: m % 60 })
  return t('conn.dur_m', { m })
}

// One row per local day, newest first, with the stretches that fall in it.
const dayRows = computed(() => {
  if (!hist.value) return []
  const out = []
  const today = new Date(hist.value.now * 1000); today.setHours(0, 0, 0, 0)
  for (let i = 0; i < days.value; i++) {
    const startD = new Date(today); startD.setDate(today.getDate() - i)
    const endD = new Date(startD); endD.setDate(startD.getDate() + 1)
    const start = startD.getTime() / 1000, end = endD.getTime() / 1000
    const span = end - start
    const segs = []
    for (const c of hist.value.items) {
      const a = Math.max(c.started_at, start), b = Math.min(c.until, end, hist.value.now)
      if (b > a || (b === a && c.started_at >= start && c.started_at < end)) segs.push({ left: (a - start) / span * 100, width: (b - a) / span * 100 })
    }
    out.push({ start, segs, label: startD.toLocaleDateString(locale(), { weekday: 'short', day: 'numeric' }) })
  }
  return out
})
</script>
