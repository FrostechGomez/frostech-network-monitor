<template>
  <PageHeader :title="t('overview.title')" :subtitle="t('overview.subtitle')">
    <span v-if="ov" class="text-[12px] text-ink-3 hidden sm:inline">{{ t('scanner.last_ok') }}: {{ fmtRelative(ov.scanner.last_ok_at) }}</span>
    <button class="btn btn-primary" :disabled="scanBusy || ov?.scanner?.status === 'scanning'" @click="scan">
      <RefreshCw :size="15" :class="ov?.scanner?.status === 'scanning' || ov?.scanner?.pending_request ? 'animate-spin' : ''" aria-hidden="true" />
      {{ ov?.scanner?.pending_request ? t('scanner.queued') : t('scanner.scan_now') }}
    </button>
  </PageHeader>

  <StateBlock v-if="!ov && store.error" kind="error" :message="errorText(store.error)"><button class="btn" @click="refreshOverview">{{ t('common.retry') }}</button></StateBlock>
  <StateBlock v-else-if="!ov" kind="loading" :message="t('common.loading')" />

  <template v-else>
    <div v-if="!ov.scanner.alive" class="card mb-4 px-4 py-3 flex items-center gap-3 !border-bad text-[13px]" role="alert">
      <TriangleAlert :size="16" class="text-bad shrink-0" aria-hidden="true" /> {{ t('scanner.dead') }}
    </div>
    <div v-else-if="ov.scanner.status === 'error'" class="card mb-4 px-4 py-3 flex items-center gap-3 !border-bad text-[13px]" role="alert">
      <TriangleAlert :size="16" class="text-bad shrink-0" aria-hidden="true" />
      <span class="min-w-0"><b>{{ t('event.scan_error') }}:</b> <span class="mono">{{ ov.scanner.last_error }}</span></span>
    </div>

    <!-- KPI tiles -->
    <section class="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3 mb-4" :aria-label="t('overview.title')">
      <StatTile :label="t('overview.total')" :value="s.total" :icon="Boxes" :sub="t('overview.new_24h', { n: s.new_24h })" to="/devices" />
      <StatTile :label="t('overview.online')" :value="s.online" :icon="Wifi" :sub="t('overview.seen_24h', { n: s.seen_24h })" :to="{ path: '/devices', query: { presence: 'online' } }" />
      <StatTile :label="t('overview.offline')" :value="s.offline" :icon="WifiOff" :sub="t('overview.random', { n: s.random_mac })" :to="{ path: '/devices', query: { presence: 'offline' } }" />
      <StatTile :label="t('overview.approved')" :value="s.approved" :icon="ShieldCheck" :to="{ path: '/devices', query: { trust: 'approved' } }" />
      <StatTile :label="t('overview.pending')" :value="s.pending" :icon="ShieldQuestion" tone="warn" to="/pending" />
      <StatTile :label="t('overview.suspicious')" :value="s.suspicious" :icon="ShieldAlert" tone="bad" :to="{ path: '/devices', query: { trust: 'suspicious' } }" />
    </section>

    <div class="grid gap-4 xl:grid-cols-3 mb-4">
      <!-- Activity chart -->
      <section class="card xl:col-span-2 min-w-0">
        <div class="card-h">
          <h2 class="card-t">{{ t('overview.activity') }}</h2>
          <div class="flex rounded-lg border border-line p-0.5 bg-surface-2" role="tablist">
            <button v-for="r in ['24h', '7d', '30d']" :key="r" role="tab" :aria-selected="range === r"
              class="h-7 px-2.5 rounded-md text-[12px] font-medium" :class="range === r ? 'bg-surface text-ink shadow-sm' : 'text-ink-3 hover:text-ink'"
              @click="range = r">{{ t('range.' + r) }}</button>
          </div>
        </div>
        <div class="px-2 pb-3">
          <StateBlock v-if="activity && !hasScans" kind="empty" :message="t('overview.no_scans')" />
          <ChartBox v-else-if="activity" :build="buildOnline" :deps="[activity, i18n.locale]" :height="200" :label="t('overview.activity')" />
          <div v-else class="h-[200px]"></div>
        </div>
        <div class="border-t border-line px-4 pt-3 pb-1"><h3 class="card-t">{{ t('overview.events_chart') }}</h3></div>
        <div class="px-2 pb-3">
          <ChartBox v-if="activity" :build="buildEvents" :deps="[activity, i18n.locale]" :height="150" :label="t('overview.events_chart')" />
        </div>
      </section>

      <!-- Scanner + quick actions -->
      <section class="flex flex-col gap-4 min-w-0">
        <div class="card">
          <div class="card-h"><h2 class="card-t">{{ t('scanner.title') }}</h2><span class="chip">{{ t('scanner.' + scannerState) }}</span></div>
          <dl class="px-4 pb-4 grid grid-cols-2 gap-y-3 gap-x-4 text-[12.5px]">
            <div><dt class="eyebrow mb-0.5">{{ t('scanner.network') }}</dt><dd class="mono truncate">{{ ov.scanner.iface || '—' }} · {{ ov.scanner.cidr || '—' }}</dd></div>
            <div><dt class="eyebrow mb-0.5">{{ t('scanner.scans_24h') }}</dt><dd class="tabular-nums">{{ ov.scans_24h.ok }} / {{ ov.scans_24h.total }}</dd></div>
            <div><dt class="eyebrow mb-0.5">{{ t('scanner.last_ok') }}</dt><dd :title="fmtDate(ov.scanner.last_ok_at)">{{ fmtRelative(ov.scanner.last_ok_at) }}</dd></div>
            <div><dt class="eyebrow mb-0.5">{{ t('scanner.next') }}</dt><dd :title="fmtDate(ov.scanner.next_scan_at)">{{ ov.scanner.next_scan_at ? fmtRelative(ov.scanner.next_scan_at) : '—' }}</dd></div>
          </dl>
        </div>
        <div class="card">
          <div class="card-h"><h2 class="card-t">{{ t('overview.quick') }}</h2></div>
          <div class="px-3 pb-3 grid gap-1">
            <router-link to="/pending" class="btn btn-ghost !justify-start"><ListChecks :size="15" aria-hidden="true" />{{ t('overview.review') }}<span class="ml-auto text-ink-3 tabular-nums">{{ s.pending }}</span></router-link>
            <a href="/api/devices/export?format=csv" class="btn btn-ghost !justify-start" download><Download :size="15" aria-hidden="true" />{{ t('overview.export_csv') }}</a>
            <router-link to="/settings" class="btn btn-ghost !justify-start"><Settings2 :size="15" aria-hidden="true" />{{ t('overview.settings') }}</router-link>
          </div>
        </div>
      </section>
    </div>

    <div class="grid gap-4 xl:grid-cols-3">
      <section class="card xl:col-span-2 min-w-0">
        <div class="card-h"><h2 class="card-t">{{ t('overview.recent') }}</h2><router-link to="/activity" class="text-[12px] text-accent hover:underline">{{ t('common.view_all') }}</router-link></div>
        <ul v-if="ov.recent_events.length" class="pb-2">
          <EventItem v-for="e in ov.recent_events" :key="e.id" :event="e" />
        </ul>
        <StateBlock v-else kind="empty" :message="t('common.empty')" />
      </section>
      <section class="card min-w-0">
        <div class="card-h"><h2 class="card-t">{{ t('overview.categories') }}</h2></div>
        <ul v-if="ov.categories.length" class="px-4 pb-4 space-y-2.5">
          <li v-for="c in ov.categories" :key="c.category">
            <router-link :to="{ path: '/devices', query: { category: c.category } }" class="group block" :title="`${t('cat.' + c.category)}: ${c.count}`">
              <div class="flex items-center justify-between text-[12.5px] mb-1">
                <span class="flex items-center gap-2 text-ink-2 group-hover:text-ink"><component :is="CATEGORY_ICONS[c.category]" :size="13" aria-hidden="true" />{{ t('cat.' + c.category) }}</span>
                <span class="tabular-nums text-ink">{{ c.count }}</span>
              </div>
              <div class="h-1.5 rounded-full bg-surface-3 overflow-hidden">
                <div class="h-full rounded-full" :style="{ width: (c.count / maxCat * 100) + '%', background: 'var(--series-1)' }"></div>
              </div>
            </router-link>
          </li>
        </ul>
        <StateBlock v-else kind="empty" :message="t('common.empty')" />
      </section>
    </div>
  </template>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { RefreshCw, Boxes, Wifi, WifiOff, ShieldCheck, ShieldQuestion, ShieldAlert, TriangleAlert, ListChecks, Download, Settings2 } from 'lucide-vue-next'
