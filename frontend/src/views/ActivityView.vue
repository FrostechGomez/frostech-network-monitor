<template>
  <PageHeader :title="t('activity.title')" :subtitle="t('activity.subtitle')">
    <div class="seg" role="tablist" :aria-label="t('activity.title')">
      <button v-for="tb in ['events', 'scans']" :key="tb" role="tab" :aria-selected="tab === tb" class="seg-btn !h-8 !px-3" @click="tab = tb">{{ t('activity.' + tb) }}</button>
    </div>
  </PageHeader>

  <template v-if="tab === 'events'">
    <div class="flex flex-wrap gap-2 mb-4">
      <select v-model="type" class="input !w-auto flex-1 sm:flex-none" :aria-label="t('activity.type')">
        <option value="">{{ t('activity.type') }}: {{ t('common.all') }}</option>
        <option v-for="ty in types" :key="ty" :value="ty">{{ t('event.' + ty) }}</option>
      </select>
      <select v-model="severity" class="input !w-auto flex-1 sm:flex-none" :aria-label="t('activity.severity')">
        <option value="">{{ t('activity.severity') }}: {{ t('common.all') }}</option>
        <option v-for="s in ['info', 'notice', 'warning', 'error']" :key="s" :value="s">{{ s }}</option>
      </select>
    </div>
    <section class="panel">
      <StateBlock v-if="error && !events" kind="error" :message="errorText(error)" />
      <StateBlock v-else-if="!events" kind="loading" :message="t('common.loading')" />
      <StateBlock v-else-if="!events.length" kind="empty" :message="t('common.empty')" />
      <ul v-else class="divide-y divide-[var(--border)]"><EventItem v-for="e in events" :key="e.id" :event="e" /></ul>
      <div v-if="next" class="p-3 border-t border-line text-center"><button class="btn btn-sm" @click="more">{{ t('common.load_more') }}</button></div>
    </section>
  </template>

  <section v-else class="panel overflow-x-auto">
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
              <StatusGlyph :tone="s.status === 'ok' ? 'ok' : s.status === 'running' ? 'accent' : 'bad'" />{{ s.status }}
            </span>
            <span v-if="s.error" class="block text-[12px] text-ink-3 mono truncate max-w-[280px]">{{ s.error }}</span>
          </td>
          <td class="text-ink-2">{{ t('activity.' + s.trigger) }}</td>
          <td class="mono text-ink-2 whitespace-nowrap">{{ s.iface || '—' }} {{ s.cidr || '' }}</td>
          <td class="text-right num">{{ s.devices_found }}</td>
          <td class="text-right num" :class="s.new_devices ? 'font-medium' : 'text-ink-3'">{{ s.new_devices }}</td>
          <td class="text-right num text-ink-2 !pr-5">{{ s.duration_ms != null ? (s.duration_ms / 1000).toFixed(1) + ' s' : '—' }}</td>
        </tr>
      </tbody>
    </table>
  </section>
</template>
<script setup>
import { ref, watch } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import StateBlock from '../components/StateBlock.vue'
import EventItem from '../components/EventItem.vue'
import StatusGlyph from '../components/StatusGlyph.vue'
import { api } from '../lib/api'
import { t } from '../lib/i18n'
import { errorText, fmtDate } from '../lib/format'
import { usePoll } from '../lib/poll'

const tab = ref('events')
const type = ref('')
const severity = ref('')
const events = ref(null)
const next = ref(null)
const error = ref(null)
const scans = ref(null)
const types = ['device_new', 'device_offline', 'device_returned', 'ip_changed', 'trust_changed', 'device_updated', 'device_deleted',
  'scan_error', 'scan_recovered', 'backup_problem', 'database_recovered', 'baseline_completed', 'service_started', 'service_stopped', 'settings_changed', 'login', 'login_failed', 'duplicate_reply']

async function load() {
  try {
    if (tab.value === 'events') {
      const r = await api('/events', { query: { type: type.value, severity: severity.value, limit: 50 } })
      events.value = r.items; next.value = r.next_before_id; error.value = null
    } else {
      scans.value = (await api('/scans', { query: { limit: 200 } })).items
    }
  } catch (e) { error.value = e }
}
async function more() {
  const r = await api('/events', { query: { type: type.value, severity: severity.value, limit: 50, before_id: next.value } })
  events.value = events.value.concat(r.items); next.value = r.next_before_id
}
watch([type, severity, tab], () => { events.value = null; load() })
usePoll(() => { if (!next.value || tab.value === 'scans') load() }, 20000)
</script>
