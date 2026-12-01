import { i18n, t } from './i18n'

export function fmtDate(ts) {
  if (!ts) return '—'
  return new Date(ts * 1000).toLocaleString(i18n.locale === 'es' ? 'es-ES' : 'en-GB', {
    year: 'numeric', month: 'short', day: '2-digit', hour: '2-digit', minute: '2-digit',
  })
}

export function fmtRelative(ts) {
  if (!ts) return t('common.never')
  const diff = Math.round(Date.now() / 1000 - ts)
  const rtf = new Intl.RelativeTimeFormat(i18n.locale, { numeric: 'auto' })
  const abs = Math.abs(diff)
  if (abs < 45) return rtf.format(-diff, 'second')
  if (abs < 2700) return rtf.format(-Math.round(diff / 60), 'minute')
  if (abs < 79200) return rtf.format(-Math.round(diff / 3600), 'hour')
  if (abs < 86400 * 30) return rtf.format(-Math.round(diff / 86400), 'day')
  return fmtDate(ts)
}

export function deviceName(d) {
  return d?.name || d?.device_name || d?.hostname || d?.device_hostname || d?.vendor || d?.device_vendor || t('devices.unnamed')
}

/** Secondary line under a device name: whatever the title did not already show. */
export function deviceSubtitle(d) {
  const primary = deviceName(d)
  const parts = [d?.hostname, d?.vendor].filter((v) => v && v !== primary)
  return parts.length ? parts.join(' · ') : t('cat.' + (d?.category || 'unknown'))
}

export function errorText(e) {
  if (!e) return ''
  if (e.status === 0) return t('errors.network')
  const key = 'errors.' + (typeof e.detail === 'string' ? e.detail : '')
  const tr = t(key)
  if (tr !== key) return tr
  if (e.detail?.password) return e.detail.password.map((p) => t('errors.pw_' + p)).join(' ')
  return typeof e.detail === 'string' ? e.detail : t('errors.generic')
}
