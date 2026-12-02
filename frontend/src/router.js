import { createRouter, createWebHashHistory } from 'vue-router'
import { session } from './lib/api'

const routes = [
  { path: '/', redirect: '/overview' },
  { path: '/login', component: () => import('./views/LoginView.vue'), meta: { public: true } },
  { path: '/setup', component: () => import('./views/SetupView.vue'), meta: { public: true } },
  { path: '/overview', component: () => import('./views/OverviewView.vue') },
  { path: '/devices', component: () => import('./views/DevicesView.vue') },
  { path: '/devices/:id(\\d+)', component: () => import('./views/DeviceDetailView.vue'), props: true },
  { path: '/identify', component: () => import('./views/PendingView.vue') },
  { path: '/pending', redirect: '/identify' },
  { path: '/activity', component: () => import('./views/ActivityView.vue') },
  { path: '/settings', component: () => import('./views/SettingsView.vue') },
  { path: '/:pathMatch(.*)*', redirect: '/overview' },
]

export const router = createRouter({ history: createWebHashHistory(), routes, scrollBehavior: () => ({ top: 0 }) })

router.beforeEach((to) => {
  if (session.setupRequired) return to.path === '/setup' ? true : '/setup'
  if (to.path === '/setup') return '/login'
  if (!to.meta.public && !session.user) return { path: '/login', query: to.fullPath !== '/overview' ? { next: to.fullPath } : {} }
  if (to.path === '/login' && session.user) return '/overview'
  return true
})

// After an update the old chunk names disappear: reload once to fetch the new build.
router.onError((err, to) => {
  if (/dynamically imported module|Importing a module script failed/i.test(String(err?.message))) {
    try {
      if (sessionStorage.getItem('fnm.reloaded') !== to.fullPath) {
        sessionStorage.setItem('fnm.reloaded', to.fullPath)
        window.location.hash = to.fullPath
        window.location.reload()
      }
    } catch { window.location.reload() }
  }
})
