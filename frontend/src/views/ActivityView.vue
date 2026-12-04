<template>
  <!-- Actividad answers: what happened, and when? Device movements by default; system events one click away. -->
  <PageHeader :title="t('activity.title')" :subtitle="t('activity.subtitle')">
    <div class="seg" role="tablist" :aria-label="t('activity.title')">
      <button v-for="tb in ['events', 'scans']" :key="tb" role="tab" :aria-selected="tab === tb" class="seg-btn !h-8 !px-3" @click="tab = tb">{{ t('activity.' + tb) }}</button>
    </div>
  </PageHeader>

  <div v-if="tab === 'events'" class="flex flex-col gap-10">
    <!-- Arrivals and departures over time (moved here from Resumen). -->
    <SectionBlock :title="t('activity.chart')" :description="t('activity.chart_sub')">
      <template #actions>
        <div class="seg" role="tablist" :aria-label="t('activity.chart')">
          <button v-for="r in ['24h', '7d', '30d']" :key="r" role="tab" :aria-selected="range === r" class="seg-btn" @click="range = r">{{ t('range.' + r) }}</button>
        </div>
      </template>
      <div class="panel px-3 sm:px-4 pt-4 pb-3">
        <ChartBox v-if="stats" :build="buildEvents" :deps="[stats, i18n.locale]" :height="180" :label="eventsLabel" />
        <div v-else class="h-[180px]"></div>
      </div>
    </SectionBlock>

    <SectionBlock :title="t('activity.log')" :description="t('activity.log_sub')">
      <div class="flex flex-wrap items-center gap-2">
        <div class="seg" role="radiogroup" :aria-label="t('activity.show')">
          <button v-for="g in ['devices', 'system', 'all']" :key="g" role="radio" :aria-checked="group === g" class="seg-btn !h-8 !px-3" @click="setGroup(g)">{{ t('activity.group_' + g) }}</button>
        </div>
        <select v-model="type" class="input !w-auto !h-9 flex-1 sm:flex-none min-w-0" :aria-label="t('activity.type')">
          <option value="">{{ t('activity.type') }}: {{ t('common.all') }}</option>
          <option v-for="ty in typeOptions" :key="ty" :value="ty">{{ t('event.' + ty) }}</option>
        </select>
        <select v-model="severity" class="input !w-auto !h-9 flex-1 sm:flex-none min-w-0" :aria-label="t('activity.severity')">
          <option value="">{{ t('activity.severity') }}: {{ t('common.all') }}</option>
          <option v-for="sv in ['info', 'notice', 'warning', 'error']" :key="sv" :value="sv">{{ t('activity.sev_' + sv) }}</option>
        </select>
      </div>

      <div v-if="error && !events" class="panel"><StateBlock kind="error" :message="errorText(error)" /></div>
      <div v-else-if="!events" class="panel"><StateBlock kind="loading" :message="t('common.loading')" /></div>
      <div v-else-if="!events.length" class="panel"><StateBlock kind="empty" :message="t('common.empty')" /></div>
      <div v-else class="rows">
        <div v-for="day in days" :key="day.key" class="row">
          <h3 class="group-h !pt-3 !pb-1.5 bg-surface-2 border-b border-line">{{ day.label }}</h3>
          <ul class="divide-y divide-[var(--border)]"><EventItem v-for="e in day.items" :key="e.id" :event="e" show-time /></ul>
        </div>
        <div v-if="next" class="row p-3 text-center"><button class="btn btn-sm" @click="more">{{ t('common.load_more') }}</button></div>
      </div>
    </SectionBlock>
  </div>

  <SectionBlock v-else :title="t('activity.scans_title')" :description="t('activity.scans_sub')">
    <div class="panel overflow-x-auto">
      <StateBlock v-if="!scans" kind="loading" :message="t('common.loading')" />
      <StateBlock v-else-if="!scans.length" kind="empty" :message="t('common.empty')" />
      <table v-else class="table-x">
        <thead><tr>
          <th class="!pl-5">{{ t('activity.started') }}</th><th>{{ t('activity.status') }}</th><th>{{ t('activity.trigger') }}</th><th>{{ t('scanner.network') }}</th>
          <th class="!text-right">{{ t('activity.found') }}</th><th class="!text-right">{{ t('activity.new') }}</th><th class="!text-right !pr-5">{{ t('activity.duration') }}</th>
        </tr></thead>
        <tbody>
          <tr v-for="s in scans" :key="s.id">
            <td class="whitespace-nowrap !pl-5 num">{{ fmtDate(s.started_at) }}</td>
            <td>
              <span class="inline-flex items-center gap-1.5 text-[12.5px] font-medium" :class="s.status === 'ok' ? 'text-ok' : s.status === 'running' ? 'text-ink-2' : 'text-bad'" :title="s.error || ''">
                <StatusGlyph :tone="s.status === 'ok' ? 'ok' : s.status === 'running' ? 'accent' : 'bad'" />{{ t('activity.st_' + s.status) }}
              </span>
              <span v-if="s.error" class="block text-[12px] text-ink-3 mono truncate max-w-[280px]">{{ s.error }}</span>
            </td>
            <td class="text-ink-2">{{ t('activity.' + s.trigger) }}</td>
            <td class="mono text-ink-3 whitespace-nowrap">{{ s.iface || '—' }} {{ s.cidr || '' }}</td>
            <td class="text-right num">{{ s.devices_found }}</td>
            <td class="text-right num" :class="s.new_devices ? 'font-medium' : 'text-ink-3'">{{ s.new_devices }}</td>
            <td class="text-right num text-ink-2 !pr-5">{{ s.duration_ms != null ? (s.duration_ms / 1000).toFixed(1) + ' s' : '—' }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </SectionBlock>
</template>
<script setup>
import { computed, ref, watch } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import SectionBlock from '../components/SectionBlock.vue'
import StateBlock from '../components/StateBlock.vue'
import EventItem from '../components/EventItem.vue'
import StatusGlyph from '../components/StatusGlyph.vue'
import ChartBox from '../components/ChartBox.vue'
import { api } from '../lib/api'
import { i18n, t } from '../lib/i18n'
import { dayKey, errorText, fmtDate, fmtDay } from '../lib/format'
import { usePoll } from '../lib/poll'
import { collapse } from '../lib/events'
import { baseOptions } from '../lib/chartTheme'

// What happened to a device, versus what happened to FNM itself.
const DEVICE_TYPES = ['device_new', 'device_offline', 'device_returned', 'ip_changed', 'trust_changed', 'device_updated', 'device_deleted',
  'device_merged', 'device_classified', 'hostname_changed', 'duplicate_reply']
const SYSTEM_TYPES = ['scan_error', 'scan_recovered', 'backup_problem', 'database_recovered', 'baseline_completed', 'baseline_reset',
  'service_started', 'service_stopped', 'settings_changed', 'secret_changed', 'login', 'login_failed', 'setup_completed', 'password_changed', 'password_reset_cli']

const tab = ref('events')
const group = ref('devices')
const type = ref('')
const severity = ref('')
const events = ref(null)
const next = ref(null)
const error = ref(null)
const scans = ref(null)

const typeOptions = computed(() => (group.value === 'devices' ? DEVICE_TYPES : group.value === 'system' ? SYSTEM_TYPES : [...DEVICE_TYPES, ...SYSTEM_TYPES]))
function setGroup(g) { group.value = g; if (type.value && !typeOptions.value.includes(type.value)) type.value = '' }
const typeQuery = () => type.value || (group.value === 'devices' ? DEVICE_TYPES.join(',') : group.value === 'system' ? SYSTEM_TYPES.join(',') : '')

const days = computed(() => {
  const out = []
  for (const e of events.value || []) {
    const k = dayKey(e.ts)
    if (!out.length || out[out.length - 1].key !== k) out.push({ key: k, label: fmtDay(e.ts), items: [] })
    out[out.length - 1].items.push(e)
  }
  return out.map((d) => ({ ...d, items: type.value ? d.items : collapse(d.items) }))
})

async function load() {
  try {
    if (tab.value === 'events') {
      const r = await api('/events', { query: { type: typeQuery(), severity: severity.value, limit: 50 } })
      events.value = r.items; next.value = r.next_before_id; error.value = null
    } else {
      scans.value = (await api('/scans', { query: { limit: 200 } })).items
    }
  } catch (e) { error.value = e }
}
async function more() {
  const r = await api('/events', { query: { type: typeQuery(), severity: severity.value, limit: 50, before_id: next.value } })
  events.value = events.value.concat(r.items); next.value = r.next_before_id
}
watch([type, severity, tab, group], () => { events.value = null; load() })
usePoll(() => { if (!next.value || tab.value === 'scans') load() }, 20000)

// Chart: arrivals / departures / returns per interval.
const range = ref('24h')
const stats = ref(null)
async function loadStats() {
  try { stats.value = await api('/stats/activity', { query: { range: range.value } }) } catch { /* keep previous */ }
}
watch(range, loadStats)
usePoll(() => { if (tab.value === 'events') loadStats() }, 60000)

const eventsLabel = computed(() => {
  const ev = stats.value?.events || {}
  const sum = (k) => (ev[k] || []).reduce((a, b) => a + (b || 0), 0)
  return `${t('activity.chart')} (${t('range.' + range.value)}): ` +
    ['device_new', 'device_offline', 'device_returned'].map((k) => `${t('event.' + k)} ${sum(k)}`).join(', ')
})
function labels(a) {
  const loc = i18n.locale === 'es' ? 'es-ES' : 'en-GB'
  return a.buckets.map((b) => {
    const d = new Date(b * 1000)
    return a.range === '24h'
      ? d.toLocaleTimeString(loc, { hour: '2-digit', minute: '2-digit' })
      : d.toLocaleString(loc, { day: '2-digit', month: 'short', hour: '2-digit' })
  })
}
function buildEvents(p) {
  const a = stats.value
  const ds = (key, color) => ({
    label: t('event.' + key), data: a.events[key], backgroundColor: color, borderColor: p.surface,
    borderWidth: { top: 2 }, borderSkipped: 'bottom', borderRadius: 2, barPercentage: 0.9, categoryPercentage: 0.8, maxBarThickness: 16,
  })
  return {
    type: 'bar',
    data: { labels: labels(a), datasets: [ds('device_new', p.s1), ds('device_offline', p.s2), ds('device_returned', p.s3)] },
    options: baseOptions(p, { stacked: true, legend: true }),
  }
}
</script>
