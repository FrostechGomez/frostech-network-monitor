<template>
  <svg :width="size" :height="size" viewBox="0 0 32 32" aria-hidden="true">
    <rect width="32" height="32" rx="7" fill="var(--text)" />
    <g fill="none" stroke="var(--surface)" stroke-width="2" stroke-linecap="round">
      <path d="M16 7v18M8.2 11.5l15.6 9M8.2 20.5l15.6-9" />
    </g>
    <circle cx="16" cy="16" r="3.2" fill="var(--accent)" stroke="var(--text)" stroke-width="1.5" />
  </svg>
</template>
<script setup>
defineProps({ size: { type: Number, default: 28 } })
</script>
