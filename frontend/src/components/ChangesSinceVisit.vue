<template>
  <section class="panel" :aria-label="t('changes.title')">
    <div class="panel-h flex-wrap">
      <div class="min-w-0">
        <h2 class="panel-t">{{ t('changes.title') }}</h2>
        <p class="panel-sub" :title="fmtDate(data?.since)">{{ data ? t('changes.since', { when: fmtRelative(data.since) }) : '' }}</p>
      </div>
      <button v-if="data?.total" class="btn btn-sm" :disabled="busy" @click="ack">
        <CheckCheck :size="15" aria-hidden="true" />{{ t('changes.ack') }}
      </button>
    </div>

    <p v-if="!data" class="px-5 pb-4 text-[13px] text-ink-3">{{ t('common.loading') }}</p>
    <div v-else-if="!data.total" class="px-5 pb-4 flex items-center gap-2 text-[13px] text-ink-2">
      <StatusGlyph tone="ok" />{{ t('changes.none') }}
    </div>
    <template v-else>
      <div v-if="data.truncated" class="notice notice-warn mx-5 mb-3">
        <Info :size="16" class="shrink-0 mt-[1px]" aria-hidden="true" /><span>{{ t('changes.truncated') }}</span>
      </div>
      <!-- Counts strip: each group has its own icon, so it never relies on colour alone. -->
      <ul class="grid grid-cols-2 sm:grid-cols-4 border-t border-line">
        <li v-for="g in groups" :key="g.key" class="border-line [&:nth-child(n+3)]:border-t sm:[&:nth-child(n+3)]:border-t-0 [&:nth-child(even)]:border-l sm:[&:not(:first-child)]:border-l">
          <a :href="'#chg-' + g.key" class="flex items-center gap-2 sm:gap-2.5 px-4 sm:px-5 py-3 hover:bg-surface-2" :class="g.count ? '' : 'pointer-events-none'" :aria-disabled="!g.count">
            <component :is="g.icon" :size="16" :class="g.count ? g.cls : 'text-ink-3'" aria-hidden="true" />
            <span class="flex-1 min-w-0 text-[12.5px] leading-tight text-ink-2">{{ t('changes.' + g.key) }}</span>
            <span class="num text-[18px] font-medium" :class="g.count ? 'text-ink' : 'text-ink-3'">{{ g.count }}</span>
          </a>
        </li>
      </ul>
      <div class="grid lg:grid-cols-2 border-t border-line">
        <div v-for="(g, gi) in visibleGroups" :key="g.key" :id="'chg-' + g.key" class="min-w-0 border-line"
             :class="[gi > 0 ? 'border-t' : '', gi === 1 ? 'lg:border-t-0 lg:border-l' : '', gi > 1 ? 'lg:[&:nth-child(even)]:border-l' : '']">
          <h3 class="flex items-center gap-2 px-5 pt-3 pb-1 text-[12.5px] font-medium text-ink-2">
            <component :is="g.icon" :size="14" :class="g.cls" aria-hidden="true" />{{ t('changes.' + g.key) }}
            <span class="num text-ink-3 font-normal">{{ g.count }}</span>
          </h3>
          <ul class="pb-2">
            <li v-for="item in shown(g)" :key="item.device_id ?? (item.mac + item.ts)">
              <component :is="item.device_id ? 'router-link' : 'div'" :to="item.device_id ? `/devices/${item.device_id}` : undefined"
                         class="flex items-center gap-3 px-5 py-2" :class="item.device_id ? 'group hover:bg-surface-2' : ''">
                <span class="min-w-0 flex-1">
                  <span class="block truncate text-[13.5px] text-ink group-hover:text-accent">{{ deviceName(item) }}</span>
                  <span class="block truncate text-[12px] text-ink-3">
                    <template v-if="g.key === 'ip_changed'"><span class="mono">{{ item.old_ip }}</span> → <span class="mono text-ink-2">{{ item.ip }}</span><span v-if="item.changes > 1"> · {{ t('changes.times', { n: item.changes }) }}</span></template>
                    <template v-else-if="g.key === 'reclassified'">
                      <span v-for="(c, f, i) in item.fields" :key="f"><span v-if="i"> · </span>{{ fieldLabel(f, c.from) }} → <span class="text-ink-2">{{ fieldLabel(f, c.to) }}</span></span>
                    </template>
                    <template v-else-if="item.deleted">{{ t('changes.deleted') }} · <span class="mono">{{ item.mac }}</span></template>
                    <template v-else><span class="mono">{{ item.ip }}</span><span v-if="item.vendor && item.vendor !== deviceName(item)"> · {{ item.vendor }}</span></template>
                  </span>
                </span>
                <span v-if="g.key === 'new' && item.trust" class="hidden sm:block"><TrustBadge :trust="item.trust" /></span>
                <span class="shrink-0 text-[12px] text-ink-3 num" :title="fmtDate(item.ts)">{{ fmtRelative(item.ts) }}</span>
              </component>
            </li>
          </ul>
          <button v-if="g.items.length > LIMIT" class="link text-[12.5px] px-5 pb-3" @click="toggle(g.key)">
            {{ open[g.key] ? t('changes.less') : t('changes.more', { n: g.items.length - LIMIT }) }}
          </button>
          <p v-if="open[g.key] && g.count > g.items.length" class="px-5 pb-3 text-[12px] text-ink-3">
            {{ t('changes.capped', { n: g.items.length, total: g.count }) }} <router-link to="/activity" class="link">{{ t('common.view_all') }}</router-link>
          </p>
        </div>
      </div>
    </template>
  </section>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { Plus, Unplug, ArrowRightLeft, Tag, CheckCheck, Info } from 'lucide-vue-next'
import StatusGlyph from './StatusGlyph.vue'
import TrustBadge from './TrustBadge.vue'
import { api } from '../lib/api'
import { t } from '../lib/i18n'
import { deviceName, fmtDate, fmtRelative } from '../lib/format'
import { usePoll } from '../lib/poll'

const LIMIT = 4
const data = ref(null)
const busy = ref(false)
const open = reactive({})

const META = {
  new: { icon: Plus, cls: 'text-warn' },
  gone: { icon: Unplug, cls: 'text-ink-2' },
  ip_changed: { icon: ArrowRightLeft, cls: 'text-accent' },
  reclassified: { icon: Tag, cls: 'text-accent' },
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
