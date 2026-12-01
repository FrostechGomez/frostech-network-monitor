<template>
  <a href="#main" class="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 btn">Skip to content</a>
  <router-view v-if="route.meta.public" />
  <div v-else class="min-h-screen lg:grid lg:grid-cols-[232px_1fr]">
    <!-- Sidebar -->
    <aside class="fixed inset-y-0 left-0 z-40 w-[232px] border-r border-line bg-surface flex flex-col transition-transform lg:translate-x-0 lg:sticky lg:top-0 lg:h-screen"
           :class="menuOpen ? 'translate-x-0' : '-translate-x-full'" aria-label="Sidebar">
      <div class="h-14 flex items-center gap-2.5 px-4 border-b border-line">
        <BrandMark :size="26" />
        <div class="leading-tight">
          <div class="text-[13px] font-semibold tracking-tight">{{ t('app.brand') }}</div>
          <div class="text-[11px] text-ink-3">{{ t('app.name') }}</div>
        </div>
      </div>
      <nav class="flex-1 p-2.5 space-y-0.5" :aria-label="t('nav.menu')">
        <router-link v-for="item in nav" :key="item.to" :to="item.to" @click="menuOpen = false"
          class="flex items-center gap-2.5 h-9 px-2.5 rounded-lg text-[13px] text-ink-2 hover:bg-surface-3 hover:text-ink"
          active-class="!bg-accent-soft !text-ink font-medium">
          <component :is="item.icon" :size="16" aria-hidden="true" />
          <span class="flex-1">{{ t(item.label) }}</span>
          <span v-if="item.badge" class="min-w-5 h-5 px-1.5 rounded-md bg-warn-soft text-warn text-[11px] font-semibold grid place-items-center tabular-nums">{{ item.badge }}</span>
        </router-link>
      </nav>
      <div class="p-3 border-t border-line space-y-3">
        <ScannerPill />
        <div class="flex items-center gap-1">
          <button class="btn btn-ghost btn-sm !px-2" :title="t('nav.theme')" :aria-label="t('nav.theme')" @click="toggleTheme">
            <component :is="theme === 'dark' ? Sun : Moon" :size="15" />
          </button>
          <button class="btn btn-ghost btn-sm !px-2" @click="setLocale(i18n.locale === 'es' ? 'en' : 'es')">
            <Languages :size="15" aria-hidden="true" /> {{ i18n.locale === 'es' ? 'EN' : 'ES' }}
          </button>
          <button class="btn btn-ghost btn-sm !px-2 ml-auto" :title="t('nav.logout')" :aria-label="t('nav.logout')" @click="logout">
            <LogOut :size="15" />
          </button>
        </div>
        <div class="text-[11px] text-ink-3 truncate">{{ session.user }}</div>
      </div>
    </aside>
    <div v-if="menuOpen" class="fixed inset-0 z-30 bg-black/40 lg:hidden" @click="menuOpen = false"></div>

    <div class="min-w-0 flex flex-col">
      <header class="lg:hidden sticky top-0 z-20 h-14 flex items-center gap-3 px-4 border-b border-line bg-surface/90 backdrop-blur">
        <button class="btn btn-ghost !px-2" :aria-label="t('nav.menu')" :aria-expanded="menuOpen" @click="menuOpen = !menuOpen"><Menu :size="18" /></button>
        <BrandMark :size="22" />
        <span class="text-[13px] font-semibold">{{ t('app.brand') }} <span class="text-ink-3 font-normal">{{ t('app.name') }}</span></span>
      </header>
      <div v-if="store.overview?.scanner?.simulation" class="px-4 sm:px-6 py-2 text-[12px] font-medium bg-warn-soft text-warn border-b border-line flex items-center gap-2" role="note">
        <FlaskConical :size="14" aria-hidden="true" /> {{ t('app.simulation') }}
      </div>
      <main id="main" class="flex-1 w-full max-w-[1400px] mx-auto px-4 sm:px-6 py-6">
        <router-view />
      </main>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { LayoutDashboard, MonitorSmartphone, ListChecks, Activity, Settings, LogOut, Moon, Sun, Languages, Menu, FlaskConical } from 'lucide-vue-next'
import BrandMark from './components/BrandMark.vue'
import ScannerPill from './components/ScannerPill.vue'
import { api, session } from './lib/api'
import { i18n, setLocale, t } from './lib/i18n'
import { refreshOverview, store } from './lib/store'
import { usePoll } from './lib/poll'

const route = useRoute()
const router = useRouter()
const menuOpen = ref(false)
const theme = ref(document.documentElement.getAttribute('data-theme') || 'dark')

usePoll(() => { if (session.user) refreshOverview() }, 15000)
watch(() => session.user, (u) => { if (u) refreshOverview() })

const nav = computed(() => [
  { to: '/overview', label: 'nav.overview', icon: LayoutDashboard },
  { to: '/devices', label: 'nav.devices', icon: MonitorSmartphone },
  { to: '/pending', label: 'nav.pending', icon: ListChecks, badge: store.overview?.summary?.pending || 0 },
  { to: '/activity', label: 'nav.activity', icon: Activity },
  { to: '/settings', label: 'nav.settings', icon: Settings },
])

function toggleTheme() {
  theme.value = theme.value === 'dark' ? 'light' : 'dark'
  document.documentElement.setAttribute('data-theme', theme.value)
  try { localStorage.setItem('fnm.theme', theme.value) } catch { /* ignore */ }
}

async function logout() {
  try { await api('/auth/logout', { method: 'POST' }) } catch { /* ignore */ }
  session.user = null
  session.csrf = null
  store.overview = null
  router.push('/login')
}
</script>
