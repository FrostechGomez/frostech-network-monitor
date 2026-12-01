<template>
  <router-link to="/devices" class="inline-flex items-center gap-1.5 text-[13px] text-ink-3 hover:text-ink mb-5"><ArrowLeft :size="14" aria-hidden="true" />{{ t('detail.back') }}</router-link>

  <StateBlock v-if="error?.status === 404" kind="empty" :message="t('detail.not_found')" />
  <StateBlock v-else-if="error && !dev" kind="error" :message="errorText(error)"><button class="btn" @click="load">{{ t('common.retry') }}</button></StateBlock>
  <StateBlock v-else-if="!dev" kind="loading" :message="t('common.loading')" />

  <template v-else>
    <header class="flex flex-col md:flex-row md:items-start gap-x-5 gap-y-4 mb-7">
      <DeviceIcon :device="dev" :size="48" />
      <div class="min-w-0 flex-1">
        <h1 class="text-[24px] leading-tight font-semibold tracking-[-0.02em] break-words">{{ deviceName(dev) }}</h1>
        <div class="flex flex-wrap items-center gap-x-4 gap-y-1 mt-2 text-[13px] text-ink-2">
          <PresenceDot :presence="dev.presence" label />
          <span class="mono">{{ dev.ip }}</span>
          <span class="mono text-ink-3">{{ dev.mac }}</span>
          <span v-if="dev.is_random_mac" class="tag" :title="t('devices.random_mac_hint')"><Shuffle :size="12" aria-hidden="true" />{{ t('devices.random_mac') }}</span>
        </div>
      </div>
      <div class="flex flex-col gap-1.5 md:items-end">
        <div class="seg self-start md:self-auto max-w-full overflow-x-auto" role="radiogroup" :aria-label="t('devices.trust')">
          <button v-for="tr in ['pending', 'approved', 'suspicious']" :key="tr" role="radio" :aria-checked="dev.trust === tr"
            class="seg-btn !h-8 !px-3" :class="dev.trust === tr ? trustActive[tr] : ''" @click="setTrust(tr)">
            <component :is="trustIcon[tr]" :size="14" aria-hidden="true" />{{ t('trust.' + tr) }}
          </button>
        </div>
        <p class="text-[12px] text-ink-3 flex items-start gap-1.5 max-w-[46ch] md:text-right"><Info :size="13" class="shrink-0 mt-[2px]" aria-hidden="true" />{{ t('detail.trust_note') }}</p>
      </div>
    </header>

    <div class="grid gap-6 lg:grid-cols-[minmax(0,1fr)_340px] items-start">
      <div class="flex flex-col gap-6 min-w-0">
        <!-- Edit form -->
        <section class="panel">
          <div class="panel-h"><h2 class="panel-t">{{ t('detail.edit') }}</h2><span v-if="savedAt" class="text-[12.5px] text-ok inline-flex items-center gap-1" role="status"><Check :size="14" aria-hidden="true" />{{ t('common.saved') }}</span></div>
          <form class="px-5 pb-5 grid sm:grid-cols-2 gap-x-4 gap-y-5" @submit.prevent="save">
            <div><label class="label" for="n">{{ t('devices.name') }}</label><input id="n" v-model="form.name" maxlength="64" class="input" :placeholder="dev.hostname || dev.vendor || ''" /></div>
            <div><label class="label" for="o">{{ t('devices.owner') }}</label><input id="o" v-model="form.owner" maxlength="64" class="input" /></div>
            <div>
              <label class="label" for="c">{{ t('devices.category') }}</label>
              <select id="c" v-model="form.category" class="input"><option v-for="c in categories" :key="c" :value="c">{{ t('cat.' + c) }}</option></select>
            </div>
            <div>
              <label class="label" for="nt">{{ t('detail.notify') }}</label>
              <select id="nt" v-model="form.notify" class="input">
                <option value="default">{{ t('detail.notify_default') }}</option><option value="all">{{ t('detail.notify_all') }}</option><option value="none">{{ t('detail.notify_none') }}</option>
              </select>
            </div>
            <div class="sm:col-span-2">
              <span class="label" id="icon-label">{{ t('devices.icon') }}</span>
              <div class="flex flex-wrap gap-1" role="radiogroup" aria-labelledby="icon-label">
                <button type="button" role="radio" :aria-checked="form.icon === 'auto'" class="icon-opt !w-auto px-2.5 text-[12.5px] font-medium" @click="form.icon = 'auto'">Auto</button>
                <button v-for="(ic, key) in CATEGORY_ICONS" :key="key" type="button" role="radio" :aria-checked="form.icon === key" :title="t('cat.' + key)" :aria-label="t('cat.' + key)"
                  class="icon-opt" @click="form.icon = key"><component :is="ic" :size="16" :stroke-width="1.75" aria-hidden="true" /></button>
              </div>
            </div>
            <div class="sm:col-span-2"><label class="label" for="nn">{{ t('devices.notes') }}</label><textarea id="nn" v-model="form.notes" rows="3" maxlength="2000" class="input"></textarea></div>
            <p v-if="saveError" class="sm:col-span-2 notice notice-bad" role="alert">{{ saveError }}</p>
            <div class="sm:col-span-2 flex items-center gap-2 pt-1">
              <button class="btn btn-primary" :disabled="busy || !dirty">{{ t('common.save') }}</button>
              <button type="button" class="btn btn-ghost !text-bad ml-auto" @click="remove"><Trash2 :size="14" aria-hidden="true" />{{ t('common.delete') }}</button>
            </div>
          </form>
        </section>

        <section class="panel">
          <div class="panel-h"><h2 class="panel-t">{{ t('detail.timeline') }}</h2></div>
          <ul v-if="dev.events.length" class="max-h-[460px] overflow-y-auto divide-y divide-[var(--border)] border-t border-line"><EventItem v-for="e in dev.events" :key="e.id" :event="e" /></ul>
          <StateBlock v-else kind="empty" :message="t('common.empty')" />
        </section>
      </div>

      <div class="flex flex-col gap-6 min-w-0">
        <!-- Identity -->
        <section class="panel">
          <div class="panel-h"><h2 class="panel-t">{{ t('detail.info') }}</h2></div>
          <dl class="px-5 pb-3 text-[13px]">
            <div class="dl-row"><dt>{{ t('devices.mac') }}</dt><dd class="mono">{{ dev.mac }}</dd></div>
            <div v-if="dev.is_random_mac" class="notice notice-warn !text-[12.5px] my-2"><Shuffle :size="14" class="shrink-0 mt-0.5" aria-hidden="true" />{{ t('devices.random_mac_hint') }}</div>
            <div class="dl-row"><dt>{{ t('devices.hostname') }}</dt><dd class="break-all">{{ dev.hostname || '—' }}<span v-if="dev.hostname_source" class="text-ink-3"> · {{ t('names.' + dev.hostname_source) }}</span></dd></div>
            <div class="dl-row"><dt>{{ t('devices.vendor') }}</dt><dd>{{ dev.vendor || '—' }}</dd></div>
            <div class="dl-row"><dt>{{ t('devices.ip') }}</dt><dd class="mono">{{ dev.ip }}</dd></div>
            <div class="dl-row"><dt>{{ t('devices.first_seen') }}</dt><dd>{{ fmtDate(dev.first_seen) }}</dd></div>
            <div class="dl-row"><dt>{{ t('devices.last_seen') }}</dt><dd><span :title="fmtDate(dev.last_seen)">{{ fmtRelative(dev.last_seen) }}</span></dd></div>
            <div class="dl-row"><dt>ID</dt><dd class="mono">#{{ dev.id }}</dd></div>
          </dl>
        </section>

        <section class="panel">
          <div class="panel-h"><h2 class="panel-t">{{ t('detail.names') }}</h2></div>
          <ul v-if="dev.hostnames?.length" class="px-5 pb-4 text-[13px]">
            <li v-for="h in dev.hostnames" :key="h.source" class="py-2.5 border-t border-line first:border-t-0 first:pt-0">
              <div class="flex items-baseline justify-between gap-3">
                <span class="break-all" :class="h.name === dev.hostname ? 'font-medium' : ''">{{ h.name }}</span>
                <span class="tag shrink-0">{{ t('names.' + h.source) }}</span>
              </div>
              <div class="text-[12px] text-ink-3 mt-0.5" :title="fmtDate(h.last_seen)">{{ t('detail.names_seen', { when: fmtRelative(h.last_seen) }) }}</div>
            </li>
          </ul>
          <p v-else class="px-5 pb-4 text-[12.5px] text-ink-3">{{ t('detail.names_none') }}</p>
        </section>

        <section class="panel">
          <div class="panel-h"><h2 class="panel-t">{{ t('detail.ip_history') }}</h2></div>
          <ol class="px-5 pb-4 text-[13px]">
            <li v-for="h in dev.ip_history" :key="h.ip" class="py-2.5 border-t border-line first:border-t-0 first:pt-0">
              <div class="mono">{{ h.ip }}</div>
              <div class="text-[12px] text-ink-3 mt-0.5">{{ fmtDate(h.first_seen) }} → {{ fmtRelative(h.last_seen) }}</div>
            </li>
          </ol>
        </section>
      </div>
    </div>
  </template>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowLeft, Trash2, Info, Shuffle, ShieldCheck, ShieldAlert, ShieldQuestion, Check } from 'lucide-vue-next'
