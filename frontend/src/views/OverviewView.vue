<template>
  <!-- Resumen answers one question: is my network all right right now, and what changed? -->
  <PageHeader :title="t('overview.title')" :subtitle="t('overview.subtitle')">
    <button class="btn" :disabled="scanBusy || ov?.scanner?.status === 'scanning'" @click="scan">
      {{ ov?.scanner?.pending_request ? t('scanner.queued') : ov?.scanner?.status === 'scanning' ? t('scanner.scanning') : t('scanner.scan_now') }}
    </button>
  </PageHeader>

  <StateBlock v-if="!ov && store.error" kind="error" :message="errorText(store.error)"><button class="btn" @click="refreshOverview">{{ t('common.retry') }}</button></StateBlock>
  <StateBlock v-else-if="!ov" kind="loading" :message="t('common.loading')" />

  <div v-else class="flex flex-col gap-10">
    <div v-if="!ov.scanner.alive" class="notice notice-bad -mb-4" role="alert">
      <TriangleAlert :size="16" class="shrink-0 mt-[1px]" aria-hidden="true" /><span>{{ t('scanner.dead') }}</span>
    </div>
    <div v-else-if="ov.scanner.status === 'error'" class="notice notice-bad -mb-4" role="alert">
      <TriangleAlert :size="16" class="shrink-0 mt-[1px]" aria-hidden="true" />
      <span class="min-w-0"><b class="font-semibold">{{ t('event.scan_error') }}:</b> <span class="mono break-all">{{ ov.scanner.last_error }}</span></span>
    </div>

    <!-- 1. Status in one sentence, with the one thing to do next. The numbers follow, smaller. -->
    <section class="panel overflow-hidden" :aria-label="t('overview.network_now')">
      <div class="p-5 sm:p-6 flex flex-col sm:flex-row sm:items-center gap-4 sm:gap-6">
        <div class="flex items-start gap-3 min-w-0 flex-1">
          <StatusGlyph :tone="status.tone" class="mt-[7px]" />
          <div class="min-w-0">
            <h2 class="text-[20px] leading-7 font-semibold tracking-[-0.01em] text-ink">{{ status.title }}</h2>
            <p class="text-[14px] text-ink-2 mt-1 max-w-[60ch]">{{ status.text }}</p>
          </div>
        </div>
        <router-link v-if="status.to" :to="status.to" class="btn btn-primary shrink-0 self-start sm:self-center">{{ status.action }}</router-link>
      </div>
      <div class="grid grid-cols-2 lg:grid-cols-4 border-t border-line">
        <router-link v-for="(c, i) in cells" :key="c.key" :to="c.to"
          class="px-5 sm:px-6 py-4 min-w-0 hover:bg-surface-2 transition-colors border-line"
          :class="[i % 2 ? 'border-l' : '', i > 1 ? 'border-t lg:border-t-0' : '', i === 2 ? 'lg:border-l' : '']">
          <span class="t-label">{{ t('overview.' + c.key) }}</span>
          <span class="flex items-baseline gap-1.5 mt-1"><span class="text-[22px] leading-7 font-semibold num" :class="c.count ? c.cls : 'text-ink'">{{ c.count }}</span><span v-if="c.of" class="t-meta">{{ c.of }}</span></span>
        </router-link>
      </div>
    </section>

    <!-- 2. What needs a look: what changed and moved (left), the identify queue (right). -->
    <div class="grid gap-10 lg:gap-8 items-start" :class="s.pending ? 'lg:grid-cols-[minmax(0,1.45fr)_minmax(0,1fr)]' : ''">
      <!-- On phones the queue sits between the two (contents), on desktop it is the right column. -->
      <div class="contents lg:flex lg:flex-col lg:gap-10 lg:min-w-0">
        <ChangesSinceVisit />
        <!-- Latest movements: arrivals, departures, IP changes. System events live in Actividad. -->
        <SectionBlock class="order-2 lg:order-none" :title="t('overview.recent')" :description="t('overview.recent_sub')">
          <template #actions><router-link to="/activity" class="link text-[13px]">{{ t('overview.all_activity') }}</router-link></template>
          <ul v-if="moves?.length" class="rows"><EventItem v-for="e in moves" :key="e.id" :event="e" /></ul>
          <div v-else class="panel"><StateBlock :kind="moves ? 'empty' : 'loading'" :message="moves ? t('overview.no_moves') : t('common.loading')" /></div>
        </SectionBlock>
      </div>

      <SectionBlock v-if="s.pending" class="order-1 lg:order-none" :title="t('overview.queue')" :description="queueSub">
        <template #actions><router-link to="/identify" class="btn btn-sm">{{ t('overview.review') }}</router-link></template>
        <ul class="rows">
          <li v-for="d in queue" :key="d.id">
            <router-link :to="`/devices/${d.id}`" class="row-in">
              <DeviceIcon :device="d" :size="30" />
              <span class="min-w-0 flex-1">
                <span class="row-t">{{ deviceName(d) }}</span>
                <span class="row-d">{{ guessLine(d) }}</span>
              </span>
              <span class="conf !mr-0" :class="'conf-' + d.guess.confidence">{{ t('identify.conf_' + d.guess.confidence) }}</span>
            </router-link>
          </li>
          <li v-if="!queue" class="px-5 py-4 t-meta">{{ t('common.loading') }}</li>
        </ul>
      </SectionBlock>
    </div>

    <!-- 3. One chart: how many devices answered through the day. -->
    <SectionBlock :title="t('overview.activity')" :description="t('overview.activity_sub')">
      <template #actions>
        <div class="seg" role="tablist" :aria-label="t('overview.activity')">
          <button v-for="r in ['24h', '7d', '30d']" :key="r" role="tab" :aria-selected="range === r" class="seg-btn" @click="range = r">{{ t('range.' + r) }}</button>
        </div>
      </template>
      <div class="panel px-3 sm:px-4 pt-4 pb-3">
        <StateBlock v-if="activity && !hasScans" kind="empty" :message="t('overview.no_scans')" />
        <ChartBox v-else-if="activity" :build="buildOnline" :deps="[activity, i18n.locale]" :height="200" :label="onlineLabel" />
        <div v-else class="h-[200px]"></div>
      </div>
    </SectionBlock>

  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { TriangleAlert } from 'lucide-vue-next'
