<template>
  <PageHeader :title="t('overview.title')" :subtitle="t('overview.subtitle')">
    <a href="/api/devices/export?format=csv" class="btn" download><Download :size="15" aria-hidden="true" />{{ t('overview.export_csv') }}</a>
    <button class="btn btn-primary" :disabled="scanBusy || ov?.scanner?.status === 'scanning'" @click="scan">
      <RefreshCw :size="15" :class="ov?.scanner?.status === 'scanning' || ov?.scanner?.pending_request ? 'animate-spin' : ''" aria-hidden="true" />
      {{ ov?.scanner?.pending_request ? t('scanner.queued') : t('scanner.scan_now') }}
    </button>
  </PageHeader>

  <StateBlock v-if="!ov && store.error" kind="error" :message="errorText(store.error)"><button class="btn" @click="refreshOverview">{{ t('common.retry') }}</button></StateBlock>
  <StateBlock v-else-if="!ov" kind="loading" :message="t('common.loading')" />

  <div v-else class="flex flex-col gap-6">
    <div v-if="!ov.scanner.alive" class="notice notice-bad" role="alert">
      <TriangleAlert :size="16" class="shrink-0 mt-[1px]" aria-hidden="true" /><span>{{ t('scanner.dead') }}</span>
    </div>
    <div v-else-if="ov.scanner.status === 'error'" class="notice notice-bad" role="alert">
      <TriangleAlert :size="16" class="shrink-0 mt-[1px]" aria-hidden="true" />
      <span class="min-w-0"><b class="font-semibold">{{ t('event.scan_error') }}:</b> <span class="mono break-all">{{ ov.scanner.last_error }}</span></span>
    </div>

    <!-- Network now: presence readout + trust ledger -->
    <section class="panel grid lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]" :aria-label="t('overview.network_now')">
      <div class="p-5 sm:p-6 flex flex-col gap-5">
        <div>
          <h2 class="text-[13px] text-ink-2">{{ t('overview.online') }}</h2>
          <p class="mt-1 flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <router-link :to="{ path: '/devices', query: { presence: 'online' } }" class="text-[48px] leading-none font-semibold tracking-[-0.035em] num hover:text-accent">{{ s.online }}</router-link>
            <router-link to="/devices" class="text-[14px] text-ink-3 hover:text-ink">{{ t('overview.of_total', { n: s.total }) }}</router-link>
          </p>
        </div>
        <div>
          <div class="flex h-2 gap-[2px]" role="img" :aria-label="`${t('overview.online')}: ${s.online} · ${t('overview.offline')}: ${s.offline}`">
            <span v-if="s.online" class="h-full rounded-[2px]" :style="{ flex: s.online, background: 'var(--ok)' }"></span>
            <span v-if="s.offline" class="h-full rounded-[2px]" :style="{ flex: s.offline, background: 'var(--border-strong)' }"></span>
            <span v-if="!s.total" class="h-full flex-1 rounded-[2px] bg-surface-3"></span>
          </div>
          <ul class="mt-3 flex flex-wrap gap-x-5 gap-y-1.5 text-[12.5px] text-ink-2">
            <li><router-link :to="{ path: '/devices', query: { presence: 'online' } }" class="inline-flex items-center gap-1.5 hover:text-ink"><StatusGlyph tone="ok" />{{ t('presence.online') }} <span class="num font-medium text-ink">{{ s.online }}</span></router-link></li>
            <li><router-link :to="{ path: '/devices', query: { presence: 'offline' } }" class="inline-flex items-center gap-1.5 hover:text-ink"><StatusGlyph tone="mute" />{{ t('presence.offline') }} <span class="num font-medium text-ink">{{ s.offline }}</span></router-link></li>
          </ul>
        </div>
        <p class="text-[12.5px] text-ink-3 flex flex-wrap gap-x-2 mt-auto">
          <span>{{ t('overview.new_24h', { n: s.new_24h }) }}</span><span aria-hidden="true">·</span>
          <span>{{ t('overview.seen_24h', { n: s.seen_24h }) }}</span><span aria-hidden="true">·</span>
          <router-link :to="{ path: '/devices', query: { random: '1' } }" class="hover:text-ink">{{ t('overview.random', { n: s.random_mac }) }}</router-link>
        </p>
      </div>

      <div class="border-t lg:border-t-0 lg:border-l border-line p-5 sm:p-6">
        <h2 class="text-[13px] text-ink-2 mb-2">{{ t('overview.trust') }}</h2>
        <ul>
          <li v-for="row in trustRows" :key="row.key" class="border-b border-line last:border-0">
            <router-link :to="row.to" class="group flex items-center gap-3 h-12">
              <component :is="row.icon" :size="16" :class="row.count ? row.cls : 'text-ink-3'" aria-hidden="true" />
              <span class="flex-1 text-[13.5px] text-ink-2 group-hover:text-ink">{{ t('overview.' + row.key) }}</span>
              <span class="num text-[18px] font-medium" :class="row.count && row.key !== 'approved' ? row.cls : 'text-ink'">{{ row.count }}</span>
              <ChevronRight :size="15" class="text-ink-3 group-hover:text-ink" aria-hidden="true" />
            </router-link>
          </li>
        </ul>
        <router-link v-if="s.pending" to="/identify" class="btn btn-sm mt-4 w-full sm:w-auto"><ListChecks :size="15" aria-hidden="true" />{{ t('overview.review') }}</router-link>
      </div>
    </section>

    <ChangesSinceVisit />

    <div class="grid gap-6 xl:grid-cols-[minmax(0,1fr)_340px] items-start">
        <!-- Activity -->
        <section class="panel min-w-0 xl:col-start-1 xl:row-start-1">
          <div class="panel-h flex-wrap">
            <div class="min-w-0">
              <h2 class="panel-t">{{ t('overview.activity') }}</h2>
              <p class="panel-sub">{{ t('overview.avg') }}</p>
            </div>
            <div class="seg" role="tablist" :aria-label="t('overview.activity')">
              <button v-for="r in ['24h', '7d', '30d']" :key="r" role="tab" :aria-selected="range === r" class="seg-btn" @click="range = r">{{ t('range.' + r) }}</button>
            </div>
          </div>
          <div class="px-3 sm:px-4 pb-4">
            <StateBlock v-if="activity && !hasScans" kind="empty" :message="t('overview.no_scans')" />
            <ChartBox v-else-if="activity" :build="buildOnline" :deps="[activity, i18n.locale]" :height="220" :label="onlineLabel" />
            <div v-else class="h-[220px]"></div>
          </div>
          <div class="border-t border-line">
            <div class="panel-h !pb-1"><h3 class="panel-t">{{ t('overview.events_chart') }}</h3></div>
            <div class="px-3 sm:px-4 pb-4">
              <ChartBox v-if="activity" :build="buildEvents" :deps="[activity, i18n.locale]" :height="170" :label="eventsLabel" />
              <div v-else class="h-[170px]"></div>
            </div>
          </div>
        </section>

      <div class="flex flex-col gap-6 min-w-0 xl:col-start-2 xl:row-start-1 xl:row-span-2">
        <!-- Scanner -->
        <section class="panel">
          <div class="panel-h">
            <h2 class="panel-t">{{ t('scanner.title') }}</h2>
            <span class="inline-flex items-center gap-1.5 text-[12.5px]" :class="scannerTone === 'bad' ? 'text-bad' : 'text-ink-2'"><StatusGlyph :tone="scannerTone" :pulse="scannerState === 'scanning'" />{{ t('scanner.' + scannerState) }}</span>
          </div>
          <dl class="px-5 pb-2 text-[13px]">
            <div class="flex items-baseline justify-between gap-4 py-2.5 border-t border-line">
              <dt class="text-ink-3 shrink-0">{{ t('scanner.network') }}</dt>
              <dd class="mono text-right truncate">{{ ov.scanner.iface || '—' }} · {{ ov.scanner.cidr || '—' }}</dd>
            </div>
            <div class="flex items-baseline justify-between gap-4 py-2.5 border-t border-line">
              <dt class="text-ink-3">{{ t('scanner.scans_24h') }}</dt>
              <dd class="num">{{ ov.scans_24h.ok }} / {{ ov.scans_24h.total }}</dd>
            </div>
            <div class="flex items-baseline justify-between gap-4 py-2.5 border-t border-line">
              <dt class="text-ink-3">{{ t('scanner.last_ok') }}</dt>
              <dd class="text-right" :title="fmtDate(ov.scanner.last_ok_at)">{{ fmtRelative(ov.scanner.last_ok_at) }}</dd>
            </div>
            <div class="flex items-baseline justify-between gap-4 py-2.5 border-t border-line">
              <dt class="text-ink-3">{{ t('scanner.next') }}</dt>
              <dd class="text-right" :title="fmtDate(ov.scanner.next_scan_at)">{{ ov.scanner.next_scan_at ? fmtRelative(ov.scanner.next_scan_at) : '—' }}</dd>
            </div>
          </dl>
          <div class="px-5 py-3 border-t border-line">
            <router-link to="/settings" class="link text-[13px] inline-flex items-center gap-1.5"><Settings2 :size="14" aria-hidden="true" />{{ t('overview.settings') }}</router-link>
          </div>
        </section>

        <!-- Categories -->
        <section class="panel">
          <div class="panel-h"><h2 class="panel-t">{{ t('overview.categories') }}</h2></div>
          <ul v-if="ov.categories.length" class="px-5 pb-5 flex flex-col gap-3.5">
            <li v-for="c in ov.categories" :key="c.category">
              <router-link :to="{ path: '/devices', query: { category: c.category } }" class="group block" :title="`${t('cat.' + c.category)}: ${c.count}`">
                <span class="flex items-center justify-between gap-3 text-[13px] mb-1.5">
                  <span class="flex items-center gap-2 text-ink-2 group-hover:text-ink min-w-0"><component :is="CATEGORY_ICONS[c.category]" :size="14" class="shrink-0 text-ink-3" aria-hidden="true" /><span class="truncate">{{ t('cat.' + c.category) }}</span></span>
                  <span class="num text-ink">{{ c.count }}</span>
                </span>
                <span class="block h-1 rounded-full bg-surface-3">
                  <span class="block h-full rounded-full" :style="{ width: (c.count / maxCat * 100) + '%', background: 'var(--accent)' }"></span>
                </span>
              </router-link>
            </li>
          </ul>
          <StateBlock v-else kind="empty" :message="t('common.empty')" />
        </section>
      </div>
        <!-- Recent events -->
        <section class="panel min-w-0 xl:col-start-1 xl:row-start-2">
          <div class="panel-h">
            <h2 class="panel-t">{{ t('overview.recent') }}</h2>
            <router-link to="/activity" class="link text-[13px] inline-flex items-center gap-1">{{ t('common.view_all') }}<ArrowRight :size="14" aria-hidden="true" /></router-link>
          </div>
          <ul v-if="ov.recent_events.length" class="divide-y divide-[var(--border)] border-t border-line">
            <EventItem v-for="e in ov.recent_events" :key="e.id" :event="e" />
          </ul>
          <StateBlock v-else kind="empty" :message="t('common.empty')" />
        </section>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { RefreshCw, ShieldCheck, ShieldQuestion, ShieldAlert, TriangleAlert, ListChecks, Download, Settings2, ChevronRight, ArrowRight } from 'lucide-vue-next'
