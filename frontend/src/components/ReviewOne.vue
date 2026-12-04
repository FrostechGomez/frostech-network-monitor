<template>
  <!-- One device at a time, one question: do you recognise it? Answers: yes (with an optional name), no, or later. -->
  <section class="panel max-w-[640px] mx-auto" :aria-label="t('identify.one_by_one')">
    <div class="flex items-center justify-between gap-3 px-5 sm:px-6 py-3 border-b border-line">
      <span class="t-meta num" aria-live="polite">{{ current ? t('identify.one_progress', { i: done + 1, n: total }) : '' }}</span>
      <button type="button" class="link text-[13px]" @click="$emit('close')">{{ t('identify.one_close') }}</button>
    </div>
    <div class="h-1 bg-surface-3" aria-hidden="true"><div class="h-full bg-[var(--accent)] transition-[width] duration-300" :style="{ width: (total ? (done / total) * 100 : 100) + '%' }"></div></div>

    <div v-if="current" :key="current.id" class="px-5 sm:px-6 py-6 grid gap-5">
      <h2 class="t-page !text-[22px]" tabindex="-1" ref="heading">{{ t('identify.one_q') }}</h2>

      <div class="flex items-start gap-4">
        <DeviceIcon :device="guessDevice(current)" :size="48" />
        <div class="min-w-0">
          <p class="text-[17px] font-semibold text-ink break-words">{{ deviceName(current) }}</p>
          <p class="text-[14px] text-ink-2 mt-1">
            <template v-if="current.guess.category">{{ t('identify.looks_like') }} <strong class="font-semibold text-ink">{{ catWord(current.guess.category) }}</strong><span v-if="brand"> · {{ brand }}</span></template>
            <template v-else-if="current.guess.kind === 'private_mac'">{{ t('identify.private_mac') }}</template>
            <template v-else>{{ brand ? brand + ' — ' + t('identify.unknown_what') : t('identify.no_clues') }}</template>
          </p>
          <p class="t-meta mt-2 flex flex-wrap gap-x-4 gap-y-1">
            <PresenceDot :presence="current.presence" label />
            <span :title="fmtDate(current.first_seen)">{{ t('identify.first_seen', { when: fmtRelative(current.first_seen) }) }}</span>
          </p>
        </div>
      </div>

      <p v-if="!SURE.has(current.guess.confidence)" class="notice notice-info !text-[13.5px]">{{ t('identify.one_unsure') }}</p>

      <div>
        <label :for="'one-name-' + current.id" class="block t-label mb-1.5">{{ t('identify.one_name') }}</label>
        <input :id="'one-name-' + current.id" v-model="name" class="input" maxlength="64" :placeholder="deviceName(current)" @keydown.enter="answer('approved')" />
        <p class="t-meta mt-1.5">{{ t('identify.one_name_hint') }}</p>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-[1fr_1fr_auto] gap-2">
        <button class="btn btn-primary" :disabled="busy" @click="answer('approved')">{{ t('identify.one_yes') }}</button>
        <button class="btn btn-danger" :disabled="busy" @click="answer('suspicious')">{{ t('identify.one_no') }}</button>
        <button class="btn btn-ghost" :disabled="busy" @click="later">{{ t('identify.one_later') }}</button>
      </div>
    </div>

    <div v-else class="px-5 sm:px-6 py-10 text-center grid gap-3 justify-items-center">
      <StatusGlyph tone="ok" />
      <p class="text-[17px] font-semibold text-ink">{{ t('identify.one_done') }}</p>
      <p v-if="skipped.length" class="t-meta">{{ t('identify.one_done_skipped', { n: skipped.length }) }}</p>
      <button class="btn mt-2" @click="$emit('close')">{{ t('identify.one_close') }}</button>
    </div>
  </section>
</template>

<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import DeviceIcon from './DeviceIcon.vue'
import PresenceDot from './PresenceDot.vue'
import StatusGlyph from './StatusGlyph.vue'
import { t } from '../lib/i18n'
import { catWord, deviceName, fmtDate, fmtRelative } from '../lib/format'
import { shortBrand } from '../lib/brands'

const props = defineProps({ items: Array })
const emit = defineEmits(['decide', 'close'])

const SURE = new Set(['high', 'medium'])
// Surest first: the quick yeses build confidence before the hard ones.
const ORDER = { high: 0, medium: 1, low: 2, none: 3 }
const queue = ref([...props.items].sort((a, b) => ORDER[a.guess.confidence] - ORDER[b.guess.confidence]).map((d) => d.id))
const total = queue.value.length
const skipped = ref([])
const answered = ref(0)
const done = computed(() => answered.value + skipped.value.length)
const byId = computed(() => Object.fromEntries(props.items.map((d) => [d.id, d])))
const current = computed(() => queue.value.map((id) => byId.value[id]).find((d) => d && !skipped.value.includes(d.id)) || null)
const brand = computed(() => {
  const b = shortBrand(current.value?.guess.brand || current.value?.vendor)
  return b && !deviceName(current.value).includes(b) ? b : null
})
const guessDevice = (d) => (d.category === 'unknown' && d.guess.category ? { ...d, category: d.guess.category } : d)

const name = ref('')
const busy = ref(false)
const heading = ref(null)
watch(() => current.value?.id, async () => { name.value = ''; await nextTick(); heading.value?.focus() })

async function answer(trust) {
  const d = current.value
  if (!d) return
  busy.value = true
  try {
    await new Promise((resolve, reject) => emit('decide', d, trust, name.value.trim(), { resolve, reject }))
    queue.value = queue.value.filter((id) => id !== d.id)
    answered.value++
  } catch { /* the list shows the error */ } finally { busy.value = false }
}
function later() { if (current.value) skipped.value.push(current.value.id) }
</script>
