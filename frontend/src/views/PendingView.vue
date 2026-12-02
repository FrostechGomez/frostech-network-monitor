<template>
  <!-- «Identificar»: every pending device with its clues and FNM's guess, plus the unplug finder. -->
  <PageHeader :title="t('identify.title')" :subtitle="t('identify.subtitle')">
    <button v-if="!finderOpen" class="btn" @click="finderOpen = true"><Unplug :size="15" aria-hidden="true" />{{ t('identify.finder') }}</button>
  </PageHeader>
  <p v-if="msg" class="notice notice-bad mb-4" role="alert">{{ msg }}</p>
  <DeviceFinder v-if="finderOpen" class="mb-5" @pick="pick" @close="finderOpen = false" />

  <StateBlock v-if="error && !items" kind="error" :message="errorText(error)"><button class="btn" @click="load">{{ t('common.retry') }}</button></StateBlock>
  <StateBlock v-else-if="!items" kind="loading" :message="t('common.loading')" />
  <div v-else-if="!items.length" class="panel"><StateBlock kind="empty" :message="t('pending.empty')" /></div>
  <template v-else>
    <section v-for="g in groups" :key="g.key" class="panel mb-5" :aria-label="t('identify.' + g.key)">
      <div class="px-5 py-3 border-b border-line flex flex-wrap items-center gap-x-4 gap-y-2">
        <label class="flex items-center gap-2 text-[13px] font-medium text-ink cursor-pointer">
          <input type="checkbox" class="accent-[var(--accent)] h-4 w-4" :checked="allChecked(g.items)" :indeterminate.prop="someChecked(g.items)"
                 :aria-label="`${t('identify.select_all')} — ${t('identify.' + g.key)}`" @change="toggleAll(g.items, $event.target.checked)" />
          <component :is="g.icon" :size="15" :class="g.cls" aria-hidden="true" />
          {{ t('identify.' + g.key) }} <span class="num text-ink-3 font-normal">· {{ g.items.length }}</span>
        </label>
        <span class="text-[12.5px] text-ink-3 flex-1 min-w-[200px]">{{ t('identify.' + g.key + '_hint') }}</span>
        <button v-if="g.key === 'sure' && sureIds.length" class="btn btn-sm" :disabled="busy" @click="approve(sureIds)">
          <CheckCheck :size="14" aria-hidden="true" />{{ t('identify.approve_sure') }} <span class="num">({{ sureIds.length }})</span>
        </button>
      </div>
      <ul class="divide-y divide-[var(--border)]">
        <li v-for="d in g.items" :id="`dev-${d.id}`" :key="d.id"
            class="px-5 py-4 grid gap-x-4 gap-y-3 sm:grid-cols-[minmax(0,1fr)_auto] xl:grid-cols-[auto_minmax(0,1fr)_minmax(180px,220px)_auto] xl:items-start transition-colors"
            :class="{ 'bg-surface-2': highlight === d.id }">
          <input v-model="checked[d.id]" type="checkbox" class="accent-[var(--accent)] h-4 w-4 mt-2.5 hidden xl:block" :aria-label="deviceName(d)" />
          <div class="flex items-start gap-3 min-w-0 sm:col-span-2 xl:col-span-1">
            <DeviceIcon :device="guessDevice(d)" :size="36" />
            <div class="min-w-0 flex-1">
              <div class="flex items-center gap-2 min-w-0">
                <input v-model="checked[d.id]" type="checkbox" class="accent-[var(--accent)] h-4 w-4 xl:hidden shrink-0" :aria-label="deviceName(d)" />
                <router-link :to="`/devices/${d.id}`" class="font-medium text-[14px] hover:text-accent truncate">{{ deviceName(d) }}</router-link>
              </div>
              <p class="text-[13px] mt-1 text-ink-2">
                <span class="conf" :class="'conf-' + d.guess.confidence">{{ t('identify.conf_' + d.guess.confidence) }}</span>
                <template v-if="d.guess.category">
                  {{ t('identify.probably') }} <strong class="text-ink font-medium">{{ t('cat.' + d.guess.category) }}</strong><span v-if="d.guess.brand"> · {{ d.guess.brand }}</span>
                  <span class="text-ink-3"> — {{ why(d.guess) }}</span>
                </template>
                <template v-else>
                  <span v-if="d.guess.brand">{{ d.guess.brand }} — </span>
                  <span class="text-ink-3">{{ d.guess.kind === 'private_mac' ? t('identify.private_mac') : (d.guess.brand ? t('identify.unknown_what') : t('identify.no_clues')) }}</span>
                </template>
              </p>
              <ul v-if="d.clues.length" class="flex flex-wrap gap-1.5 mt-2" :aria-label="t('ident.services')">
                <li v-for="(c, i) in d.clues" :key="i" class="clue" :title="clueLabel(c)">
                  <span class="text-ink-3 whitespace-nowrap shrink-0">{{ clueLabel(c) }}</span><span v-if="c.value" class="text-ink-2 truncate min-w-0 max-w-[28ch]">{{ clueValue(c) }}</span>
                </li>
              </ul>
              <div class="mono text-[12px] text-ink-3 truncate mt-2">{{ d.ip }} · {{ d.mac }}</div>
              <div class="flex flex-wrap items-center gap-x-4 gap-y-1 mt-1 text-[12px] text-ink-3">
                <PresenceDot :presence="d.presence" label />
                <span :title="fmtDate(d.first_seen)">{{ t('devices.first_seen') }} · {{ fmtRelative(d.first_seen) }}</span>
              </div>
            </div>
          </div>
          <input v-model="names[d.id]" class="input" :placeholder="t('pending.rename')" :aria-label="`${t('pending.rename')} — ${deviceName(d)}`" maxlength="64" @keydown.enter="decide(d, 'approved')" />
          <div class="flex gap-2">
            <button class="btn flex-1 xl:flex-none" @click="decide(d, 'approved')"><ShieldCheck :size="15" class="text-ok" aria-hidden="true" />{{ t('devices.approve') }}</button>
            <button class="btn btn-danger flex-1 xl:flex-none" @click="decide(d, 'suspicious')"><ShieldAlert :size="15" aria-hidden="true" />{{ t('trust.suspicious') }}</button>
          </div>
          <DuplicateNotice v-for="c in dups[d.id] || []" :key="c.id" class="sm:col-span-2 xl:col-span-4" :device="d" :candidate="c" @merged="onMerged" @error="(m) => (msg = m)" />
        </li>
      </ul>
    </section>
  </template>

  <!-- Bulk bar -->
  <div v-if="selectedIds.length" class="fixed bottom-4 inset-x-4 md:left-auto md:right-6 md:inset-x-auto z-20 panel shadow-lg px-4 py-3 flex items-center gap-3" role="region" :aria-label="t('identify.selected', { n: selectedIds.length })">
    <span class="text-[13px] text-ink-2 num">{{ t('identify.selected', { n: selectedIds.length }) }}</span>
    <button class="btn btn-sm btn-ghost" @click="clearChecked">{{ t('dup.cancel') }}</button>
    <button class="btn btn-sm btn-primary" :disabled="busy" @click="approve(selectedIds)"><CheckCheck :size="14" aria-hidden="true" />{{ t('identify.approve_selected', { n: selectedIds.length }) }}</button>
  </div>
