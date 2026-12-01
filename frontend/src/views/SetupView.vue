<template>
  <AuthLayout :title="t('setup.title')" :subtitle="t('setup.subtitle')">
    <form class="flex flex-col gap-5" @submit.prevent="submit" novalidate>
      <div>
        <label class="label" for="code">{{ t('setup.code') }}</label>
        <input id="code" v-model="code" class="input mono uppercase tracking-widest" autocomplete="one-time-code" required autofocus />
        <p class="hint">{{ t('setup.code_hint') }}</p>
      </div>
      <div>
        <label class="label" for="u">{{ t('login.username') }}</label>
        <input id="u" v-model="username" class="input" autocomplete="username" pattern="[A-Za-z0-9_.\-]+" required />
      </div>
      <div>
        <label class="label" for="p">{{ t('login.password') }}</label>
        <input id="p" v-model="password" type="password" class="input" autocomplete="new-password" minlength="10" required />
        <p class="hint">{{ t('settings.password_hint').split('.')[0] }}.</p>
      </div>
      <div>
        <label class="label" for="p2">{{ t('setup.confirm') }}</label>
        <input id="p2" v-model="confirm" type="password" class="input" autocomplete="new-password" required />
      </div>
      <div>
        <span class="label" id="lang-label">{{ t('setup.language') }}</span>
        <div class="seg" role="radiogroup" aria-labelledby="lang-label">
          <button type="button" v-for="l in ['es', 'en']" :key="l" role="radio" class="seg-btn !px-3"
            :aria-checked="i18n.locale === l" @click="setLocale(l)">{{ l === 'es' ? 'Español' : 'English' }}</button>
        </div>
      </div>
      <p v-if="error" class="notice notice-bad" role="alert">{{ error }}</p>
      <button class="btn btn-primary w-full" :disabled="busy || !code || !username || !password">{{ t('setup.submit') }}</button>
    </form>
  </AuthLayout>
</template>
<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import AuthLayout from '../components/AuthLayout.vue'
import { api, session } from '../lib/api'
import { i18n, setLocale, t } from '../lib/i18n'
import { errorText } from '../lib/format'

const router = useRouter()
const code = ref('')
const username = ref('admin')
const password = ref('')
const confirm = ref('')
const error = ref('')
const busy = ref(false)

async function submit() {
  error.value = ''
  if (password.value !== confirm.value) { error.value = t('setup.mismatch'); return }
  busy.value = true
  try {
    const r = await api('/setup', { method: 'POST', body: { setup_code: code.value.trim(), username: username.value.trim(), password: password.value, language: i18n.locale } })
    session.user = r.username
    session.csrf = r.csrf_token
    session.setupRequired = false
    router.replace('/settings')
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}
</script>
