<template>
  <!-- Ajustes answers: how do I want FNM to work? Four everyday sections in sight; the rest under «Advanced». -->
  <PageHeader :title="t('settings.title')" :subtitle="t('settings.subtitle')" />
  <StateBlock v-if="error && !s" kind="error" :message="errorText(error)"><button class="btn" @click="load">{{ t('common.retry') }}</button></StateBlock>
  <StateBlock v-else-if="!s" kind="loading" :message="t('common.loading')" />

  <div v-else class="grid gap-x-12 gap-y-6 lg:grid-cols-[200px_minmax(0,760px)]">
    <!-- Phone: one select with the same groups. Desktop: a grouped list. -->
    <div class="lg:hidden">
      <label class="label" for="settings-section">{{ t('settings.section') }}</label>
      <select id="settings-section" v-model="tab" class="input">
        <optgroup v-for="g in sectionGroups" :key="g.id" :label="t('settings.group_' + g.id)">
          <option v-for="id in g.items" :key="id" :value="id">{{ t('settings.' + id) }}</option>
        </optgroup>
      </select>
    </div>
    <nav class="hidden lg:flex flex-col gap-5" :aria-label="t('settings.title')">
      <div v-for="g in sectionGroups" :key="g.id" class="flex flex-col gap-0.5">
        <span class="t-label px-2.5 mb-1">{{ t('settings.group_' + g.id) }}<span v-if="g.id === 'advanced'" class="block font-normal normal-case tracking-normal text-[12px] text-ink-3 mt-0.5">{{ t('settings.group_advanced_hint') }}</span></span>
        <button v-for="id in g.items" :key="id" :aria-current="tab === id ? 'page' : undefined"
          class="flex items-center h-8 px-2.5 rounded-lg text-[14px] text-left whitespace-nowrap transition-colors"
          :class="tab === id ? 'bg-surface-3 text-ink font-medium' : 'text-ink-2 hover:bg-surface-2 hover:text-ink'" @click="tab = id">
          {{ t('settings.' + id) }}
        </button>
      </div>
    </nav>

    <div class="min-w-0 flex flex-col gap-6">
      <div>
        <h2 class="t-section">{{ t('settings.' + tab) }}</h2>
        <p class="section-d">{{ t('settings.desc_' + tab) }}</p>
      </div>
      <div v-if="msg" class="notice" :class="msg.ok ? 'notice-ok' : 'notice-bad'" role="status">
        <component :is="msg.ok ? CircleCheck : TriangleAlert" :size="16" class="shrink-0 mt-[1px]" aria-hidden="true" />{{ msg.text }}
      </div>

      <!-- Network -->
      <form v-if="tab === 'network'" class="panel p-5 sm:p-6 grid sm:grid-cols-2 gap-x-4 gap-y-5" @submit.prevent="saveKeys(['interface', 'cidr', 'scan_interval_seconds', 'scan_timeout_seconds', 'arp_retry', 'arp_timeout_ms'])">
        <div>
          <label class="label" for="if">{{ t('settings.interface') }}</label>
          <select id="if" v-model="s.interface" class="input">
            <option value="">{{ t('settings.auto') }}{{ defaultIface ? ` (${defaultIface.name})` : '' }}</option>
            <option v-for="i in data.interfaces" :key="i.name + i.cidr" :value="i.name">{{ i.name }} · {{ i.address }} ({{ i.cidr }})</option>
          </select>
        </div>
        <div>
          <label class="label" for="cidr">{{ t('settings.cidr') }}</label>
          <input id="cidr" v-model.trim="s.cidr" class="input mono" placeholder="192.168.1.0/24" />
          <p class="hint">{{ t('settings.cidr_hint') }}</p>
        </div>
        <NumField id="iv" v-model="s.scan_interval_seconds" :label="t('settings.interval')" :min="60" :max="86400" />
        <NumField id="to" v-model="s.scan_timeout_seconds" :label="t('settings.timeout')" :min="10" :max="600" />
        <NumField id="rt" v-model="s.arp_retry" :label="t('settings.retry')" :min="1" :max="5" />
        <NumField id="at" v-model="s.arp_timeout_ms" :label="t('settings.arp_timeout')" :min="100" :max="5000" />
        <div class="sm:col-span-2 pt-1"><button class="btn btn-primary" :disabled="busy">{{ t('common.save') }}</button></div>
      </form>

      <!-- Presence -->
      <form v-if="tab === 'presence'" class="panel p-5 sm:p-6 grid sm:grid-cols-2 gap-x-4 gap-y-5" @submit.prevent="saveKeys(['offline_after_minutes', 'offline_missed_scans', 'flap_window_minutes', 'flap_threshold', 'notify_cooldown_minutes'])">
        <p class="sm:col-span-2 text-[13px] text-ink-2 max-w-[62ch]">{{ t('settings.presence_hint') }}</p>
        <NumField id="oa" v-model="s.offline_after_minutes" :label="t('settings.offline_after')" :min="1" :max="1440" />
        <NumField id="ms" v-model="s.offline_missed_scans" :label="t('settings.missed')" :min="1" :max="20" />
        <NumField id="fw" v-model="s.flap_window_minutes" :label="t('settings.flap_window')" :min="5" :max="1440" />
        <NumField id="ft" v-model="s.flap_threshold" :label="t('settings.flap_threshold')" :min="2" :max="50" />
        <NumField id="cd" v-model="s.notify_cooldown_minutes" :label="t('settings.cooldown')" :min="0" :max="1440" />
        <div class="sm:col-span-2 pt-1"><button class="btn btn-primary" :disabled="busy">{{ t('common.save') }}</button></div>
      </form>

      <!-- Host names -->
      <template v-if="tab === 'names'">
        <form class="panel p-5 sm:p-6 flex flex-col gap-5" @submit.prevent="saveKeys(['names_enabled', 'names_sources', 'names_refresh_hours'])">
          <h3 class="panel-t -mb-1">{{ t('settings.names_title') }}</h3>
          <Toggle v-model="s.names_enabled" :label="t('settings.names_enabled')" />
          <p class="text-[13px] text-ink-2 max-w-[62ch]">{{ t('settings.names_hint') }}</p>
          <div>
            <span class="label" id="name-sources">{{ t('settings.names_sources') }}</span>
            <div class="flex flex-col" role="group" aria-labelledby="name-sources">
              <label v-for="src in ['dhcp', 'mdns', 'netbios', 'dns']" :key="src" class="flex items-start gap-2.5 py-2 text-[13.5px] cursor-pointer"
                :class="s.names_enabled && sourceAvailable(src) ? 'text-ink-2 hover:text-ink' : 'text-ink-3 cursor-not-allowed'">
                <input type="checkbox" :value="src" v-model="s.names_sources" :disabled="!s.names_enabled || !sourceAvailable(src)" class="h-4 w-4 mt-[2px] accent-[var(--accent)]" />
                <span>
                  <span class="font-medium">{{ t('names.' + src) }}</span>
                  <span class="block text-[12.5px] text-ink-3">{{ t('settings.names_src_' + src) }}<template v-if="!sourceAvailable(src)"> {{ t('settings.names_dhcp_missing') }}</template></span>
                </span>
              </label>
            </div>
          </div>
          <div class="max-w-[260px]"><NumField id="nr" v-model="s.names_refresh_hours" :label="t('settings.names_refresh')" :min="1" :max="168" /></div>
          <div class="pt-1"><button class="btn btn-primary" :disabled="busy">{{ t('common.save') }}</button></div>
        </form>
        <form class="panel p-5 sm:p-6 flex flex-col gap-5" @submit.prevent="saveKeys(['identify_enabled', 'dhcp_listen', 'merge_auto'])">
          <h3 class="panel-t -mb-1">{{ t('settings.identify_title') }}</h3>
          <Toggle v-model="s.identify_enabled" :label="t('settings.identify_enabled')" />
          <p class="text-[13px] text-ink-2 max-w-[62ch]">{{ t('settings.identify_hint') }}</p>
          <Toggle v-model="s.dhcp_listen" :label="t('settings.dhcp_listen')" />
          <p class="text-[13px] text-ink-2 max-w-[62ch]">{{ t('settings.dhcp_hint') }}</p>
          <h3 class="panel-t -mb-1 pt-2 border-t border-line">{{ t('settings.merge_title') }}</h3>
          <p class="text-[13px] text-ink-2 max-w-[62ch]">{{ t('settings.merge_hint') }}</p>
          <Toggle v-model="s.merge_auto" :label="t('settings.merge_auto')" />
          <div class="pt-1"><button class="btn btn-primary" :disabled="busy">{{ t('common.save') }}</button></div>
        </form>
        <section class="panel">
          <div class="panel-h">
            <h3 class="panel-t">{{ t('settings.names_service') }}</h3>
            <span class="inline-flex items-center gap-1.5 text-[12.5px]" :class="resolverTone === 'bad' ? 'text-bad' : 'text-ink-2'"><StatusGlyph :tone="resolverTone" />{{ t('settings.names_state_' + resolverState) }}</span>
          </div>
          <dl class="px-5 pb-2 text-[13px]">
            <div class="flex items-baseline justify-between gap-4 py-2.5 border-t border-line"><dt class="text-ink-3">{{ t('settings.names_named') }}</dt><dd class="num">{{ data.resolver.named_devices }}</dd></div>
            <div class="flex items-baseline justify-between gap-4 py-2.5 border-t border-line"><dt class="text-ink-3">{{ t('settings.names_last_run') }}</dt><dd class="text-right" :title="fmtDate(data.resolver.last_run_at)">{{ fmtRelative(data.resolver.last_run_at) }}<span v-if="data.resolver.last_run_ms != null" class="text-ink-3 num"> · {{ data.resolver.last_run_ms }} ms</span></dd></div>
            <div v-if="data.resolver.last_error" class="py-2.5 border-t border-line"><ProblemNote :raw="data.resolver.last_error" service="names" /></div>
          </dl>
          <div class="px-5 py-3 border-t border-line">
            <button class="btn btn-sm" :disabled="busy || !s.names_enabled" @click="refreshNames">{{ t('settings.names_refresh_now') }}</button>
          </div>
        </section>
        <section v-if="data.dhcp && !data.simulation" class="panel">
          <div class="panel-h">
            <h3 class="panel-t">{{ t('settings.dhcp_service') }}</h3>
            <span class="inline-flex items-center gap-1.5 text-[12.5px]" :class="dhcpTone === 'bad' ? 'text-bad' : 'text-ink-2'"><StatusGlyph :tone="dhcpTone" />{{ t('settings.dhcp_state_' + dhcpState) }}</span>
          </div>
          <dl class="px-5 pb-2 text-[13px]">
            <div v-if="data.dhcp.iface" class="flex items-baseline justify-between gap-4 py-2.5 border-t border-line"><dt class="text-ink-3">{{ t('settings.dhcp_iface') }}</dt><dd class="mono">{{ data.dhcp.iface }}</dd></div>
            <div class="flex items-baseline justify-between gap-4 py-2.5 border-t border-line"><dt class="text-ink-3">{{ t('settings.dhcp_clients') }}</dt><dd class="num">{{ data.dhcp.clients }}</dd></div>
            <div class="flex items-baseline justify-between gap-4 py-2.5 border-t border-line"><dt class="text-ink-3">{{ t('settings.dhcp_with_os') }}</dt><dd class="num">{{ data.dhcp.with_os }}</dd></div>
            <div class="flex items-baseline justify-between gap-4 py-2.5 border-t border-line"><dt class="text-ink-3">{{ t('settings.dhcp_last') }}</dt><dd class="text-right" :title="fmtDate(data.dhcp.last_packet_at)">{{ data.dhcp.last_packet_at ? fmtRelative(data.dhcp.last_packet_at) : '—' }}</dd></div>
            <div v-if="data.dhcp.error" class="py-2.5 border-t border-line"><ProblemNote :raw="data.dhcp.error" service="dhcp" /></div>
            <div v-else-if="dhcpState === 'offline'" class="py-2.5 border-t border-line text-ink-3 text-[12.5px]">{{ t('settings.dhcp_offline_hint') }}</div>
          </dl>
        </section>
      </template>

      <!-- Notifications -->
      <template v-if="tab === 'notifications'">
        <form class="panel p-5 sm:p-6 flex flex-col gap-5" @submit.prevent="saveKeys(['notify_events', 'notify_offline_for', 'language'])">
          <div>
            <span class="label" id="which-events">{{ t('settings.which_events') }}</span>
            <div class="grid sm:grid-cols-2 gap-x-4 gap-y-0.5" role="group" aria-labelledby="which-events">
              <label v-for="ev in notifiable" :key="ev" class="flex items-center gap-2.5 h-9 text-[13.5px] text-ink-2 cursor-pointer hover:text-ink">
                <input type="checkbox" :value="ev" v-model="s.notify_events" class="h-4 w-4 accent-[var(--accent)]" />{{ t('event.' + ev) }}
              </label>
            </div>
          </div>
          <div class="grid sm:grid-cols-2 gap-4">
            <div>
              <label class="label" for="of">{{ t('settings.offline_for') }}</label>
              <select id="of" v-model="s.notify_offline_for" class="input">
                <option v-for="o in ['none', 'approved', 'all']" :key="o" :value="o">{{ t('settings.offline_' + o) }}</option>
              </select>
            </div>
            <div>
              <label class="label" for="lg">{{ t('settings.language') }}</label>
              <select id="lg" v-model="s.language" class="input"><option value="es">Español</option><option value="en">English</option></select>
            </div>
          </div>
          <div><button class="btn btn-primary" :disabled="busy">{{ t('common.save') }}</button></div>
        </form>

        <form class="panel p-5 sm:p-6 flex flex-col gap-5" @submit.prevent="saveTelegram">
          <div class="flex items-center justify-between gap-3">
            <h3 class="panel-t">{{ t('settings.telegram') }}</h3>
            <Toggle v-model="s.telegram_enabled" :label="t('settings.enabled')" />
          </div>
          <p class="text-[13px] text-ink-3 -mt-2 max-w-[62ch]">{{ t('settings.telegram_hint') }}</p>
          <div class="grid sm:grid-cols-2 gap-4">
            <div>
              <label class="label" for="tk">{{ t('settings.token') }} <SecretState :ok="data.secrets.telegram_bot_token" /></label>
              <input id="tk" v-model="tgToken" type="password" class="input mono" autocomplete="off" :placeholder="t('settings.token_placeholder')" />
              <button v-if="data.secrets.telegram_bot_token" type="button" class="text-[12px] text-bad mt-1 hover:underline" @click="clearSecret('telegram_bot_token')">{{ t('settings.remove_secret') }}</button>
            </div>
            <div>
              <label class="label" for="ci">{{ t('settings.chat_ids') }}</label>
              <input id="ci" v-model="chatIds" class="input mono" placeholder="123456789" inputmode="numeric" />
              <p class="hint">{{ t('settings.chat_ids_hint') }}</p>
            </div>
          </div>
          <p v-if="tgMissing" class="notice notice-warn">{{ t('problem.incomplete', { what: tgMissing }) }}</p>
          <ProblemNote v-else-if="data.notifier_errors.telegram" :raw="data.notifier_errors.telegram" service="telegram" />
          <div class="flex gap-2">
            <button class="btn btn-primary" :disabled="busy">{{ t('common.save') }}</button>
            <button type="button" class="btn" :disabled="busy" @click="test('telegram')">{{ t('common.test') }}</button>
          </div>
        </form>

        <form class="panel p-5 sm:p-6 flex flex-col gap-5" @submit.prevent="saveEmail">
          <div class="flex items-center justify-between gap-3">
            <h3 class="panel-t">{{ t('settings.email') }}</h3>
            <Toggle v-model="s.email_enabled" :label="t('settings.enabled')" />
          </div>
          <div class="grid sm:grid-cols-[1fr_110px_150px] gap-4">
            <div><label class="label" for="sh">{{ t('settings.smtp_host') }}</label><input id="sh" v-model.trim="s.smtp_host" class="input" placeholder="smtp.example.com" /></div>
            <NumField id="sp" v-model="s.smtp_port" :label="t('settings.smtp_port')" :min="1" :max="65535" />
            <div><label class="label" for="ss">{{ t('settings.smtp_security') }}</label>
              <select id="ss" v-model="s.smtp_security" class="input"><option value="starttls">STARTTLS</option><option value="ssl">SSL/TLS</option><option value="none">—</option></select></div>
          </div>
          <div class="grid sm:grid-cols-2 gap-4">
            <div><label class="label" for="su">{{ t('settings.smtp_user') }}</label><input id="su" v-model.trim="s.smtp_username" class="input" autocomplete="off" /></div>
            <div>
              <label class="label" for="spw">{{ t('settings.smtp_password') }} <SecretState :ok="data.secrets.smtp_password" /></label>
              <input id="spw" v-model="smtpPassword" type="password" class="input" autocomplete="new-password" />
              <button v-if="data.secrets.smtp_password" type="button" class="text-[12px] text-bad mt-1 hover:underline" @click="clearSecret('smtp_password')">{{ t('settings.remove_secret') }}</button>
            </div>
            <div><label class="label" for="sf">{{ t('settings.smtp_from') }}</label><input id="sf" v-model.trim="s.smtp_from" class="input" type="email" /></div>
            <div><label class="label" for="st">{{ t('settings.smtp_to') }}</label><input id="st" v-model.trim="s.smtp_to" class="input" placeholder="a@example.com, b@example.com" /></div>
          </div>
          <p v-if="mailMissing" class="notice notice-warn">{{ t('problem.incomplete', { what: mailMissing }) }}</p>
          <ProblemNote v-else-if="data.notifier_errors.email" :raw="data.notifier_errors.email" service="email" />
          <div class="flex gap-2">
            <button class="btn btn-primary" :disabled="busy">{{ t('common.save') }}</button>
            <button type="button" class="btn" :disabled="busy" @click="test('email')">{{ t('common.test') }}</button>
          </div>
        </form>
      </template>

      <!-- Home Assistant -->
      <template v-if="tab === 'ha'">
        <form class="panel p-5 sm:p-6 flex flex-col gap-5" @submit.prevent="saveHA">
          <Toggle v-model="s.ha_enabled" :label="t('settings.ha_enabled')" />
          <p class="text-[13px] text-ink-2 max-w-[62ch]">{{ t('settings.ha_hint') }}</p>
          <div class="grid sm:grid-cols-[1fr_110px] gap-4">
            <div><label class="label" for="hh">{{ t('settings.ha_host') }}</label><input id="hh" v-model.trim="s.ha_host" class="input mono" placeholder="homeassistant.local" autocomplete="off" /></div>
            <NumField id="hp" v-model="s.ha_port" :label="t('settings.ha_port')" :min="1" :max="65535" />
          </div>
          <div class="flex flex-wrap gap-x-6 gap-y-3">
            <Toggle v-model="s.ha_tls" :label="t('settings.ha_tls')" />
            <Toggle v-if="s.ha_tls" v-model="s.ha_tls_verify" :label="t('settings.ha_tls_verify')" />
          </div>
          <div class="grid sm:grid-cols-2 gap-4">
            <div><label class="label" for="hu">{{ t('settings.ha_user') }}</label><input id="hu" v-model.trim="s.ha_username" class="input" autocomplete="off" /></div>
            <div>
              <label class="label" for="hpw">{{ t('settings.ha_password') }} <SecretState :ok="data.secrets.mqtt_password" /></label>
              <input id="hpw" v-model="mqttPassword" type="password" class="input" autocomplete="new-password" />
              <button v-if="data.secrets.mqtt_password" type="button" class="text-[12px] text-bad mt-1 hover:underline" @click="clearSecret('mqtt_password')">{{ t('settings.remove_secret') }}</button>
            </div>
            <div><label class="label" for="hx">{{ t('settings.ha_prefix') }}</label><input id="hx" v-model.trim="s.ha_discovery_prefix" class="input mono" /></div>
            <div>
              <label class="label" for="hw">{{ t('settings.ha_publish') }}</label>
              <select id="hw" v-model="s.ha_publish" class="input" aria-describedby="hw-hint">
                <option v-for="o in ['approved', 'all', 'selected']" :key="o" :value="o">{{ t('settings.ha_publish_' + o) }}</option>
              </select>
              <p id="hw-hint" class="hint">{{ t('settings.ha_publish_hint') }}</p>
            </div>
          </div>
          <p class="text-[12.5px] text-ink-3 max-w-[62ch]">{{ t('settings.ha_disable_note') }}</p>
          <div class="flex gap-2">
            <button class="btn btn-primary" :disabled="busy">{{ t('common.save') }}</button>
            <button type="button" class="btn" :disabled="busy || !data.settings.ha_host" @click="testHA">{{ t('common.test') }}</button>
          </div>
        </form>
        <section class="panel">
          <div class="panel-h">
            <h3 class="panel-t">{{ t('settings.ha_status') }}</h3>
            <span class="inline-flex items-center gap-1.5 text-[12.5px]" :class="data.ha.state === 'error' ? 'text-bad' : 'text-ink-2'"><StatusGlyph :tone="haTone" />{{ t('settings.ha_state_' + data.ha.state) }}</span>
          </div>
          <dl class="px-5 pb-2 text-[13px]">
            <div class="flex items-baseline justify-between gap-4 py-2.5 border-t border-line"><dt class="text-ink-3">{{ t('settings.ha_published') }}</dt><dd class="num">{{ data.ha.published }}</dd></div>
            <div v-if="data.ha.connected_at" class="flex items-baseline justify-between gap-4 py-2.5 border-t border-line"><dt class="text-ink-3">{{ t('settings.ha_since') }}</dt><dd :title="fmtDate(data.ha.connected_at)">{{ fmtRelative(data.ha.connected_at) }}</dd></div>
            <div v-if="data.ha.last_error" class="py-2.5 border-t border-line"><ProblemNote :raw="data.ha.last_error" service="ha" /></div>
          </dl>
        </section>
      </template>

      <!-- Router client list -->
      <template v-if="tab === 'router'">
        <form class="panel p-5 sm:p-6 flex flex-col gap-5" @submit.prevent="saveRouter">
          <Toggle v-model="s.router_enabled" :label="t('settings.router_enabled')" />
          <p class="text-[13px] text-ink-2 max-w-[62ch]">{{ t('settings.router_hint') }}</p>
          <div>
            <label class="label" for="rk">{{ t('settings.router_kind') }}</label>
            <select id="rk" v-model="s.router_kind" class="input max-w-[360px]" aria-describedby="rk-hint">
              <option v-for="k in ['openwrt', 'mikrotik', 'fritzbox', 'unifi']" :key="k" :value="k">{{ t('settings.router_kind_' + k) }}</option>
            </select>
            <p id="rk-hint" class="hint max-w-[62ch]">{{ t('settings.router_kind_hint_' + s.router_kind) }}</p>
          </div>
          <div class="grid sm:grid-cols-[1fr_110px] gap-4">
            <div><label class="label" for="rh">{{ t('settings.router_host') }}</label><input id="rh" v-model.trim="s.router_host" class="input mono" placeholder="192.168.1.1" autocomplete="off" /></div>
            <NumField id="rp" v-model="s.router_port" :label="t('settings.router_port')" :min="0" :max="65535" />
          </div>
          <div class="grid sm:grid-cols-2 gap-4">
            <div><label class="label" for="ru">{{ t('settings.router_user') }}</label><input id="ru" v-model.trim="s.router_username" class="input" autocomplete="off" /></div>
            <div>
              <label class="label" for="rpw">{{ t('settings.router_password') }} <SecretState :ok="data.secrets.router_password" /></label>
              <input id="rpw" v-model="routerPassword" type="password" class="input" autocomplete="new-password" />
              <button v-if="data.secrets.router_password" type="button" class="text-[12px] text-bad mt-1 hover:underline" @click="clearSecret('router_password')">{{ t('settings.remove_secret') }}</button>
            </div>
            <div v-if="s.router_kind === 'unifi'"><label class="label" for="rs">{{ t('settings.router_site') }}</label><input id="rs" v-model.trim="s.router_site" class="input mono" /></div>
            <NumField id="ri" v-model="s.router_interval_minutes" :label="t('settings.router_interval')" :min="1" :max="1440" />
          </div>
          <p class="text-[12.5px] text-ink-3 max-w-[62ch]">{{ t('settings.router_safety') }}</p>
          <div class="flex gap-2">
            <button class="btn btn-primary" :disabled="busy">{{ t('common.save') }}</button>
            <button type="button" class="btn" :disabled="busy || (!data.settings.router_host && !data.simulation)" @click="testRouter">{{ t('common.test') }}</button>
          </div>
        </form>
        <section class="panel">
          <div class="panel-h">
            <h3 class="panel-t">{{ t('settings.router_status') }}</h3>
            <span class="inline-flex items-center gap-1.5 text-[12.5px]" :class="data.router.state === 'error' ? 'text-bad' : 'text-ink-2'"><StatusGlyph :tone="routerTone" />{{ t('settings.router_state_' + data.router.state) }}</span>
          </div>
          <dl class="px-5 pb-2 text-[13px]">
            <div class="flex items-baseline justify-between gap-4 py-2.5 border-t border-line"><dt class="text-ink-3">{{ t('settings.router_clients') }}</dt><dd class="num">{{ data.router.clients }}</dd></div>
            <div v-if="data.router.last_ok_at" class="flex items-baseline justify-between gap-4 py-2.5 border-t border-line"><dt class="text-ink-3">{{ t('settings.router_last') }}</dt><dd :title="fmtDate(data.router.last_ok_at)">{{ fmtRelative(data.router.last_ok_at) }}</dd></div>
            <div v-if="data.router.last_error" class="py-2.5 border-t border-line"><ProblemNote :raw="data.router.last_error" service="router" /></div>
          </dl>
        </section>
      </template>

      <!-- Backups -->
      <template v-if="tab === 'backups'">
        <section class="panel">
          <div class="panel-h flex-wrap">
            <h3 class="panel-t">{{ t('settings.backups_daily') }}</h3>
            <span class="inline-flex items-center gap-1.5 text-[12.5px]" :class="['failed', 'stale'].includes(bk.state) ? 'text-bad' : 'text-ink-2'"><StatusGlyph :tone="backupTone" />{{ t('settings.backups_state_' + bk.state) }}</span>
          </div>
          <div v-if="bk.state !== 'ok' || bk.error" class="px-5 pb-4 flex flex-col gap-3 text-[13px]">
            <p v-if="bk.state === 'manual'" class="text-ink-2 max-w-[62ch]">{{ t('settings.backups_manual') }}</p>
            <p v-else-if="bk.state === 'none'" class="text-ink-2 max-w-[62ch]">{{ t('settings.backups_none') }}</p>
            <p v-else-if="bk.state === 'stale'" class="text-bad max-w-[62ch]">{{ t('settings.backups_stale', { h: bk.stale_after_hours }) }}</p>
            <div v-if="bk.error" class="rounded-md border border-line p-3 flex flex-col gap-1">
              <span class="text-bad">{{ t('settings.backups_failed', { when: fmtRelative(bk.error.at) }) }}</span>
              <span class="mono text-[12px] text-ink-2 break-all">{{ bk.error.error }}</span>
              <span class="hint !mt-0">{{ t('settings.backups_failed_hint') }}</span>
            </div>
          </div>
          <dl v-if="bk.scheduled" class="px-5 pb-2 text-[13px]">
            <div class="flex items-baseline justify-between gap-4 py-2.5 border-t border-line"><dt class="text-ink-3">{{ t('settings.backups_last') }}</dt><dd :title="bk.last_ok_at ? fmtDate(bk.last_ok_at) : ''">{{ bk.last_ok_at ? fmtRelative(bk.last_ok_at) : '—' }}</dd></div>
            <div class="flex items-baseline justify-between gap-4 py-2.5 border-t border-line"><dt class="text-ink-3">{{ t('settings.backups_kept') }}</dt><dd class="num">{{ bk.count }}</dd></div>
            <div v-if="bk.newest" class="flex items-baseline justify-between gap-4 py-2.5 border-t border-line"><dt class="text-ink-3">{{ t('settings.backups_newest') }}</dt><dd class="mono text-[12px] text-right break-all">{{ bk.newest.name }} · {{ fmtSize(bk.newest.size) }}</dd></div>
            <div class="flex items-baseline justify-between gap-4 py-2.5 border-t border-line"><dt class="text-ink-3">{{ t('settings.backups_folder') }}</dt><dd class="mono text-[12px] text-right break-all">{{ bk.dir }}</dd></div>
            <div class="flex items-baseline justify-between gap-4 py-2.5 border-t border-line"><dt class="text-ink-3">{{ t('settings.backups_when') }}</dt><dd class="text-right">{{ t('settings.backups_when_value') }}</dd></div>
          </dl>
        </section>
        <section v-if="bk.scheduled" class="panel">
          <div class="panel-h flex-wrap">
            <h3 class="panel-t">{{ t('settings.backups_copy') }}</h3>
            <span class="inline-flex items-center gap-1.5 text-[12.5px]" :class="bk.copy_state === 'stale' ? 'text-bad' : 'text-ink-2'"><StatusGlyph :tone="copyTone" />{{ t('settings.backups_copy_' + bk.copy_state) }}</span>
          </div>
          <div v-if="bk.copy_state !== 'ok'" class="px-5 pb-4 flex flex-col gap-3 text-[13px]">
            <p v-if="bk.copy_state === 'none'" class="text-ink-2 max-w-[62ch]">{{ t('settings.backups_copy_none_hint') }}</p>
            <p v-else-if="bk.copy_state === 'stale'" class="text-bad max-w-[62ch]">{{ t('settings.backups_copy_stale_hint', { h: bk.copy_stale_after_hours }) }}</p>
            <p v-if="bk.copy_state === 'none'"><a class="text-accent hover:underline" href="https://github.com/FrostechGomez/frostech-network-monitor/blob/main/docs/12-respaldos.md" target="_blank" rel="noopener noreferrer">{{ t('settings.backups_guide') }}</a></p>
          </div>
          <dl v-if="bk.copied" class="px-5 pb-2 text-[13px]">
            <div class="flex items-baseline justify-between gap-4 py-2.5 border-t border-line"><dt class="text-ink-3">{{ t('settings.backups_copied') }}</dt><dd :title="fmtDate(bk.copied.at)">{{ fmtRelative(bk.copied.at) }}</dd></div>
            <div v-if="bk.copied.from" class="flex items-baseline justify-between gap-4 py-2.5 border-t border-line"><dt class="text-ink-3">{{ t('settings.backups_copied_from') }}</dt><dd class="mono">{{ bk.copied.from }}</dd></div>
          </dl>
        </section>
        <p class="hint">{{ t('settings.backups_alert_hint') }}</p>
      </template>

      <!-- Data -->
      <template v-if="tab === 'data'">
        <form class="panel p-5 sm:p-6 grid sm:grid-cols-2 gap-x-4 gap-y-5" @submit.prevent="saveKeys(['events_retention_days', 'scans_retention_days'])">
          <NumField id="er" v-model="s.events_retention_days" :label="t('settings.events_retention')" :min="7" :max="3650" />
          <NumField id="sr" v-model="s.scans_retention_days" :label="t('settings.scans_retention')" :min="1" :max="3650" />
          <div class="sm:col-span-2 flex flex-wrap gap-2">
            <button class="btn btn-primary" :disabled="busy">{{ t('common.save') }}</button>
            <a class="btn" href="/api/devices/export?format=csv" download>CSV</a>
            <a class="btn" href="/api/devices/export?format=json" download>JSON</a>
          </div>
          <p class="sm:col-span-2 hint mono !mt-0 break-words">{{ t('settings.backup_hint') }}</p>
        </form>
        <div class="panel p-5 sm:p-6 flex flex-col gap-3 items-start">
          <h3 class="panel-t">{{ t('settings.baseline') }}</h3>
          <p class="text-[13px] text-ink-3 max-w-[62ch]">{{ t('settings.baseline_hint') }}</p>
          <button class="btn" @click="resetBaseline">{{ t('settings.baseline_reset') }}</button>
        </div>
      </template>

      <!-- Account -->
      <form v-if="tab === 'account'" class="panel p-5 sm:p-6 grid sm:grid-cols-2 gap-x-4 gap-y-5" @submit.prevent="changePassword">
        <div class="sm:col-span-2"><label class="label" for="cp">{{ t('settings.current_password') }}</label><input id="cp" v-model="pw.current" type="password" class="input" autocomplete="current-password" /></div>
        <div><label class="label" for="np">{{ t('settings.new_password') }}</label><input id="np" v-model="pw.next" type="password" class="input" autocomplete="new-password" /></div>
        <div><label class="label" for="np2">{{ t('setup.confirm') }}</label><input id="np2" v-model="pw.confirm" type="password" class="input" autocomplete="new-password" /></div>
        <p class="sm:col-span-2 hint !mt-0">{{ t('settings.password_hint') }}</p>
        <div><button class="btn btn-primary" :disabled="busy || !pw.current || !pw.next">{{ t('settings.change_password') }}</button></div>
      </form>

      <!-- About -->
      <div v-if="tab === 'about'" class="panel p-5 sm:p-6 flex flex-col gap-5 text-[13.5px]">
        <div class="flex items-center gap-3"><BrandMark :size="36" /><div><div class="font-semibold">Frostech Network Monitor</div><div class="text-ink-3 text-[13px]">{{ t('settings.version') }} <span class="mono">{{ data.version }}</span> · MIT</div></div></div>
        <div v-if="data.simulation" class="notice notice-warn">{{ t('app.simulation') }}</div>
        <div><h3 class="panel-t mb-1.5">{{ t('settings.limitations') }}</h3><p class="text-ink-2 leading-relaxed max-w-[62ch]">{{ t('settings.limitations_text') }}</p></div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, h, reactive, ref } from 'vue'
