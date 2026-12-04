<template>
  <a href="#main" class="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 btn">Skip to content</a>
  <router-view v-if="route.meta.public" />
  <div v-else class="min-h-screen lg:grid lg:grid-cols-[236px_minmax(0,1fr)]">
    <!-- Sidebar -->
    <aside class="fixed inset-y-0 left-0 z-40 w-[248px] bg-surface border-r border-line transition-transform lg:static lg:w-auto lg:translate-x-0"
           :class="menuOpen ? 'translate-x-0' : '-translate-x-full'" aria-label="Sidebar">
      <div class="flex flex-col h-full lg:h-screen lg:sticky lg:top-0">
        <router-link to="/overview" class="h-16 flex items-center gap-3 px-5 shrink-0" @click="menuOpen = false">
          <BrandMark :size="26" />
          <span class="leading-[1.15]">
            <span class="block text-[14px] font-semibold tracking-[-0.01em]">{{ t('app.brand') }}</span>
            <span class="block text-[12px] text-ink-3">{{ t('app.name') }}</span>
          </span>
        </router-link>

        <nav class="flex-1 overflow-y-auto px-3 py-2 flex flex-col gap-0.5" :aria-label="t('nav.menu')">
          <router-link v-for="item in nav" :key="item.to" :to="item.to" @click="menuOpen = false" v-slot="{ href, navigate, isActive }" custom>
            <a :href="href" @click="navigate" :aria-current="isActive ? 'page' : undefined"
              class="group flex items-center gap-3 h-9 px-2.5 rounded-lg text-[14px] transition-colors"
              :class="isActive ? 'bg-surface-3 text-ink font-medium' : 'text-ink-2 hover:bg-surface-2 hover:text-ink'">
              <component :is="item.icon" :size="16" :stroke-width="isActive ? 2.2 : 1.8" :class="isActive ? 'text-accent' : 'text-ink-3 group-hover:text-ink-2'" aria-hidden="true" />
              <span class="flex-1">{{ t(item.label) }}</span>
              <span v-if="item.badge" class="num text-[12px] font-semibold text-warn" :aria-label="`${item.badge} ${t('trust.pending')}`">{{ item.badge }}</span>
            </a>
          </router-link>
        </nav>

        <div class="px-3 py-3 border-t border-line flex flex-col gap-2 shrink-0">
          <router-link to="/settings" class="block rounded-lg px-2 py-2 hover:bg-surface-2" :title="t('scanner.configure')" @click="menuOpen = false"><ScannerPill /></router-link>
          <div class="flex items-center gap-1 px-0.5">
            <button class="btn btn-ghost btn-sm btn-icon" :title="t('nav.theme')" :aria-label="t('nav.theme')" @click="toggleTheme">
              <component :is="theme === 'dark' ? Sun : Moon" :size="15" aria-hidden="true" />
            </button>
            <button class="btn btn-ghost btn-sm !px-2 !gap-1.5" :aria-label="t('nav.language')" @click="setLocale(i18n.locale === 'es' ? 'en' : 'es')">
              <Languages :size="15" aria-hidden="true" /> {{ i18n.locale === 'es' ? 'EN' : 'ES' }}
            </button>
            <span class="ml-auto text-[12px] text-ink-3 truncate max-w-[90px]" :title="session.user">{{ session.user }}</span>
            <button class="btn btn-ghost btn-sm btn-icon" :title="t('nav.logout')" :aria-label="t('nav.logout')" @click="logout">
              <LogOut :size="15" aria-hidden="true" />
            </button>
          </div>
        </div>
      </div>
    </aside>
    <div v-if="menuOpen" class="fixed inset-0 z-30 lg:hidden" style="background: var(--scrim)" @click="menuOpen = false"></div>

    <div class="min-w-0 flex flex-col">
      <header class="lg:hidden sticky top-0 z-20 h-14 flex items-center gap-2 px-2 border-b border-line bg-surface">
        <button class="btn btn-ghost btn-icon !h-10 !w-10" :aria-label="t('nav.menu')" :aria-expanded="menuOpen" @click="menuOpen = !menuOpen"><Menu :size="19" aria-hidden="true" /></button>
        <router-link to="/overview" class="flex items-center gap-2.5">
          <BrandMark :size="22" />
          <span class="text-[14px] font-semibold tracking-[-0.01em]">{{ t('app.brand') }} <span class="text-ink-3 font-normal">{{ t('app.name') }}</span></span>
        </router-link>
      </header>
      <div v-if="store.overview?.scanner?.simulation" class="px-4 sm:px-8 py-2 text-[12.5px] text-warn bg-warn-soft" role="note">{{ t('app.simulation') }}</div>
      <main id="main" class="flex-1 w-full max-w-[1240px] mx-auto px-4 sm:px-8 pt-8 pb-16">
        <router-view />
      </main>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { LayoutDashboard, MonitorSmartphone, ListChecks, Activity, Settings, LogOut, Moon, Sun, Languages, Menu } from 'lucide-vue-next'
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
  { to: '/identify', label: 'nav.pending', icon: ListChecks, badge: store.overview?.summary?.pending || 0 },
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
