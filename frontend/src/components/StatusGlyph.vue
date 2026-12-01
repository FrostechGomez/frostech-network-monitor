<template>
  <!-- A small state mark whose SHAPE also changes with the state, so it never relies on colour alone. -->
  <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true" class="shrink-0" :class="pulse ? 'pulse' : ''">
    <circle v-if="tone === 'ok' || tone === 'accent'" cx="5" cy="5" r="4" :fill="color" />
    <rect v-else-if="tone === 'bad'" x="1.2" y="1.2" width="7.6" height="7.6" rx="1" :fill="color" transform="rotate(45 5 5)" />
    <rect v-else-if="tone === 'warn'" x="1" y="1" width="8" height="8" rx="1.5" :fill="color" />
    <circle v-else cx="5" cy="5" r="3.4" fill="none" :stroke="color" stroke-width="1.6" />
  </svg>
</template>
<script setup>
import { computed } from 'vue'
const props = defineProps({ tone: { type: String, default: 'mute' }, pulse: Boolean })
const color = computed(() => ({ ok: 'var(--ok)', accent: 'var(--accent)', bad: 'var(--bad)', warn: 'var(--warn)' }[props.tone] || 'var(--muted-dot)'))
</script>