import { CircleCheck, CircleDashed, TriangleAlert } from 'lucide-vue-next'
import PageHeader from '../components/PageHeader.vue'
import StateBlock from '../components/StateBlock.vue'
import BrandMark from '../components/BrandMark.vue'
import StatusGlyph from '../components/StatusGlyph.vue'
import ProblemNote from '../components/ProblemNote.vue'
import { api, session } from '../lib/api'
import { t } from '../lib/i18n'
import { errorText, fmtDate, fmtRelative } from '../lib/format'

const NumField = (props, { emit }) => h('div', [
  h('label', { class: 'label', for: props.id }, props.label),
  h('input', { id: props.id, class: 'input tabular-nums', type: 'number', min: props.min, max: props.max, value: props.modelValue,
    onInput: (e) => emit('update:modelValue', e.target.value === '' ? '' : Number(e.target.value)) }),
])
NumField.props = ['id', 'label', 'min', 'max', 'modelValue']
NumField.emits = ['update:modelValue']

const Toggle = (props, { emit }) => h('label', { class: 'toggle inline-flex items-center gap-2.5 text-[13px] text-ink-2 cursor-pointer' }, [
  h('input', { type: 'checkbox', role: 'switch', class: 'peer sr-only', checked: props.modelValue, onChange: (e) => emit('update:modelValue', e.target.checked) }),
  h('span', { class: 'toggle-track relative h-5 w-9 rounded-full border transition-colors ' + (props.modelValue ? 'bg-accent border-accent' : 'bg-surface-3 border-line-strong'), 'aria-hidden': 'true' },
    [h('span', { class: 'absolute top-[1px] h-4 w-4 rounded-full transition-[left] ' + (props.modelValue ? 'left-[17px]' : 'left-[1px]'), style: { background: props.modelValue ? 'var(--surface)' : 'var(--text-3)' } })]),
  props.label,
])
Toggle.props = ['modelValue', 'label']
Toggle.emits = ['update:modelValue']

