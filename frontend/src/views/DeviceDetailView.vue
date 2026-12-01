<template>
  <router-link to="/devices" class="inline-flex items-center gap-1.5 text-[12.5px] text-ink-3 hover:text-ink mb-4"><ArrowLeft :size="14" aria-hidden="true" />{{ t('detail.back') }}</router-link>

  <StateBlock v-if="error?.status === 404" kind="empty" :message="t('detail.not_found')" />
  <StateBlock v-else-if="error && !dev" kind="error" :message="errorText(error)"><button class="btn" @click="load">{{ t('common.retry') }}</button></StateBlock>
  <StateBlock v-else-if="!dev" kind="loading" :message="t('common.loading')" />

  <template v-else>
    <div class="flex flex-col md:flex-row md:items-center gap-4 mb-6">
      <DeviceIcon :device="dev" :size="52" />
      <div class="min-w-0 flex-1">
        <h1 class="text-[22px] font-semibold tracking-tight truncate">{{ deviceName(dev) }}</h1>
        <div class="flex flex-wrap items-center gap-x-3 gap-y-1 mt-1 text-[12.5px] text-ink-3">
          <PresenceDot :presence="dev.presence" label />
          <span class="mono">{{ dev.ip }}</span>
          <span class="mono">{{ dev.mac }}</span>
        </div>
      </div>
      <div class="flex rounded-lg border border-line p-0.5 bg-surface-2 self-start md:self-auto" role="radiogroup" :aria-label="t('devices.trust')">
        <button v-for="tr in ['pending', 'approved', 'suspicious']" :key="tr" role="radio" :aria-checked="dev.trust === tr"
          class="h-8 px-3 rounded-md text-[12.5px] font-medium inline-flex items-center gap-1.5"
          :class="dev.trust === tr ? trustActive[tr] : 'text-ink-3 hover:text-ink'" @click="setTrust(tr)">
          <component :is="trustIcon[tr]" :size="14" aria-hidden="true" />{{ t('trust.' + tr) }}
        </button>
      </div>
    </div>
    <p class="text-[12px] text-ink-3 -mt-3 mb-5 flex items-center gap-1.5"><Info :size="13" aria-hidden="true" />{{ t('detail.trust_note') }}</p>

    <div class="grid gap-4 lg:grid-cols-3">
      <!-- Edit form -->
      <section class="card lg:col-span-2">
        <div class="card-h"><h2 class="card-t">{{ t('detail.edit') }}</h2><span v-if="savedAt" class="text-[12px] text-ok" role="status">{{ t('common.saved') }}</span></div>
        <form class="px-4 pb-4 grid sm:grid-cols-2 gap-4" @submit.prevent="save">
          <div><label class="label" for="n">{{ t('devices.name') }}</label><input id="n" v-model="form.name" maxlength="64" class="input" :placeholder="dev.vendor || ''" /></div>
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
            <span class="label">{{ t('devices.icon') }}</span>
            <div class="flex flex-wrap gap-1.5" role="radiogroup" :aria-label="t('devices.icon')">
              <button type="button" role="radio" :aria-checked="form.icon === 'auto'" class="btn btn-sm" :class="form.icon === 'auto' ? '!border-accent !text-accent' : ''" @click="form.icon = 'auto'">Auto</button>
              <button v-for="(ic, key) in CATEGORY_ICONS" :key="key" type="button" role="radio" :aria-checked="form.icon === key" :title="t('cat.' + key)" :aria-label="t('cat.' + key)"
                class="btn btn-sm !px-2" :class="form.icon === key ? '!border-accent !text-accent' : ''" @click="form.icon = key"><component :is="ic" :size="15" /></button>
            </div>
          </div>
          <div class="sm:col-span-2"><label class="label" for="nn">{{ t('devices.notes') }}</label><textarea id="nn" v-model="form.notes" rows="3" maxlength="2000" class="input"></textarea></div>
          <p v-if="saveError" class="sm:col-span-2 text-[12.5px] text-bad" role="alert">{{ saveError }}</p>
          <div class="sm:col-span-2 flex items-center gap-2">
            <button class="btn btn-primary" :disabled="busy || !dirty">{{ t('common.save') }}</button>
            <button type="button" class="btn btn-danger ml-auto" @click="remove"><Trash2 :size="14" aria-hidden="true" />{{ t('common.delete') }}</button>
          </div>
        </form>
      </section>

      <!-- Identity -->
      <section class="card">
        <div class="card-h"><h2 class="card-t">{{ t('detail.info') }}</h2></div>
        <dl class="px-4 pb-4 space-y-3 text-[13px]">
          <div><dt class="eyebrow">{{ t('devices.mac') }}</dt><dd class="mono mt-0.5">{{ dev.mac }}</dd></div>
          <div v-if="dev.is_random_mac" class="rounded-lg bg-warn-soft text-warn p-2.5 text-[12px] flex gap-2"><Shuffle :size="14" class="shrink-0 mt-0.5" aria-hidden="true" />{{ t('devices.random_mac_hint') }}</div>
          <div><dt class="eyebrow">{{ t('devices.vendor') }}</dt><dd class="mt-0.5">{{ dev.vendor || '—' }}</dd></div>
          <div><dt class="eyebrow">{{ t('devices.ip') }}</dt><dd class="mono mt-0.5">{{ dev.ip }}</dd></div>
          <div><dt class="eyebrow">{{ t('devices.first_seen') }}</dt><dd class="mt-0.5">{{ fmtDate(dev.first_seen) }}</dd></div>
          <div><dt class="eyebrow">{{ t('devices.last_seen') }}</dt><dd class="mt-0.5">{{ fmtDate(dev.last_seen) }} <span class="text-ink-3">· {{ fmtRelative(dev.last_seen) }}</span></dd></div>
          <div><dt class="eyebrow">ID</dt><dd class="mono mt-0.5">#{{ dev.id }}</dd></div>
        </dl>
      </section>

      <section class="card">
        <div class="card-h"><h2 class="card-t">{{ t('detail.ip_history') }}</h2></div>
        <ul class="px-4 pb-4 space-y-2">
          <li v-for="h in dev.ip_history" :key="h.ip" class="flex items-center justify-between gap-3 text-[12.5px]">
            <span class="mono">{{ h.ip }}</span>
            <span class="text-ink-3 text-right">{{ fmtDate(h.first_seen) }} → {{ fmtRelative(h.last_seen) }}</span>
          </li>
        </ul>
      </section>

      <section class="card lg:col-span-2">
        <div class="card-h"><h2 class="card-t">{{ t('detail.timeline') }}</h2></div>
        <ul v-if="dev.events.length" class="pb-2 max-h-[420px] overflow-y-auto"><EventItem v-for="e in dev.events" :key="e.id" :event="e" /></ul>
        <StateBlock v-else kind="empty" :message="t('common.empty')" />
      </section>
    </div>
  </template>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowLeft, Trash2, Info, Shuffle, ShieldCheck, ShieldAlert, ShieldQuestion } from 'lucide-vue-next'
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
const trustActive = { pending: 'bg-warn-soft text-warn', approved: 'bg-ok-soft text-ok', suspicious: 'bg-bad-soft text-bad' }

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
