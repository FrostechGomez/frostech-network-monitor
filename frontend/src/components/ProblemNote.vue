<template>
  <!-- A failure in words: what happened and what to try. The raw message stays one click away for whoever helps. -->
  <div class="notice notice-bad flex-col !items-stretch !gap-1.5" role="alert">
    <span>{{ message }}</span>
    <details class="text-[12px]">
      <summary class="cursor-pointer text-ink-3 w-fit">{{ t('problem.detail') }}</summary>
      <span class="mono break-all text-ink-2 block mt-1">{{ raw }}</span>
    </details>
  </div>
</template>
<script setup>
import { computed } from 'vue'
import { t } from '../lib/i18n'
const props = defineProps({ raw: String, service: String })
// Order matters: a Telegram 400 is about the chat, a timeout wrapped in URLError is a timeout.
const KINDS = [
  ['chat', /chat not found|bad request: chat/i],
  ['timeout', /timed? ?out|timeout/i],
  ['dns', /name or service not known|getaddrinfo|nodename nor servname|name resolution|nxdomain/i],
  ['tls', /certificate|ssl|tls/i],
  ['auth', /\b(401|403|535)\b|unauthori[sz]ed|forbidden|authentication|credentials|password/i],
  ['refused', /refused|unreachable|no route|reset by peer|host is down/i],
  ['permission', /permission denied|operation not permitted/i],
]
const message = computed(() => {
  const kind = (KINDS.find(([, re]) => re.test(props.raw || '')) || ['other'])[0]
  const svc = t('problem.svc_' + props.service)
  const text = t('problem.' + kind, { svc })
  return text.charAt(0).toUpperCase() + text.slice(1)
})
</script>