const SecretState = (props) => h('span', { class: 'ml-1 inline-flex items-center gap-1 text-[11px] font-normal ' + (props.ok ? 'text-ok' : 'text-ink-3') },
  [h(props.ok ? CircleCheck : CircleDashed, { size: 11, 'aria-hidden': 'true' }), t(props.ok ? 'common.configured' : 'common.not_configured')])
SecretState.props = ['ok']

// What most people need, then «Advanced» (connections and how FNM runs), then the about page.
const sectionGroups = [
  { id: 'basic', items: ['notifications', 'presence', 'backups', 'account'] },
  { id: 'advanced', items: ['names', 'network', 'router', 'ha', 'data'] },
  { id: 'info', items: ['about'] },
]
const notifiable = ['device_new', 'device_offline', 'device_returned', 'ip_changed', 'scan_error', 'baseline_completed', 'service_started']
const tab = ref('notifications')
const data = ref(null)
const s = ref(null)
const error = ref(null)
const busy = ref(false)
const msg = ref(null)
const tgToken = ref('')
const smtpPassword = ref('')
const mqttPassword = ref('')
const routerPassword = ref('')
const chatIds = ref('')
// A channel switched on without what it needs sends nothing: say so, in words.
const tgMissing = computed(() => {
  if (!s.value?.telegram_enabled) return ''
  if (!data.value.secrets.telegram_bot_token && !tgToken.value) return t('problem.miss_token')
  return chatIds.value.trim() ? '' : t('problem.miss_chat')
})
const mailMissing = computed(() => {
  if (!s.value?.email_enabled) return ''
  return !s.value.smtp_host ? t('problem.miss_host') : !s.value.smtp_to ? t('problem.miss_to') : ''
})
const pw = reactive({ current: '', next: '', confirm: '' })
const defaultIface = computed(() => data.value?.interfaces.find((i) => i.is_default) || data.value?.interfaces[0])

