<template>
  <!-- Ficha: what this device is (first), what you can change, when it was here, and the technical clues last. -->
  <StateBlock v-if="error?.status === 404" kind="empty" :message="t('detail.not_found')" />
  <StateBlock v-else-if="error && !dev" kind="error" :message="errorText(error)"><button class="btn" @click="load">{{ t('common.retry') }}</button></StateBlock>
  <StateBlock v-else-if="!dev" kind="loading" :message="t('common.loading')" />

  <template v-else>
    <router-link to="/devices" class="inline-flex items-center gap-1.5 text-[13px] text-ink-3 hover:text-ink mb-4"><ArrowLeft :size="14" aria-hidden="true" />{{ t('nav.devices') }}</router-link>
    <header class="flex flex-col md:flex-row md:items-start gap-x-5 gap-y-4 mb-8">
      <DeviceIcon :device="dev" :size="48" />
      <div class="min-w-0 flex-1">
        <h1 class="t-page break-words">{{ deviceName(dev) }}</h1>
        <div class="flex flex-wrap items-center gap-x-4 gap-y-1 mt-1.5 text-[13.5px] text-ink-2">
          <PresenceDot :presence="dev.presence" label />
          <span class="text-ink-3">{{ t('cat.' + dev.category) }}<template v-if="dev.model"> · {{ dev.model }}</template></span>
        </div>
      </div>
      <div class="flex flex-col gap-1.5 md:items-end">
        <span class="t-label" id="trust-label">{{ t('detail.trust_q') }}</span>
        <div class="seg self-start md:self-auto max-w-full overflow-x-auto" role="radiogroup" aria-labelledby="trust-label">
          <button v-for="tr in ['pending', 'approved', 'suspicious']" :key="tr" role="radio" :aria-checked="dev.trust === tr"
            class="seg-btn !h-8 !px-3" :class="dev.trust === tr ? trustActive[tr] : ''" @click="setTrust(tr)">
            <StatusGlyph v-if="dev.trust === tr" :tone="trustTone[tr]" />{{ t('trust.' + tr) }}
          </button>
        </div>
        <p class="text-[12px] text-ink-3 max-w-[44ch] md:text-right">{{ t('detail.trust_note') }}</p>
      </div>
    </header>

    <div class="flex flex-col gap-3 mb-6 empty:hidden">
      <p v-if="mergeMsg" class="notice" :class="mergeMsg.ok ? 'notice-ok' : 'notice-bad'" role="status">{{ mergeMsg.text }}</p>
      <DuplicateNotice v-for="c in dev.duplicates" :key="c.id" :device="dev" :candidate="c" @merged="onMerged" @error="(m) => (mergeMsg = { ok: false, text: m })" />
    </div>

    <div class="grid gap-6 lg:grid-cols-[minmax(0,1fr)_340px] items-start">
      <div class="flex flex-col gap-6 min-w-0">
        <!-- 1. What FNM knows: each fact once. -->
        <section class="panel" aria-labelledby="h-info">
          <div class="panel-h"><h2 id="h-info" class="panel-t">{{ t('detail.info') }}</h2></div>
          <dl class="px-5 pb-5 grid grid-cols-1 sm:grid-cols-2 gap-x-8 gap-y-4 text-[14px]">
            <div class="min-w-0"><dt class="t-label">{{ t('devices.vendor') }}</dt><dd class="mt-0.5 break-words" :title="dev.vendor || ''">{{ shortBrand(dev.vendor) || dev.vendor || '—' }}<span v-if="dev.manufacturer && dev.manufacturer !== dev.vendor" class="block text-[12.5px] text-ink-3">{{ t('ident.manufacturer') }}: {{ dev.manufacturer }}</span></dd></div>
            <div class="min-w-0"><dt class="t-label">{{ t('ident.model') }}</dt><dd class="mt-0.5 break-words">{{ dev.model || '—' }}</dd></div>
            <div class="min-w-0"><dt class="t-label">{{ t('devices.category') }}</dt><dd class="mt-0.5">{{ t('cat.' + dev.category) }}<span v-if="isAuto" class="text-ink-3" :title="t('ident.auto_title') + ' · ' + autoReason(dev.category_reason)"> · {{ t('ident.auto') }}</span></dd></div>
            <div v-if="dev.os" class="min-w-0"><dt class="t-label">{{ t('ident.os') }}</dt><dd class="mt-0.5" :title="t('ident.os_hint')">{{ dev.os }}</dd></div>
            <div v-if="dev.web_port" class="min-w-0"><dt class="t-label">{{ t('ident.web') }}</dt><dd class="mt-0.5 min-w-0"><a :href="webUrl" target="_blank" rel="noopener noreferrer" class="link break-words">{{ dev.web_title || webUrl }}</a><span v-if="dev.web_server" class="block text-[12.5px] text-ink-3 break-all">{{ dev.web_server }}</span></dd></div>
            <div class="min-w-0"><dt class="t-label">{{ t('devices.first_seen') }}</dt><dd class="mt-0.5">{{ fmtDate(dev.first_seen) }}</dd></div>
            <div class="min-w-0"><dt class="t-label">{{ t('devices.last_seen') }}</dt><dd class="mt-0.5" :title="fmtDate(dev.last_seen)">{{ fmtRelative(dev.last_seen) }}</dd></div>
            <div v-if="dev.owner" class="min-w-0"><dt class="t-label">{{ t('devices.owner') }}</dt><dd class="mt-0.5 break-words">{{ dev.owner }}</dd></div>
            <div v-if="dev.notes" class="min-w-0 sm:col-span-2"><dt class="t-label">{{ t('devices.notes') }}</dt><dd class="mt-0.5 whitespace-pre-line break-words text-ink-2">{{ dev.notes }}</dd></div>
          </dl>
          <p v-if="dev.is_random_mac" class="mx-5 mb-5 notice notice-info !text-[12.5px]">{{ t('devices.random_mac_hint') }}</p>
        </section>

        <!-- 2. What you can change. -->
        <section class="panel" aria-labelledby="h-edit">
          <div class="panel-h">
            <div><h2 id="h-edit" class="panel-t">{{ t('detail.edit') }}</h2><p class="panel-sub">{{ t('detail.edit_sub') }}</p></div>
            <span v-if="savedAt" class="text-[12.5px] text-ok" role="status">{{ t('common.saved') }}</span>
          </div>
          <form class="px-5 pb-5 grid sm:grid-cols-2 gap-x-4 gap-y-5" @submit.prevent="save">
            <div><label class="label" for="n">{{ t('devices.name') }}</label><input id="n" v-model="form.name" maxlength="64" class="input" :placeholder="dev.hostname || dev.vendor || ''" /></div>
            <div><label class="label" for="o">{{ t('devices.owner') }}</label><input id="o" v-model="form.owner" maxlength="64" class="input" /></div>
            <div>
              <label class="label" for="c">{{ t('devices.category') }}</label>
              <select id="c" v-model="form.category" class="input" :aria-describedby="isAuto ? 'c-auto' : undefined"><option v-for="c in categories" :key="c" :value="c">{{ t('cat.' + c) }}</option></select>
              <p v-if="isAuto" id="c-auto" class="hint">{{ t('ident.auto_hint', { reason: autoReason(dev.category_reason) }) }}</p>
            </div>
            <div>
              <span class="label" id="icon-label">{{ t('devices.icon') }}</span>
              <div class="flex items-center gap-2">
                <DeviceIcon :device="{ ...dev, icon: form.icon, category: form.category }" :size="36" />
                <button type="button" class="btn btn-sm" :aria-expanded="iconsOpen" aria-controls="icon-picker" @click="iconsOpen = !iconsOpen">{{ iconsOpen ? t('detail.icon_close') : t('detail.icon_change') }}</button>
                <span class="t-meta">{{ form.icon === 'auto' ? t('detail.icon_auto') : t('cat.' + form.icon) }}</span>
              </div>
            </div>
            <div v-if="iconsOpen" id="icon-picker" class="sm:col-span-2 -mt-2 rounded-lg border border-line bg-surface-2 p-2">
              <div class="flex flex-wrap gap-1" role="radiogroup" aria-labelledby="icon-label">
                <button type="button" role="radio" :aria-checked="form.icon === 'auto'" class="icon-opt !w-auto px-2.5 text-[12.5px] font-medium" @click="form.icon = 'auto'">Auto</button>
                <button v-for="(ic, key) in CATEGORY_ICONS" :key="key" type="button" role="radio" :aria-checked="form.icon === key" :title="t('cat.' + key)" :aria-label="t('cat.' + key)"
                  class="icon-opt" @click="form.icon = key"><component :is="ic" :size="16" :stroke-width="1.75" aria-hidden="true" /></button>
              </div>
            </div>
            <details class="sm:col-span-2 group" :open="moreOpen" @toggle="moreOpen = $event.target.open">
              <summary class="link text-[13.5px] w-fit cursor-pointer">{{ t('detail.more') }}</summary>
              <div class="grid sm:grid-cols-2 gap-x-4 gap-y-5 mt-4">
            <div>
              <label class="label" for="nt">{{ t('detail.notify') }}</label>
              <select id="nt" v-model="form.notify" class="input">
                <option value="default">{{ t('detail.notify_default') }}</option><option value="all">{{ t('detail.notify_all') }}</option><option value="none">{{ t('detail.notify_none') }}</option>
              </select>
            </div>
            <div>
              <label class="label" for="ha">{{ t('detail.ha_publish') }}</label>
              <select id="ha" v-model="form.ha_publish" class="input">
                <option value="default">{{ t('detail.ha_default') }}</option><option value="yes">{{ t('detail.ha_yes') }}</option><option value="no">{{ t('detail.ha_no') }}</option>
              </select>
            </div>
            <div class="sm:col-span-2"><label class="label" for="nn">{{ t('devices.notes') }}</label><textarea id="nn" v-model="form.notes" rows="3" maxlength="2000" class="input"></textarea></div>
            <div class="sm:col-span-2 flex flex-wrap gap-2">
              <button type="button" class="btn btn-sm" :aria-expanded="mergeOpen" @click="openMerge">{{ t('dup.merge_into') }}</button>
              <button type="button" class="btn btn-sm !text-bad" @click="remove">{{ t('common.delete') }}</button>
            </div>
              </div>
            </details>
            <p v-if="saveError" class="sm:col-span-2 notice notice-bad" role="alert">{{ saveError }}</p>
            <div class="sm:col-span-2 flex flex-wrap items-center gap-2 pt-1">
              <button class="btn btn-primary" :disabled="busy || !dirty">{{ t('common.save') }}</button>
            </div>
          </form>
          <form v-if="mergeOpen" class="px-5 py-4 border-t border-line flex flex-col gap-3" @submit.prevent="mergeInto">
            <p class="text-[13px] text-ink-2 max-w-[62ch]">{{ t('dup.manual_hint') }}</p>
            <div class="flex flex-col sm:flex-row gap-2 sm:items-end">
              <div class="flex-1 min-w-0">
                <label class="label" for="mt">{{ t('dup.merge_pick') }}</label>
                <select id="mt" v-model="mergeTarget" class="input">
                  <option v-for="o in mergeOptions" :key="o.id" :value="o.id">{{ deviceName(o) }} · {{ o.ip || o.mac }}</option>
                </select>
              </div>
              <div class="flex gap-2">
                <button class="btn btn-primary" :disabled="!mergeTarget || busy">{{ t('dup.merge_go') }}</button>
                <button type="button" class="btn" @click="mergeOpen = false">{{ t('dup.cancel') }}</button>
              </div>
            </div>
          </form>
        </section>

        <!-- 3. When it was here. -->
        <ConnectionHistory :device-id="dev.id" :last-seen="dev.last_seen" />

        <section class="panel" aria-labelledby="h-timeline">
          <div class="panel-h"><h2 id="h-timeline" class="panel-t">{{ t('detail.timeline') }}</h2></div>
          <ul v-if="dev.events.length" class="max-h-[460px] overflow-y-auto divide-y divide-[var(--border)] border-t border-line"><EventItem v-for="e in collapse(dev.events)" :key="e.id" :event="e" hide-device /></ul>
          <StateBlock v-else kind="empty" :message="t('common.empty')" />
        </section>
      </div>

      <!-- 4. Technical clues: what the device itself announced. One card, quiet sub-headings. -->
      <section class="panel min-w-0" aria-labelledby="h-clues">
        <div class="panel-h"><div><h2 id="h-clues" class="panel-t">{{ t('detail.clues') }}</h2><p class="panel-sub">{{ t('detail.clues_sub') }}</p></div></div>
        <div class="px-5 pb-5 flex flex-col gap-5 text-[13px]">
          <div>
            <h3 class="t-label mb-1.5">{{ t('detail.addresses') }}</h3>
            <dl>
              <div class="dl-row"><dt>{{ t('devices.ip') }}</dt><dd class="mono">{{ dev.ip || '—' }}</dd></div>
              <div class="dl-row"><dt>{{ t('devices.mac') }}</dt><dd><span class="mono">{{ dev.mac }}</span><span v-if="dev.is_random_mac" class="tag ml-2" :title="t('devices.random_mac_hint')">{{ t('devices.random_mac') }}</span></dd></div>
              <div v-if="dev.hostname" class="dl-row"><dt>{{ t('devices.hostname') }}</dt><dd class="break-all">{{ dev.hostname }}<span v-if="dev.hostname_source" class="text-ink-3"> · {{ t('names.' + dev.hostname_source) }}</span></dd></div>
              <div v-if="dev.vendor" class="dl-row"><dt>{{ t('devices.vendor') }}</dt><dd class="break-words">{{ dev.vendor }}</dd></div>
            </dl>
          </div>
          <div>
            <h3 class="t-label mb-1.5">{{ t('ident.services') }}</h3>
            <ul v-if="dev.services?.length">
              <li v-for="sv in dev.services" :key="sv.source + sv.type" class="py-2 border-t border-line first:border-t-0 first:pt-0">
                <div class="flex items-baseline justify-between gap-3"><span class="font-medium break-words">{{ serviceLabel(sv) }}</span><span class="tag shrink-0">{{ t('ident.src_' + sv.source) }}</span></div>
                <div class="text-[12px] text-ink-3 mt-0.5 break-all"><span v-if="sv.name">{{ sv.name }} · </span><span class="mono">{{ sv.type }}</span></div>
              </li>
            </ul>
            <p v-else class="text-ink-3">{{ t('ident.services_none') }}</p>
          </div>

          <div>
            <h3 class="t-label mb-1.5">{{ t('detail.names') }}</h3>
            <ul v-if="dev.hostnames?.length">
              <li v-for="h in dev.hostnames" :key="h.source" class="py-2 border-t border-line first:border-t-0 first:pt-0">
                <div class="flex items-baseline justify-between gap-3"><span class="break-all" :class="h.name === dev.hostname ? 'font-medium' : ''">{{ h.name }}</span><span class="tag shrink-0">{{ t('names.' + h.source) }}</span></div>
                <div class="text-[12px] text-ink-3 mt-0.5" :title="fmtDate(h.last_seen)">{{ t('detail.names_seen', { when: fmtRelative(h.last_seen) }) }}</div>
              </li>
            </ul>
            <p v-else class="text-ink-3">{{ t('detail.names_none') }}</p>
          </div>

          <div v-if="dev.router">
            <h3 class="t-label mb-1.5">{{ t('ident.router') }}</h3>
            <dl>
              <div v-if="dev.router.label" class="dl-row"><dt>{{ t('ident.router_label') }}</dt><dd class="break-all">{{ dev.router.label }}</dd></div>
              <div v-if="dev.router.hostname" class="dl-row"><dt>{{ t('ident.dhcp_name') }}</dt><dd class="break-all">{{ dev.router.hostname }}</dd></div>
              <div v-if="dev.router.interface" class="dl-row"><dt>{{ t('identify.clue_connection') }}</dt><dd>{{ t('identify.conn_' + dev.router.interface) }}<span v-if="dev.router.ssid"> · {{ dev.router.ssid }}</span></dd></div>
              <div class="dl-row"><dt>{{ t('ident.dhcp_heard') }}</dt><dd :title="fmtDate(dev.router.last_seen)">{{ fmtRelative(dev.router.last_seen) }}</dd></div>
            </dl>
          </div>

          <div v-if="dev.dhcp">
            <h3 class="t-label mb-1.5">{{ t('ident.dhcp') }}</h3>
            <dl>
              <div v-if="dev.dhcp.hostname" class="dl-row"><dt>{{ t('ident.dhcp_name') }}</dt><dd class="break-all">{{ dev.dhcp.hostname }}</dd></div>
              <div v-if="dev.dhcp.os" class="dl-row"><dt>{{ t('ident.os') }}</dt><dd>{{ dev.dhcp.os }}</dd></div>
              <div v-if="dev.dhcp.vendor_class" class="dl-row"><dt>{{ t('ident.dhcp_client') }}</dt><dd class="mono text-[12px] break-all">{{ dev.dhcp.vendor_class }}</dd></div>
              <div v-if="dev.dhcp.fingerprint" class="dl-row"><dt>{{ t('ident.dhcp_fp') }}</dt><dd class="mono text-[12px] break-all">{{ dev.dhcp.fingerprint }}</dd></div>
              <div class="dl-row"><dt>{{ t('ident.dhcp_heard') }}</dt><dd :title="fmtDate(dev.dhcp.last_seen)">{{ fmtRelative(dev.dhcp.last_seen) }}</dd></div>
            </dl>
          </div>

          <div>
            <h3 class="t-label mb-1.5">{{ t('detail.ip_history') }}</h3>
            <ol>
              <li v-for="h in dev.ip_history" :key="h.ip" class="py-2 border-t border-line first:border-t-0 first:pt-0">
                <div class="mono">{{ h.ip }}</div>
                <div class="text-[12px] text-ink-3 mt-0.5">{{ fmtDate(h.first_seen) }} → {{ fmtRelative(h.last_seen) }}</div>
              </li>
            </ol>
          </div>

          <div v-if="dev.macs?.length">
            <h3 class="t-label mb-1.5">{{ t('ident.other_macs') }}</h3>
            <ul>
              <li v-for="m in dev.macs" :key="m.mac" class="py-2 border-t border-line first:border-t-0 first:pt-0 flex items-baseline justify-between gap-3"><span class="mono">{{ m.mac }}</span><span class="text-[12px] text-ink-3" :title="fmtDate(m.last_seen)">{{ fmtRelative(m.last_seen) }}</span></li>
            </ul>
          </div>

          <p class="text-[12px] text-ink-3 border-t border-line pt-3">ID <span class="mono">#{{ dev.id }}</span></p>
        </div>
      </section>
    </div>
  </template>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowLeft } from 'lucide-vue-next'
