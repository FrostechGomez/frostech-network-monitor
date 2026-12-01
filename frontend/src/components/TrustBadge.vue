<template>
  <span class="inline-flex items-center gap-1.5 text-[12.5px] font-medium whitespace-nowrap" :class="cls" :title="t('trust.' + trust)">
    <component :is="icon" :size="14" aria-hidden="true" />{{ t('trust.' + trust) }}
  </span>
</template>
<script setup>
import { computed } from 'vue'
import { ShieldCheck, ShieldAlert, ShieldQuestion } from 'lucide-vue-next'
import { t } from '../lib/i18n'
const props = defineProps({ trust: { type: String, default: 'pending' } })
const cls = computed(() => ({ approved: 'text-ok', suspicious: 'text-bad', pending: 'text-warn' }[props.trust]))
const icon = computed(() => ({ approved: ShieldCheck, suspicious: ShieldAlert, pending: ShieldQuestion }[props.trust]))
</script>
