<template>
  <li class="flex gap-3 py-2.5 px-4 hover:bg-surface-2">
    <span class="mt-0.5 grid place-items-center h-6 w-6 shrink-0 rounded-md" :style="{ background: tone.bg, color: tone.fg }">
      <component :is="tone.icon" :size="13" aria-hidden="true" />
    </span>
    <div class="min-w-0 flex-1">
      <div class="flex items-baseline justify-between gap-3">
        <p class="text-[13px] text-ink truncate">
          <span class="font-medium">{{ t('event.' + event.type) }}</span>
          <template v-if="event.device_id">
            · <router-link :to="`/devices/${event.device_id}`" class="hover:text-accent" @click.stop>{{ deviceName(event) }}</router-link>
          </template>
        </p>
        <time class="text-[11.5px] text-ink-3 shrink-0 tabular-nums" :datetime="new Date(event.ts * 1000).toISOString()" :title="fmtDate(event.ts)">{{ fmtRelative(event.ts) }}</time>
      </div>
      <p v-if="detail" class="text-[12px] text-ink-3 truncate mono">{{ detail }}</p>
    </div>
  </li>
</template>
<script setup>
import { computed } from 'vue'
import { Plus, WifiOff, Wifi, ArrowLeftRight, Shield, Pencil, TriangleAlert, Activity, Trash2, LogIn, Settings2, Flag } from 'lucide-vue-next'
import { t } from '../lib/i18n'
import { deviceName, fmtDate, fmtRelative } from '../lib/format'
const props = defineProps({ event: Object })
const S = {
  ok: { bg: 'var(--ok-soft)', fg: 'var(--ok)' }, warn: { bg: 'var(--warn-soft)', fg: 'var(--warn)' },
  bad: { bg: 'var(--bad-soft)', fg: 'var(--bad)' }, acc: { bg: 'var(--accent-soft)', fg: 'var(--accent)' },
  mute: { bg: 'var(--surface-3)', fg: 'var(--text-2)' },
}
const tone = computed(() => {
  const m = {
    device_new: [S.acc, Plus], device_offline: [S.mute, WifiOff], device_returned: [S.ok, Wifi], ip_changed: [S.warn, ArrowLeftRight],
    trust_changed: [S.acc, Shield], device_updated: [S.mute, Pencil], scan_error: [S.bad, TriangleAlert], device_deleted: [S.mute, Trash2],
    login: [S.mute, LogIn], login_failed: [S.bad, LogIn], settings_changed: [S.mute, Settings2], baseline_completed: [S.ok, Flag],
    duplicate_reply: [S.warn, TriangleAlert],
  }[props.event.type] || [S.mute, Activity]
  return { ...m[0], icon: m[1] }
})
const detail = computed(() => {
  const e = props.event, d = e.data || {}
  switch (e.type) {
    case 'ip_changed': return `${d.old_ip} → ${d.new_ip}`
    case 'trust_changed': return `${t('trust.' + d.from)} → ${t('trust.' + d.to)}`
    case 'device_new': return [d.ip, d.mac].filter(Boolean).join(' · ')
    case 'scan_error': return d.error
    case 'baseline_completed': return `${d.devices}`
    case 'device_updated': return Object.keys(d.changes || {}).concat(d.notes_changed ? ['notes'] : []).join(', ')
    case 'settings_changed': return (d.keys || []).join(', ')
    case 'login': case 'login_failed': return [d.username, d.ip].filter(Boolean).join(' · ')
    case 'device_offline': case 'device_returned': return d.ip
    case 'service_started': case 'service_stopped': return [d.component, d.version, d.simulation ? 'simulation' : ''].filter(Boolean).join(' · ')
    case 'duplicate_reply': return `${d.ip} · ${d.mac}`
    default: return e.actor && e.actor !== 'scanner' && e.actor !== 'system' ? e.actor : ''
  }
})
</script>
