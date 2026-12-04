<template>
  <!-- A titled block: title, one line on why it is here, then its content. -->
  <section class="section" :aria-labelledby="id">
    <div class="section-h">
      <div class="min-w-0">
        <h2 :id="id" class="t-section">{{ title }}</h2>
        <p v-if="description || $slots.description" class="section-d"><slot name="description">{{ description }}</slot></p>
      </div>
      <div v-if="$slots.actions" class="flex flex-wrap items-center gap-2 shrink-0"><slot name="actions" /></div>
    </div>
    <slot />
  </section>
</template>
<script setup>
let n = 0
defineProps({ title: String, description: String })
const id = `sec-${Math.random().toString(36).slice(2, 8)}${n++}`
</script>