import PageHeader from '../components/PageHeader.vue'
import StatTile from '../components/StatTile.vue'
import StateBlock from '../components/StateBlock.vue'
import EventItem from '../components/EventItem.vue'
import ChartBox from '../components/ChartBox.vue'
import { api } from '../lib/api'
import { i18n, t } from '../lib/i18n'
import { errorText, fmtDate, fmtRelative } from '../lib/format'
import { refreshOverview, requestScan, store } from '../lib/store'
import { usePoll } from '../lib/poll'
import { CATEGORY_ICONS } from '../lib/icons'
import { baseOptions } from '../lib/chartTheme'

const ov = computed(() => store.overview)
const s = computed(() => ov.value?.summary || {})
const maxCat = computed(() => Math.max(1, ...(ov.value?.categories || []).map((c) => c.count)))
const scannerState = computed(() => (!ov.value?.scanner?.alive ? 'offline' : ov.value.scanner.status))
const range = ref('24h')
const activity = ref(null)
const scanBusy = ref(false)
const hasScans = computed(() => activity.value?.online.some((v) => v !== null))

async function loadActivity() {
  try { activity.value = await api('/stats/activity', { query: { range: range.value } }) } catch { /* keep previous */ }
}
watch(range, loadActivity)
usePoll(loadActivity, 60000)

