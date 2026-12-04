<template>
  <!-- Resumen answers one question: is my network all right right now, and what changed? -->
  <PageHeader :title="t('overview.title')" :subtitle="t('overview.subtitle')">
    <button class="btn btn-primary" :disabled="scanBusy || ov?.scanner?.status === 'scanning'" @click="scan">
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

    <!-- 1. Status strip: the four numbers that say whether all is well. Each one opens its list. -->
    <section class="panel grid grid-cols-3 lg:grid-cols-[minmax(0,1.6fr)_repeat(3,minmax(0,1fr))] overflow-hidden" :aria-label="t('overview.network_now')">
      <router-link :to="{ path: '/devices', query: { presence: 'online' } }" class="col-span-3 lg:col-span-1 p-5 sm:p-6 hover:bg-surface-2 transition-colors">
        <span class="t-label">{{ t('overview.online') }}</span>
        <span class="flex items-baseline gap-2 mt-1.5"><span class="t-figure">{{ s.online }}</span><span class="t-meta">{{ t('overview.of_total', { n: s.total }) }}</span></span>
        <span class="flex h-1.5 gap-[2px] mt-4" role="img" :aria-label="`${t('presence.online')}: ${s.online} · ${t('presence.offline')}: ${s.offline}`">
          <span v-if="s.online" class="h-full rounded-[2px]" :style="{ flex: s.online, background: 'var(--ok)' }"></span>
          <span v-if="s.offline" class="h-full rounded-[2px]" :style="{ flex: s.offline, background: 'var(--border-strong)' }"></span>
          <span v-if="!s.total" class="h-full flex-1 rounded-[2px] bg-surface-3"></span>
        </span>
        <span class="block t-meta mt-3">{{ t('overview.online_sub', { off: s.offline, n: s.new_24h }) }}</span>
      </router-link>
      <router-link v-for="c in cells" :key="c.key" :to="c.to"
        class="px-4 py-4 sm:p-6 min-w-0 border-t lg:border-t-0 border-l border-line hover:bg-surface-2 transition-colors [&:nth-child(2)]:border-l-0 lg:[&:nth-child(2)]:border-l">
        <span class="t-label">{{ t('overview.' + c.key) }}</span>
        <span class="block t-figure mt-1.5" :class="c.count ? c.cls : ''">{{ c.count }}</span>
        <span class="block t-meta mt-1">{{ t('overview.' + c.key + '_sub') }}</span>
      </router-link>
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
import { api } from '../lib/api'
import { i18n, t } from '../lib/i18n'
import { deviceName, errorText } from '../lib/format'
import { refreshOverview, requestScan, store } from '../lib/store'
import { usePoll } from '../lib/poll'
import { baseOptions } from '../lib/chartTheme'

const MOVE_TYPES = ['device_new', 'device_offline', 'device_returned', 'ip_changed']

const ov = computed(() => store.overview)
const s = computed(() => ov.value?.summary || {})
const cells = computed(() => [
  { key: 'pending', count: s.value.pending, cls: 'text-warn', to: '/identify' },
  { key: 'approved', count: s.value.approved, cls: '', to: { path: '/devices', query: { trust: 'approved' } } },
  { key: 'suspicious', count: s.value.suspicious, cls: 'text-bad', to: { path: '/devices', query: { trust: 'suspicious' } } },
])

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
  if (g.category) return t('overview.probably', { what: t('cat.' + g.category) }) + (g.brand ? ` · ${g.brand}` : '')
  if (g.kind === 'private_mac') return (g.brand ? g.brand + ' · ' : '') + t('devices.random_mac')
  return g.brand || t('identify.no_clues')
}

// Latest movements
const moves = ref(null)
async function loadMoves() {
  try { moves.value = (await api('/events', { query: { type: MOVE_TYPES.join(','), limit: 6 } })).items } catch { /* keep previous */ }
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
