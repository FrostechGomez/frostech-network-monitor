<template>
  <div class="min-h-screen flex flex-col px-4 sm:px-8">
    <header class="h-16 flex items-center justify-between gap-3 max-w-[1120px] w-full mx-auto">
      <span class="flex items-center gap-3">
        <BrandMark :size="26" />
        <span class="leading-[1.15]">
          <span class="block text-[14px] font-semibold tracking-[-0.01em]">Frostech</span>
          <span class="block text-[12px] text-ink-3">Network Monitor</span>
        </span>
      </span>
      <button class="btn btn-ghost btn-sm !gap-1.5" :aria-label="t('nav.language')" @click="setLocale(i18n.locale === 'es' ? 'en' : 'es')">
        <Languages :size="15" aria-hidden="true" /> {{ i18n.locale === 'es' ? 'EN' : 'ES' }}
      </button>
    </header>
    <main class="flex-1 grid place-items-center py-10">
      <div class="w-full max-w-[380px]">
        <h1 class="text-[24px] leading-tight font-semibold tracking-[-0.02em]">{{ title }}</h1>
        <p class="text-[13.5px] text-ink-2 mt-1.5 mb-6">{{ subtitle }}</p>
        <div class="panel p-5 sm:p-6">
          <slot />
        </div>
      </div>
    </main>
    <footer class="h-14 flex items-center justify-center text-[12px] text-ink-3">Open source · MIT · self-hosted</footer>
  </div>
</template>
<script setup>
import { Languages } from 'lucide-vue-next'
import BrandMark from './BrandMark.vue'
import { i18n, setLocale, t } from '../lib/i18n'
defineProps({ title: String, subtitle: String })
</script>
