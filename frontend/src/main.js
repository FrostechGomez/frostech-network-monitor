import { createApp } from 'vue'
import App from './App.vue'
import { router } from './router'
import { bootstrap, setUnauthorizedHandler } from './lib/api'
import './style.css'

setUnauthorizedHandler(() => {
  if (router.currentRoute.value.path !== '/login') router.push('/login')
})

bootstrap()
  .catch(() => {})
  .finally(() => createApp(App).use(router).mount('#app'))
