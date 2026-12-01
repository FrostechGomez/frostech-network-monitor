<template>
  <component :is="to ? 'router-link' : 'div'" :to="to"
    class="card p-4 flex flex-col gap-2 min-w-0 transition-colors" :class="to ? 'hover:border-line-strong' : ''">
    <div class="flex items-center justify-between gap-2">
      <span class="eyebrow truncate">{{ label }}</span>
      <component :is="icon" :size="15" class="shrink-0" :style="{ color: tone ? `var(--${tone})` : 'var(--text-3)' }" aria-hidden="true" />
    </div>
    <div class="text-[28px] leading-none font-semibold tracking-tight tabular-nums" :style="tone && value > 0 ? { color: `var(--${tone})` } : {}">
      {{ value ?? '—' }}
    </div>
    <div class="text-[12px] text-ink-3 truncate min-h-[16px]">{{ sub }}</div>
  </component>
</template>
<script setup>
defineProps({ label: String, value: Number, sub: String, icon: Object, tone: String, to: [String, Object] })
</script>