import PageHeader from '../components/PageHeader.vue'
import SectionBlock from '../components/SectionBlock.vue'
import StateBlock from '../components/StateBlock.vue'
import EventItem from '../components/EventItem.vue'
import ChartBox from '../components/ChartBox.vue'
import DeviceIcon from '../components/DeviceIcon.vue'
import ChangesSinceVisit from '../components/ChangesSinceVisit.vue'
import StatusGlyph from '../components/StatusGlyph.vue'
import { api } from '../lib/api'
import { i18n, t } from '../lib/i18n'
import { catWord, deviceName, errorText } from '../lib/format'
import { refreshOverview, requestScan, store } from '../lib/store'
import { usePoll } from '../lib/poll'
import { collapse } from '../lib/events'
import { shortBrand } from '../lib/brands'
import { baseOptions } from '../lib/chartTheme'

const MOVE_TYPES = ['device_new', 'device_offline', 'device_returned', 'ip_changed']

const ov = computed(() => store.overview)
const s = computed(() => ov.value?.summary || {})
const cells = computed(() => [
  { key: 'online', count: s.value.online, of: t('overview.of_total', { n: s.value.total }), cls: '', to: { path: '/devices', query: { presence: 'online' } } },
  { key: 'pending', count: s.value.pending, cls: 'text-warn', to: '/identify' },
  { key: 'approved', count: s.value.approved, cls: '', to: { path: '/devices', query: { trust: 'approved' } } },
  { key: 'suspicious', count: s.value.suspicious, cls: 'text-bad', to: { path: '/devices', query: { trust: 'suspicious' } } },
])

// The one sentence at the top: what matters most right now, and what to do about it.
const status = computed(() => {
  const v = s.value
  if (v.pending) return { tone: 'warn', title: t(v.pending === 1 ? 'overview.st_pending_one' : 'overview.st_pending', { n: v.pending }), text: t('overview.st_pending_text'), action: t('overview.st_pending_action'), to: '/identify' }
  if (v.suspicious) return { tone: 'bad', title: t(v.suspicious === 1 ? 'overview.st_suspicious_one' : 'overview.st_suspicious', { n: v.suspicious }), text: t('overview.st_suspicious_text'), action: t('overview.st_suspicious_action'), to: { path: '/devices', query: { trust: 'suspicious' } } }
  return { tone: 'ok', title: t('overview.st_ok'), text: t('overview.st_ok_text', { n: v.online ?? 0 }) }
})

// Identify queue: the first five, surest first.
const queue = ref(null)
const queueAll = ref([])
const ORDER = { high: 0, medium: 1, low: 2, none: 3 }
async function loadQueue() {
  if (!s.value.pending) return
  try {
    const r = await api('/identify')
    queueAll.value = r.items
    queue.value = [...r.items].sort((a, b) => ORDER[a.guess.confidence] - ORDER[b.guess.confidence]).slice(0, 5)
  } catch { /* keep previous */ }
}
const queueSub = computed(() => {
  const sure = queueAll.value.filter((d) => d.guess.confidence === 'high' || d.guess.confidence === 'medium').length
  return queueAll.value.length ? t('overview.queue_sub', { sure, help: queueAll.value.length - sure }) : ''
})
function guessLine(d) {
  const g = d.guess
  const b = shortBrand(g.brand || d.vendor)
  const brand = b && !deviceName(d).includes(b) ? b : null
  if (g.category) return t('identify.looks_like') + ' ' + catWord(g.category) + (brand ? ` · ${brand}` : '')
  if (g.kind === 'private_mac') return t('identify.private_mac')
  return brand || t('identify.no_clues')
}

// Latest movements
const moves = ref(null)
async function loadMoves() {
  try { moves.value = collapse((await api('/events', { query: { type: MOVE_TYPES.join(','), limit: 60 } })).items).slice(0, 6) } catch { /* keep previous */ }
}
usePoll(() => { loadMoves(); loadQueue() }, 30000)
watch(() => s.value.pending, loadQueue)

// Chart
const range = ref('24h')
const activity = ref(null)
const scanBusy = ref(false)
const hasScans = computed(() => activity.value?.online.some((v) => v !== null))
const lastOnline = computed(() => [...(activity.value?.online || [])].reverse().find((v) => v !== null))
const onlineLabel = computed(() => `${t('overview.activity')} (${t('range.' + range.value)}): ${lastOnline.value ?? '—'}`)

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
  opts.plugins.tooltip.callbacks = { label: (ctx) => ` ${t('overview.devices_n', { n: ctx.parsed.y ?? '—' })}` }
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
</script>
