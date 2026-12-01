<template>
  <div class="flex flex-col sm:flex-row sm:items-end justify-between gap-x-6 gap-y-4 mb-7">
    <div class="min-w-0">
      <h1 class="text-[24px] leading-tight font-semibold tracking-[-0.02em]">{{ title }}</h1>
      <p v-if="subtitle" class="text-[13.5px] text-ink-2 mt-1.5 max-w-[62ch]">{{ subtitle }}</p>
      <slot name="meta" />
    </div>
    <div v-if="$slots.default" class="flex flex-wrap items-center gap-2 shrink-0"><slot /></div>
  </div>
</template>
<script setup>
defineProps({ title: String, subtitle: String })
</script>
