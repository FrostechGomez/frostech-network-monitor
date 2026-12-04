<template>
  <li class="grid grid-cols-[10px_minmax(0,1fr)_auto] gap-x-3 py-2.5 px-4 sm:px-5">
    <span class="pt-[5px]"><StatusGlyph :tone="tone" /></span>
    <div class="min-w-0">
      <p class="text-[14px] text-ink break-words sm:truncate">
        <span class="font-medium">{{ event.type === 'flapping' ? t('event.flapping', { n: event.count }) : t('event.' + event.type) }}</span>
        <template v-if="event.device_id && !hideDevice">
          <span class="text-ink-3"> · </span><router-link :to="`/devices/${event.device_id}`" class="text-ink-2 hover:text-accent hover:underline" @click.stop>{{ deviceName(event) }}</router-link>
        </template>
      </p>
      <p v-if="detail" class="text-[12.5px] text-ink-3 truncate mt-0.5" :class="ADDRESS.has(event.type) ? 'mono' : ''">{{ detail }}</p>
    </div>
    <time class="text-[12.5px] text-ink-3 shrink-0 num pt-[1px]" :datetime="new Date(event.ts * 1000).toISOString()" :title="fmtDate(event.ts)">{{ showTime ? fmtTime(event.ts) : fmtRelative(event.ts) }}</time>
  </li>
</template>
<script setup>
import { computed } from 'vue'
import StatusGlyph from './StatusGlyph.vue'
import { t } from '../lib/i18n'
import { deviceName, fmtDate, fmtRelative, fmtTime } from '../lib/format'
const props = defineProps({ event: Object, showTime: Boolean, hideDevice: Boolean })
// Details that are addresses are set in mono; everything else reads as plain text.
const ADDRESS = new Set(['ip_changed', 'duplicate_reply', 'scan_error', 'login', 'login_failed'])
// State is told by the glyph's shape and colour: hollow = gone, filled = here, square = needs a look, diamond = problem.
const TONES = {
  device_new: 'warn', device_offline: 'mute', flapping: 'mute', device_returned: 'ok', ip_changed: 'warn', duplicate_reply: 'warn',
  trust_changed: 'accent', device_merged: 'accent', baseline_completed: 'ok', scan_recovered: 'ok', database_recovered: 'ok',
  scan_error: 'bad', backup_problem: 'bad', login_failed: 'bad',
}
const tone = computed(() => TONES[props.event.type] || 'mute')
const detail = computed(() => {
  const e = props.event, d = e.data || {}
  switch (e.type) {
    case 'ip_changed': return `${d.old_ip} → ${d.new_ip}`
    case 'flapping': return `${fmtTime(e.from)} – ${fmtTime(e.to)}`
    case 'hostname_changed': return `${d.from} → ${d.to}` + (d.source ? ` (${t('names.' + d.source)})` : '')
    case 'trust_changed': return `${t('trust.' + d.from)} → ${t('trust.' + d.to)}`
    case 'device_new': return ''
    case 'scan_error': return d.error
    case 'backup_problem': return t('event.backup_' + d.reason) + (d.error ? ' · ' + d.error : '')
    case 'baseline_completed': return `${d.devices}`
    case 'device_updated': return Object.keys(d.changes || {}).concat(d.notes_changed ? ['notes'] : []).join(', ')
    case 'settings_changed': return (d.keys || []).join(', ')
    case 'login': case 'login_failed': return [d.username, d.ip].filter(Boolean).join(' · ')
    case 'device_offline': case 'device_returned': return ''
    case 'service_started': case 'service_stopped': return [d.component, d.version, d.simulation ? t('event.simulation') : ''].filter(Boolean).join(' · ')
    case 'duplicate_reply': return `${d.ip} · ${d.mac}`
    case 'device_merged': return [d.source?.name || d.source?.hostname, d.source?.mac].filter(Boolean).join(' · ')
    case 'device_classified': return `${t('cat.' + d.from)} → ${t('cat.' + d.to)}`
    default: return e.actor && e.actor !== 'scanner' && e.actor !== 'system' ? e.actor : ''
  }
})
</script>
