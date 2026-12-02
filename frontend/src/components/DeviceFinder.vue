<template>
  <!-- «Buscar desconectando»: remember who answered, then show who stopped answering (or appeared). -->
  <section class="panel" :aria-label="t('identify.finder_title')">
    <div class="panel-h">
      <div class="flex items-center gap-2 min-w-0">
        <Unplug :size="16" class="text-accent shrink-0" aria-hidden="true" />
        <h2 class="panel-t">{{ t('identify.finder_title') }}</h2>
      </div>
      <button class="btn btn-sm btn-ghost" :aria-label="t('identify.finder_stop')" @click="close"><X :size="15" aria-hidden="true" /></button>
    </div>
    <div class="px-5 pb-5 space-y-4">
      <template v-if="!state?.active">
        <p class="text-[13px] text-ink-2 leading-relaxed max-w-[70ch]">{{ t('identify.finder_intro') }}</p>
        <p v-if="expired" class="notice notice-warn">{{ t('identify.expired') }}</p>
        <p v-if="msg" class="notice notice-bad" role="alert">{{ msg }}</p>
        <button class="btn btn-primary" :disabled="busy" @click="start"><Play :size="15" aria-hidden="true" />{{ t('identify.finder_start') }}</button>
      </template>
      <template v-else>
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p class="text-[14px] font-medium text-ink">{{ t('identify.finder_now') }}</p>
            <p class="text-[12.5px] text-ink-3 mt-0.5 flex items-center gap-1.5" aria-live="polite">
              <Loader2 :size="13" class="animate-spin" aria-hidden="true" />
              {{ t('identify.finder_status', { n: state.watched, scans: state.scans }) }}
            </p>
          </div>
          <button class="btn" @click="stop"><Square :size="14" aria-hidden="true" />{{ t('identify.finder_stop') }}</button>
        </div>
        <p v-if="!state.gone.length && !state.appeared.length" class="text-[13px] text-ink-3">{{ t('identify.finder_waiting') }}</p>
        <div v-for="group in groups" :key="group.key">
          <h3 class="text-[12.5px] font-medium text-ink-2 mb-2 flex items-center gap-1.5">
            <component :is="group.icon" :size="14" :class="group.cls" aria-hidden="true" />{{ t('identify.' + group.key) }}
          </h3>
          <p v-if="group.key === 'gone'" class="hint -mt-1 mb-2">{{ t('identify.gone_hint') }}</p>
          <ul class="divide-y divide-[var(--border)] border border-line rounded-lg">
            <li v-for="d in group.items" :key="d.id" class="px-3.5 py-2.5 flex items-center gap-3">
              <DeviceIcon :device="d" :size="30" />
              <div class="min-w-0 flex-1">
                <router-link :to="`/devices/${d.id}`" class="font-medium text-[13.5px] hover:text-accent truncate block">{{ deviceName(d) }}</router-link>
                <div class="mono text-[12px] text-ink-3 truncate">
                  {{ d.ip }} · {{ d.mac }}<span v-if="d.missed" class="font-sans"> · {{ t('identify.missed', { n: d.missed, total: state.scans }) }}</span>
                </div>
              </div>
              <button class="btn btn-sm shrink-0" @click="$emit('pick', d)"><Crosshair :size="14" aria-hidden="true" />{{ t('identify.this_one') }}</button>
            </li>
          </ul>
        </div>
      </template>
    </div>
  </section>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { Crosshair, Loader2, Play, PlugZap, Square, Unplug, X } from 'lucide-vue-next'
import DeviceIcon from './DeviceIcon.vue'
import { api } from '../lib/api'
import { t } from '../lib/i18n'
import { deviceName, errorText } from '../lib/format'

const emit = defineEmits(['pick', 'close'])
const state = ref(null)
const busy = ref(false)
const expired = ref(false)
const msg = ref('')
let timer = null

const groups = computed(() => [
  { key: 'gone', items: state.value?.gone || [], icon: Unplug, cls: 'text-warn' },
  { key: 'appeared', items: state.value?.appeared || [], icon: PlugZap, cls: 'text-ok' },
].filter((g) => g.items.length))

async function poll() {
  try {
    const s = await api('/identify/watch')
    if (state.value?.active && !s.active) expired.value = !!s.expired
    state.value = s
    // Keep the scanner busy while the finder is open: one queued scan at a time.
    if (s.active && document.visibilityState === 'visible') await api('/identify/watch/scan', { method: 'POST' }).catch(() => {})
  } catch { /* the next tick retries */ }
}

async function start() {
  busy.value = true; msg.value = ''; expired.value = false
  try {
    state.value = await api('/identify/watch', { method: 'POST' })
    await api('/identify/watch/scan', { method: 'POST' }).catch(() => {})
  } catch (e) {
    msg.value = e.detail === 'no_scan_yet' ? t('identify.finder_no_scan') : errorText(e)
  } finally { busy.value = false }
}

async function stop() {
  await api('/identify/watch', { method: 'DELETE' }).catch(() => {})
  state.value = { active: false }
}

async function close() {
  if (state.value?.active) await stop()
  emit('close')
}

onMounted(() => { poll(); timer = setInterval(poll, 3000) })
onBeforeUnmount(() => clearInterval(timer))
defineExpose({ stop })
</script>
