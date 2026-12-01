<template>
  <div class="flex flex-col sm:flex-row sm:items-end justify-between gap-3 mb-6">
    <div class="min-w-0">
      <h1 class="text-[22px] font-semibold tracking-tight">{{ title }}</h1>
      <p v-if="subtitle" class="text-[13px] text-ink-3 mt-1">{{ subtitle }}</p>
    </div>
    <div class="flex flex-wrap items-center gap-2"><slot /></div>
  </div>
</template>
<script setup>
defineProps({ title: String, subtitle: String })
</script>
