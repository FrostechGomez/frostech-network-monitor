<template>
  <li class="grid grid-cols-[18px_minmax(0,1fr)_auto] gap-x-3 py-3 px-5">
    <component :is="tone.icon" :size="15" class="mt-[2px]" :style="{ color: tone.fg }" aria-hidden="true" />
    <div class="min-w-0">
      <p class="text-[13.5px] text-ink break-words sm:truncate">
        <span class="font-medium">{{ t('event.' + event.type) }}</span>
        <template v-if="event.device_id">
          <span class="text-ink-3"> · </span><router-link :to="`/devices/${event.device_id}`" class="text-ink-2 hover:text-accent hover:underline" @click.stop>{{ deviceName(event) }}</router-link>
        </template>
      </p>
      <p v-if="detail" class="text-[12px] text-ink-3 truncate mono mt-0.5">{{ detail }}</p>
    </div>
    <time class="text-[12px] text-ink-3 shrink-0 num pt-[2px]" :datetime="new Date(event.ts * 1000).toISOString()" :title="fmtDate(event.ts)">{{ fmtRelative(event.ts) }}</time>
  </li>
</template>
<script setup>
import { computed } from 'vue'
import { Plus, WifiOff, Wifi, ArrowLeftRight, Shield, Pencil, TriangleAlert, Activity, Trash2, LogIn, Settings2, Flag, AtSign, GitMerge, Sparkles, HardDriveDownload } from 'lucide-vue-next'
import { t } from '../lib/i18n'
import { deviceName, fmtDate, fmtRelative } from '../lib/format'
const props = defineProps({ event: Object })
const S = {
  ok: { fg: 'var(--ok)' }, warn: { fg: 'var(--warn)' }, bad: { fg: 'var(--bad)' },
  acc: { fg: 'var(--accent)' }, mute: { fg: 'var(--text-3)' },
}
const tone = computed(() => {
  const m = {
    device_new: [S.acc, Plus], device_offline: [S.mute, WifiOff], device_returned: [S.ok, Wifi], ip_changed: [S.warn, ArrowLeftRight],
    trust_changed: [S.acc, Shield], device_updated: [S.mute, Pencil], scan_error: [S.bad, TriangleAlert], backup_problem: [S.bad, HardDriveDownload], device_deleted: [S.mute, Trash2],
    login: [S.mute, LogIn], login_failed: [S.bad, LogIn], settings_changed: [S.mute, Settings2], baseline_completed: [S.ok, Flag],
    duplicate_reply: [S.warn, TriangleAlert], hostname_changed: [S.mute, AtSign],
    device_merged: [S.acc, GitMerge], device_classified: [S.mute, Sparkles],
  }[props.event.type] || [S.mute, Activity]
  return { ...m[0], icon: m[1] }
})
const detail = computed(() => {
  const e = props.event, d = e.data || {}
  switch (e.type) {
    case 'ip_changed': return `${d.old_ip} → ${d.new_ip}`
    case 'hostname_changed': return `${d.from} → ${d.to}` + (d.source ? ` (${t('names.' + d.source)})` : '')
    case 'trust_changed': return `${t('trust.' + d.from)} → ${t('trust.' + d.to)}`
    case 'device_new': return [d.ip, d.mac].filter(Boolean).join(' · ')
    case 'scan_error': return d.error
    case 'backup_problem': return t('event.backup_' + d.reason) + (d.error ? ' · ' + d.error : '')
    case 'baseline_completed': return `${d.devices}`
    case 'device_updated': return Object.keys(d.changes || {}).concat(d.notes_changed ? ['notes'] : []).join(', ')
    case 'settings_changed': return (d.keys || []).join(', ')
    case 'login': case 'login_failed': return [d.username, d.ip].filter(Boolean).join(' · ')
    case 'device_offline': case 'device_returned': return d.ip
    case 'service_started': case 'service_stopped': return [d.component, d.version, d.simulation ? 'simulation' : ''].filter(Boolean).join(' · ')
    case 'duplicate_reply': return `${d.ip} · ${d.mac}`
    case 'device_merged': return [d.source?.name || d.source?.hostname, d.source?.mac].filter(Boolean).join(' · ')
    case 'device_classified': return `${t('cat.' + d.from)} → ${t('cat.' + d.to)}`
    default: return e.actor && e.actor !== 'scanner' && e.actor !== 'system' ? e.actor : ''
  }
})
</script>