async function scan() {
  scanBusy.value = true
  try { await requestScan(); await refreshOverview() } finally { scanBusy.value = false }
}

function labels(a) {
  const loc = i18n.locale === 'es' ? 'es-ES' : 'en-GB'
  return a.buckets.map((b) => {
    const d = new Date(b * 1000)
    return a.range === '24h'
      ? d.toLocaleTimeString(loc, { hour: '2-digit', minute: '2-digit' })
      : d.toLocaleString(loc, { day: '2-digit', month: 'short', hour: '2-digit' })
  })
}

function buildOnline(p) {
  const a = activity.value
  const opts = baseOptions(p)
  opts.plugins.tooltip.callbacks = { label: (ctx) => ` ${t('overview.avg')}: ${ctx.parsed.y ?? '—'}` }
  return {
    type: 'line',
    data: {
      labels: labels(a),
      datasets: [{
        data: a.online, borderColor: p.s1, borderWidth: 2, tension: 0.3, spanGaps: true,
        pointRadius: a.online.filter((v) => v !== null).length < 3 ? 3 : 0, pointBackgroundColor: p.s1, pointHoverRadius: 4, pointHoverBorderWidth: 2, pointHoverBorderColor: p.surface, pointHoverBackgroundColor: p.s1,
        fill: true, backgroundColor: (ctx) => {
          const { chart } = ctx
          if (!chart.chartArea) return 'transparent'
          const g = chart.ctx.createLinearGradient(0, chart.chartArea.top, 0, chart.chartArea.bottom)
          g.addColorStop(0, p.s1 + '33'); g.addColorStop(1, p.s1 + '00')
          return g
        },
      }],
    },
    options: opts,
  }
}

function buildEvents(p) {
  const a = activity.value
  const ds = (key, color) => ({
    label: t('event.' + key), data: a.events[key], backgroundColor: color, borderColor: p.surface,
    borderWidth: { top: 2 }, borderSkipped: 'bottom', borderRadius: 3, barPercentage: 0.8, categoryPercentage: 0.9,
  })
  return {
    type: 'bar',
    data: { labels: labels(a), datasets: [ds('device_new', p.s1), ds('device_offline', p.s2), ds('device_returned', p.s3)] },
    options: baseOptions(p, { stacked: true, legend: true }),
  }
}
</script>
