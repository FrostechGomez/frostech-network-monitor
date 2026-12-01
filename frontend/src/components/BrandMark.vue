<template>
  <svg :width="size" :height="size" viewBox="0 0 32 32" aria-hidden="true">
    <rect width="32" height="32" rx="8" fill="var(--text)" />
    <g fill="none" stroke="var(--bg)" stroke-width="2.2" stroke-linecap="round" opacity=".25">
      <circle cx="16" cy="16" r="10" />
    </g>
    <g fill="none" stroke="var(--accent)" stroke-width="2.2" stroke-linecap="round">
      <path d="M16 6v20M7.3 11l17.4 10M7.3 21l17.4-10" />
    </g>
    <circle cx="16" cy="16" r="3" fill="var(--accent)" />
  </svg>
</template>
<script setup>
defineProps({ size: { type: Number, default: 28 } })
</script>
