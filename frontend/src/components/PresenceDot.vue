<template>
  <span class="inline-flex items-center gap-1.5" :title="t('presence.' + presence)">
    <StatusGlyph :tone="presence === 'online' ? 'ok' : 'mute'" />
    <span v-if="label" class="text-[12.5px] text-ink-2">{{ t('presence.' + presence) }}</span>
    <span v-else class="sr-only">{{ t('presence.' + presence) }}</span>
  </span>
</template>
<script setup>
import StatusGlyph from './StatusGlyph.vue'
import { t } from '../lib/i18n'
defineProps({ presence: { type: String, default: 'unknown' }, label: Boolean })
</script>