const resolverState = computed(() => {
  const r = data.value?.resolver
  if (!r) return 'stopped'
  if (!r.alive) return 'offline'
  return ['idle', 'resolving', 'disabled', 'error', 'starting'].includes(r.status) ? r.status : 'stopped'
})
const dhcpState = computed(() => {
  const d = data.value?.dhcp
  if (!d) return 'offline'
  if (!d.alive && d.status !== 'disabled') return 'offline'
  return d.status || 'offline'
})
const dhcpTone = computed(() => ({ listening: 'ok', starting: 'accent', error: 'bad', offline: 'bad' }[dhcpState.value] || 'mute'))
const resolverTone = computed(() => ({ idle: 'ok', resolving: 'accent', starting: 'accent', error: 'bad', offline: 'bad' }[resolverState.value] || 'mute'))
const haTone = computed(() => ({ connected: 'ok', connecting: 'accent', error: 'bad' }[data.value?.ha?.state] || 'mute'))

async function saveHA() {
  if (mqttPassword.value) {
    try { data.value.secrets = (await api('/settings/secrets', { method: 'PUT', body: { mqtt_password: mqttPassword.value } })).secrets; mqttPassword.value = '' }
    catch (e) { flash(false, errorText(e)); return }
  }
  await saveKeys(['ha_enabled', 'ha_host', 'ha_port', 'ha_tls', 'ha_tls_verify', 'ha_username', 'ha_discovery_prefix', 'ha_publish'])
  setTimeout(refreshStatus, 1500)   // the bridge reconnects in the background
}
const bk = computed(() => data.value?.backups || { state: 'manual', scheduled: false })
const backupTone = computed(() => ({ ok: 'ok', none: 'accent', failed: 'bad', stale: 'bad' }[bk.value.state] || 'mute'))
const copyTone = computed(() => ({ ok: 'ok', stale: 'bad' }[bk.value.copy_state] || 'mute'))
function fmtSize(n) {
  if (n < 1024) return n + ' B'
  if (n < 1024 * 1024) return (n / 1024).toFixed(0) + ' KB'
  return (n / 1024 / 1024).toFixed(1) + ' MB'
}
const routerTone = computed(() => ({ ok: 'ok', reading: 'accent', error: 'bad' }[data.value?.router?.state] || 'mute'))
async function saveRouter() {
  if (routerPassword.value) {
    try { data.value.secrets = (await api('/settings/secrets', { method: 'PUT', body: { router_password: routerPassword.value } })).secrets; routerPassword.value = '' }
    catch (e) { flash(false, errorText(e)); return }
  }
  await saveKeys(['router_enabled', 'router_kind', 'router_host', 'router_port', 'router_username', 'router_site', 'router_interval_minutes'])
  setTimeout(refreshStatus, 3000)   // the poller reads the router in the background
}
async function testRouter() {
  busy.value = true
  try {
    const r = await api('/router/test', { method: 'POST' })
    flash(true, t('settings.router_test_ok', { n: r.clients, labelled: r.labelled }) + (r.sample.length ? ' · ' + r.sample.join(', ') : ''))
  } catch (e) { flash(false, t('settings.router_test_fail') + ' ' + errorText(e)) } finally { busy.value = false }
}
async function testHA() {
  busy.value = true
  try { await api('/ha/test', { method: 'POST' }); flash(true, t('settings.ha_test_ok')) }
  catch (e) { flash(false, errorText(e)) } finally { busy.value = false }
}
async function refreshStatus() {
  try { const r = await api('/settings'); data.value.ha = r.ha; data.value.router = r.router; data.value.resolver = r.resolver; data.value.dhcp = r.dhcp } catch { /* keep */ }
}

