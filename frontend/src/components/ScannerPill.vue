<template>
  <div class="text-[12.5px] leading-snug" role="status">
    <div class="flex items-center gap-2">
      <StatusGlyph :tone="tone" :pulse="state === 'scanning'" />
      <span class="font-medium text-ink">{{ t('scanner.title') }}</span>
    </div>
    <div class="mt-1 pl-[18px] text-ink-3">
      <span :class="tone === 'bad' ? 'text-bad' : ''">{{ t('scanner.' + state) }}</span>
      <span v-if="s?.last_ok_at" :title="fmtDate(s.last_ok_at)"> · {{ fmtRelative(s.last_ok_at) }}</span>
    </div>
    <div v-if="s?.cidr" class="mt-1 pl-[18px] mono text-[11.5px] text-ink-3 truncate">{{ s.iface }} {{ s.cidr }}</div>
  </div>
</template>
<script setup>
import { computed } from 'vue'
import StatusGlyph from './StatusGlyph.vue'
import { t } from '../lib/i18n'
import { fmtDate, fmtRelative } from '../lib/format'
import { store } from '../lib/store'
const s = computed(() => store.overview?.scanner)
const state = computed(() => {
  if (!s.value) return 'starting'
  if (!s.value.alive) return 'offline'
  return s.value.status
})
const tone = computed(() => ({ idle: 'ok', scanning: 'accent', error: 'bad', offline: 'bad' }[state.value] || 'mute'))
</script>