import PageHeader from '../components/PageHeader.vue'
import StatusGlyph from '../components/StatusGlyph.vue'
import StateBlock from '../components/StateBlock.vue'
import EventItem from '../components/EventItem.vue'
import ChartBox from '../components/ChartBox.vue'
import ChangesSinceVisit from '../components/ChangesSinceVisit.vue'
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
const scannerTone = computed(() => ({ idle: 'ok', scanning: 'accent', error: 'bad', offline: 'bad' }[scannerState.value] || 'mute'))
const trustRows = computed(() => [
  { key: 'approved', count: s.value.approved, icon: ShieldCheck, cls: 'text-ok', to: { path: '/devices', query: { trust: 'approved' } } },
  { key: 'pending', count: s.value.pending, icon: ShieldQuestion, cls: 'text-warn', to: '/identify' },
  { key: 'suspicious', count: s.value.suspicious, icon: ShieldAlert, cls: 'text-bad', to: { path: '/devices', query: { trust: 'suspicious' } } },
])
const lastOnline = computed(() => [...(activity.value?.online || [])].reverse().find((v) => v !== null))
const onlineLabel = computed(() => `${t('overview.activity')} (${t('range.' + range.value)}). ${t('overview.avg')}: ${lastOnline.value ?? '—'}`)
const eventsLabel = computed(() => {
  const ev = activity.value?.events || {}
  const sum = (k) => (ev[k] || []).reduce((a, b) => a + (b || 0), 0)
  return `${t('overview.events_chart')} (${t('range.' + range.value)}): ` +
    ['device_new', 'device_offline', 'device_returned'].map((k) => `${t('event.' + k)} ${sum(k)}`).join(', ')
})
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
  const pts = a.online.filter((v) => v !== null).length
  let last = -1
  a.online.forEach((v, i) => { if (v !== null) last = i })
  const radius = a.online.map((v, i) => (pts < 3 || i === last ? 4 : 0))
  return {
    type: 'line',
    data: {
      labels: labels(a),
      datasets: [{
        data: a.online, borderColor: p.line1, borderWidth: 2, cubicInterpolationMode: 'monotone', spanGaps: true, fill: false,
        borderCapStyle: 'round', borderJoinStyle: 'round',
        pointRadius: radius, pointBackgroundColor: p.line1, pointBorderColor: p.surface, pointBorderWidth: 2,
        pointHoverRadius: 5, pointHoverBorderWidth: 2, pointHoverBorderColor: p.surface, pointHoverBackgroundColor: p.line1, pointHitRadius: 12,
      }],
    },
    options: opts,
  }
}

function buildEvents(p) {
  const a = activity.value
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