const sourceAvailable = (src) => src !== 'dhcp' || (data.value?.resolver?.sources || []).includes('dhcp')

async function refreshNames() {
  busy.value = true
  try { await api('/names/refresh', { method: 'POST' }); flash(true, t('settings.names_queued')) } catch (e) { flash(false, errorText(e)) } finally { busy.value = false }
}

function flash(ok, text) { msg.value = { ok, text }; setTimeout(() => (msg.value = null), 4000) }

async function load() {
  try {
    data.value = await api('/settings')
    s.value = { ...data.value.settings }
    chatIds.value = s.value.telegram_allowed_chat_ids.join(', ')
    error.value = null
  } catch (e) { error.value = e }
}
load()

async function saveKeys(keys) {
  busy.value = true
  try {
    const body = Object.fromEntries(keys.map((k) => [k, s.value[k]]))
    const r = await api('/settings', { method: 'PUT', body })
    data.value.settings = r.settings
    s.value = { ...s.value, ...r.settings }
    flash(true, t('common.saved'))
  } catch (e) { flash(false, errorText(e)) } finally { busy.value = false }
}

function parseIds() {
  return chatIds.value.split(/[\s,]+/).filter(Boolean).map((x) => Number(x)).filter((x) => Number.isInteger(x))
}

async function saveTelegram() {
  s.value.telegram_allowed_chat_ids = parseIds()
  if (tgToken.value) {
    try { data.value.secrets = (await api('/settings/secrets', { method: 'PUT', body: { telegram_bot_token: tgToken.value.trim() } })).secrets; tgToken.value = '' }
    catch (e) { flash(false, errorText(e)); return }
  }
  await saveKeys(['telegram_enabled', 'telegram_allowed_chat_ids'])
}

