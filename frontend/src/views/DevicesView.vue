<template>
  <PageHeader :title="t('devices.title')" :subtitle="t('devices.subtitle')">
    <a class="btn" href="/api/devices/export?format=csv" download><Download :size="15" aria-hidden="true" />CSV</a>
    <a class="btn" href="/api/devices/export?format=json" download><Download :size="15" aria-hidden="true" />JSON</a>
  </PageHeader>

  <!-- Filters: one row above the table -->
  <div class="card p-3 mb-3 flex flex-wrap items-center gap-2">
    <div class="relative flex-1 min-w-[200px]">
      <Search :size="15" class="absolute left-3 top-1/2 -translate-y-1/2 text-ink-3" aria-hidden="true" />
      <input v-model="f.q" class="input !pl-9" :placeholder="t('common.search') + ' · IP, MAC, ' + t('devices.vendor').toLowerCase() + '…'" :aria-label="t('common.search')" />
    </div>
    <select v-model="f.trust" class="input !w-auto" :aria-label="t('devices.filter_trust')">
      <option value="">{{ t('devices.filter_trust') }}: {{ t('common.all') }}</option>
      <option v-for="x in ['pending', 'approved', 'suspicious']" :key="x" :value="x">{{ t('trust.' + x) }}</option>
    </select>
    <select v-model="f.presence" class="input !w-auto" :aria-label="t('devices.filter_presence')">
      <option value="">{{ t('devices.filter_presence') }}: {{ t('common.all') }}</option>
      <option v-for="x in ['online', 'offline']" :key="x" :value="x">{{ t('presence.' + x) }}</option>
    </select>
    <select v-model="f.category" class="input !w-auto" :aria-label="t('devices.filter_category')">
      <option value="">{{ t('devices.filter_category') }}: {{ t('common.all') }}</option>
      <option v-for="c in categories" :key="c" :value="c">{{ t('cat.' + c) }}</option>
    </select>
    <label class="chip h-9 cursor-pointer"><input type="checkbox" v-model="f.random" class="accent-[var(--accent)]" />{{ t('devices.only_random') }}</label>
    <button v-if="filtered" class="btn btn-ghost btn-sm" @click="clear"><X :size="14" aria-hidden="true" />{{ t('devices.clear') }}</button>
  </div>

  <div v-if="selected.size" class="card px-3 py-2 mb-3 flex flex-wrap items-center gap-2 !border-accent">
    <span class="text-[12.5px] font-medium mr-2">{{ t('common.selected', { n: selected.size }) }}</span>
    <button class="btn btn-sm" @click="bulk('approved')"><ShieldCheck :size="14" aria-hidden="true" />{{ t('devices.approve') }}</button>
    <button class="btn btn-sm" @click="bulk('suspicious')"><ShieldAlert :size="14" aria-hidden="true" />{{ t('devices.suspicious') }}</button>
    <button class="btn btn-sm" @click="bulk('pending')"><ShieldQuestion :size="14" aria-hidden="true" />{{ t('devices.reset_trust') }}</button>
    <button class="btn btn-ghost btn-sm ml-auto" @click="selected.clear()">{{ t('common.cancel') }}</button>
  </div>

  <section class="card overflow-hidden">
    <StateBlock v-if="error && !data" kind="error" :message="errorText(error)"><button class="btn" @click="load">{{ t('common.retry') }}</button></StateBlock>
    <StateBlock v-else-if="!data" kind="loading" :message="t('common.loading')" />
    <StateBlock v-else-if="!data.items.length" kind="empty" :message="filtered ? t('devices.none') : t('devices.none_yet')" />
    <template v-else>
      <!-- Desktop table -->
      <div class="hidden md:block overflow-x-auto max-h-[calc(100vh-280px)]">
        <table class="table-x">
          <thead>
            <tr>
              <th class="w-8"><input type="checkbox" :checked="allSelected" @change="toggleAll" :aria-label="t('common.select_all')" class="accent-[var(--accent)]" /></th>
              <th v-for="c in columns" :key="c.key" :class="c.cls" :aria-sort="sort === c.key ? (order === 'asc' ? 'ascending' : 'descending') : 'none'">
                <button class="inline-flex items-center gap-1 hover:text-ink uppercase" @click="setSort(c.key)">
                  {{ t(c.label) }}
                  <component :is="sort === c.key ? (order === 'asc' ? ChevronUp : ChevronDown) : ChevronsUpDown" :size="12" aria-hidden="true" />
                </button>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="d in data.items" :key="d.id" @click="open(d)" :class="selected.has(d.id) ? '!bg-accent-soft' : ''">
              <td @click.stop><input type="checkbox" :checked="selected.has(d.id)" @change="toggle(d.id)" :aria-label="deviceName(d)" class="accent-[var(--accent)]" /></td>
              <td>
                <div class="flex items-center gap-3 min-w-0">
                  <DeviceIcon :device="d" :size="30" />
                  <div class="min-w-0">
                    <router-link :to="`/devices/${d.id}`" class="font-medium truncate block hover:text-accent" @click.stop>{{ deviceName(d) }}</router-link>
                    <div class="text-[11.5px] text-ink-3 truncate">{{ d.name ? (d.vendor || t('cat.' + d.category)) : t('cat.' + d.category) }}</div>
                  </div>
                </div>
              </td>
              <td><span class="inline-flex items-center gap-2"><PresenceDot :presence="d.presence" /><span class="mono">{{ d.ip }}</span></span></td>
              <td>
                <span class="mono text-ink-2">{{ d.mac }}</span>
                <span v-if="d.is_random_mac" class="chip ml-1.5 !h-5 !text-[10.5px]" :title="t('devices.random_mac_hint')">{{ t('devices.random_mac') }}</span>
              </td>
              <td class="text-ink-2 truncate max-w-[180px] hidden xl:table-cell">{{ d.owner || '—' }}</td>
              <td><TrustBadge :trust="d.trust" /></td>
              <td class="text-ink-2 whitespace-nowrap" :title="fmtDate(d.last_seen)">{{ fmtRelative(d.last_seen) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <!-- Mobile cards -->
      <ul class="md:hidden divide-y divide-[var(--border)]">
        <li v-for="d in data.items" :key="d.id">
          <router-link :to="`/devices/${d.id}`" class="flex items-center gap-3 p-3">
            <DeviceIcon :device="d" :size="36" />
            <div class="min-w-0 flex-1">
              <div class="flex items-center gap-2"><PresenceDot :presence="d.presence" /><span class="font-medium text-[13.5px] truncate">{{ deviceName(d) }}</span></div>
              <div class="mono text-[12px] text-ink-3 truncate">{{ d.ip }} · {{ d.mac }}</div>
            </div>
            <TrustBadge :trust="d.trust" />
          </router-link>
        </li>
      </ul>
      <div class="px-4 py-2.5 border-t border-line text-[12px] text-ink-3">{{ t('devices.count', { n: data.total }) }}</div>
    </template>
  </section>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Download, Search, X, ShieldCheck, ShieldAlert, ShieldQuestion, ChevronUp, ChevronDown, ChevronsUpDown } from 'lucide-vue-next'
import PageHeader from '../components/PageHeader.vue'
import StateBlock from '../components/StateBlock.vue'
import DeviceIcon from '../components/DeviceIcon.vue'
import TrustBadge from '../components/TrustBadge.vue'
import PresenceDot from '../components/PresenceDot.vue'
import { api } from '../lib/api'
import { t } from '../lib/i18n'
import { deviceName, errorText, fmtDate, fmtRelative } from '../lib/format'
import { usePoll } from '../lib/poll'
import { loadMeta, refreshOverview } from '../lib/store'

const route = useRoute()
const router = useRouter()
const q = route.query
const f = reactive({ q: q.q || '', trust: q.trust || '', presence: q.presence || '', category: q.category || '', random: q.random === '1' })
const sort = ref(q.sort || 'last_seen')
const order = ref(q.order || 'desc')
const data = ref(null)
const error = ref(null)
const selected = reactive(new Set())
const categories = ref([])
loadMeta().then((m) => (categories.value = m.categories)).catch(() => {})

const columns = [
  { key: 'name', label: 'devices.name' }, { key: 'ip', label: 'devices.ip' }, { key: 'mac', label: 'devices.mac' },
  { key: 'owner', label: 'devices.owner', cls: 'hidden xl:table-cell' }, { key: 'trust', label: 'devices.trust' }, { key: 'last_seen', label: 'devices.last_seen' },
]
const filtered = computed(() => !!(f.q || f.trust || f.presence || f.category || f.random))
const allSelected = computed(() => data.value?.items.length && data.value.items.every((d) => selected.has(d.id)))

let seq = 0
async function load() {
  const my = ++seq
  try {
    const r = await api('/devices', { query: {
      q: f.q.trim(), trust: f.trust, presence: f.presence, category: f.category,
      random_mac: f.random ? 'true' : '', sort: sort.value, order: order.value, limit: 1000,
    } })
    if (my === seq) { data.value = r; error.value = null }
  } catch (e) { if (my === seq) error.value = e }
}
usePoll(load, 15000)

let debounce
watch(f, () => {
  clearTimeout(debounce)
  debounce = setTimeout(() => {
    router.replace({ query: Object.fromEntries(Object.entries({ ...f, random: f.random ? '1' : '' , sort: sort.value, order: order.value }).filter(([, v]) => v)) })
    load()
  }, 200)
})

function setSort(key) {
  if (sort.value === key) order.value = order.value === 'asc' ? 'desc' : 'asc'
  else { sort.value = key; order.value = key === 'last_seen' ? 'desc' : 'asc' }
  load()
}
function clear() { Object.assign(f, { q: '', trust: '', presence: '', category: '', random: false }) }
function open(d) { router.push(`/devices/${d.id}`) }
function toggle(id) { selected.has(id) ? selected.delete(id) : selected.add(id) }
function toggleAll() {
  if (allSelected.value) selected.clear()
  else data.value.items.forEach((d) => selected.add(d.id))
}
async function bulk(trust) {
  await api('/devices/bulk/trust', { method: 'POST', body: { ids: [...selected], trust } })
  selected.clear()
  load()
  refreshOverview()
}
</script>