import StateBlock from '../components/StateBlock.vue'
import DeviceIcon from '../components/DeviceIcon.vue'
import PresenceDot from '../components/PresenceDot.vue'
import EventItem from '../components/EventItem.vue'
import { api } from '../lib/api'
import { t } from '../lib/i18n'
import { deviceName, errorText, fmtDate, fmtRelative } from '../lib/format'
import { CATEGORY_ICONS } from '../lib/icons'
import { loadMeta, refreshOverview } from '../lib/store'

const props = defineProps({ id: String })
const router = useRouter()
const dev = ref(null)
const error = ref(null)
const busy = ref(false)
const saveError = ref('')
const savedAt = ref(0)
const categories = ref(Object.keys(CATEGORY_ICONS))
loadMeta().then((m) => (categories.value = m.categories)).catch(() => {})
const FIELDS = ['name', 'owner', 'category', 'icon', 'notes', 'notify']
const form = reactive({})
const trustIcon = { pending: ShieldQuestion, approved: ShieldCheck, suspicious: ShieldAlert }
const trustActive = { pending: '!text-warn', approved: '!text-ok', suspicious: '!text-bad' }

function fill(d) { for (const k of FIELDS) form[k] = d[k] ?? '' }
const dirty = computed(() => dev.value && FIELDS.some((k) => (dev.value[k] ?? '') !== form[k]))

async function load() {
  try { dev.value = await api(`/devices/${props.id}`); fill(dev.value); error.value = null } catch (e) { error.value = e }
}
load()

async function save() {
  busy.value = true; saveError.value = ''
  try {
    const body = {}
    for (const k of FIELDS) if ((dev.value[k] ?? '') !== form[k]) body[k] = form[k]
    await api(`/devices/${props.id}`, { method: 'PATCH', body })
    await load()
    savedAt.value = Date.now(); setTimeout(() => (savedAt.value = 0), 2500)
  } catch (e) { saveError.value = errorText(e) } finally { busy.value = false }
}

async function setTrust(tr) {
  if (dev.value.trust === tr) return
  await api(`/devices/${props.id}`, { method: 'PATCH', body: { trust: tr } })
  await load(); refreshOverview()
}

async function remove() {
  if (!confirm(t('detail.delete_confirm'))) return
  await api(`/devices/${props.id}`, { method: 'DELETE' })
  refreshOverview()
  router.replace('/devices')
}
</script>
