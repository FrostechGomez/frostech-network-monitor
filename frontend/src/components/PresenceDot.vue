<template>
  <span class="inline-flex items-center gap-1.5" :title="t('presence.' + presence)">
    <span class="relative inline-flex h-2 w-2 rounded-full" :style="{ background: color }"></span>
    <span v-if="label" class="text-[12px] text-ink-2">{{ t('presence.' + presence) }}</span>
    <span v-else class="sr-only">{{ t('presence.' + presence) }}</span>
  </span>
</template>
<script setup>
import { computed } from 'vue'
import { t } from '../lib/i18n'
const props = defineProps({ presence: { type: String, default: 'unknown' }, label: Boolean })
const color = computed(() => (props.presence === 'online' ? 'var(--ok)' : 'var(--muted-dot)'))
</script>