import StatusGlyph from '../components/StatusGlyph.vue'
import StateBlock from '../components/StateBlock.vue'
import DuplicateNotice from '../components/DuplicateNotice.vue'
import DeviceIcon from '../components/DeviceIcon.vue'
import PresenceDot from '../components/PresenceDot.vue'
import EventItem from '../components/EventItem.vue'
import ConnectionHistory from '../components/ConnectionHistory.vue'
import { api } from '../lib/api'
import { t } from '../lib/i18n'
import { autoReason, deviceLabel as label, deviceName, errorText, fmtDate, fmtRelative, serviceLabel } from '../lib/format'
import { CATEGORY_ICONS } from '../lib/icons'
import { shortBrand } from '../lib/brands'
import { collapse } from '../lib/events'
import { loadMeta, refreshOverview } from '../lib/store'

const props = defineProps({ id: String })
const router = useRouter()
const dev = ref(null)
const webUrl = computed(() => {
  const d = dev.value
  if (!d?.web_port || !d.ip) return ''
  const https = d.web_port === 443 || d.web_port === 8443
  const std = (https && d.web_port === 443) || (!https && d.web_port === 80)
  return `${https ? 'https' : 'http'}://${d.ip}${std ? '' : ':' + d.web_port}/`
})
const error = ref(null)
const busy = ref(false)
const saveError = ref('')
const savedAt = ref(0)
const categories = ref(Object.keys(CATEGORY_ICONS))
loadMeta().then((m) => (categories.value = m.categories)).catch(() => {})
const FIELDS = ['name', 'owner', 'category', 'icon', 'notes', 'notify', 'ha_publish']
const HA = { null: 'default', 1: 'yes', 0: 'no' }
const form = reactive({})
const trustTone = { pending: 'warn', approved: 'ok', suspicious: 'bad' }
const iconsOpen = ref(false)
const moreOpen = ref(false)
const trustActive = { pending: '!text-warn', approved: '!text-ok', suspicious: '!text-bad' }

