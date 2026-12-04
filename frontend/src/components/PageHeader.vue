<template>
  <!-- Every page opens the same way: what it is, one line on what it is for, at most two actions. -->
  <header class="flex flex-col sm:flex-row sm:items-end justify-between gap-x-6 gap-y-4 mb-8">
    <div class="min-w-0">
      <slot name="before" />
      <h1 class="t-page">{{ title }}</h1>
      <p v-if="subtitle" class="text-[14px] text-ink-3 mt-1 max-w-[68ch]">{{ subtitle }}</p>
      <slot name="meta" />
    </div>
    <div v-if="$slots.default" class="flex flex-wrap items-center gap-2 shrink-0"><slot /></div>
  </header>
</template>
<script setup>
defineProps({ title: String, subtitle: String })
</script>
