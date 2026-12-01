<template>
  <span class="grid place-items-center shrink-0 rounded-lg bg-surface-3 text-ink-2"
        :style="{ width: size + 'px', height: size + 'px' }">
    <component :is="iconFor(device)" :size="Math.round(size * 0.5)" :stroke-width="1.75" aria-hidden="true" />
  </span>
</template>
<script setup>
import { iconFor } from '../lib/icons'
defineProps({ device: Object, size: { type: Number, default: 32 } })
</script>