// ha_publish is null/1/0 in the API's device and default/yes/no in the form.
const current = (d, k) => (k === 'ha_publish' ? HA[d.ha_publish ?? null] : d[k] ?? '')
function fill(d) { for (const k of FIELDS) form[k] = current(d, k) }
const dirty = computed(() => dev.value && FIELDS.some((k) => current(dev.value, k) !== form[k]))
const isAuto = computed(() => dev.value?.category_source === 'auto' && dev.value.category !== 'unknown')

const mergeMsg = ref(null)
const mergeOpen = ref(false)
const mergeOptions = ref([])
const mergeTarget = ref(null)
async function openMerge() {
  mergeOpen.value = !mergeOpen.value
  if (!mergeOpen.value) return
  const r = await api('/devices', { query: { sort: 'name', order: 'asc', limit: 1000 } })
  mergeOptions.value = r.items.filter((d) => d.id !== dev.value.id)
  mergeTarget.value = dev.value.duplicates?.[0]?.id ?? null
}
async function mergeInto() {
  const target = mergeOptions.value.find((d) => d.id === mergeTarget.value)
  if (!target || !confirm(t('dup.confirm', { source: label(dev.value), target: label(target) }))) return
  busy.value = true
  try {
    await api(`/devices/${target.id}/merge`, { method: 'POST', body: { source_id: dev.value.id } })
    onMerged(target.id)
  } catch (e) { mergeMsg.value = { ok: false, text: errorText(e) } } finally { busy.value = false }
}
function onMerged(targetId) {
  mergeOpen.value = false
  mergeMsg.value = { ok: true, text: t('dup.merged') }
  refreshOverview()
  if (String(targetId) !== String(props.id)) router.replace(`/devices/${targetId}`)
  else load()
}

async function load() {
  try { dev.value = await api(`/devices/${props.id}`); fill(dev.value); error.value = null } catch (e) { error.value = e }
}
load()
watch(() => props.id, () => { dev.value = null; load() })   // after a merge into another device

async function save() {
  busy.value = true; saveError.value = ''
  try {
    const body = {}
    for (const k of FIELDS) if (current(dev.value, k) !== form[k]) body[k] = form[k]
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
