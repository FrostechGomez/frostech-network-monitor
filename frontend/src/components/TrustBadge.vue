<template>
  <span class="inline-flex items-center gap-1.5 text-[12.5px] font-medium whitespace-nowrap" :class="cls">
    <StatusGlyph :tone="tone" />{{ t('trust.' + trust) }}
  </span>
</template>
<script setup>
import { computed } from 'vue'
import StatusGlyph from './StatusGlyph.vue'
import { t } from '../lib/i18n'
const props = defineProps({ trust: { type: String, default: 'pending' } })
const tone = computed(() => ({ approved: 'ok', suspicious: 'bad', pending: 'warn' }[props.trust]))
const cls = computed(() => ({ approved: 'text-ok', suspicious: 'text-bad', pending: 'text-warn' }[props.trust]))
</script>
