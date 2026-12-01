<template>
  <div class="rounded-lg border border-line bg-surface-2 p-2.5">
    <div class="flex items-center gap-2">
      <span class="h-2 w-2 rounded-full" :class="state === 'scanning' ? 'pulse' : ''" :style="{ background: color }"></span>
      <span class="text-[12px] font-medium">{{ t('scanner.title') }}</span>
      <span class="ml-auto text-[11px] text-ink-3">{{ t('scanner.' + state) }}</span>
    </div>
    <div class="mt-1 text-[11px] text-ink-3 truncate" :title="fmtDate(s?.last_ok_at)">{{ t('scanner.last_ok') }}: {{ fmtRelative(s?.last_ok_at) }}</div>
  </div>
</template>
<script setup>
import { computed } from 'vue'
import { t } from '../lib/i18n'
import { fmtDate, fmtRelative } from '../lib/format'
import { store } from '../lib/store'
const s = computed(() => store.overview?.scanner)
const state = computed(() => {
  if (!s.value) return 'starting'
  if (!s.value.alive) return 'offline'
  return s.value.status
})
const color = computed(() => ({ idle: 'var(--ok)', scanning: 'var(--accent)', error: 'var(--bad)', offline: 'var(--bad)' }[state.value] || 'var(--muted-dot)'))
</script>
