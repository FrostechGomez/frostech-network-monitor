<template>
  <SectionBlock :title="t('changes.title')">
    <template #description><span :title="fmtDate(data?.since)">{{ data ? t('changes.since', { when: fmtRelative(data.since) }) : '' }}<template v-if="data?.total"> · {{ data.total === 1 ? t('changes.total_one') : t('changes.total', { n: data.total }) }}</template></span></template>
    <template v-if="data?.total" #actions>
      <button class="btn btn-sm" :disabled="busy" @click="ack">{{ t('changes.ack') }}</button>
    </template>

    <div v-if="!data" class="panel px-5 py-4 t-meta">{{ t('common.loading') }}</div>
    <div v-else-if="!data.total" class="panel px-5 py-4 flex items-center gap-2.5 text-[14px] text-ink-2">
      <StatusGlyph tone="ok" />{{ t('changes.none') }}
    </div>
    <template v-else>
      <div v-if="data.truncated" class="notice notice-warn">
        <Info :size="16" class="shrink-0 mt-[1px]" aria-hidden="true" /><span>{{ t('changes.truncated') }}</span>
      </div>
      <div class="rows">
        <div v-for="g in visibleGroups" :key="g.key" :id="'chg-' + g.key" class="row pb-1">
          <h3 class="group-h">{{ t('changes.' + g.key) }} <span class="num font-normal">· {{ g.count }}</span></h3>
          <ul>
            <li v-for="item in shown(g)" :key="item.device_id ?? (item.mac + item.ts)">
              <component :is="item.device_id ? 'router-link' : 'div'" :to="item.device_id ? `/devices/${item.device_id}` : undefined"
                         class="row-in !py-2.5" :class="item.device_id ? 'group hover:bg-surface-2' : ''">
                <StatusGlyph :tone="g.tone" />
                <span class="min-w-0 flex-1">
                  <span class="row-t group-hover:text-accent">{{ deviceName(item) }}</span>
                  <span class="row-d">
                    <template v-if="g.key === 'ip_changed'"><span class="mono">{{ item.old_ip }}</span> → <span class="mono text-ink-2">{{ item.ip }}</span><span v-if="item.changes > 1"> · {{ t('changes.times', { n: item.changes }) }}</span></template>
                    <template v-else-if="g.key === 'reclassified'">
                      <span v-for="(c, f, i) in item.fields" :key="f"><span v-if="i"> · </span>{{ fieldLabel(f, c.from) }} → <span class="text-ink-2">{{ fieldLabel(f, c.to) }}</span></span>
                    </template>
                    <template v-else-if="item.deleted">{{ t('changes.deleted') }}</template>
                    <template v-else>{{ brandNote(item) }}</template>
                  </span>
                </span>
                <span v-if="g.key === 'new' && item.trust" class="hidden sm:block"><TrustBadge :trust="item.trust" /></span>
                <span class="row-w" :title="fmtDate(item.ts)">{{ fmtRelative(item.ts) }}</span>
              </component>
            </li>
          </ul>
          <button v-if="g.items.length > LIMIT" class="link text-[13px] px-4 sm:px-5 pb-2 pt-1" @click="toggle(g.key)">
            {{ open[g.key] ? t('changes.less') : t('changes.more', { n: g.items.length - LIMIT }) }}
          </button>
          <p v-if="open[g.key] && g.count > g.items.length" class="px-4 sm:px-5 pb-3 text-[12.5px] text-ink-3">
            {{ t('changes.capped', { n: g.items.length, total: g.count }) }} <router-link to="/activity" class="link">{{ t('common.view_all') }}</router-link>
          </p>
        </div>
      </div>
    </template>
  </SectionBlock>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { Info } from 'lucide-vue-next'
import SectionBlock from './SectionBlock.vue'
import StatusGlyph from './StatusGlyph.vue'
import TrustBadge from './TrustBadge.vue'
import { api } from '../lib/api'
import { t } from '../lib/i18n'
import { deviceName, fmtDate, fmtRelative } from '../lib/format'
import { shortBrand } from '../lib/brands'
// The maker, when the name does not already say it. Addresses live in the device's technical details.
const brandNote = (item) => { const b = shortBrand(item.vendor); return b && !deviceName(item).includes(b) ? b : '' }
import { usePoll } from '../lib/poll'

const LIMIT = 4
const data = ref(null)
const busy = ref(false)
const open = reactive({})

// Each group's glyph matches the event it summarises (see EventItem).
const META = {
  new: { tone: 'warn' },
  gone: { tone: 'mute' },
  ip_changed: { tone: 'warn' },
  reclassified: { tone: 'accent' },
}
const groups = computed(() => Object.entries(META).map(([key, m]) => ({ key, ...m, ...(data.value?.[key] || { count: 0, items: [] }) })))
const visibleGroups = computed(() => groups.value.filter((g) => g.count))

const shown = (g) => (open[g.key] ? g.items : g.items.slice(0, LIMIT))
const toggle = (k) => { open[k] = !open[k] }
const fieldLabel = (field, v) => (v == null ? '—' : t((field === 'trust' ? 'trust.' : 'cat.') + v))

async function load() {
  try { data.value = await api('/changes') } catch { /* keep previous */ }
}
async function ack() {
  busy.value = true
  try { await api('/changes/ack', { method: 'POST' }); await load() } finally { busy.value = false }
}
usePoll(load, 60000)
</script>
