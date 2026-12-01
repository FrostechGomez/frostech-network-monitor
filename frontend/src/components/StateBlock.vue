<template>
  <div class="flex flex-col items-center justify-center text-center gap-3 py-12 px-4" role="status">
    <component :is="icon" :size="22" class="text-ink-3" :class="kind === 'loading' ? 'pulse' : ''" aria-hidden="true" />
    <p class="text-[13px] text-ink-2 max-w-sm">{{ message }}</p>
    <slot />
  </div>
</template>
<script setup>
import { computed } from 'vue'
import { LoaderCircle, TriangleAlert, Inbox } from 'lucide-vue-next'
const props = defineProps({ kind: { type: String, default: 'empty' }, message: String })
const icon = computed(() => ({ loading: LoaderCircle, error: TriangleAlert, empty: Inbox }[props.kind]))
</script>
