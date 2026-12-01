<template>
  <div class="flex flex-col items-center justify-center text-center gap-3 py-14 px-4" :role="kind === 'error' ? 'alert' : 'status'">
    <component :is="icon" :size="20" :stroke-width="1.75" :class="[kind === 'error' ? 'text-bad' : 'text-ink-3', kind === 'loading' ? 'animate-spin' : '']" aria-hidden="true" />
    <p class="text-[13.5px] text-ink-2 max-w-sm">{{ message }}</p>
    <slot />
  </div>
</template>
<script setup>
import { computed } from 'vue'
import { LoaderCircle, TriangleAlert, Inbox } from 'lucide-vue-next'
const props = defineProps({ kind: { type: String, default: 'empty' }, message: String })
const icon = computed(() => ({ loading: LoaderCircle, error: TriangleAlert, empty: Inbox }[props.kind]))
</script>
