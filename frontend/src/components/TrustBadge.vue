<template>
  <span class="chip" :class="cls" :title="t('trust.' + trust)">
    <component :is="icon" :size="12" aria-hidden="true" />{{ t('trust.' + trust) }}
  </span>
</template>
<script setup>
import { computed } from 'vue'
import { ShieldCheck, ShieldAlert, ShieldQuestion } from 'lucide-vue-next'
import { t } from '../lib/i18n'
const props = defineProps({ trust: { type: String, default: 'pending' } })
const cls = computed(() => ({
  approved: '!text-ok !bg-ok-soft !border-transparent',
  suspicious: '!text-bad !bg-bad-soft !border-transparent',
  pending: '!text-warn !bg-warn-soft !border-transparent',
}[props.trust]))
const icon = computed(() => ({ approved: ShieldCheck, suspicious: ShieldAlert, pending: ShieldQuestion }[props.trust]))
</script>
