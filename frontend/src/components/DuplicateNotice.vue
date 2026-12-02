<template>
  <!-- "Looks like the same device as X": private-MAC duplicates, merged on confirmation. -->
  <div class="notice notice-warn items-start" role="group" :aria-label="t('dup.title', { name: deviceName(candidate) })">
    <Copy :size="16" class="shrink-0 mt-[1px]" aria-hidden="true" />
    <div class="min-w-0 flex-1">
      <p class="font-medium text-ink">
        {{ title[0] }}<router-link :to="`/devices/${candidate.id}`" class="underline hover:text-accent">{{ deviceName(candidate) }}</router-link>{{ title[1] }}
      </p>
      <p class="text-[12.5px] mt-0.5">{{ t('dup.why', { host: candidate.hostname }) }}</p>
      <p class="text-[12px] mt-1 text-ink-3 mono break-all">{{ candidate.mac }} · {{ fmtRelative(candidate.last_seen) }}</p>
    </div>
    <button class="btn btn-sm shrink-0 self-center" :disabled="busy" @click="merge"><GitMerge :size="14" aria-hidden="true" />{{ t('dup.merge') }}</button>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { Copy, GitMerge } from 'lucide-vue-next'
import { api } from '../lib/api'
import { t } from '../lib/i18n'
import { deviceLabel as label, deviceName, errorText, fmtRelative } from '../lib/format'

const props = defineProps({ device: Object, candidate: Object })
const emit = defineEmits(['merged', 'error'])
const busy = ref(false)
// The device name inside the sentence is a link: split the translated text around it.
const title = computed(() => t('dup.title', { name: '\u0000' }).split('\u0000'))

async function merge() {
  const c = props.candidate
  const target = c.into === c.id ? c : props.device
  const source = c.into === c.id ? props.device : c
  if (!confirm(t('dup.confirm', { source: label(source), target: label(target) }))) return
  busy.value = true
  try {
    await api(`/devices/${target.id}/merge`, { method: 'POST', body: { source_id: source.id } })
    emit('merged', target.id)
  } catch (e) { emit('error', errorText(e)) } finally { busy.value = false }
}
</script>