</template>

<script setup>
import { computed, nextTick, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { CheckCheck, HelpCircle, ShieldAlert, ShieldCheck, Sparkles, Unplug } from 'lucide-vue-next'
import PageHeader from '../components/PageHeader.vue'
import StateBlock from '../components/StateBlock.vue'
import DeviceIcon from '../components/DeviceIcon.vue'
import DeviceFinder from '../components/DeviceFinder.vue'
import DuplicateNotice from '../components/DuplicateNotice.vue'
import PresenceDot from '../components/PresenceDot.vue'
import { api } from '../lib/api'
import { t } from '../lib/i18n'
import { autoReason, deviceName, errorText, fmtDate, fmtRelative, serviceLabel } from '../lib/format'
import { usePoll } from '../lib/poll'
import { refreshOverview } from '../lib/store'

const router = useRouter()
const items = ref(null)
const error = ref(null)
const names = reactive({})
const checked = reactive({})
const dups = ref({})
const msg = ref('')
const busy = ref(false)
const finderOpen = ref(false)
const highlight = ref(null)

async function load() {
  try {
    const [res, dup] = await Promise.all([
      api('/identify'),
      api('/duplicates').catch(() => ({ items: [] })),
    ])
    items.value = res.items
    dups.value = Object.fromEntries(dup.items.map((x) => [x.device_id, x.candidates]))
    error.value = null
  } catch (e) { error.value = e }
}
usePoll(load, 15000)

const SURE = new Set(['high', 'medium'])
const groups = computed(() => [
  { key: 'sure', items: items.value.filter((d) => SURE.has(d.guess.confidence)), icon: Sparkles, cls: 'text-ok' },
  { key: 'help', items: items.value.filter((d) => !SURE.has(d.guess.confidence)), icon: HelpCircle, cls: 'text-warn' },
].filter((g) => g.items.length))
const sureIds = computed(() => (items.value || []).filter((d) => d.guess.confidence === 'high').map((d) => d.id))
const selectedIds = computed(() => (items.value || []).filter((d) => checked[d.id]).map((d) => d.id))

const allChecked = (list) => list.every((d) => checked[d.id])
const someChecked = (list) => !allChecked(list) && list.some((d) => checked[d.id])
function toggleAll(list, on) { for (const d of list) checked[d.id] = on }
function clearChecked() { for (const k of Object.keys(checked)) delete checked[k] }

// Show the guessed category's icon even before the device has one.
const guessDevice = (d) => (d.category === 'unknown' && d.guess.category ? { ...d, category: d.guess.category } : d)

function why(g) {
  if (g.kind === 'user') return t('identify.by_user')
  return g.kind ? autoReason(`${g.kind}:${g.value}`) : ''
}
function clueLabel(c) {
  if (c.kind === 'name') return t('identify.clue_name', { source: t('names.' + c.source) })
  if (c.kind === 'service') return c.source === 'ssdp' ? 'UPnP' : 'mDNS'
  return t('identify.clue_' + c.kind)
}
function clueValue(c) {
  if (c.kind === 'service') return serviceLabel({ source: c.source, type: c.value })
  if (c.kind === 'connection') return t('identify.conn_' + c.value) + (c.ssid ? ` · ${c.ssid}` : '')
  return c.value
}

function onMerged() { msg.value = ''; load(); refreshOverview() }

async function decide(d, trust) {
  const body = { trust }
  if (names[d.id]?.trim()) body.name = names[d.id].trim()
  try {
    await api(`/devices/${d.id}`, { method: 'PATCH', body })
    items.value = items.value.filter((x) => x.id !== d.id)
    delete checked[d.id]
    refreshOverview()
  } catch (e) { msg.value = errorText(e) }
}

/** Approve several at once; names typed in their boxes are saved too. */
async function approve(ids) {
  if (!confirm(t('identify.confirm_selected', { n: ids.length }))) return
  busy.value = true
  try {
    const named = ids.filter((id) => names[id]?.trim())
    for (const id of named) await api(`/devices/${id}`, { method: 'PATCH', body: { name: names[id].trim(), trust: 'approved' } })
    const rest = ids.filter((id) => !named.includes(id))
    if (rest.length) await api('/devices/bulk/trust', { method: 'POST', body: { ids: rest, trust: 'approved' } })
    clearChecked()
    await load(); refreshOverview()
  } catch (e) { msg.value = errorText(e) } finally { busy.value = false }
}

/** From the finder: jump to the device in the list (or open it if already reviewed). */
async function pick(d) {
  if (!items.value?.some((x) => x.id === d.id)) return router.push(`/devices/${d.id}`)
  highlight.value = d.id
  await nextTick()
  const row = document.getElementById(`dev-${d.id}`)
  row?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  row?.querySelector('input.input')?.focus({ preventScroll: true })
  setTimeout(() => { if (highlight.value === d.id) highlight.value = null }, 4000)
}
</script>