async function saveEmail() {
  if (smtpPassword.value) {
    try { data.value.secrets = (await api('/settings/secrets', { method: 'PUT', body: { smtp_password: smtpPassword.value } })).secrets; smtpPassword.value = '' }
    catch (e) { flash(false, errorText(e)); return }
  }
  await saveKeys(['email_enabled', 'smtp_host', 'smtp_port', 'smtp_security', 'smtp_username', 'smtp_from', 'smtp_to'])
}

async function clearSecret(key) {
  data.value.secrets = (await api('/settings/secrets', { method: 'PUT', body: { [key]: '' } })).secrets
}

async function test(channel) {
  busy.value = true
  try { await api(`/notifications/test/${channel}`, { method: 'POST' }); flash(true, t('settings.test_ok')) }
  catch (e) { flash(false, errorText(e)) } finally { busy.value = false }
}

async function resetBaseline() {
  await api('/baseline/reset', { method: 'POST' })
  flash(true, t('common.saved'))
}

async function changePassword() {
  if (pw.next !== pw.confirm) { flash(false, t('setup.mismatch')); return }
  busy.value = true
  try {
    const r = await api('/auth/password', { method: 'POST', body: { current_password: pw.current, new_password: pw.next } })
    session.csrf = r.csrf_token
    Object.assign(pw, { current: '', next: '', confirm: '' })
    flash(true, t('settings.password_changed'))
  } catch (e) { flash(false, errorText(e)) } finally { busy.value = false }
}
</script>
