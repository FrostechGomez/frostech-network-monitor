<template>
  <AuthLayout :title="t('login.title')" :subtitle="t('login.subtitle')">
    <form class="flex flex-col gap-5" @submit.prevent="submit" novalidate>
      <div>
        <label class="label" for="u">{{ t('login.username') }}</label>
        <input id="u" v-model="username" class="input" autocomplete="username" required autofocus />
      </div>
      <div>
        <label class="label" for="p">{{ t('login.password') }}</label>
        <input id="p" v-model="password" type="password" class="input" autocomplete="current-password" required />
      </div>
      <p v-if="error" class="notice notice-bad" role="alert">{{ error }}</p>
      <button class="btn btn-primary w-full" :disabled="busy || !username || !password">{{ t('login.submit') }}</button>
    </form>
  </AuthLayout>
</template>
<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AuthLayout from '../components/AuthLayout.vue'
import { api, session } from '../lib/api'
import { t } from '../lib/i18n'
import { errorText } from '../lib/format'

const router = useRouter()
const route = useRoute()
const username = ref('')
const password = ref('')
const error = ref('')
const busy = ref(false)

async function submit() {
  busy.value = true
  error.value = ''
  try {
    const r = await api('/auth/login', { method: 'POST', body: { username: username.value, password: password.value } })
    session.user = r.username
    session.csrf = r.csrf_token
    const next = typeof route.query.next === 'string' && route.query.next.startsWith('/') ? route.query.next : '/overview'
    router.replace(next)
  } catch (e) {
    error.value = errorText(e)
    password.value = ''
  } finally {
    busy.value = false
  }
}
</script>
