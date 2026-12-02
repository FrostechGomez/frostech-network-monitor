<template>
  <PageHeader :title="t('pending.title')" :subtitle="t('pending.subtitle')">
    <button v-if="items?.length > 1" class="btn" @click="approveAll"><CheckCheck :size="15" aria-hidden="true" />{{ t('pending.approve_all') }}</button>
  </PageHeader>
  <p v-if="msg" class="notice notice-bad mb-4" role="alert">{{ msg }}</p>
  <StateBlock v-if="error && !items" kind="error" :message="errorText(error)"><button class="btn" @click="load">{{ t('common.retry') }}</button></StateBlock>
  <StateBlock v-else-if="!items" kind="loading" :message="t('common.loading')" />
  <div v-else-if="!items.length" class="panel"><StateBlock kind="empty" :message="t('pending.empty')" /></div>
  <section v-else class="panel" :aria-label="t('pending.title')">
    <div class="px-5 py-3 border-b border-line text-[12.5px] text-ink-3 flex items-center gap-2">
      <ShieldQuestion :size="14" class="text-warn" aria-hidden="true" /><span><span class="num font-medium text-ink">{{ items.length }}</span> {{ t('overview.pending').toLowerCase() }}</span>
    </div>
    <ul class="divide-y divide-[var(--border)]">
      <li v-for="d in items" :key="d.id" class="px-5 py-4 grid gap-x-5 gap-y-3 md:grid-cols-[minmax(0,1fr)_minmax(180px,240px)_auto] md:items-center">
        <div class="flex items-start gap-3 min-w-0">
          <DeviceIcon :device="d" :size="36" />
          <div class="min-w-0">
            <router-link :to="`/devices/${d.id}`" class="font-medium text-[14px] hover:text-accent truncate block">{{ deviceName(d) }}</router-link>
            <div class="mono text-[12px] text-ink-3 truncate mt-0.5">{{ d.ip }} · {{ d.mac }}</div>
            <div class="flex flex-wrap items-center gap-x-4 gap-y-1 mt-1.5 text-[12px] text-ink-3">
              <PresenceDot :presence="d.presence" label />
              <span v-if="d.is_random_mac" class="tag" :title="t('devices.random_mac_hint')"><Shuffle :size="12" aria-hidden="true" />{{ t('devices.random_mac') }}</span>
              <span :title="fmtDate(d.first_seen)">{{ t('devices.first_seen') }} · {{ fmtRelative(d.first_seen) }}</span>
            </div>
          </div>
        </div>
        <input v-model="names[d.id]" class="input" :placeholder="t('pending.rename')" :aria-label="`${t('pending.rename')} — ${deviceName(d)}`" maxlength="64" @keydown.enter="decide(d, 'approved')" />
        <div class="flex gap-2">
          <button class="btn flex-1 md:flex-none" @click="decide(d, 'approved')"><ShieldCheck :size="15" class="text-ok" aria-hidden="true" />{{ t('devices.approve') }}</button>
          <button class="btn btn-danger flex-1 md:flex-none" @click="decide(d, 'suspicious')"><ShieldAlert :size="15" aria-hidden="true" />{{ t('trust.suspicious') }}</button>
        </div>
        <DuplicateNotice v-for="c in dups[d.id] || []" :key="c.id" class="md:col-span-3" :device="d" :candidate="c" @merged="onMerged" @error="(m) => (msg = m)" />
      </li>
    </ul>
  </section>
</template>
<script setup>
import { reactive, ref } from 'vue'
import { CheckCheck, ShieldCheck, ShieldAlert, ShieldQuestion, Shuffle } from 'lucide-vue-next'
import PageHeader from '../components/PageHeader.vue'
import StateBlock from '../components/StateBlock.vue'
import DeviceIcon from '../components/DeviceIcon.vue'
import DuplicateNotice from '../components/DuplicateNotice.vue'
import PresenceDot from '../components/PresenceDot.vue'
import { api } from '../lib/api'
import { t } from '../lib/i18n'
import { deviceName, errorText, fmtDate, fmtRelative } from '../lib/format'
import { usePoll } from '../lib/poll'
import { refreshOverview } from '../lib/store'

const items = ref(null)
const error = ref(null)
const names = reactive({})
const dups = ref({})
const msg = ref('')
async function load() {
  try {
    const [devs, dup] = await Promise.all([
      api('/devices', { query: { trust: 'pending', sort: 'first_seen', order: 'desc', limit: 500 } }),
      api('/duplicates').catch(() => ({ items: [] })),
    ])
    items.value = devs.items
    dups.value = Object.fromEntries(dup.items.map((x) => [x.device_id, x.candidates]))
    error.value = null
  } catch (e) { error.value = e }
}
function onMerged() { msg.value = ''; load(); refreshOverview() }
usePoll(load, 15000)

async function decide(d, trust) {
  const body = { trust }
  if (names[d.id]?.trim()) body.name = names[d.id].trim()
  await api(`/devices/${d.id}`, { method: 'PATCH', body })
  items.value = items.value.filter((x) => x.id !== d.id)
  refreshOverview()
}
async function approveAll() {
  if (!confirm(t('pending.confirm_all', { n: items.value.length }))) return
  await api('/devices/bulk/trust', { method: 'POST', body: { ids: items.value.map((d) => d.id), trust: 'approved' } })
  load(); refreshOverview()
}
</script>
