<template>
  <div class="min-h-screen grid place-items-center px-4 py-10">
    <div class="w-full max-w-[400px]">
      <div class="flex items-center gap-3 mb-8">
        <BrandMark :size="36" />
        <div class="leading-tight">
          <div class="text-[15px] font-semibold tracking-tight">Frostech</div>
          <div class="text-[12px] text-ink-3">Network Monitor</div>
        </div>
        <button class="btn btn-ghost btn-sm ml-auto" @click="setLocale(i18n.locale === 'es' ? 'en' : 'es')">
          <Languages :size="14" aria-hidden="true" /> {{ i18n.locale === 'es' ? 'EN' : 'ES' }}
        </button>
      </div>
      <div class="card p-6">
        <h1 class="text-[18px] font-semibold tracking-tight">{{ title }}</h1>
        <p class="text-[13px] text-ink-3 mt-1 mb-5">{{ subtitle }}</p>
        <slot />
      </div>
      <p class="text-[11px] text-ink-3 mt-6 text-center">Open source · MIT · self-hosted</p>
    </div>
  </div>
</template>
<script setup>
import { Languages } from 'lucide-vue-next'
import BrandMark from './BrandMark.vue'
import { i18n, setLocale } from '../lib/i18n'
defineProps({ title: String, subtitle: String })
</script>
