import { i18n, t } from './i18n'
import { cryptic, isNotBrand, shortBrand } from './brands'

export function fmtDate(ts) {
  if (!ts) return '—'
  return new Date(ts * 1000).toLocaleString(i18n.locale === 'es' ? 'es-ES' : 'en-GB', {
    year: 'numeric', month: 'short', day: '2-digit', hour: '2-digit', minute: '2-digit',
  })
}

const loc = () => (i18n.locale === 'es' ? 'es-ES' : 'en-GB')

/** Clock time only (used under a day heading). */
export function fmtTime(ts) {
  if (!ts) return '—'
  return new Date(ts * 1000).toLocaleTimeString(loc(), { hour: '2-digit', minute: '2-digit' })
}

/** Day heading for grouped lists: "Hoy", "Ayer", or "lunes, 30 de noviembre". */
export function fmtDay(ts) {
  const d = new Date(ts * 1000)
  const start = (x) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime()
  const days = Math.round((start(new Date()) - start(d)) / 86400000)
  if (days === 0) return t('common.today')
  if (days === 1) return t('common.yesterday')
  const s = d.toLocaleDateString(loc(), { weekday: 'long', day: 'numeric', month: 'long' })
  return s.charAt(0).toUpperCase() + s.slice(1)
}

/** Key that groups timestamps by local calendar day. */
export function dayKey(ts) {
  const d = new Date(ts * 1000)
  return `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`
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

// Page titles that classify a device but make a poor name ("WEB SERVICE" is Dahua's).
const weakWebTitle = (s) => !s || /^web service$/i.test(s) || isNotBrand(s)

const knownCategory = (d) => [d?.category, d?.device_category, d?.guess?.category].find((c) => c && c !== 'unknown') || null

/**
 * What to call a device: the user's name, a readable host name or web title,
 * then «<what it is> <brand>» («Cámara Dahua»). Never the vendor's legal name.
 */
export function deviceName(d) {
  if (!d) return t('devices.unnamed')
  const own = d.name || d.device_name
  if (own) return own
  const host = d.hostname || d.device_hostname
  if (host && !cryptic(host)) return host
  if (!weakWebTitle(d.web_title)) return d.web_title
  const brand = shortBrand(d.vendor || d.device_vendor)
  const cat = knownCategory(d)
  const what = cat ? t('cat.' + cat) : null
  if (what && brand) return i18n.locale === 'en' ? `${brand} ${catWord(cat)}` : `${what} ${brand}`
  return brand || what || host || t('devices.unnamed')
}

/** Secondary line under a device name: whatever the title did not already show. */
export function deviceSubtitle(d) {
  const primary = deviceName(d)
  const host = d?.hostname
  const brand = shortBrand(d?.vendor)
  const parts = [host, d?.model || (weakWebTitle(d?.web_title) ? null : d.web_title) || (brand && !primary.includes(brand) ? brand : null)]
    .filter((v) => v && v !== primary)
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

// Friendly names for common DNS-SD service types (product names: not translated).
const SERVICES = {
  '_googlecast._tcp': 'Google Cast', '_airplay._tcp': 'AirPlay', '_raop._tcp': 'AirPlay Audio', '_ipp._tcp': 'IPP',
  '_ipps._tcp': 'IPPS', '_printer._tcp': 'LPD', '_pdl-datastream._tcp': 'RAW 9100', '_uscan._tcp': 'eSCL', '_scanner._tcp': 'Scanner',
  '_hap._tcp': 'HomeKit', '_homekit._tcp': 'HomeKit', '_spotify-connect._tcp': 'Spotify Connect', '_sonos._tcp': 'Sonos',
  '_smb._tcp': 'SMB', '_afpovertcp._tcp': 'AFP', '_adisk._tcp': 'Time Machine', '_ssh._tcp': 'SSH', '_sftp-ssh._tcp': 'SFTP',
  '_http._tcp': 'HTTP', '_https._tcp': 'HTTPS', '_workstation._tcp': 'Workstation', '_matter._tcp': 'Matter', '_matterc._udp': 'Matter',
  '_esphomelib._tcp': 'ESPHome', '_hue._tcp': 'Philips Hue', '_shelly._tcp': 'Shelly', '_companion-link._tcp': 'Apple Continuity',
  '_amzn-wplay._tcp': 'Fire TV', '_mediaremotetv._tcp': 'Apple TV Remote', '_apple-mobdev2._tcp': 'Apple Sync', '_axis-video._tcp': 'Axis Video',
  '_rfb._tcp': 'VNC', '_rdlink._tcp': 'Remote Desktop', '_device-info._tcp': 'Device info',
}

/** Label for a service row: friendly DNS-SD name or the UPnP device type's short form. */
export function serviceLabel(svc) {
  if (svc.source === 'ssdp') {
    const parts = (svc.type || '').split(':')
    return parts.length >= 3 ? parts[parts.length - 2] : svc.type
  }
  return SERVICES[svc.type] || svc.type
}

/** "mdns:_ipp._tcp" -> "because it announces IPP" (null if not automatic). */
export function autoReason(reason) {
  if (!reason) return ''
  const i = reason.indexOf(':')
  const kind = reason.slice(0, i), value = reason.slice(i + 1)
  const shown = kind === 'mdns' ? (SERVICES[value] || value) : value
  const key = 'ident.by_' + kind
  const out = t(key, { value: shown })
  return out === key ? reason : out
}

/** Name plus MAC, to tell apart two devices with the same name (merge confirmations). */
export function deviceLabel(d) {
  return `${deviceName(d)} (${d.mac})`
}

/** A category inside a sentence: «Parece portátil», but «Parece NAS» and «Parece IoT». */
export function catWord(cat) {
  const w = t('cat.' + cat)
  return /^\p{Lu}[\p{Ll}\s]+$/u.test(w) ? w.toLowerCase() : w
}
