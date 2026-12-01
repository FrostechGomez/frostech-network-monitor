<template>
  <PageHeader :title="t('pending.title')" :subtitle="t('pending.subtitle')">
    <button v-if="items?.length > 1" class="btn" @click="approveAll"><CheckCheck :size="15" aria-hidden="true" />{{ t('pending.approve_all') }}</button>
  </PageHeader>
  <StateBlock v-if="error && !items" kind="error" :message="errorText(error)"><button class="btn" @click="load">{{ t('common.retry') }}</button></StateBlock>
  <StateBlock v-else-if="!items" kind="loading" :message="t('common.loading')" />
  <div v-else-if="!items.length" class="card"><StateBlock kind="empty" :message="t('pending.empty')" /></div>
  <div v-else class="grid gap-3 md:grid-cols-2 2xl:grid-cols-3">
    <article v-for="d in items" :key="d.id" class="card p-4 flex flex-col gap-3">
      <div class="flex items-start gap-3">
        <DeviceIcon :device="d" :size="40" />
        <div class="min-w-0 flex-1">
          <router-link :to="`/devices/${d.id}`" class="font-medium text-[14px] hover:text-accent truncate block">{{ deviceName(d) }}</router-link>
          <div class="mono text-[12px] text-ink-3 truncate">{{ d.ip }} · {{ d.mac }}</div>
          <div class="flex flex-wrap gap-1.5 mt-2">
            <span class="chip"><PresenceDot :presence="d.presence" />{{ t('presence.' + d.presence) }}</span>
            <span v-if="d.is_random_mac" class="chip" :title="t('devices.random_mac_hint')"><Shuffle :size="11" aria-hidden="true" />{{ t('devices.random_mac') }}</span>
            <span class="chip" :title="fmtDate(d.first_seen)">{{ t('devices.first_seen') }} {{ fmtRelative(d.first_seen) }}</span>
          </div>
        </div>
      </div>
      <div class="flex gap-2">
        <input v-model="names[d.id]" class="input" :placeholder="t('pending.rename')" :aria-label="t('pending.rename')" maxlength="64" @keydown.enter="decide(d, 'approved')" />
      </div>
      <div class="flex gap-2">
        <button class="btn btn-primary flex-1" @click="decide(d, 'approved')"><ShieldCheck :size="15" aria-hidden="true" />{{ t('devices.approve') }}</button>
        <button class="btn btn-danger flex-1" @click="decide(d, 'suspicious')"><ShieldAlert :size="15" aria-hidden="true" />{{ t('trust.suspicious') }}</button>
      </div>
    </article>
  </div>
</template>
<script setup>
import { reactive, ref } from 'vue'
import { CheckCheck, ShieldCheck, ShieldAlert, Shuffle } from 'lucide-vue-next'
import PageHeader from '../components/PageHeader.vue'
import StateBlock from '../components/StateBlock.vue'
import DeviceIcon from '../components/DeviceIcon.vue'
import PresenceDot from '../components/PresenceDot.vue'
import { api } from '../lib/api'
import { t } from '../lib/i18n'
import { deviceName, errorText, fmtDate, fmtRelative } from '../lib/format'
import { usePoll } from '../lib/poll'
import { refreshOverview } from '../lib/store'

const items = ref(null)
const error = ref(null)
const names = reactive({})
async function load() {
  try { items.value = (await api('/devices', { query: { trust: 'pending', sort: 'first_seen', order: 'desc', limit: 500 } })).items; error.value = null }
  catch (e) { error.value = e }
}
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
