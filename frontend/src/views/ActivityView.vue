<template>
  <PageHeader :title="t('activity.title')" :subtitle="t('activity.subtitle')">
    <div class="flex rounded-lg border border-line p-0.5 bg-surface-2" role="tablist">
      <button v-for="tb in ['events', 'scans']" :key="tb" role="tab" :aria-selected="tab === tb" class="h-8 px-3 rounded-md text-[12.5px] font-medium"
        :class="tab === tb ? 'bg-surface text-ink shadow-sm' : 'text-ink-3 hover:text-ink'" @click="tab = tb">{{ t('activity.' + tb) }}</button>
    </div>
  </PageHeader>

  <template v-if="tab === 'events'">
    <div class="card p-3 mb-3 flex flex-wrap gap-2">
      <select v-model="type" class="input !w-auto" :aria-label="t('activity.type')">
        <option value="">{{ t('activity.type') }}: {{ t('common.all') }}</option>
        <option v-for="ty in types" :key="ty" :value="ty">{{ t('event.' + ty) }}</option>
      </select>
      <select v-model="severity" class="input !w-auto" :aria-label="t('activity.severity')">
        <option value="">{{ t('activity.severity') }}: {{ t('common.all') }}</option>
        <option v-for="s in ['info', 'notice', 'warning', 'error']" :key="s" :value="s">{{ s }}</option>
      </select>
    </div>
    <section class="card">
      <StateBlock v-if="error && !events" kind="error" :message="errorText(error)" />
      <StateBlock v-else-if="!events" kind="loading" :message="t('common.loading')" />
      <StateBlock v-else-if="!events.length" kind="empty" :message="t('common.empty')" />
      <ul v-else class="py-1"><EventItem v-for="e in events" :key="e.id" :event="e" /></ul>
      <div v-if="next" class="p-3 border-t border-line text-center"><button class="btn btn-sm" @click="more">{{ t('common.load_more') }}</button></div>
    </section>
  </template>

  <section v-else class="card overflow-x-auto">
    <StateBlock v-if="!scans" kind="loading" :message="t('common.loading')" />
    <StateBlock v-else-if="!scans.length" kind="empty" :message="t('common.empty')" />
    <table v-else class="table-x">
      <thead><tr>
        <th>{{ t('activity.started') }}</th><th>{{ t('activity.status') }}</th><th>{{ t('activity.trigger') }}</th><th>{{ t('scanner.network') }}</th>
        <th class="!text-right">{{ t('activity.found') }}</th><th class="!text-right">{{ t('activity.new') }}</th><th class="!text-right">{{ t('activity.duration') }}</th>
      </tr></thead>
      <tbody>
        <tr v-for="s in scans" :key="s.id" class="!cursor-default">
          <td class="whitespace-nowrap">{{ fmtDate(s.started_at) }}</td>
          <td><span class="chip" :class="s.status === 'ok' ? '!text-ok !bg-ok-soft !border-transparent' : s.status === 'running' ? '' : '!text-bad !bg-bad-soft !border-transparent'" :title="s.error || ''">{{ s.status }}</span>
            <span v-if="s.error" class="block text-[11.5px] text-ink-3 mono truncate max-w-[280px]">{{ s.error }}</span></td>
          <td class="text-ink-2">{{ t('activity.' + s.trigger) }}</td>
          <td class="mono text-ink-2 whitespace-nowrap">{{ s.iface || '—' }} {{ s.cidr || '' }}</td>
          <td class="text-right tabular-nums">{{ s.devices_found }}</td>
          <td class="text-right tabular-nums">{{ s.new_devices }}</td>
          <td class="text-right tabular-nums text-ink-2">{{ s.duration_ms != null ? (s.duration_ms / 1000).toFixed(1) + ' s' : '—' }}</td>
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
  'scan_error', 'scan_recovered', 'baseline_completed', 'service_started', 'service_stopped', 'settings_changed', 'login', 'login_failed', 'duplicate_reply']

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
